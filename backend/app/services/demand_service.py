"""Mahallede Var mı? Ters Talep ve Esnaf Teklif Eşleştirme iş mantığı servisleri."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only

from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.demand import DemandRequest, MerchantOffer
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.demand import (
    DemandCreateRequest,
    DemandResponse,
    MerchantOfferCreateRequest,
    MerchantOfferResponse,
    MerchantOfferUpdateRequest,
    OfferAcceptResponse,
)
from app.services.notification_service import (
    notify_demand_offer_accepted,
    notify_demand_offer_created,
    notify_nearby_demand,
)

MAX_ACTIVE_DEMANDS_PER_USER = 5


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_merchant_store_or_404(db: Session, *, current_user: User) -> Store:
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
            detail="Henüz bir mağaza profiliniz bulunmuyor. Önce mağazanızı oluşturmalısınız.",
        )
    return store


def _get_demand_or_404(db: Session, *, demand_id: int) -> DemandRequest:
    demand = db.scalars(
        select(DemandRequest)
        .options(
            load_only(
                DemandRequest.id,
                DemandRequest.user_id,
                DemandRequest.title,
                DemandRequest.description,
                DemandRequest.category_id,
                DemandRequest.city,
                DemandRequest.district,
                DemandRequest.neighborhood,
                DemandRequest.max_budget,
                DemandRequest.urgency,
                DemandRequest.status,
                DemandRequest.expires_at,
                DemandRequest.created_at,
            )
        )
        .where(DemandRequest.id == demand_id)
    ).first()
    if demand is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="İhtiyaç talebi bulunamadı.",
        )
    return demand


def _sync_demand_expiry_if_needed(db: Session, demand: DemandRequest, *, now: datetime) -> None:
    if demand.status == "acik" and _as_utc(demand.expires_at) <= now:
        demand.status = "suresi_doldu"
        db.commit()


def _to_demand_response(
    demand: DemandRequest,
    *,
    category_name: str | None = None,
    offer_count: int = 0,
    same_neighborhood: bool | None = None,
    already_offered: bool | None = None,
    category_slug: str | None = None,
) -> DemandResponse:
    return DemandResponse(
        id=demand.id,
        user_id=demand.user_id,
        title=demand.title,
        description=demand.description,
        category_id=demand.category_id,
        category_name=category_name,
        category_slug=category_slug,
        city=demand.city,
        district=demand.district,
        neighborhood=demand.neighborhood,
        max_budget=demand.max_budget,
        urgency=demand.urgency,
        status=demand.status,
        offer_count=offer_count,
        same_neighborhood=same_neighborhood,
        already_offered=already_offered,
        expires_at=demand.expires_at,
        created_at=demand.created_at,
    )


def _to_offer_response(
    offer: MerchantOffer,
    *,
    store: Store,
    demand_neighborhood: str,
    product: Product | None = None,
) -> MerchantOfferResponse:
    return MerchantOfferResponse(
        id=offer.id,
        demand_id=offer.demand_id,
        store_id=store.id,
        store_name=store.name,
        store_slug=store.slug,
        store_city=store.city,
        store_district=store.district,
        store_neighborhood=store.neighborhood,
        same_neighborhood=store.neighborhood.strip().lower() == demand_neighborhood.strip().lower(),
        product_id=offer.product_id,
        product_name=product.name if product is not None else None,
        product_visibility=product.visibility_status if product is not None else None,
        offered_price=offer.offered_price,
        pickup_ready_minutes=offer.pickup_ready_minutes,
        note=offer.note,
        status=offer.status,
        created_at=offer.created_at,
    )


def create_demand_request(
    db: Session,
    *,
    current_user: User,
    payload: DemandCreateRequest,
) -> DemandResponse:
    """Müşteri için yeni ihtiyaç talebi oluşturur ve aynı konumdaki ilgili esnafları bilgilendirir."""
    category: Category | None = None
    if payload.category_id is not None:
        category = db.scalars(
            select(Category)
            .options(load_only(Category.id, Category.name, Category.is_active))
            .where(Category.id == payload.category_id, Category.is_active.is_(True))
        ).first()
    if payload.category_id is not None and category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seçilen kategori bulunamadı veya aktif değil.",
        )

    now = utc_now()
    # Süresi dolmuş eski açık talepleri otomatik güncelle
    db.execute(
        update(DemandRequest)
        .where(
            DemandRequest.user_id == current_user.id,
            DemandRequest.status == "acik",
            DemandRequest.expires_at <= now,
        )
        .values(status="suresi_doldu")
        .execution_options(synchronize_session=False)
    )

    active_count = (
        db.scalar(
            select(func.count(DemandRequest.id)).where(
                DemandRequest.user_id == current_user.id,
                DemandRequest.status == "acik",
                DemandRequest.expires_at > now,
            )
        )
        or 0
    )
    if active_count >= MAX_ACTIVE_DEMANDS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Aynı anda en fazla {MAX_ACTIVE_DEMANDS_PER_USER} aktif ihtiyaç talebi açabilirsiniz. "
                "Yeni talep oluşturmak için mevcut taleplerinizden birini kapatın."
            ),
        )

    ttl_hours = 24 if payload.urgency == "bugun_lazim" else 72
    demand = DemandRequest(
        user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        category_id=category.id if category is not None else None,
        city=payload.city,
        district=payload.district,
        neighborhood=payload.neighborhood,
        max_budget=payload.max_budget,
        urgency=payload.urgency,
        status="acik",
        expires_at=now + timedelta(hours=ttl_hours),
    )
    db.add(demand)
    db.flush()

    # Aynı il/ilçedeki doğrulanmış esnafı bilgilendir (kategori seçildiyse yalnızca o türü satanları)
    recipients = select(Store.owner_id).where(
        Store.verification_status == "onaylandi",
        Store.is_published.is_(True),
        func.lower(Store.city) == func.lower(payload.city),
        func.lower(Store.district) == func.lower(payload.district),
        Store.owner_id != current_user.id,
    )
    if category is not None:
        recipients = recipients.join(Product, Product.store_id == Store.id).where(
            Product.category_id == category.id,
            Product.is_deleted.is_(False),
        )
    matching_merchant_ids = db.scalars(recipients.distinct()).all()

    for merchant_user_id in matching_merchant_ids:
        notify_nearby_demand(
            db,
            merchant_user_id=merchant_user_id,
            demand_id=demand.id,
            demand_title=demand.title,
            neighborhood=demand.neighborhood,
            district=demand.district,
        )

    db.commit()
    db.refresh(demand)
    return _hydrate_demand_responses(db, [demand])[0]


def list_my_demands(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    status_filter: str | None = None,
) -> tuple[list[DemandResponse], PaginationMeta]:
    """Müşterinin kendi ihtiyaç taleplerini sayfalı olarak listeler."""
    now = utc_now()
    db.execute(
        update(DemandRequest)
        .where(
            DemandRequest.user_id == current_user.id,
            DemandRequest.status == "acik",
            DemandRequest.expires_at <= now,
        )
        .values(status="suresi_doldu")
        .execution_options(synchronize_session=False)
    )
    db.commit()

    filters = [DemandRequest.user_id == current_user.id]
    if status_filter:
        filters.append(DemandRequest.status == status_filter)

    total_items = db.scalar(select(func.count(DemandRequest.id)).where(*filters)) or 0
    demands = db.scalars(
        select(DemandRequest)
        .options(
            load_only(
                DemandRequest.id,
                DemandRequest.user_id,
                DemandRequest.title,
                DemandRequest.description,
                DemandRequest.category_id,
                DemandRequest.city,
                DemandRequest.district,
                DemandRequest.neighborhood,
                DemandRequest.max_budget,
                DemandRequest.urgency,
                DemandRequest.status,
                DemandRequest.expires_at,
                DemandRequest.created_at,
            )
        )
        .where(*filters)
        .order_by(DemandRequest.created_at.desc(), DemandRequest.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = attach_board_details(
        db, _hydrate_demand_responses(db, demands), viewer=current_user
    )
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def close_my_demand(
    db: Session,
    *,
    current_user: User,
    demand_id: int,
) -> DemandResponse:
    """Müşterinin kendi ihtiyaç talebini kapatır (IDOR korumalı)."""
    demand = _get_demand_or_404(db, demand_id=demand_id)
    verify_ownership(
        resource_owner_id=demand.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="ihtiyaç talebi",
    )

    if demand.status == "kapali":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu ihtiyaç talebi zaten kapatılmış.",
        )
    if demand.status == "karsilandi":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Teklif onaylanarak karşılanmış bir talep kapatılamaz.",
        )

    demand.status = "kapali"
    db.commit()
    db.refresh(demand)
    return _hydrate_demand_responses(db, [demand])[0]


def list_merchant_nearby_demands(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    neighborhood_only: bool = False,
) -> tuple[list[DemandResponse], PaginationMeta]:
    """Esnafın mağaza konumuyla (il/ilçe/mahalle) eşleşen açık ihtiyaç taleplerini listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    now = utc_now()

    filters = [
        DemandRequest.status == "acik",
        DemandRequest.expires_at > now,
        func.lower(DemandRequest.city) == func.lower(store.city),
        func.lower(DemandRequest.district) == func.lower(store.district),
    ]
    if neighborhood_only:
        filters.append(func.lower(DemandRequest.neighborhood) == func.lower(store.neighborhood))

    total_items = db.scalar(select(func.count(DemandRequest.id)).where(*filters)) or 0
    same_nb_order = case(
        (func.lower(DemandRequest.neighborhood) == func.lower(store.neighborhood), 0),
        else_=1,
    )
    urgency_order = case(
        (DemandRequest.urgency == "bugun_lazim", 0),
        else_=1,
    )

    demands = db.scalars(
        select(DemandRequest)
        .options(
            load_only(
                DemandRequest.id,
                DemandRequest.user_id,
                DemandRequest.title,
                DemandRequest.description,
                DemandRequest.category_id,
                DemandRequest.city,
                DemandRequest.district,
                DemandRequest.neighborhood,
                DemandRequest.max_budget,
                DemandRequest.urgency,
                DemandRequest.status,
                DemandRequest.expires_at,
                DemandRequest.created_at,
            )
        )
        .where(*filters)
        .order_by(same_nb_order, urgency_order, DemandRequest.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = _hydrate_demand_responses(db, demands, store_for_context=store)
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def _short_name(full_name: str) -> str:
    """Kişisel veriyi azaltmak için 'Ayşe Kaya' adını 'Ayşe K.' olarak kısaltır."""
    parts = full_name.split()
    if not parts:
        return "Komşu"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


def attach_board_details(
    db: Session, items: list[DemandResponse], *, viewer: User | None
) -> list[DemandResponse]:
    """Pano için kısaltılmış adı ve görme yetkisi olan teklifleri ekler; kullanıcı kimliğini gizler."""
    if not items:
        return items
    names = dict(
        db.execute(
            select(User.id, User.full_name).where(User.id.in_({i.user_id for i in items}))
        ).all()
    )
    neighborhoods = {i.id: i.neighborhood for i in items}
    offers_by_demand: dict[int, list[MerchantOfferResponse]] = {}
    if viewer is not None:
        offers = db.scalars(
            select(MerchantOffer)
            .join(DemandRequest, DemandRequest.id == MerchantOffer.demand_id)
            .join(Store, Store.id == MerchantOffer.store_id)
            .where(
                MerchantOffer.demand_id.in_(neighborhoods),
                or_(DemandRequest.user_id == viewer.id, Store.owner_id == viewer.id),
            )
            .order_by(MerchantOffer.offered_price.asc(), MerchantOffer.id.asc())
        ).all()
        for demand_id, neighborhood in neighborhoods.items():
            own = [o for o in offers if o.demand_id == demand_id]
            offers_by_demand[demand_id] = _hydrate_offer_responses(
                db, own, demand_neighborhood=neighborhood
            )
    for item in items:
        item.is_mine = viewer is not None and item.user_id == viewer.id
        item.requester_name = _short_name(names.get(item.user_id, ""))
        item.offers = offers_by_demand.get(item.id, [])
        if not item.is_mine:
            item.user_id = None
    return items


def list_open_demands(
    db: Session,
    *,
    viewer: User | None,
    pagination: PaginationParams,
    city: str | None = None,
    district: str | None = None,
    neighborhood: str | None = None,
    category_id: int | None = None,
) -> tuple[list[DemandResponse], PaginationMeta]:
    """Herkese açık panodaki güncel talepleri listeler."""
    filters = [DemandRequest.status == "acik", DemandRequest.expires_at > utc_now()]
    for column, value in (
        (DemandRequest.city, city),
        (DemandRequest.district, district),
        (DemandRequest.neighborhood, neighborhood),
        (DemandRequest.category_id, category_id),
    ):
        if value:
            filters.append(column == value)
    total_items = db.scalar(select(func.count(DemandRequest.id)).where(*filters)) or 0
    demands = db.scalars(
        select(DemandRequest)
        .where(*filters)
        .order_by(DemandRequest.created_at.desc(), DemandRequest.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()
    items = attach_board_details(db, _hydrate_demand_responses(db, demands), viewer=viewer)
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    return items, meta


def update_my_offer(
    db: Session,
    *,
    current_user: User,
    demand_id: int,
    payload: MerchantOfferUpdateRequest,
) -> MerchantOfferResponse:
    """Esnafın henüz yanıtlanmamış kendi teklifini değiştirmesini sağlar."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    demand = _get_demand_or_404(db, demand_id=demand_id)
    _sync_demand_expiry_if_needed(db, demand, now=utc_now())
    offer = db.scalars(
        select(MerchantOffer).where(
            MerchantOffer.demand_id == demand.id, MerchantOffer.store_id == store.id
        )
    ).first()
    if offer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu talebe henüz teklif vermediniz.",
        )
    if demand.status != "acik" or offer.status != "beklemede":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu talep artık açık değil; teklif değiştirilemez.",
        )
    offer.offered_price = payload.offered_price
    offer.pickup_ready_minutes = payload.pickup_ready_minutes
    offer.note = payload.note
    db.commit()
    db.refresh(offer)
    return _hydrate_offer_responses(db, [offer], demand_neighborhood=demand.neighborhood)[0]


def submit_merchant_offer(
    db: Session,
    *,
    current_user: User,
    demand_id: int,
    payload: MerchantOfferCreateRequest,
) -> MerchantOfferResponse:
    """Doğrulanmış esnafın açık bir ihtiyaç talebine ürün bağlayarak veya notla teklif sunmasını sağlar."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    if store.verification_status != "onaylandi":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teklif gönderebilmek için mağazanızın yönetici tarafından doğrulanmış olması gerekir.",
        )

    demand = _get_demand_or_404(db, demand_id=demand_id)
    now = utc_now()
    _sync_demand_expiry_if_needed(db, demand, now=now)

    if demand.status == "suresi_doldu":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu ihtiyaç talebinin süresi dolduğu için artık teklif verilemez.",
        )
    if demand.status != "acik":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu ihtiyaç talebi artık açık değil; yeni teklif kabul edilmiyor.",
        )

    if (
        store.city.strip().lower() != demand.city.strip().lower()
        or store.district.strip().lower() != demand.district.strip().lower()
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yalnızca mağazanızın bulunduğu il ve ilçedeki taleplere teklif gönderebilirsiniz.",
        )

    existing_offer_id = db.scalar(
        select(MerchantOffer.id).where(
            MerchantOffer.demand_id == demand.id,
            MerchantOffer.store_id == store.id,
        )
    )
    if existing_offer_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu ihtiyaç talebine zaten teklif gönderdiniz.",
        )

    linked_product: Product | None = None
    if payload.product_id is not None:
        linked_product = db.scalars(
            select(Product)
            .options(
                load_only(
                    Product.id,
                    Product.store_id,
                    Product.name,
                    Product.visibility_status,
                    Product.is_deleted,
                )
            )
            .where(Product.id == payload.product_id, Product.is_deleted.is_(False))
        ).first()
        if linked_product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Teklife bağlamak istediğiniz ürün bulunamadı.",
            )
        if linked_product.store_id != store.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Yalnızca kendi mağazanıza ait vitrin veya arka raf ürünlerini teklife bağlayabilirsiniz.",
            )

    offer = MerchantOffer(
        demand_id=demand.id,
        store_id=store.id,
        product_id=linked_product.id if linked_product is not None else None,
        offered_price=payload.offered_price,
        pickup_ready_minutes=payload.pickup_ready_minutes,
        note=payload.note,
        status="beklemede",
    )
    db.add(offer)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu ihtiyaç talebine zaten teklif gönderdiniz.",
        ) from exc

    notify_demand_offer_created(
        db,
        customer_user_id=demand.user_id,
        demand_id=demand.id,
        demand_title=demand.title,
        store_name=store.name,
        offered_price=offer.offered_price,
    )

    db.commit()
    db.refresh(offer)
    return _to_offer_response(
        offer,
        store=store,
        demand_neighborhood=demand.neighborhood,
        product=linked_product,
    )


def list_demand_offers_for_owner(
    db: Session,
    *,
    current_user: User,
    demand_id: int,
    pagination: PaginationParams,
) -> tuple[list[MerchantOfferResponse], PaginationMeta]:
    """Talep sahibi müşterinin gelen esnaf tekliflerini karşılaştırmalı ve sayfalı listelemesini sağlar."""
    demand = _get_demand_or_404(db, demand_id=demand_id)
    verify_ownership(
        resource_owner_id=demand.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="ihtiyaç talebi",
    )

    total_items = (
        db.scalar(
            select(func.count(MerchantOffer.id)).where(MerchantOffer.demand_id == demand.id)
        )
        or 0
    )
    offers = db.scalars(
        select(MerchantOffer)
        .options(
            load_only(
                MerchantOffer.id,
                MerchantOffer.demand_id,
                MerchantOffer.store_id,
                MerchantOffer.product_id,
                MerchantOffer.offered_price,
                MerchantOffer.pickup_ready_minutes,
                MerchantOffer.note,
                MerchantOffer.status,
                MerchantOffer.created_at,
            )
        )
        .where(MerchantOffer.demand_id == demand.id)
        .order_by(
            MerchantOffer.offered_price.asc(),
            MerchantOffer.pickup_ready_minutes.asc(),
            MerchantOffer.created_at.desc(),
        )
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = _hydrate_offer_responses(db, offers, demand_neighborhood=demand.neighborhood)
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def accept_demand_offer(
    db: Session,
    *,
    current_user: User,
    demand_id: int,
    offer_id: int,
) -> OfferAcceptResponse:
    """Müşterinin seçtiği teklifi onaylar ve mağaza vitrini / Gel-Al yönlendirmesini döndürür."""
    demand = _get_demand_or_404(db, demand_id=demand_id)
    verify_ownership(
        resource_owner_id=demand.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="ihtiyaç talebi",
    )

    now = utc_now()
    _sync_demand_expiry_if_needed(db, demand, now=now)
    if demand.status == "suresi_doldu":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu talebin süresi dolduğu için teklif onaylanamaz.",
        )
    if demand.status != "acik":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu talep zaten kapatılmış veya karşılanmış.",
        )

    offer = db.scalars(
        select(MerchantOffer)
        .options(
            load_only(
                MerchantOffer.id,
                MerchantOffer.demand_id,
                MerchantOffer.store_id,
                MerchantOffer.product_id,
                MerchantOffer.offered_price,
                MerchantOffer.pickup_ready_minutes,
                MerchantOffer.note,
                MerchantOffer.status,
                MerchantOffer.created_at,
            )
        )
        .where(
            MerchantOffer.id == offer_id,
            MerchantOffer.demand_id == demand.id,
        )
    ).first()
    if offer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Onaylanacak esnaf teklifi bulunamadı.",
        )
    if offer.status != "beklemede":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu teklif zaten işleme alınmış.",
        )

    offer.status = "kabul_edildi"
    demand.status = "karsilandi"
    db.execute(
        update(MerchantOffer)
        .where(
            MerchantOffer.demand_id == demand.id,
            MerchantOffer.id != offer.id,
            MerchantOffer.status == "beklemede",
        )
        .values(status="reddedildi")
    )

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
            )
        )
        .where(Store.id == offer.store_id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teklifi gönderen mağaza bulunamadı.",
        )

    notify_demand_offer_accepted(
        db,
        merchant_user_id=store.owner_id,
        demand_id=demand.id,
        demand_title=demand.title,
        offered_price=offer.offered_price,
    )

    db.commit()
    db.refresh(offer)
    hydrated_offer = _hydrate_offer_responses(
        db, [offer], demand_neighborhood=demand.neighborhood
    )[0]

    redirect_url = f"./magaza.html?slug={store.slug}"
    if offer.product_id is not None:
        redirect_url = f"./magaza.html?slug={store.slug}&product_id={offer.product_id}"

    return OfferAcceptResponse(
        offer=hydrated_offer,
        demand_status=demand.status,
        store_slug=store.slug,
        product_id=offer.product_id,
        redirect_url=redirect_url,
    )


def _hydrate_demand_responses(
    db: Session,
    demands: list[DemandRequest],
    *,
    store_for_context: Store | None = None,
) -> list[DemandResponse]:
    if not demands:
        return []

    demand_ids = [d.id for d in demands]
    category_ids = list({d.category_id for d in demands if d.category_id is not None})

    categories = db.scalars(
        select(Category)
        .options(load_only(Category.id, Category.name, Category.slug))
        .where(Category.id.in_(category_ids))
    ).all()
    cat_map = {c.id: c for c in categories}

    offer_counts_rows = db.execute(
        select(MerchantOffer.demand_id, func.count(MerchantOffer.id))
        .where(MerchantOffer.demand_id.in_(demand_ids))
        .group_by(MerchantOffer.demand_id)
    ).all()
    offer_count_map = {row[0]: int(row[1]) for row in offer_counts_rows}

    offered_demand_ids: set[int] = set()
    if store_for_context is not None:
        offered_demand_ids = set(
            db.scalars(
                select(MerchantOffer.demand_id).where(
                    MerchantOffer.demand_id.in_(demand_ids),
                    MerchantOffer.store_id == store_for_context.id,
                )
            ).all()
        )

    results: list[DemandResponse] = []
    for d in demands:
        category = cat_map.get(d.category_id)
        same_nb = None
        already_offered = None
        if store_for_context is not None:
            same_nb = d.neighborhood.strip().lower() == store_for_context.neighborhood.strip().lower()
            already_offered = d.id in offered_demand_ids
        results.append(
            _to_demand_response(
                d,
                category_name=category.name if category is not None else None,
                category_slug=category.slug if category is not None else None,
                offer_count=offer_count_map.get(d.id, 0),
                same_neighborhood=same_nb,
                already_offered=already_offered,
            )
        )
    return results


def _hydrate_offer_responses(
    db: Session,
    offers: list[MerchantOffer],
    *,
    demand_neighborhood: str,
) -> list[MerchantOfferResponse]:
    if not offers:
        return []

    store_ids = list({o.store_id for o in offers})
    product_ids = list({o.product_id for o in offers if o.product_id is not None})

    stores = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.neighborhood,
                Store.address,
                Store.primary_category_id,
            )
        )
        .where(Store.id.in_(store_ids))
    ).all()
    store_map = {s.id: s for s in stores}
    slug_map = dict(
        db.execute(
            select(Category.id, Category.slug).where(
                Category.id.in_({s.primary_category_id for s in stores if s.primary_category_id})
            )
        ).all()
    )

    product_map: dict[int, Product] = {}
    if product_ids:
        products = db.scalars(
            select(Product)
            .options(load_only(Product.id, Product.name, Product.visibility_status))
            .where(Product.id.in_(product_ids))
        ).all()
        product_map = {p.id: p for p in products}

    results: list[MerchantOfferResponse] = []
    for o in offers:
        store = store_map.get(o.store_id)
        if store is None:
            continue
        product = product_map.get(o.product_id) if o.product_id is not None else None
        item = _to_offer_response(
            o,
            store=store,
            demand_neighborhood=demand_neighborhood,
            product=product,
        )
        item.store_address = store.address
        item.store_category_slug = slug_map.get(store.primary_category_id)
        results.append(item)
    return results
