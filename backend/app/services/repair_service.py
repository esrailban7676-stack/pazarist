"""Yerel Tamir / Bakım / Tadilat Hizmetleri ve Randevu servisleri."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import invalidate_impact_cache, invalidate_repair_cache, repair_cache
from app.core.dependencies import verify_ownership
from app.models.catalog import Category
from app.models.repair import RepairAppointment, RepairService
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta
from app.schemas.repair import (
    RepairAppointmentCreateRequest,
    RepairAppointmentResponse,
    RepairAppointmentStatusRequest,
    RepairServiceCreateRequest,
    RepairServiceResponse,
    RepairServiceUpdateRequest,
)
from app.services.notification_service import (
    notify_repair_appointment_created,
    notify_repair_appointment_updated,
)

APPOINTMENT_STATUS_LABELS: dict[str, str] = {
    "talep_edildi": "Talep Alındı — Esnaf Onayı Bekleniyor",
    "onaylandi": "Onaylandı — Usta Sizi Bekliyor",
    "tamamlandi": "Tamamlandı — Ürün Yenilendi",
    "iptal_edildi": "İptal Edildi",
}

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "talep_edildi": {"onaylandi", "tamamlandi", "iptal_edildi"},
    "onaylandi": {"tamamlandi", "iptal_edildi"},
    "tamamlandi": set(),
    "iptal_edildi": set(),
}


def _get_merchant_store(db: Session, *, current_user: User) -> Store:
    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.owner_id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.neighborhood,
                Store.verification_status,
                Store.is_published,
            )
        )
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tamir hizmeti yönetmek için önce mağaza profilinizi oluşturmalısınız.",
        )
    return store


def _ensure_active_category(db: Session, category_id: int) -> Category:
    category = db.scalars(
        select(Category)
        .options(load_only(Category.id, Category.name, Category.is_active))
        .where(Category.id == category_id, Category.is_active.is_(True))
    ).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seçilen kategori bulunamadı veya şu anda aktif değil.",
        )
    return category


def _build_service_response(row) -> RepairServiceResponse:
    return RepairServiceResponse(
        id=row.id,
        store_id=row.store_id,
        store_name=row.store_name,
        store_slug=row.store_slug,
        store_city=row.store_city,
        store_district=row.store_district,
        store_neighborhood=row.store_neighborhood,
        store_verified=(row.verification_status == "onaylandi"),
        category_id=row.category_id,
        category_name=row.category_name,
        title=row.title,
        estimated_min_price=float(row.estimated_min_price),
        estimated_max_price=float(row.estimated_max_price),
        turnaround_days=row.turnaround_days,
        description=row.description,
        is_active=row.is_active,
        created_at=row.created_at,
    )


def _fetch_service_row(db: Session, service_id: int):
    stmt = (
        select(
            RepairService.id,
            RepairService.store_id,
            RepairService.category_id,
            RepairService.title,
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            RepairService.turnaround_days,
            RepairService.description,
            RepairService.is_active,
            RepairService.created_at,
            Store.owner_id.label("store_owner_id"),
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Store.city.label("store_city"),
            Store.district.label("store_district"),
            Store.neighborhood.label("store_neighborhood"),
            Store.verification_status.label("verification_status"),
            Store.is_published.label("store_is_published"),
            Category.name.label("category_name"),
        )
        .join(Store, Store.id == RepairService.store_id)
        .join(Category, Category.id == RepairService.category_id)
        .where(RepairService.id == service_id)
    )
    return db.execute(stmt).first()


def create_repair_service(
    db: Session,
    *,
    current_user: User,
    payload: RepairServiceCreateRequest,
) -> RepairServiceResponse:
    """Esnafın mağazasına yeni tamir / bakım / tadilat hizmeti ekler."""
    store = _get_merchant_store(db, current_user=current_user)
    _ensure_active_category(db, payload.category_id)

    service = RepairService(
        store_id=store.id,
        category_id=payload.category_id,
        title=payload.title,
        estimated_min_price=payload.estimated_min_price,
        estimated_max_price=payload.estimated_max_price,
        turnaround_days=payload.turnaround_days,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    invalidate_repair_cache()

    row = _fetch_service_row(db, service.id)
    return _build_service_response(row)


def list_merchant_repair_services(
    db: Session,
    *,
    current_user: User,
    page: int = 1,
    limit: int = 20,
) -> tuple[list[RepairServiceResponse], PaginationMeta]:
    """Esnafın kendi mağazasındaki tüm tamir hizmetlerini sayfalı listeler."""
    store = _get_merchant_store(db, current_user=current_user)
    total = int(
        db.scalar(
            select(func.count(RepairService.id)).where(RepairService.store_id == store.id)
        )
        or 0
    )

    stmt = (
        select(
            RepairService.id,
            RepairService.store_id,
            RepairService.category_id,
            RepairService.title,
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            RepairService.turnaround_days,
            RepairService.description,
            RepairService.is_active,
            RepairService.created_at,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Store.city.label("store_city"),
            Store.district.label("store_district"),
            Store.neighborhood.label("store_neighborhood"),
            Store.verification_status.label("verification_status"),
            Category.name.label("category_name"),
        )
        .join(Store, Store.id == RepairService.store_id)
        .join(Category, Category.id == RepairService.category_id)
        .where(RepairService.store_id == store.id)
        .order_by(RepairService.created_at.desc(), RepairService.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    items = [_build_service_response(row) for row in rows]
    return items, PaginationMeta.from_query(page=page, limit=limit, total_items=total)


def update_repair_service(
    db: Session,
    *,
    current_user: User,
    service_id: int,
    payload: RepairServiceUpdateRequest,
) -> RepairServiceResponse:
    """Esnafın kendi tamir hizmetini sahiplik doğrulamasıyla günceller."""
    service = db.scalars(
        select(RepairService)
        .options(
            load_only(
                RepairService.id,
                RepairService.store_id,
                RepairService.category_id,
                RepairService.title,
                RepairService.estimated_min_price,
                RepairService.estimated_max_price,
                RepairService.turnaround_days,
                RepairService.description,
                RepairService.is_active,
            )
        )
        .where(RepairService.id == service_id)
    ).first()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Güncellenmek istenen tamir hizmeti bulunamadı.",
        )

    store = _get_merchant_store(db, current_user=current_user)
    verify_ownership(
        resource_owner_id=store.id,
        current_user=User(id=service.store_id, role="esnaf"),  # store_id eşleşmesi aşağıda kontrol edilir
        allow_admin=False,
        resource_label="tamir hizmeti",
    ) if False else None

    if service.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yalnızca kendi mağazanıza ait tamir hizmetlerini güncelleyebilirsiniz.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates and updates["category_id"] is not None:
        _ensure_active_category(db, updates["category_id"])

    new_min = updates.get("estimated_min_price", service.estimated_min_price)
    new_max = updates.get("estimated_max_price", service.estimated_max_price)
    if new_max < new_min:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tahmini maksimum ücret, minimum ücretten küçük olamaz.",
        )

    for field, val in updates.items():
        setattr(service, field, val)

    db.commit()
    invalidate_repair_cache()
    row = _fetch_service_row(db, service.id)
    return _build_service_response(row)


def delete_repair_service(
    db: Session,
    *,
    current_user: User,
    service_id: int,
) -> None:
    """Esnafın tamir hizmetini sahiplik doğrulamasıyla siler."""
    store = _get_merchant_store(db, current_user=current_user)
    service = db.scalars(
        select(RepairService)
        .options(load_only(RepairService.id, RepairService.store_id))
        .where(RepairService.id == service_id)
    ).first()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Silinmek istenen tamir hizmeti bulunamadı.",
        )
    if service.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yalnızca kendi mağazanıza ait tamir hizmetlerini silebilirsiniz.",
        )

    db.delete(service)
    db.commit()
    invalidate_repair_cache()


def list_public_repair_services(
    db: Session,
    *,
    city: str | None = None,
    district: str | None = None,
    neighborhood: str | None = None,
    category_id: int | None = None,
    q: str | None = None,
    page: int = 1,
    limit: int = 20,
) -> tuple[list[RepairServiceResponse], PaginationMeta]:
    """Herkese açık yerel tamir ustası rehberini konum ve kategori filtreli listeler."""
    norm_city = (city or "").strip().lower()
    norm_district = (district or "").strip().lower()
    norm_neighborhood = (neighborhood or "").strip().lower()
    norm_q = (q or "").strip().lower()

    cache_key = (
        f"repair:public:c={norm_city}:d={norm_district}:n={norm_neighborhood}"
        f":cat={category_id}:q={norm_q}:p={page}:l={limit}"
    )
    cached = repair_cache.get(cache_key)
    if cached is not None:
        items_data, pagination_data = cached
        return (
            [RepairServiceResponse(**item) for item in items_data],
            PaginationMeta(**pagination_data),
        )

    conditions = [
        RepairService.is_active.is_(True),
        Store.is_published.is_(True),
    ]
    if norm_city:
        conditions.append(Store.city.ilike(city.strip()))
    if norm_district:
        conditions.append(Store.district.ilike(district.strip()))
    if norm_neighborhood:
        conditions.append(Store.neighborhood.ilike(neighborhood.strip()))
    if category_id is not None:
        conditions.append(RepairService.category_id == category_id)
    if norm_q:
        like_q = f"%{norm_q}%"
        conditions.append(
            func.lower(RepairService.title).like(like_q)
            | func.lower(func.coalesce(RepairService.description, "")).like(like_q)
            | func.lower(Store.name).like(like_q)
        )

    total = int(
        db.scalar(
            select(func.count(RepairService.id))
            .select_from(RepairService)
            .join(Store, Store.id == RepairService.store_id)
            .where(*conditions)
        )
        or 0
    )

    stmt = (
        select(
            RepairService.id,
            RepairService.store_id,
            RepairService.category_id,
            RepairService.title,
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            RepairService.turnaround_days,
            RepairService.description,
            RepairService.is_active,
            RepairService.created_at,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Store.city.label("store_city"),
            Store.district.label("store_district"),
            Store.neighborhood.label("store_neighborhood"),
            Store.verification_status.label("verification_status"),
            Category.name.label("category_name"),
        )
        .join(Store, Store.id == RepairService.store_id)
        .join(Category, Category.id == RepairService.category_id)
        .where(*conditions)
        .order_by(
            (Store.verification_status == "onaylandi").desc(),
            RepairService.created_at.desc(),
            RepairService.id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    items = [_build_service_response(row) for row in rows]
    pagination = PaginationMeta.from_query(page=page, limit=limit, total_items=total)

    repair_cache.set(
        cache_key,
        ([item.model_dump(mode="json") for item in items], pagination.model_dump(mode="json")),
    )
    return items, pagination


def _fetch_appointment_response(db: Session, appointment_id: int) -> RepairAppointmentResponse:
    stmt = (
        select(
            RepairAppointment.id,
            RepairAppointment.service_id,
            RepairAppointment.user_id,
            RepairAppointment.store_id,
            RepairAppointment.item_description,
            RepairAppointment.preferred_date,
            RepairAppointment.status,
            RepairAppointment.merchant_note,
            RepairAppointment.created_at,
            RepairAppointment.updated_at,
            RepairService.title.label("service_title"),
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            User.full_name.label("customer_name"),
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
        )
        .join(RepairService, RepairService.id == RepairAppointment.service_id)
        .join(User, User.id == RepairAppointment.user_id)
        .join(Store, Store.id == RepairAppointment.store_id)
        .where(RepairAppointment.id == appointment_id)
    )
    row = db.execute(stmt).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tamir randevusu bulunamadı.",
        )
    return RepairAppointmentResponse(
        id=row.id,
        service_id=row.service_id,
        service_title=row.service_title,
        user_id=row.user_id,
        customer_name=row.customer_name,
        store_id=row.store_id,
        store_name=row.store_name,
        store_slug=row.store_slug,
        item_description=row.item_description,
        preferred_date=row.preferred_date,
        status=row.status,
        status_label=APPOINTMENT_STATUS_LABELS.get(row.status, row.status),
        merchant_note=row.merchant_note,
        estimated_min_price=float(row.estimated_min_price),
        estimated_max_price=float(row.estimated_max_price),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def create_repair_appointment(
    db: Session,
    *,
    current_user: User,
    service_id: int,
    payload: RepairAppointmentCreateRequest,
) -> RepairAppointmentResponse:
    """Müşteri için yerel tamir ustasına randevu talebi oluşturur ve esnafa bildirim gönderir."""
    row = _fetch_service_row(db, service_id)
    if row is None or not row.is_active or not row.store_is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seçilen tamir hizmeti bulunamadı veya şu anda randevuya kapalı.",
        )

    appointment = RepairAppointment(
        service_id=row.id,
        user_id=current_user.id,
        store_id=row.store_id,
        item_description=payload.item_description,
        preferred_date=payload.preferred_date,
        status="talep_edildi",
    )
    db.add(appointment)
    db.flush()

    notify_repair_appointment_created(
        db,
        merchant_user_id=row.store_owner_id,
        service_title=row.title,
        preferred_date_str=payload.preferred_date.isoformat(),
    )
    db.commit()
    return _fetch_appointment_response(db, appointment.id)


def list_customer_repair_appointments(
    db: Session,
    *,
    current_user: User,
    page: int = 1,
    limit: int = 20,
) -> tuple[list[RepairAppointmentResponse], PaginationMeta]:
    """Müşterinin kendi tamir randevularını sayfalı listeler."""
    total = int(
        db.scalar(
            select(func.count(RepairAppointment.id)).where(
                RepairAppointment.user_id == current_user.id
            )
        )
        or 0
    )

    stmt = (
        select(
            RepairAppointment.id,
            RepairAppointment.service_id,
            RepairAppointment.user_id,
            RepairAppointment.store_id,
            RepairAppointment.item_description,
            RepairAppointment.preferred_date,
            RepairAppointment.status,
            RepairAppointment.merchant_note,
            RepairAppointment.created_at,
            RepairAppointment.updated_at,
            RepairService.title.label("service_title"),
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            User.full_name.label("customer_name"),
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
        )
        .join(RepairService, RepairService.id == RepairAppointment.service_id)
        .join(User, User.id == RepairAppointment.user_id)
        .join(Store, Store.id == RepairAppointment.store_id)
        .where(RepairAppointment.user_id == current_user.id)
        .order_by(RepairAppointment.created_at.desc(), RepairAppointment.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    items = [
        RepairAppointmentResponse(
            id=r.id,
            service_id=r.service_id,
            service_title=r.service_title,
            user_id=r.user_id,
            customer_name=r.customer_name,
            store_id=r.store_id,
            store_name=r.store_name,
            store_slug=r.store_slug,
            item_description=r.item_description,
            preferred_date=r.preferred_date,
            status=r.status,
            status_label=APPOINTMENT_STATUS_LABELS.get(r.status, r.status),
            merchant_note=r.merchant_note,
            estimated_min_price=float(r.estimated_min_price),
            estimated_max_price=float(r.estimated_max_price),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]
    return items, PaginationMeta.from_query(page=page, limit=limit, total_items=total)


def list_merchant_repair_appointments(
    db: Session,
    *,
    current_user: User,
    status_filter: str | None = None,
    page: int = 1,
    limit: int = 20,
) -> tuple[list[RepairAppointmentResponse], PaginationMeta]:
    """Esnafın mağazasına gelen tamir randevularını sayfalı listeler."""
    store = _get_merchant_store(db, current_user=current_user)
    conditions = [RepairAppointment.store_id == store.id]
    if status_filter:
        conditions.append(RepairAppointment.status == status_filter)

    total = int(
        db.scalar(select(func.count(RepairAppointment.id)).where(*conditions)) or 0
    )

    stmt = (
        select(
            RepairAppointment.id,
            RepairAppointment.service_id,
            RepairAppointment.user_id,
            RepairAppointment.store_id,
            RepairAppointment.item_description,
            RepairAppointment.preferred_date,
            RepairAppointment.status,
            RepairAppointment.merchant_note,
            RepairAppointment.created_at,
            RepairAppointment.updated_at,
            RepairService.title.label("service_title"),
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            User.full_name.label("customer_name"),
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
        )
        .join(RepairService, RepairService.id == RepairAppointment.service_id)
        .join(User, User.id == RepairAppointment.user_id)
        .join(Store, Store.id == RepairAppointment.store_id)
        .where(*conditions)
        .order_by(RepairAppointment.created_at.desc(), RepairAppointment.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    items = [
        RepairAppointmentResponse(
            id=r.id,
            service_id=r.service_id,
            service_title=r.service_title,
            user_id=r.user_id,
            customer_name=r.customer_name,
            store_id=r.store_id,
            store_name=r.store_name,
            store_slug=r.store_slug,
            item_description=r.item_description,
            preferred_date=r.preferred_date,
            status=r.status,
            status_label=APPOINTMENT_STATUS_LABELS.get(r.status, r.status),
            merchant_note=r.merchant_note,
            estimated_min_price=float(r.estimated_min_price),
            estimated_max_price=float(r.estimated_max_price),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]
    return items, PaginationMeta.from_query(page=page, limit=limit, total_items=total)


def update_repair_appointment_status(
    db: Session,
    *,
    current_user: User,
    appointment_id: int,
    payload: RepairAppointmentStatusRequest,
) -> RepairAppointmentResponse:
    """Esnafın gelen tamir randevusunu onaylamasını, tamamlamasını veya iptal etmesini sağlar."""
    store = _get_merchant_store(db, current_user=current_user)
    appointment = db.scalars(
        select(RepairAppointment)
        .options(
            load_only(
                RepairAppointment.id,
                RepairAppointment.service_id,
                RepairAppointment.user_id,
                RepairAppointment.store_id,
                RepairAppointment.status,
                RepairAppointment.merchant_note,
            )
        )
        .where(RepairAppointment.id == appointment_id)
    ).first()
    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Güncellenmek istenen tamir randevusu bulunamadı.",
        )

    if appointment.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yalnızca kendi mağazanıza gelen tamir randevularını yönetebilirsiniz.",
        )

    allowed = ALLOWED_STATUS_TRANSITIONS.get(appointment.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"'{appointment.status}' durumundaki bir tamir randevusu "
                f"'{payload.status}' durumuna geçirilemez."
            ),
        )

    service_title = db.scalar(
        select(RepairService.title).where(RepairService.id == appointment.service_id)
    ) or "Tamir Hizmeti"

    appointment.status = payload.status
    if payload.merchant_note is not None:
        appointment.merchant_note = payload.merchant_note

    notify_repair_appointment_updated(
        db,
        customer_user_id=appointment.user_id,
        store_name=store.name,
        service_title=service_title,
        new_status=payload.status,
    )
    db.commit()
    invalidate_impact_cache(user_id=appointment.user_id, store_id=store.id)
    return _fetch_appointment_response(db, appointment.id)
