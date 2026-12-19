"""İçerik şikâyet ve Admin moderasyon iş akışı servis katmanı."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import invalidate_search_cache, invalidate_store_cache
from app.models.catalog import Product
from app.models.engagement import Review
from app.models.security import ContentReport
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.security import (
    AdminContentReportResponse,
    ContentReportCreateRequest,
    ContentReportResolveRequest,
    ContentReportResponse,
    ReportStatus,
    ReportTargetType,
)
from app.services.audit_service import record_audit_log
from app.services.review_service import _recalculate_store_rating


def _verify_target_exists(db: Session, *, target_type: ReportTargetType, target_id: int) -> None:
    if target_type == "product":
        exists = db.scalar(
            select(Product.id).where(Product.id == target_id, Product.is_deleted.is_(False))
        )
        label = "Ürün"
    elif target_type == "review":
        exists = db.scalar(select(Review.id).where(Review.id == target_id))
        label = "Değerlendirme"
    else:
        exists = db.scalar(select(Store.id).where(Store.id == target_id))
        label = "Mağaza"

    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bildirilmek istenen {label.lower()} kaydı bulunamadı.",
        )


def create_content_report(
    db: Session,
    *,
    reporter_user: User,
    payload: ContentReportCreateRequest,
    client_ip: str | None = None,
) -> ContentReportResponse:
    """Kullanıcı içerik şikâyeti oluşturur; aynı hedef için mükerrer bekleyen şikâyeti engeller."""
    _verify_target_exists(db, target_type=payload.target_type, target_id=payload.target_id)

    existing_pending_id = db.scalar(
        select(ContentReport.id).where(
            ContentReport.reporter_id == reporter_user.id,
            ContentReport.target_type == payload.target_type,
            ContentReport.target_id == payload.target_id,
            ContentReport.status == "beklemede",
        )
    )
    if existing_pending_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu içerik için zaten inceleme bekleyen bir bildiriminiz bulunuyor.",
        )

    report = ContentReport(
        reporter_id=reporter_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason_code=payload.reason_code,
        description=payload.description,
        status="beklemede",
    )
    db.add(report)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=reporter_user.id,
        action="report.created",
        target_type=payload.target_type,
        target_id=payload.target_id,
        ip_address=client_ip,
        metadata={"report_id": report.id, "reason_code": payload.reason_code},
    )
    db.commit()
    db.refresh(report)
    return ContentReportResponse.model_validate(report)


def list_reports_for_admin(
    db: Session,
    *,
    pagination: PaginationParams,
    status_filter: ReportStatus | None = None,
    target_type: ReportTargetType | None = None,
) -> tuple[list[AdminContentReportResponse], PaginationMeta]:
    """Admin moderasyon kuyruğu için sayfalı ve filtrelenebilir şikâyet listesi döndürür."""
    filters = []
    if status_filter is not None:
        filters.append(ContentReport.status == status_filter)
    if target_type is not None:
        filters.append(ContentReport.target_type == target_type)

    count_stmt = select(func.count(ContentReport.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total_items = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(ContentReport)
        .options(
            load_only(
                ContentReport.id,
                ContentReport.reporter_id,
                ContentReport.target_type,
                ContentReport.target_id,
                ContentReport.reason_code,
                ContentReport.description,
                ContentReport.status,
                ContentReport.resolved_by,
                ContentReport.resolution_note,
                ContentReport.created_at,
            )
        )
        .order_by(ContentReport.created_at.desc(), ContentReport.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    if filters:
        items_stmt = items_stmt.where(*filters)

    reports = db.scalars(items_stmt).all()

    reporter_ids = {r.reporter_id for r in reports}
    reporters_map: dict[int, tuple[str, str]] = {}
    if reporter_ids:
        rows = db.execute(
            select(User.id, User.email, User.full_name).where(User.id.in_(reporter_ids))
        ).all()
        reporters_map = {int(r[0]): (str(r[1]), str(r[2])) for r in rows}

    product_ids = {r.target_id for r in reports if r.target_type == "product"}
    review_ids = {r.target_id for r in reports if r.target_type == "review"}
    store_ids = {r.target_id for r in reports if r.target_type == "store"}

    product_names: dict[int, str] = {}
    if product_ids:
        for pid, pname in db.execute(
            select(Product.id, Product.name).where(Product.id.in_(product_ids))
        ).all():
            product_names[int(pid)] = str(pname)

    review_comments: dict[int, str] = {}
    if review_ids:
        for rid, rcomment in db.execute(
            select(Review.id, Review.comment).where(Review.id.in_(review_ids))
        ).all():
            text = str(rcomment)
            review_comments[int(rid)] = text[:80] + ("..." if len(text) > 80 else "")

    store_names: dict[int, str] = {}
    if store_ids:
        for sid, sname in db.execute(
            select(Store.id, Store.name).where(Store.id.in_(store_ids))
        ).all():
            store_names[int(sid)] = str(sname)

    items: list[AdminContentReportResponse] = []
    for report in reports:
        rep_email, rep_name = reporters_map.get(report.reporter_id, (None, None))
        if report.target_type == "product":
            summary = product_names.get(report.target_id, f"Ürün #{report.target_id}")
        elif report.target_type == "review":
            summary = review_comments.get(report.target_id, f"Yorum #{report.target_id}")
        else:
            summary = store_names.get(report.target_id, f"Mağaza #{report.target_id}")

        items.append(
            AdminContentReportResponse(
                id=report.id,
                reporter_id=report.reporter_id,
                reporter_email=rep_email,
                reporter_name=rep_name,
                target_type=report.target_type,
                target_id=report.target_id,
                target_summary=summary,
                reason_code=report.reason_code,
                description=report.description,
                status=report.status,
                resolved_by=report.resolved_by,
                resolution_note=report.resolution_note,
                created_at=report.created_at,
            )
        )

    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def _deactivate_reported_target(
    db: Session,
    *,
    target_type: str,
    target_id: int,
) -> None:
    if target_type == "product":
        product = db.scalars(
            select(Product)
            .options(load_only(Product.id, Product.store_id, Product.visibility_status))
            .where(Product.id == target_id)
        ).first()
        if product is not None:
            product.visibility_status = "pasif"
            store_slug = db.scalar(select(Store.slug).where(Store.id == product.store_id))
            if store_slug:
                invalidate_store_cache(store_slug)
            invalidate_search_cache()
    elif target_type == "review":
        review = db.scalars(
            select(Review)
            .options(load_only(Review.id, Review.store_id, Review.is_visible))
            .where(Review.id == target_id)
        ).first()
        if review is not None and review.is_visible:
            review.is_visible = False
            db.flush()
            _recalculate_store_rating(db, store_id=review.store_id)
            store_slug = db.scalar(select(Store.slug).where(Store.id == review.store_id))
            if store_slug:
                invalidate_store_cache(store_slug)
    elif target_type == "store":
        store = db.scalars(
            select(Store)
            .options(load_only(Store.id, Store.slug, Store.is_published))
            .where(Store.id == target_id)
        ).first()
        if store is not None:
            store.is_published = False
            invalidate_store_cache(store.slug)
            invalidate_search_cache()


def resolve_content_report_by_admin(
    db: Session,
    *,
    report_id: int,
    admin_user: User,
    payload: ContentReportResolveRequest,
    client_ip: str | None = None,
) -> AdminContentReportResponse:
    """Admin şikâyeti onaylayıp içeriği pasife alır veya reddeder."""
    report = db.scalars(
        select(ContentReport)
        .options(
            load_only(
                ContentReport.id,
                ContentReport.reporter_id,
                ContentReport.target_type,
                ContentReport.target_id,
                ContentReport.reason_code,
                ContentReport.description,
                ContentReport.status,
                ContentReport.resolved_by,
                ContentReport.resolution_note,
                ContentReport.created_at,
            )
        )
        .where(ContentReport.id == report_id)
    ).first()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Çözümlenmek istenen şikâyet kaydı bulunamadı.",
        )

    if report.status != "beklemede":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu şikâyet kaydı daha önce sonuçlandırılmış.",
        )

    if payload.action == "pasife_al":
        _deactivate_reported_target(
            db,
            target_type=report.target_type,
            target_id=report.target_id,
        )
        report.status = "onaylandi"
    else:
        report.status = "reddedildi"

    report.resolved_by = admin_user.id
    report.resolution_note = payload.resolution_note

    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="admin.report_resolved",
        target_type=report.target_type,
        target_id=report.target_id,
        ip_address=client_ip,
        metadata={
            "report_id": report.id,
            "decision": payload.action,
            "new_status": report.status,
            "resolution_note": payload.resolution_note,
        },
    )
    db.commit()
    db.refresh(report)

    return AdminContentReportResponse(
        id=report.id,
        reporter_id=report.reporter_id,
        target_type=report.target_type,
        target_id=report.target_id,
        reason_code=report.reason_code,
        description=report.description,
        status=report.status,
        resolved_by=report.resolved_by,
        resolution_note=report.resolution_note,
        created_at=report.created_at,
    )
