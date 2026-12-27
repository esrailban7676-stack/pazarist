"""Konum Referansları (İl/İlçe/Mahalle), Esnaf Keşfi ve Çok Kriterli Ürün Arama servis katmanı."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import (
    discover_stores_cache_key,
    location_cache,
    location_cities_cache_key,
    location_districts_cache_key,
    location_neighborhoods_cache_key,
    product_search_cache_key,
    search_cache,
)
from app.models.catalog import Category, Product
from app.models.engagement import FavoriteStore
from app.models.location import Location
from app.models.store import Store
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.search import (
    DELIVERY_LABEL_MAP,
    SORT_LABEL_MAP,
    VISIBILITY_SEARCH_LABEL_MAP,
    ActiveFilterChip,
    LocationCityItem,
    LocationDistrictItem,
    LocationNeighborhoodItem,
    ProductSearchQuery,
    ProductSearchResponse,
    ProductSortOption,
    StoreDiscoverItem,
    StoreDiscoverLocation,
    StoreDiscoverQuery,
    StoreDiscoverResponse,
)
from app.schemas.store import build_delivery_options, build_verification_badge
from app.services.product_service import _product_query_options, _serialize_products_batch
from app.services.scorecard_service import compute_store_scorecards_batch
from app.services.store_service import _fetch_product_counts_by_store, _store_load_options
from app.utils.sanitize import sanitize_plain_text

# Sıralama beyaz listesi (whitelist): ham kullanıcı girdisi asla ORDER BY içine yazılmaz.
PRODUCT_SORT_WHITELIST: dict[ProductSortOption, tuple[Any, ...]] = {
    "newest": (Product.created_at.desc(), Product.id.desc()),
    "price_asc": (Product.price.asc(), Product.id.asc()),
    "price_desc": (Product.price.desc(), Product.id.desc()),
    "rating_desc": (
        Store.average_rating.desc(),
        Store.review_count.desc(),
        Product.created_at.desc(),
        Product.id.desc(),
    ),
}

_TR_SORT_MAP = str.maketrans(
    {
        "Ç": "C~",
        "ç": "c~",
        "Ğ": "G~",
        "ğ": "g~",
        "İ": "I~",
        "ı": "i",
        "Ö": "O~",
        "ö": "o~",
        "Ş": "S~",
        "ş": "s~",
        "Ü": "U~",
        "ü": "u~",
    }
)


def _tr_sort_key(value: str) -> str:
    return value.translate(_TR_SORT_MAP).lower()


def _escape_like_pattern(term: str) -> str:
    """Kullanıcı arama metnindeki LIKE joker karakterlerini (`%`, `_`, `\\`) güvenli biçimde kaçışlar."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _tr_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _matches_text(term: str, *columns: Any) -> Any:
    """Terimi sütunlarda arar. Veritabanı ı/I ve i/İ eşlemesini bilmediği için Türkçe yazımlar da denenir."""
    lower = _tr_lower(term)
    capitalized = " ".join(_tr_upper(word[0]) + word[1:] for word in lower.split())
    first_only = _tr_upper(lower[0]) + lower[1:]
    patterns = {_escape_like_pattern(v) for v in (term, lower, _tr_upper(term), capitalized, first_only)}
    return or_(*(col.ilike(p, escape="\\") for col in columns for p in sorted(patterns)))


def _clean_required_location_param(value: str, *, field_label: str) -> str:
    cleaned = sanitize_plain_text(value)
    if len(cleaned) < 2 or len(cleaned) > 60:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field_label} bilgisi 2 ile 60 karakter arasında olmalıdır.",
        )
    return cleaned


def _format_price_tr(value: Decimal) -> str:
    normalized = value.quantize(Decimal("0.01"))
    if normalized == normalized.to_integral_value():
        return f"{int(normalized)} TL"
    return f"{normalized:.2f} TL".replace(".", ",")


# ---------------------------------------------------------------------------
# 1. Konum Referans Servisleri (TTL Önbellekli)
# ---------------------------------------------------------------------------


def list_cities(db: Session) -> list[LocationCityItem]:
    """Aktif konum tablosu ve yayındaki doğrulanmış mağazalardan il listesini TTL önbellekle döndürür."""
    cache_key = location_cities_cache_key()
    cached = location_cache.get(cache_key)
    if cached is not None:
        return [LocationCityItem.model_validate(item) for item in cached]

    districts_by_city: dict[str, set[str]] = defaultdict(set)
    store_counts_by_city: dict[str, int] = defaultdict(int)

    loc_rows = db.execute(
        select(Location.city, Location.district)
        .where(Location.is_active.is_(True))
        .distinct()
    ).all()
    for city_name, district_name in loc_rows:
        districts_by_city[str(city_name)].add(str(district_name))

    store_rows = db.execute(
        select(Store.city, Store.district, func.count(Store.id))
        .where(
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
        .group_by(Store.city, Store.district)
    ).all()
    for city_name, district_name, count_val in store_rows:
        city_str = str(city_name)
        districts_by_city[city_str].add(str(district_name))
        store_counts_by_city[city_str] += int(count_val)

    all_cities = sorted(districts_by_city.keys(), key=_tr_sort_key)
    items = [
        LocationCityItem(
            city=city_name,
            district_count=len(districts_by_city[city_name]),
            active_store_count=store_counts_by_city.get(city_name, 0),
        )
        for city_name in all_cities
    ]

    location_cache.set(cache_key, [item.model_dump(mode="json") for item in items])
    return items


def list_districts(db: Session, *, city: str) -> list[LocationDistrictItem]:
    """Seçilen ile bağlı ilçeleri ve aktif mağaza sayılarını TTL önbellekle döndürür."""
    cleaned_city = _clean_required_location_param(city, field_label="İl")
    cache_key = location_districts_cache_key(cleaned_city)
    cached = location_cache.get(cache_key)
    if cached is not None:
        return [LocationDistrictItem.model_validate(item) for item in cached]

    neighborhoods_by_district: dict[str, set[str]] = defaultdict(set)
    store_counts_by_district: dict[str, int] = defaultdict(int)

    loc_rows = db.execute(
        select(Location.district, Location.neighborhood)
        .where(
            Location.city == cleaned_city,
            Location.is_active.is_(True),
        )
        .distinct()
    ).all()
    for district_name, neighborhood_name in loc_rows:
        names = neighborhoods_by_district[str(district_name)]
        if neighborhood_name:  # boş mahalle ilçenin kendisidir
            names.add(str(neighborhood_name))

    store_rows = db.execute(
        select(Store.district, Store.neighborhood, func.count(Store.id))
        .where(
            Store.city == cleaned_city,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
        .group_by(Store.district, Store.neighborhood)
    ).all()
    for district_name, neighborhood_name, count_val in store_rows:
        district_str = str(district_name)
        neighborhoods_by_district[district_str].add(str(neighborhood_name))
        store_counts_by_district[district_str] += int(count_val)

    all_districts = sorted(neighborhoods_by_district.keys(), key=_tr_sort_key)
    items = [
        LocationDistrictItem(
            city=cleaned_city,
            district=district_name,
            neighborhood_count=len(neighborhoods_by_district[district_name]),
            active_store_count=store_counts_by_district.get(district_name, 0),
        )
        for district_name in all_districts
    ]

    location_cache.set(cache_key, [item.model_dump(mode="json") for item in items])
    return items


def list_neighborhoods(
    db: Session,
    *,
    city: str,
    district: str,
) -> list[LocationNeighborhoodItem]:
    """Seçilen il ve ilçeye bağlı mahalleleri ve aktif mağaza sayılarını TTL önbellekle döndürür."""
    cleaned_city = _clean_required_location_param(city, field_label="İl")
    cleaned_district = _clean_required_location_param(district, field_label="İlçe")
    cache_key = location_neighborhoods_cache_key(cleaned_city, cleaned_district)
    cached = location_cache.get(cache_key)
    if cached is not None:
        return [LocationNeighborhoodItem.model_validate(item) for item in cached]

    neighborhoods: set[str] = set()
    store_counts_by_neighborhood: dict[str, int] = defaultdict(int)

    loc_rows = db.scalars(
        select(Location.neighborhood)
        .where(
            Location.city == cleaned_city,
            Location.district == cleaned_district,
            Location.neighborhood != "",
            Location.is_active.is_(True),
        )
        .distinct()
    ).all()
    for neighborhood_name in loc_rows:
        neighborhoods.add(str(neighborhood_name))

    store_rows = db.execute(
        select(Store.neighborhood, func.count(Store.id))
        .where(
            Store.city == cleaned_city,
            Store.district == cleaned_district,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
        .group_by(Store.neighborhood)
    ).all()
    for neighborhood_name, count_val in store_rows:
        n_str = str(neighborhood_name)
        neighborhoods.add(n_str)
        store_counts_by_neighborhood[n_str] += int(count_val)

    sorted_neighborhoods = sorted(neighborhoods, key=_tr_sort_key)
    items = [
        LocationNeighborhoodItem(
            city=cleaned_city,
            district=cleaned_district,
            neighborhood=neighborhood_name,
            active_store_count=store_counts_by_neighborhood.get(neighborhood_name, 0),
        )
        for neighborhood_name in sorted_neighborhoods
    ]

    location_cache.set(cache_key, [item.model_dump(mode="json") for item in items])
    return items


# ---------------------------------------------------------------------------
# 2. Konum Bazlı Yerel Esnaf Keşfi Servisi
# ---------------------------------------------------------------------------


def _build_discover_store_filters(query: StoreDiscoverQuery) -> list[Any]:
    filters: list[Any] = []
    if query.city:
        filters.append(Store.city == query.city)
    if query.district:
        filters.append(Store.district == query.district)
    if query.neighborhood:
        filters.append(Store.neighborhood == query.neighborhood)
    filters.append(Store.is_published.is_(True))
    if query.verified_only:
        filters.append(Store.verification_status == "onaylandi")
    if query.delivery_type == "gel_al":
        filters.append(Store.offers_pickup.is_(True))
    elif query.delivery_type == "yerel_teslimat":
        filters.append(Store.offers_local_delivery.is_(True))
    if query.category_id is not None:
        filters.append(Store.primary_category_id == query.category_id)
    if query.q:
        filters.append(_matches_text(query.q, Store.name, Store.tagline))
    return filters


def _discover_load_options() -> Any:
    """Keşif kartında kullanılan mağaza sütunları."""
    return load_only(
        Store.id,
        Store.name,
        Store.slug,
        Store.primary_category_id,
        Store.sale_highlights,
        Store.tagline,
        Store.city,
        Store.district,
        Store.neighborhood,
        Store.offers_pickup,
        Store.offers_local_delivery,
        Store.verification_status,
        Store.logo_url,
        Store.average_rating,
        Store.review_count,
        Store.view_count,
        Store.created_at,
        Store.opens_at,
        Store.closes_at,
        Store.open_days,
    )


def build_discover_stores_statement(query: StoreDiscoverQuery) -> Select[Any]:
    """Esnaf keşfi için `SELECT *` kullanmadan yalnızca gerekli sütunları çeken SQLAlchemy sorgusu."""
    filters = _build_discover_store_filters(query)
    if query.sort == "newest":
        order_cols = (Store.created_at.desc(), Store.id.desc())
    elif query.sort == "popular":
        order_cols = (Store.view_count.desc(), Store.review_count.desc(), Store.id.desc())
    else:
        order_cols = (Store.average_rating.desc(), Store.review_count.desc(), Store.id.desc())

    stmt = (
        select(Store)
        .options(
            _discover_load_options()
        )
        .where(*filters)
        .order_by(*order_cols)
    )
    if query.sort != "preferred":
        stmt = stmt.offset(query.offset).limit(query.limit)
    return stmt


def _build_discover_applied_filters_and_chips(
    query: StoreDiscoverQuery,
) -> tuple[dict[str, Any], list[ActiveFilterChip]]:
    applied: dict[str, Any] = {
        "city": query.city,
        "district": query.district,
        "neighborhood": query.neighborhood,
        "verified_only": query.verified_only,
        "delivery_type": query.delivery_type,
        "category_id": query.category_id,
        "sort": query.sort,
        "q": query.q,
    }
    chips: list[ActiveFilterChip] = []
    if query.q:
        chips.append(ActiveFilterChip(key="q", label=f"Arama: {query.q}", value=query.q))
    if query.city:
        chips.append(ActiveFilterChip(key="city", label=f"İl: {query.city}", value=query.city))
    if query.district:
        chips.append(
            ActiveFilterChip(key="district", label=f"İlçe: {query.district}", value=query.district)
        )
    if query.neighborhood:
        chips.append(
            ActiveFilterChip(
                key="neighborhood",
                label=f"Mahalle: {query.neighborhood}",
                value=query.neighborhood,
            )
        )
    if query.delivery_type:
        chips.append(
            ActiveFilterChip(
                key="delivery_type",
                label=f"Teslimat: {DELIVERY_LABEL_MAP[query.delivery_type]}",
                value=query.delivery_type,
            )
        )
    if not query.verified_only:
        chips.append(
            ActiveFilterChip(
                key="verified_only",
                label="Tüm Yayındaki Mağazalar",
                value="false",
            )
        )
    return applied, chips


def _build_discover_empty_suggestion(query: StoreDiscoverQuery) -> str:
    hints: list[str] = []
    if query.neighborhood:
        hints.append("mahalle filtresini kaldırarak tüm ilçedeki esnafları görebilir")
    elif query.district:
        hints.append("ilçe filtresini genişleterek tüm ildeki yerel esnafları inceleyebilir")
    if query.delivery_type:
        hints.append("teslimat türü kısıtını kaldırabilir")
    if query.q:
        hints.append("daha kısa veya farklı bir mağaza anahtar kelimesi deneyebilir")
    if not hints:
        return (
            "Seçtiğiniz kriterlere uygun yerel esnaf henüz bulunamadı. "
            "Farklı bir il/ilçe seçerek veya filtreleri sıfırlayarak yeniden arayabilirsiniz."
        )
    joined = ", ".join(hints)
    return f"Aradığınız kriterlerde mağaza bulunamadı. Sonuçları genişletmek için {joined}siniz."


def _build_discover_items(
    db: Session,
    stores: list[Store],
    *,
    scorecard_map: dict[int, Any] | None = None,
) -> list[StoreDiscoverItem]:
    """Mağazaları ürün sayaçları ve dükkân karnesiyle birlikte keşif kartlarına dönüştürür."""
    if scorecard_map is None:
        scorecard_map = compute_store_scorecards_batch(db, stores=stores)
    store_ids = [int(s.id) for s in stores]
    counts_map = _fetch_product_counts_by_store(db, store_ids)

    items: list[StoreDiscoverItem] = []
    for store in stores:
        raw_counts = counts_map.get(int(store.id)) or {}
        showcase_count = int(raw_counts.get("vitrin", 0))
        back_shelf_count = int(raw_counts.get("arka_raf", 0))
        badge = build_verification_badge(str(store.verification_status))
        sc = scorecard_map.get(int(store.id))
        highlights = list(store.sale_highlights) if isinstance(store.sale_highlights, list) else []
        items.append(
            StoreDiscoverItem(
                id=int(store.id),
                name=str(store.name),
                slug=str(store.slug),
                storefront_path=f"/magaza/{store.slug}",
                tagline=store.tagline,
                city=str(store.city),
                district=str(store.district),
                neighborhood=str(store.neighborhood),
                location=StoreDiscoverLocation(
                    city=str(store.city),
                    district=str(store.district),
                    neighborhood=str(store.neighborhood),
                    short_label=f"{store.neighborhood}, {store.district} / {store.city}",
                    full_label=f"{store.neighborhood} Mah., {store.district}, {store.city}",
                ),
                verification_badge=badge,
                is_verified=badge.is_verified,
                logo_url=store.logo_url,
                delivery_options=build_delivery_options(
                    offers_pickup=bool(store.offers_pickup),
                    offers_local_delivery=bool(store.offers_local_delivery),
                ),
                active_product_count=showcase_count + back_shelf_count,
                showcase_product_count=showcase_count,
                back_shelf_product_count=back_shelf_count,
                average_rating=Decimal(store.average_rating),
                review_count=int(store.review_count),
                primary_category=sc.primary_category if sc else None,
                opens_at=store.opens_at,
                closes_at=store.closes_at,
                open_days=store.open_days,
                sale_highlights=highlights,
                scorecard=sc,
            )
        )
    return items


def list_favorite_store_cards(
    db: Session, *, user_id: int, pagination: PaginationParams
) -> tuple[list[StoreDiscoverItem], PaginationMeta]:
    """Müşterinin takip ettiği, hâlâ yayında olan dükkânları listeler."""
    filters = (
        FavoriteStore.user_id == user_id,
        Store.is_published.is_(True),
        Store.verification_status == "onaylandi",
    )
    total = int(
        db.scalar(
            select(func.count(FavoriteStore.id))
            .join(Store, Store.id == FavoriteStore.store_id)
            .where(*filters)
        )
        or 0
    )
    stores = list(
        db.scalars(
        select(Store)
        .options(_discover_load_options())
        .join(FavoriteStore, FavoriteStore.store_id == Store.id)
        .where(*filters)
        .order_by(FavoriteStore.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
        ).all()
    )
    meta = PaginationMeta.from_query(page=pagination.page, limit=pagination.limit, total_items=total)
    return _build_discover_items(db, stores), meta


def discover_stores(db: Session, *, query: StoreDiscoverQuery) -> StoreDiscoverResponse:
    """Konum, teslimat seçeneği ve anahtar kelimeye göre aktif esnafları TTL önbellekle listeler."""
    cache_key = discover_stores_cache_key(
        city=query.city,
        district=query.district,
        neighborhood=query.neighborhood,
        verified_only=query.verified_only,
        delivery_type=query.delivery_type,
        q=query.q,
        category_id=query.category_id,
        sort=query.sort,
        page=query.page,
        limit=query.limit,
    )
    cached_payload = search_cache.get(cache_key)
    if cached_payload is not None:
        return StoreDiscoverResponse.model_validate(cached_payload)

    filters = _build_discover_store_filters(query)
    total_count = int(
        db.scalar(select(func.count(Store.id)).where(*filters)) or 0
    )
    stmt = build_discover_stores_statement(query)
    stores = list(db.scalars(stmt).all())

    scorecard_map = compute_store_scorecards_batch(db, stores=stores)
    if query.sort == "preferred":
        stores.sort(
            key=lambda s: (
                scorecard_map[s.id].preference_score if s.id in scorecard_map else 0,
                float(s.average_rating or 0),
                s.id,
            ),
            reverse=True,
        )
        stores = stores[query.offset : query.offset + query.limit]

    items = _build_discover_items(db, stores, scorecard_map=scorecard_map)

    pagination = PaginationMeta.from_query(
        page=query.page,
        limit=query.limit,
        total_items=total_count,
    )
    applied_filters, chips = _build_discover_applied_filters_and_chips(query)
    empty_suggestion = _build_discover_empty_suggestion(query) if not items else None
    message = (
        f"Toplam {total_count} yerel esnaf mağazası listelendi."
        if items
        else "Seçilen konum ve filtrelere uygun yerel esnaf mağazası bulunamadı."
    )

    response = StoreDiscoverResponse(
        success=True,
        message=message,
        items=items,
        pagination=pagination,
        total_count=total_count,
        total_pages=pagination.total_pages,
        applied_filters=applied_filters,
        active_filter_chips=chips,
        empty_suggestion=empty_suggestion,
    )
    search_cache.set(cache_key, response.model_dump(mode="json"))
    return response


# ---------------------------------------------------------------------------
# 3. Çok Kriterli Ürün Arama ve Filtreleme Motoru
# ---------------------------------------------------------------------------


def _resolve_category_scope(
    db: Session,
    *,
    category_id: int | None,
) -> tuple[list[int] | None, str | None]:
    """Seçilen kategori adını ve varsa aktif alt kategori ID'lerini döndürür."""
    if category_id is None:
        return None, None

    category_name = db.scalar(
        select(Category.name).where(Category.id == category_id)
    )
    child_ids = list(
        db.scalars(
            select(Category.id).where(
                Category.parent_id == category_id,
                Category.is_active.is_(True),
            )
        ).all()
    )
    return [category_id, *[int(cid) for cid in child_ids]], (
        str(category_name) if category_name is not None else None
    )


def _build_product_search_filters(
    query: ProductSearchQuery,
    *,
    category_ids: list[int] | None,
) -> list[Any]:
    filters: list[Any] = [
        Product.is_deleted.is_(False),
        Store.is_published.is_(True),
    ]

    if query.verified_store_only:
        filters.append(Store.verification_status == "onaylandi")

    # Bileşik indeks uyumu: (category_id, visibility_status, price, stock_quantity)
    if category_ids is not None:
        if len(category_ids) == 1:
            filters.append(Product.category_id == category_ids[0])
        else:
            filters.append(Product.category_id.in_(category_ids))

    if query.visibility == "vitrin":
        filters.append(Product.visibility_status == "vitrin")
    elif query.visibility == "arka_raf":
        filters.append(Product.visibility_status == "arka_raf")
    else:
        filters.append(Product.visibility_status.in_(("vitrin", "arka_raf")))

    if query.min_price is not None:
        filters.append(Product.price >= query.min_price)
    if query.max_price is not None:
        filters.append(Product.price <= query.max_price)

    if query.in_stock_only:
        filters.append(Product.stock_quantity > 0)

    # Bileşik konum indeksi uyumu: stores(city, district, neighborhood, is_published)
    if query.city:
        filters.append(Store.city == query.city)
    if query.district:
        filters.append(Store.district == query.district)
    if query.neighborhood:
        filters.append(Store.neighborhood == query.neighborhood)

    if query.delivery_type == "gel_al":
        filters.append(Store.offers_pickup.is_(True))
    elif query.delivery_type == "yerel_teslimat":
        filters.append(Store.offers_local_delivery.is_(True))

    if query.q:
        filters.append(_matches_text(query.q, Product.name, Product.description, Product.shelf_note))

    return filters


def build_product_search_statement(
    db: Session,
    *,
    query: ProductSearchQuery,
    category_ids: list[int] | None = None,
) -> Select[Any]:
    """Çok kriterli ürün araması için beyaz liste sıralamalı ve `SELECT *` olmayan SQLAlchemy sorgusu."""
    sort_clauses = PRODUCT_SORT_WHITELIST.get(query.sort)
    if sort_clauses is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Geçersiz sıralama ölçütü seçildi. İzin verilen değerler: "
                "'newest', 'price_asc', 'price_desc', 'rating_desc'."
            ),
        )

    resolved_ids = category_ids
    if resolved_ids is None and query.category_id is not None:
        resolved_ids, _ = _resolve_category_scope(db, category_id=query.category_id)

    filters = _build_product_search_filters(query, category_ids=resolved_ids)
    return (
        select(Product)
        .join(Store, Store.id == Product.store_id)
        .options(*_product_query_options())
        .where(*filters)
        .order_by(*sort_clauses)
        .offset(query.offset)
        .limit(query.limit)
    )


def _build_product_applied_filters_and_chips(
    query: ProductSearchQuery,
    *,
    category_name: str | None,
) -> tuple[dict[str, Any], list[ActiveFilterChip]]:
    applied: dict[str, Any] = {
        "q": query.q,
        "city": query.city,
        "district": query.district,
        "neighborhood": query.neighborhood,
        "category_id": query.category_id,
        "category_name": category_name,
        "min_price": str(query.min_price) if query.min_price is not None else None,
        "max_price": str(query.max_price) if query.max_price is not None else None,
        "visibility": query.visibility,
        "in_stock_only": query.in_stock_only,
        "verified_store_only": query.verified_store_only,
        "delivery_type": query.delivery_type,
        "sort": query.sort,
        "sort_label": SORT_LABEL_MAP[query.sort],
    }

    chips: list[ActiveFilterChip] = []
    if query.q:
        chips.append(ActiveFilterChip(key="q", label=f"Arama: {query.q}", value=query.q))
    if query.city:
        chips.append(ActiveFilterChip(key="city", label=f"İl: {query.city}", value=query.city))
    if query.district:
        chips.append(
            ActiveFilterChip(key="district", label=f"İlçe: {query.district}", value=query.district)
        )
    if query.neighborhood:
        chips.append(
            ActiveFilterChip(
                key="neighborhood",
                label=f"Mahalle: {query.neighborhood}",
                value=query.neighborhood,
            )
        )
    if query.category_id is not None:
        cat_label = category_name or f"#{query.category_id}"
        chips.append(
            ActiveFilterChip(
                key="category_id",
                label=f"Kategori: {cat_label}",
                value=str(query.category_id),
            )
        )
    if query.min_price is not None and query.max_price is not None:
        chips.append(
            ActiveFilterChip(
                key="price_range",
                label=f"Fiyat: {_format_price_tr(query.min_price)} – {_format_price_tr(query.max_price)}",
                value=f"{query.min_price}-{query.max_price}",
            )
        )
    elif query.min_price is not None:
        chips.append(
            ActiveFilterChip(
                key="min_price",
                label=f"En Az: {_format_price_tr(query.min_price)}",
                value=str(query.min_price),
            )
        )
    elif query.max_price is not None:
        chips.append(
            ActiveFilterChip(
                key="max_price",
                label=f"En Çok: {_format_price_tr(query.max_price)}",
                value=str(query.max_price),
            )
        )
    if query.visibility != "all":
        chips.append(
            ActiveFilterChip(
                key="visibility",
                label=f"Sergileme: {VISIBILITY_SEARCH_LABEL_MAP[query.visibility]}",
                value=query.visibility,
            )
        )
    if query.in_stock_only:
        chips.append(
            ActiveFilterChip(
                key="in_stock_only",
                label="Yalnızca Stokta Olanlar",
                value="true",
            )
        )
    if query.delivery_type:
        chips.append(
            ActiveFilterChip(
                key="delivery_type",
                label=f"Teslimat: {DELIVERY_LABEL_MAP[query.delivery_type]}",
                value=query.delivery_type,
            )
        )
    if not query.verified_store_only:
        chips.append(
            ActiveFilterChip(
                key="verified_store_only",
                label="Tüm Yayındaki Esnaflar",
                value="false",
            )
        )
    return applied, chips


def _build_product_empty_suggestion(query: ProductSearchQuery) -> str:
    suggestions: list[str] = []
    if query.min_price is not None or query.max_price is not None:
        suggestions.append("fiyat aralığını genişletmeyi")
    if query.visibility == "vitrin":
        suggestions.append("'Arka Raftan Sergile' ürünlerini de dahil etmeyi (visibility=all)")
    elif query.visibility == "arka_raf":
        suggestions.append("'Ana Vitrin' ürünlerini de görüntülemeyi (visibility=all)")
    if query.in_stock_only:
        suggestions.append("'Yalnızca Stokta Olanlar' filtresini kaldırmayı")
    if query.neighborhood:
        suggestions.append("mahalle filtresini kaldırıp tüm ilçede aramayı")
    elif query.district:
        suggestions.append("ilçe filtresini genişletip tüm ilde aramayı")
    if query.delivery_type:
        suggestions.append("teslimat türü filtresini temizlemeyi")
    if query.q:
        suggestions.append("daha genel veya farklı anahtar kelimeler denemeyi")

    if not suggestions:
        return (
            "Seçtiğiniz kriterlere uygun ürün bulunamadı. "
            "Filtreleri temizleyerek veya farklı bir kategori seçerek yerel esnaf vitrinlerini keşfedebilirsiniz."
        )

    joined = ", ".join(suggestions[:3])
    return f"Aramanıza uygun ürün bulunamadı. Daha fazla sonuç görmek için {joined} deneyebilirsiniz."


def search_products(db: Session, *, query: ProductSearchQuery) -> ProductSearchResponse:
    """Çok kriterli, parametreli, beyaz liste sıralamalı ve TTL önbellekli ürün arama motoru."""
    if query.sort not in PRODUCT_SORT_WHITELIST:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Geçersiz sıralama ölçütü seçildi. İzin verilen değerler: "
                "'newest', 'price_asc', 'price_desc', 'rating_desc'."
            ),
        )

    cache_key = product_search_cache_key(
        q=query.q,
        city=query.city,
        district=query.district,
        neighborhood=query.neighborhood,
        category_id=query.category_id,
        min_price=query.min_price,
        max_price=query.max_price,
        visibility=query.visibility,
        in_stock_only=query.in_stock_only,
        verified_store_only=query.verified_store_only,
        delivery_type=query.delivery_type,
        sort=query.sort,
        page=query.page,
        limit=query.limit,
    )
    cached_payload = search_cache.get(cache_key)
    if cached_payload is not None:
        return ProductSearchResponse.model_validate(cached_payload)

    category_ids, category_name = _resolve_category_scope(
        db, category_id=query.category_id
    )
    filters = _build_product_search_filters(query, category_ids=category_ids)

    total_count = int(
        db.scalar(
            select(func.count(Product.id))
            .select_from(Product)
            .join(Store, Store.id == Product.store_id)
            .where(*filters)
        )
        or 0
    )

    stmt = build_product_search_statement(
        db,
        query=query,
        category_ids=category_ids,
    )
    products = db.scalars(stmt).all()
    items = _serialize_products_batch(db, list(products))

    pagination = PaginationMeta.from_query(
        page=query.page,
        limit=query.limit,
        total_items=total_count,
    )
    applied_filters, chips = _build_product_applied_filters_and_chips(
        query,
        category_name=category_name,
    )
    empty_suggestion = _build_product_empty_suggestion(query) if not items else None
    message = (
        f"Toplam {total_count} ürün bulundu."
        if items
        else "Seçilen filtrelere uygun ürün bulunamadı."
    )

    response = ProductSearchResponse(
        success=True,
        message=message,
        items=items,
        pagination=pagination,
        total_count=total_count,
        total_pages=pagination.total_pages,
        applied_filters=applied_filters,
        active_filter_chips=chips,
        empty_suggestion=empty_suggestion,
    )
    search_cache.set(cache_key, response.model_dump(mode="json"))
    return response
