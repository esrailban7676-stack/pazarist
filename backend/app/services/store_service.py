"""Yerel Esnaf Mağaza Profili, Doğrulama Akışı, Dijital Vitrin ve Analitik servis katmanı."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only

from app.core.cache import (
    invalidate_store_cache,
    store_list_cache_key,
    store_slug_cache_key,
    storefront_cache,
)
from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.engagement import FavoriteStore
from app.models.store import Store, StoreVerification
from app.models.user import User
from app.services.audit_service import record_audit_log
from app.services.notification_service import notify_store_verification
from app.services.qr_service import (
    build_qr_target_url,
    get_qr_scan_counts,
    record_qr_scan,
    render_qr_png,
    render_qr_svg,
)
from app.services.scorecard_service import compute_store_scorecards_batch
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.store import (
    DailySales,
    PendingStoreItemResponse,
    QrPosterQuery,
    QrSource,
    StoreAnalyticsResponse,
    StoreSalesResponse,
    TopProduct,
    StoreCreateRequest,
    StoreDetailResponse,
    StorePrimaryCategoryItem,
    StoreProductCounts,
    StorePublicResponse,
    StoreScorecardResponse,
    StoreUpdateRequest,
    StoreVerificationActionRequest,
    StoreVerificationHistoryItem,
    build_delivery_options,
    build_location_card,
    build_verification_badge,
)
from app.utils.slug import generate_unique_store_slug


def _store_load_options():
    """Mağaza kayıtlarını `SELECT *` yerine açık kolon listesiyle yükler."""
    return load_only(
        Store.id,
        Store.owner_id,
        Store.name,
        Store.slug,
        Store.primary_category_id,
        Store.sale_highlights,
        Store.tagline,
        Store.description,
        Store.phone,
        Store.city,
        Store.district,
        Store.neighborhood,
        Store.address,
        Store.working_hours,
        Store.opens_at,
        Store.closes_at,
        Store.open_days,
        Store.offers_pickup,
        Store.offers_local_delivery,
        Store.verification_status,
        Store.rejection_reason,
        Store.is_published,
        Store.logo_url,
        Store.cover_url,
        Store.average_rating,
        Store.review_count,
        Store.view_count,
        Store.created_at,
        Store.updated_at,
    )


def _verification_load_options():
    """Doğrulama geçmişi kayıtlarını açık kolon listesiyle yükler."""
    return load_only(
        StoreVerification.id,
        StoreVerification.store_id,
        StoreVerification.reviewed_by,
        StoreVerification.status,
        StoreVerification.rejection_reason,
        StoreVerification.admin_note,
        StoreVerification.reviewed_at,
        StoreVerification.created_at,
    )


def _fetch_product_counts_by_store(
    db: Session,
    store_ids: list[int],
) -> dict[int, dict[str, int]]:
    """Birden fazla mağaza için vitrin/arka raf/taslak ürün sayılarını tek sorguda toplar (N+1 yok)."""
    if not store_ids:
        return {}

    stmt = (
        select(
            Product.store_id,
            Product.visibility_status,
            func.count(Product.id),
        )
        .where(
            Product.store_id.in_(store_ids),
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf", "taslak")),
        )
        .group_by(Product.store_id, Product.visibility_status)
    )
    rows = db.execute(stmt).all()
    counts: dict[int, dict[str, int]] = {
        sid: {"vitrin": 0, "arka_raf": 0, "taslak": 0} for sid in store_ids
    }
    for store_id, vis_status, count_val in rows:
        counts[int(store_id)][str(vis_status)] = int(count_val)
    return counts


def _fetch_verification_history(
    db: Session,
    store_id: int,
    *,
    limit: int = 10,
) -> list[StoreVerificationHistoryItem]:
    """Mağazaya ait son doğrulama işlem kayıtlarını en yeniden eskiye döndürür."""
    stmt = (
        select(StoreVerification)
        .options(_verification_load_options())
        .where(StoreVerification.store_id == store_id)
        .order_by(StoreVerification.created_at.desc(), StoreVerification.id.desc())
        .limit(limit)
    )
    records = db.scalars(stmt).all()
    return [StoreVerificationHistoryItem.model_validate(item) for item in records]


def _to_product_counts(raw: dict[str, int] | None) -> StoreProductCounts:
    showcase = int((raw or {}).get("vitrin", 0))
    back_shelf = int((raw or {}).get("arka_raf", 0))
    return StoreProductCounts(
        showcase_count=showcase,
        back_shelf_count=back_shelf,
        total_active_count=showcase + back_shelf,
    )


def _validate_active_primary_category(db: Session, category_id: int) -> StorePrimaryCategoryItem:
    """Seçilen ana konu kategorisinin gerçekten var ve aktif olduğunu doğrular."""
    cat = db.scalars(
        select(Category)
        .options(load_only(Category.id, Category.name, Category.slug, Category.is_active))
        .where(Category.id == category_id)
    ).first()
    if cat is None or not cat.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Seçilen dükkân kategorisi bulunamadı veya pasif durumdadır. Lütfen aktif bir kategori seçin.",
        )
    return StorePrimaryCategoryItem(id=cat.id, name=cat.name, slug=cat.slug)


def _to_public_response(
    store: Store,
    *,
    product_counts: StoreProductCounts | None = None,
    scorecard: StoreScorecardResponse | None = None,
) -> StorePublicResponse:
    badge = build_verification_badge(store.verification_status)
    highlights = list(store.sale_highlights) if isinstance(store.sale_highlights, list) else []
    primary_cat = scorecard.primary_category if scorecard is not None else None
    return StorePublicResponse(
        id=store.id,
        name=store.name,
        slug=store.slug,
        storefront_path=f"/magaza/{store.slug}",
        primary_category_id=store.primary_category_id,
        primary_category=primary_cat,
        sale_highlights=highlights,
        tagline=store.tagline,
        description=store.description,
        phone=store.phone,
        city=store.city,
        district=store.district,
        neighborhood=store.neighborhood,
        address=store.address,
        working_hours=store.working_hours,
        opens_at=store.opens_at,
        closes_at=store.closes_at,
        open_days=store.open_days,
        location=build_location_card(
            city=store.city,
            district=store.district,
            neighborhood=store.neighborhood,
            address=store.address,
        ),
        offers_pickup=bool(store.offers_pickup),
        offers_local_delivery=bool(store.offers_local_delivery),
        delivery_options=build_delivery_options(
            offers_pickup=bool(store.offers_pickup),
            offers_local_delivery=bool(store.offers_local_delivery),
        ),
        verification_status=badge.status,
        is_verified=badge.is_verified,
        verification_badge=badge,
        is_published=bool(store.is_published),
        logo_url=store.logo_url,
        cover_url=store.cover_url,
        average_rating=Decimal(store.average_rating),
        review_count=int(store.review_count),
        product_counts=product_counts or StoreProductCounts(),
        scorecard=scorecard,
        created_at=store.created_at,
        updated_at=store.updated_at,
    )


def _to_detail_response(
    db: Session,
    store: Store,
    *,
    raw_counts: dict[str, int] | None = None,
    include_history: bool = True,
) -> StoreDetailResponse:
    counts = raw_counts
    if counts is None:
        counts = _fetch_product_counts_by_store(db, [store.id]).get(store.id)
    scorecard = compute_store_scorecards_batch(db, stores=[store]).get(store.id)
    public = _to_public_response(
        store, product_counts=_to_product_counts(counts), scorecard=scorecard
    )
    history = _fetch_verification_history(db, store.id) if include_history else []
    return StoreDetailResponse(
        **public.model_dump(),
        owner_id=store.owner_id,
        rejection_reason=store.rejection_reason,
        view_count=int(store.view_count),
        verification_history=history,
    )


def _get_owned_store_or_404(db: Session, *, current_user: User) -> Store:
    """Oturumdaki esnafın kendi mağazasını yükler ve sahiplik kontrolü uygular."""
    store = db.scalars(
        select(Store)
        .options(_store_load_options())
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Henüz oluşturulmuş bir mağazanız bulunmuyor. "
                "Önce mağaza bilgilerinizi ekleyerek dijital vitrininizi açabilirsiniz."
            ),
        )
    verify_ownership(
        resource_owner_id=store.owner_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="mağaza",
    )
    return store


def _get_store_by_id_for_owner(db: Session, *, store_id: int, current_user: User) -> Store:
    """Belirli store_id ile mağazayı yükler ve IDOR koruması için sahiplik doğrulaması yapar."""
    store = db.scalars(
        select(Store)
        .options(_store_load_options())
        .where(Store.id == store_id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Belirtilen mağaza kaydı bulunamadı.",
        )
    verify_ownership(
        resource_owner_id=store.owner_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="mağaza",
    )
    return store


def create_store_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: StoreCreateRequest,
) -> StoreDetailResponse:
    """Esnaf kullanıcısı için yeni mağaza oluşturur ve doğrulama sürecine alır."""
    existing_store_id = db.scalar(
        select(Store.id).where(Store.owner_id == current_user.id)
    )
    if existing_store_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Hesabınıza bağlı bir mağaza zaten kayıtlı. "
                "Yeni mağaza açmak yerine mevcut mağaza bilgilerinizi güncelleyebilirsiniz."
            ),
        )

    _validate_active_primary_category(db, payload.primary_category_id)

    store: Store | None = None
    for _attempt in range(3):
        slug = generate_unique_store_slug(db, payload.name)
        candidate = Store(
            owner_id=current_user.id,
            name=payload.name,
            slug=slug,
            primary_category_id=payload.primary_category_id,
            sale_highlights=payload.sale_highlights,
            tagline=payload.tagline,
            description=payload.description,
            phone=payload.phone,
            city=payload.city,
            district=payload.district,
            neighborhood=payload.neighborhood,
            address=payload.address,
            working_hours=payload.working_hours,
            opens_at=payload.opens_at,
            closes_at=payload.closes_at,
            open_days=payload.open_days,
            offers_pickup=bool(payload.offers_pickup),
            offers_local_delivery=bool(payload.offers_local_delivery),
            verification_status="beklemede",
            rejection_reason=None,
            is_published=False,
            logo_url=payload.logo_url,
            cover_url=payload.cover_url,
            average_rating=Decimal("0.00"),
            review_count=0,
            view_count=0,
        )
        db.add(candidate)
        try:
            db.flush()
            store = candidate
            break
        except IntegrityError:
            db.rollback()

    if store is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mağaza bağlantısı oluşturulurken çakışma yaşandı. Lütfen tekrar deneyin.",
        )

    verification_entry = StoreVerification(
        store_id=store.id,
        reviewed_by=None,
        status="beklemede",
        rejection_reason=None,
        admin_note=None,
        reviewed_at=None,
    )
    db.add(verification_entry)
    db.commit()
    db.refresh(store)

    invalidate_store_cache(store.slug)
    return _to_detail_response(db, store)


def get_merchant_store(db: Session, *, current_user: User) -> StoreDetailResponse:
    """Esnafın kendi mağaza profilini, doğrulama durumunu ve ürün sayaçlarını getirir."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    return _to_detail_response(db, store)


def _apply_store_updates(
    db: Session,
    *,
    store: Store,
    payload: StoreUpdateRequest,
) -> tuple[StoreDetailResponse, bool]:
    """Ortak mağaza güncelleme iş mantığı (hem /me hem /{store_id} için)."""
    old_slug = store.slug
    fields_set = payload.model_fields_set

    simple_fields = (
        "name",
        "tagline",
        "description",
        "phone",
        "city",
        "district",
        "neighborhood",
        "address",
        "working_hours",
        "opens_at",
        "closes_at",
        "open_days",
        "logo_url",
        "cover_url",
    )
    for field_name in simple_fields:
        if field_name in fields_set:
            value = getattr(payload, field_name)
            # Zorunlu metin alanları None olarak ezilemez
            if field_name in ("name", "city", "district", "neighborhood", "address") and value is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"'{field_name}' alanı boş bırakılamaz.",
                )
            setattr(store, field_name, value)

    if "primary_category_id" in fields_set:
        if payload.primary_category_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="'primary_category_id' alanı boş bırakılamaz.",
            )
        _validate_active_primary_category(db, payload.primary_category_id)
        store.primary_category_id = payload.primary_category_id

    if "sale_highlights" in fields_set:
        store.sale_highlights = payload.sale_highlights

    next_pickup = store.offers_pickup
    next_local_delivery = store.offers_local_delivery
    if payload.delivery_options is not None:
        next_pickup = bool(payload.offers_pickup)
        next_local_delivery = bool(payload.offers_local_delivery)
    else:
        if "offers_pickup" in fields_set and payload.offers_pickup is not None:
            next_pickup = payload.offers_pickup
        if "offers_local_delivery" in fields_set and payload.offers_local_delivery is not None:
            next_local_delivery = payload.offers_local_delivery

    if not next_pickup and not next_local_delivery:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="En az bir teslimat seçeneği (Mağazadan Gel-Al veya Yerel Teslimat) aktif olmalıdır.",
        )
    store.offers_pickup = next_pickup
    store.offers_local_delivery = next_local_delivery

    if payload.regenerate_slug and "name" in fields_set and payload.name:
        store.slug = generate_unique_store_slug(
            db, payload.name, exclude_store_id=store.id
        )

    resubmitted = False
    if store.verification_status == "reddedildi":
        # Reddedilen mağaza bilgilerini güncellediğinde yeniden inceleme kuyruğuna alınır
        store.verification_status = "beklemede"
        store.rejection_reason = None
        store.is_published = False
        db.add(
            StoreVerification(
                store_id=store.id,
                reviewed_by=None,
                status="beklemede",
                rejection_reason=None,
                admin_note="Esnaf tarafından güncellenerek yeniden doğrulamaya gönderildi.",
                reviewed_at=None,
            )
        )
        resubmitted = True

    db.commit()
    db.refresh(store)

    invalidate_store_cache(old_slug, store.slug)
    return _to_detail_response(db, store), resubmitted


def update_merchant_store(
    db: Session,
    *,
    current_user: User,
    payload: StoreUpdateRequest,
) -> tuple[StoreDetailResponse, bool]:
    """Esnafın kendi mağazasını `/stores/me` üzerinden günceller."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    return _apply_store_updates(db, store=store, payload=payload)


def update_store_by_id_for_merchant(
    db: Session,
    *,
    store_id: int,
    current_user: User,
    payload: StoreUpdateRequest,
) -> tuple[StoreDetailResponse, bool]:
    """Belirli ID'li mağazayı sahiplik kontrolü (IDOR engeli) ile günceller."""
    store = _get_store_by_id_for_owner(db, store_id=store_id, current_user=current_user)
    return _apply_store_updates(db, store=store, payload=payload)


def _apply_visibility_update(
    db: Session,
    *,
    store: Store,
    is_published: bool,
) -> StoreDetailResponse:
    if is_published:
        if store.verification_status == "beklemede":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Mağazanız henüz yönetici doğrulamasından geçmediği için vitrine açılamaz. "
                    "Onay tamamlandığında vitrininiz yayınlanabilir."
                ),
            )
        if store.verification_status == "reddedildi":
            reason_suffix = (
                f" Red sebebi: {store.rejection_reason}"
                if store.rejection_reason
                else ""
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Mağaza doğrulama başvurunuz reddedildiği için vitrine açılamaz. "
                    f"Lütfen bilgilerinizi güncelleyip yeniden onaya gönderin.{reason_suffix}"
                ),
            )

    store.is_published = is_published
    db.commit()
    db.refresh(store)

    invalidate_store_cache(store.slug)
    return _to_detail_response(db, store)


def update_merchant_store_visibility(
    db: Session,
    *,
    current_user: User,
    is_published: bool,
) -> StoreDetailResponse:
    """Esnafın kendi mağazasının vitrinini yayına alır veya geçici kapalı moda çeker."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    return _apply_visibility_update(db, store=store, is_published=is_published)


def update_store_visibility_by_id(
    db: Session,
    *,
    store_id: int,
    current_user: User,
    is_published: bool,
) -> StoreDetailResponse:
    """Belirli ID'li mağazanın görünürlüğünü sahiplik kontrolü (IDOR engeli) ile günceller."""
    store = _get_store_by_id_for_owner(db, store_id=store_id, current_user=current_user)
    return _apply_visibility_update(db, store=store, is_published=is_published)


def list_pending_stores_for_admin(
    db: Session,
    *,
    pagination: PaginationParams,
) -> tuple[list[PendingStoreItemResponse], PaginationMeta]:
    """Admin için onay bekleyen mağazaları zorunlu sayfalama ve sahip bilgileriyle listeler."""
    total_items = int(
        db.scalar(
            select(func.count(Store.id)).where(Store.verification_status == "beklemede")
        )
        or 0
    )

    stmt = (
        select(
            Store,
            User.full_name,
            User.email,
            User.phone,
        )
        .join(User, User.id == Store.owner_id)
        .options(_store_load_options())
        .where(Store.verification_status == "beklemede")
        .order_by(Store.created_at.asc(), Store.id.asc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    rows = db.execute(stmt).all()
    store_ids = [row[0].id for row in rows]
    counts_map = _fetch_product_counts_by_store(db, store_ids)

    # Doğrulama geçmişlerini tek sorguda çek (N+1 önleme)
    history_map: dict[int, list[StoreVerificationHistoryItem]] = {sid: [] for sid in store_ids}
    if store_ids:
        hist_rows = db.scalars(
            select(StoreVerification)
            .options(_verification_load_options())
            .where(StoreVerification.store_id.in_(store_ids))
            .order_by(StoreVerification.created_at.desc(), StoreVerification.id.desc())
        ).all()
        for entry in hist_rows:
            if len(history_map[entry.store_id]) < 5:
                history_map[entry.store_id].append(
                    StoreVerificationHistoryItem.model_validate(entry)
                )

    items: list[PendingStoreItemResponse] = []
    for store, owner_full_name, owner_email, owner_phone in rows:
        public = _to_public_response(
            store, product_counts=_to_product_counts(counts_map.get(store.id))
        )
        items.append(
            PendingStoreItemResponse(
                **public.model_dump(),
                owner_id=store.owner_id,
                rejection_reason=store.rejection_reason,
                view_count=int(store.view_count),
                verification_history=history_map.get(store.id, []),
                owner_full_name=owner_full_name,
                owner_email=owner_email,
                owner_phone=owner_phone,
            )
        )

    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def verify_store_by_admin(
    db: Session,
    *,
    store_id: int,
    admin_user: User,
    payload: StoreVerificationActionRequest,
    client_ip: str | None = None,
) -> StoreDetailResponse:
    """Admin mağazayı onaylar ('Doğrulanmış Esnaf') veya Türkçe açıklamayla reddeder."""
    store = db.scalars(
        select(Store)
        .options(_store_load_options())
        .where(Store.id == store_id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doğrulanmak istenen mağaza kaydı bulunamadı.",
        )

    reviewed_at = utc_now()
    if payload.status == "onaylandi":
        store.verification_status = "onaylandi"
        store.rejection_reason = None
        store.is_published = True
    else:
        store.verification_status = "reddedildi"
        store.rejection_reason = payload.rejection_reason
        store.is_published = False

    db.add(
        StoreVerification(
            store_id=store.id,
            reviewed_by=admin_user.id,
            status=payload.status,
            rejection_reason=payload.rejection_reason,
            admin_note=payload.admin_note,
            reviewed_at=reviewed_at,
        )
    )
    notify_store_verification(
        db,
        merchant_user_id=store.owner_id,
        store_name=store.name,
        store_slug=store.slug,
        approved=(payload.status == "onaylandi"),
        rejection_reason=payload.rejection_reason,
    )
    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action=(
            "admin.store_verified"
            if payload.status == "onaylandi"
            else "admin.store_rejected"
        ),
        target_type="store",
        target_id=store.id,
        ip_address=client_ip,
        metadata={
            "store_slug": store.slug,
            "status": payload.status,
            "rejection_reason": payload.rejection_reason,
        },
    )
    db.commit()
    db.refresh(store)

    invalidate_store_cache(store.slug)
    return _to_detail_response(db, store)


def get_public_store_by_slug(
    db: Session,
    *,
    slug: str,
    qr_source: QrSource | None = None,
) -> StorePublicResponse:
    """Herkese açık mağaza vitrinini TTL önbellekleme ve açık kolon seçimiyle döndürür."""
    normalized_slug = slug.strip().lower()
    cache_key = store_slug_cache_key(normalized_slug)
    cached_data = storefront_cache.get(cache_key)
    if cached_data is not None:
        # Görüntülenme sayacını hafif tek sütunlu güncelleme ile artır
        db.execute(
            update(Store)
            .where(Store.slug == normalized_slug, Store.is_published.is_(True))
            .values(view_count=Store.view_count + 1)
        )
        db.commit()
        response = StorePublicResponse.model_validate(cached_data)
        if qr_source is not None:
            record_qr_scan(db, store_id=response.id, source=qr_source)
        return response

    store = db.scalars(
        select(Store)
        .options(_store_load_options())
        .where(
            Store.slug == normalized_slug,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Aradığınız mağaza vitrini bulunamadı veya şu anda yayında değil. "
                "Mağaza adresini kontrol edip tekrar deneyebilirsiniz."
            ),
        )

    db.execute(
        update(Store)
        .where(Store.id == store.id)
        .values(view_count=Store.view_count + 1)
    )
    db.commit()
    if qr_source is not None:
        record_qr_scan(db, store_id=store.id, source=qr_source)

    raw_counts = _fetch_product_counts_by_store(db, [store.id]).get(store.id)
    scorecard = compute_store_scorecards_batch(db, stores=[store]).get(store.id)
    response = _to_public_response(
        store, product_counts=_to_product_counts(raw_counts), scorecard=scorecard
    )
    storefront_cache.set(cache_key, response.model_dump(mode="json"))
    return response


def list_public_stores(
    db: Session,
    *,
    pagination: PaginationParams,
    verified_only: bool = True,
    city: str | None = None,
    district: str | None = None,
    offers_pickup: bool | None = None,
    offers_local_delivery: bool | None = None,
) -> tuple[list[StorePublicResponse], PaginationMeta]:
    """Herkese açık yayındaki mağazaları sayfalama, filtreleme ve TTL önbellekleme ile listeler."""
    cache_key = store_list_cache_key(
        page=pagination.page,
        limit=pagination.limit,
        verified_only=verified_only,
        city=city,
        district=district,
        offers_pickup=offers_pickup,
        offers_local_delivery=offers_local_delivery,
    )
    cached_payload = storefront_cache.get(cache_key)
    if cached_payload is not None:
        items = [StorePublicResponse.model_validate(item) for item in cached_payload["items"]]
        meta = PaginationMeta.model_validate(cached_payload["pagination"])
        return items, meta

    filters = [Store.is_published.is_(True)]
    if verified_only:
        filters.append(Store.verification_status == "onaylandi")
    if city:
        filters.append(Store.city == city.strip())
    if district:
        filters.append(Store.district == district.strip())
    if offers_pickup is not None:
        filters.append(Store.offers_pickup.is_(offers_pickup))
    if offers_local_delivery is not None:
        filters.append(Store.offers_local_delivery.is_(offers_local_delivery))

    total_items = int(
        db.scalar(select(func.count(Store.id)).where(*filters)) or 0
    )

    stores = db.scalars(
        select(Store)
        .options(_store_load_options())
        .where(*filters)
        .order_by(Store.average_rating.desc(), Store.created_at.desc(), Store.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    store_ids = [s.id for s in stores]
    counts_map = _fetch_product_counts_by_store(db, store_ids)

    items = [
        _to_public_response(
            store,
            product_counts=_to_product_counts(counts_map.get(store.id)),
        )
        for store in stores
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )

    storefront_cache.set(
        cache_key,
        {
            "items": [item.model_dump(mode="json") for item in items],
            "pagination": meta.model_dump(mode="json"),
        },
    )
    return items, meta


def get_merchant_store_analytics(
    db: Session,
    *,
    current_user: User,
) -> StoreAnalyticsResponse:
    """Esnafın kendi mağazası için temel vitrin analitik özetini döndürür."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    raw_counts = _fetch_product_counts_by_store(db, [store.id]).get(store.id) or {}

    showcase_count = int(raw_counts.get("vitrin", 0))
    back_shelf_count = int(raw_counts.get("arka_raf", 0))
    draft_count = int(raw_counts.get("taslak", 0))
    total_active = showcase_count + back_shelf_count
    back_shelf_ratio = (
        round((back_shelf_count / total_active) * 100.0, 2)
        if total_active > 0
        else 0.0
    )
    badge = build_verification_badge(store.verification_status)

    order_stats = db.execute(
        select(
            func.count(Order.id),
            func.coalesce(func.sum(case((Order.status == "tamamlandi", 1), else_=0)), 0),
            func.coalesce(func.sum(case((Order.status == "iptal", 1), else_=0)), 0),
            func.coalesce(func.sum(case((Order.status == "beklemede", 1), else_=0)), 0),
            func.coalesce(
                func.sum(case((Order.delivery_method == "magazadan_teslim", 1), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((Order.delivery_method == "yerel_teslimat", 1), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((Order.status == "tamamlandi", Order.total_amount), else_=0)),
                Decimal("0.00"),
            ),
        ).where(Order.store_id == store.id)
    ).first()

    total_orders = int(order_stats[0] or 0) if order_stats else 0
    completed_orders = int(order_stats[1] or 0) if order_stats else 0
    cancelled_orders = int(order_stats[2] or 0) if order_stats else 0
    pending_orders = int(order_stats[3] or 0) if order_stats else 0
    pickup_order_count = int(order_stats[4] or 0) if order_stats else 0
    local_delivery_order_count = int(order_stats[5] or 0) if order_stats else 0
    completed_revenue = (
        Decimal(order_stats[6]).quantize(Decimal("0.01"))
        if order_stats and order_stats[6] is not None
        else Decimal("0.00")
    )

    item_stats = db.execute(
        select(
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(
                func.sum(
                    case(
                        (OrderItem.visibility_snapshot == "arka_raf", OrderItem.quantity),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    case(
                        (
                            (Order.status == "tamamlandi")
                            & (OrderItem.visibility_snapshot == "arka_raf"),
                            OrderItem.line_total,
                        ),
                        else_=0,
                    )
                ),
                Decimal("0.00"),
            ),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.store_id == store.id, Order.status != "iptal")
    ).first()

    non_cancelled_item_qty = int(item_stats[0] or 0) if item_stats else 0
    back_shelf_order_item_count = int(item_stats[1] or 0) if item_stats else 0
    back_shelf_order_share_percent = (
        round((back_shelf_order_item_count / non_cancelled_item_qty) * 100.0, 2)
        if non_cancelled_item_qty > 0
        else 0.0
    )
    back_shelf_completed_revenue = (
        Decimal(item_stats[2]).quantize(Decimal("0.01"))
        if item_stats and item_stats[2] is not None
        else Decimal("0.00")
    )

    qr_vitrin_scans, qr_arka_raf_scans = get_qr_scan_counts(db, store_id=store.id)

    return StoreAnalyticsResponse(
        store_id=store.id,
        store_name=store.name,
        slug=store.slug,
        storefront_path=f"/magaza/{store.slug}",
        view_count=int(store.view_count),
        follower_count=int(
            db.scalar(
                select(func.count(FavoriteStore.id)).where(FavoriteStore.store_id == store.id)
            )
            or 0
        ),
        showcase_product_count=showcase_count,
        back_shelf_product_count=back_shelf_count,
        draft_product_count=draft_count,
        total_active_product_count=total_active,
        back_shelf_ratio_percent=back_shelf_ratio,
        average_rating=Decimal(store.average_rating),
        review_count=int(store.review_count),
        is_published=bool(store.is_published),
        verification_status=badge.status,
        is_verified=badge.is_verified,
        verification_badge=badge,
        rejection_reason=store.rejection_reason,
        total_orders=total_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        pending_orders=pending_orders,
        pickup_order_count=pickup_order_count,
        local_delivery_order_count=local_delivery_order_count,
        completed_revenue=completed_revenue,
        back_shelf_order_item_count=back_shelf_order_item_count,
        back_shelf_order_share_percent=back_shelf_order_share_percent,
        back_shelf_completed_revenue=back_shelf_completed_revenue,
        qr_vitrin_scans=qr_vitrin_scans,
        qr_arka_raf_scans=qr_arka_raf_scans,
        total_qr_scans=qr_vitrin_scans + qr_arka_raf_scans,
    )


SALES_WINDOW_DAYS = 14
# Türkiye 2016'dan beri yaz saati uygulamıyor: sabit UTC+3
TURKEY_TZ = timezone(timedelta(hours=3))


def get_merchant_sales(db: Session, *, current_user: User) -> StoreSalesResponse:
    """Son 14 günün günlük satışını ve en çok satan 5 ürünü hesaplar (iptaller hariç)."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    today = datetime.now(TURKEY_TZ).date()
    first_day = today - timedelta(days=SALES_WINDOW_DAYS - 1)
    since = datetime.combine(first_day, datetime.min.time(), TURKEY_TZ).astimezone(timezone.utc)
    in_window = (Order.store_id == store.id, Order.status != "iptal", Order.created_at >= since)

    revenue = {first_day + timedelta(days=i): Decimal("0.00") for i in range(SALES_WINDOW_DAYS)}
    counts = dict.fromkeys(revenue, 0)
    for created_at, amount in db.execute(select(Order.created_at, Order.total_amount).where(*in_window)):
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        day = created_at.astimezone(TURKEY_TZ).date()
        if day in revenue:
            revenue[day] += Decimal(amount)
            counts[day] += 1

    quantity = func.sum(OrderItem.quantity)
    top_rows = db.execute(
        select(OrderItem.product_name_snapshot, quantity, func.sum(OrderItem.line_total))
        .join(Order, Order.id == OrderItem.order_id)
        .where(*in_window)
        .group_by(OrderItem.product_name_snapshot)
        .order_by(quantity.desc(), OrderItem.product_name_snapshot.asc())
        .limit(5)
    ).all()
    return StoreSalesResponse(
        days=[DailySales(day=d.isoformat(), revenue=revenue[d], order_count=counts[d]) for d in revenue],
        total_revenue=sum(revenue.values(), Decimal("0.00")),
        order_count=sum(counts.values()),
        top_products=[
            TopProduct(name=name, quantity=int(qty), revenue=Decimal(total).quantize(Decimal("0.01")))
            for name, qty, total in top_rows
        ],
    )


def generate_merchant_qr_poster(
    db: Session,
    *,
    current_user: User,
    query: QrPosterQuery,
    base_url: str | None = None,
) -> tuple[bytes | str, str, str]:
    """Esnafın kendi mağazası için yazdırılabilir PNG/SVG QR kod afişi üretir."""
    store = _get_owned_store_or_404(db, current_user=current_user)
    target_url = build_qr_target_url(store.slug, query.target, base_url=base_url)
    suffix = "arka-raf" if query.target == "arka_raf" else "vitrin"
    kind = "afis" if query.mode == "poster" else "qr"
    filename = f"{store.slug}-{suffix}-{kind}.{query.format}"

    if query.format == "svg":
        svg_text = render_qr_svg(
            store=store,
            target=query.target,
            mode=query.mode,
            target_url=target_url,
        )
        return svg_text, "image/svg+xml; charset=utf-8", filename

    png_bytes = render_qr_png(
        store=store,
        target=query.target,
        mode=query.mode,
        target_url=target_url,
    )
    return png_bytes, "image/png", filename
