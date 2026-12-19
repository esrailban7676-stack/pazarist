"""Doğrulanmış sipariş tabanlı mağaza değerlendirme/yorum ve moderasyon servisleri."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import invalidate_store_cache
from app.core.dependencies import verify_ownership
from app.models.commerce import Order
from app.models.engagement import Review
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.engagement import (
    RatingDistributionItem,
    ReviewCreateRequest,
    ReviewResponse,
    StoreReviewsSummary,
)
from app.services.audit_service import record_audit_log


def _recalculate_store_rating(db: Session, *, store_id: int) -> tuple[Decimal, int]:
    """Mağazanın görünür yorumlarına göre ortalama puan ve yorum sayısını tutarlı günceller."""
    stats_row = db.execute(
        select(
            func.count(Review.id).label("cnt"),
            func.avg(Review.rating).label("avg_val"),
        ).where(
            Review.store_id == store_id,
            Review.is_visible.is_(True),
        )
    ).first()

    review_count = int(stats_row.cnt or 0) if stats_row is not None else 0
    if review_count > 0 and stats_row is not None and stats_row.avg_val is not None:
        average_rating = Decimal(str(stats_row.avg_val)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    else:
        average_rating = Decimal("0.00")

    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.average_rating, Store.review_count))
        .where(Store.id == store_id)
    ).first()
    if store is not None:
        store.average_rating = average_rating
        store.review_count = review_count

    return average_rating, review_count


def _fetch_review_detail_by_id(db: Session, *, review_id: int) -> ReviewResponse:
    row = db.execute(
        select(
            Review.id,
            Review.order_id,
            Review.store_id,
            Review.user_id,
            User.full_name.label("reviewer_name"),
            Review.rating,
            Review.comment,
            Review.is_visible,
            Review.created_at,
        )
        .join(User, User.id == Review.user_id)
        .where(Review.id == review_id)
    ).first()
    assert row is not None
    return ReviewResponse(
        id=row.id,
        order_id=row.order_id,
        store_id=row.store_id,
        user_id=row.user_id,
        reviewer_name=row.reviewer_name,
        rating=row.rating,
        comment=row.comment,
        is_visible=row.is_visible,
        created_at=row.created_at,
    )


def create_order_review(
    db: Session,
    *,
    current_user: User,
    order_id: int,
    payload: ReviewCreateRequest,
) -> ReviewResponse:
    """Yalnızca tamamlanmış kendi siparişi için sipariş başına en fazla 1 değerlendirme oluşturur."""
    order = db.scalars(
        select(Order)
        .options(load_only(Order.id, Order.user_id, Order.store_id, Order.status))
        .where(Order.id == order_id)
    ).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Değerlendirmek istediğiniz sipariş kaydı bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=order.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="sipariş",
    )

    if order.status != "tamamlandi":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Yalnızca teslim alınmış ve 'Tamamlandı' durumundaki siparişler için "
                "değerlendirme bırakabilirsiniz."
            ),
        )

    existing_review_id = db.scalar(
        select(Review.id).where(Review.order_id == order.id)
    )
    if existing_review_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu sipariş için daha önce değerlendirme yaptınız. Sipariş başına en fazla 1 yorum bırakılabilir.",
        )

    store_slug = db.scalar(select(Store.slug).where(Store.id == order.store_id))

    review = Review(
        order_id=order.id,
        store_id=order.store_id,
        user_id=current_user.id,
        rating=payload.rating,
        comment=payload.comment,
        is_visible=True,
    )
    db.add(review)
    db.flush()

    _recalculate_store_rating(db, store_id=order.store_id)
    db.commit()

    if store_slug:
        invalidate_store_cache(store_slug)

    return _fetch_review_detail_by_id(db, review_id=review.id)


def list_store_reviews_by_slug(
    db: Session,
    *,
    slug: str,
    pagination: PaginationParams,
    rating_filter: int | None = None,
) -> tuple[StoreReviewsSummary, list[ReviewResponse], PaginationMeta]:
    """Mağazanın herkese açık yorumlarını, yıldız dağılım özeti ve sayfalama ile döndürür."""
    normalized_slug = slug.strip().lower()
    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.average_rating,
                Store.review_count,
                Store.is_published,
                Store.verification_status,
            )
        )
        .where(
            Store.slug == normalized_slug,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Değerlendirmelerini görüntülemek istediğiniz mağaza bulunamadı.",
        )

    dist_rows = db.execute(
        select(Review.rating, func.count(Review.id).label("cnt"))
        .where(Review.store_id == store.id, Review.is_visible.is_(True))
        .group_by(Review.rating)
    ).all()
    counts_by_star = {int(r.rating): int(r.cnt) for r in dist_rows}
    total_visible = sum(counts_by_star.values())

    distribution = [
        RatingDistributionItem(
            stars=stars,
            count=counts_by_star.get(stars, 0),
            percentage=(
                round((counts_by_star.get(stars, 0) / total_visible) * 100.0, 1)
                if total_visible > 0
                else 0.0
            ),
        )
        for stars in range(5, 0, -1)
    ]

    summary = StoreReviewsSummary(
        store_id=store.id,
        store_name=store.name,
        store_slug=store.slug,
        average_rating=float(store.average_rating),
        review_count=int(store.review_count),
        distribution=distribution,
    )

    filters = [Review.store_id == store.id, Review.is_visible.is_(True)]
    if rating_filter is not None:
        filters.append(Review.rating == rating_filter)

    total_items = int(db.scalar(select(func.count(Review.id)).where(*filters)) or 0)
    rows = db.execute(
        select(
            Review.id,
            Review.order_id,
            Review.store_id,
            Review.user_id,
            User.full_name.label("reviewer_name"),
            Review.rating,
            Review.comment,
            Review.is_visible,
            Review.created_at,
        )
        .join(User, User.id == Review.user_id)
        .where(*filters)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [
        ReviewResponse(
            id=row.id,
            order_id=row.order_id,
            store_id=row.store_id,
            user_id=row.user_id,
            reviewer_name=row.reviewer_name,
            rating=row.rating,
            comment=row.comment,
            is_visible=row.is_visible,
            created_at=row.created_at,
        )
        for row in rows
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return summary, items, meta


def moderate_remove_review_by_admin(
    db: Session,
    *,
    review_id: int,
    admin_user_id: int | None = None,
    client_ip: str | None = None,
) -> dict[str, int | float]:
    """Admin tarafından uygunsuz değerlendirmeyi yayından kaldırır ve mağaza puanını günceller."""
    review = db.scalars(
        select(Review)
        .options(load_only(Review.id, Review.store_id, Review.is_visible))
        .where(Review.id == review_id)
    ).first()
    if review is None or not review.is_visible:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kaldırılmak istenen değerlendirme kaydı bulunamadı.",
        )

    store_slug = db.scalar(select(Store.slug).where(Store.id == review.store_id))
    review.is_visible = False
    db.flush()
    avg_rating, review_count = _recalculate_store_rating(db, store_id=review.store_id)
    record_audit_log(
        db,
        actor_user_id=admin_user_id,
        action="admin.review_removed",
        target_type="review",
        target_id=review.id,
        ip_address=client_ip,
        metadata={"store_id": review.store_id},
    )
    db.commit()

    if store_slug:
        invalidate_store_cache(store_slug)

    return {
        "review_id": review.id,
        "store_id": review.store_id,
        "average_rating": float(avg_rating),
        "review_count": review_count,
    }
