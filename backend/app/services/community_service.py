"""Askıda Mahalle sosyal dayanışma ve Yerel Topluluk Koleksiyonları servis katmanı."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import secrets

from fastapi import HTTPException, status
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, load_only, selectinload

from app.core.cache import (
    collection_cache,
    collection_detail_cache_key,
    collection_list_cache_key,
    invalidate_collection_cache,
    invalidate_store_cache,
)
from app.db.base import utc_now
from app.models.catalog import Product, ProductImage
from app.models.community import (
    CollectionItem,
    CommunityCollection,
    SuspendedItem,
    SuspendedRedemption,
)
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.community import (
    AskidaClaimResponse,
    AskidaNeighborhoodSummary,
    AskidaProductSummary,
    AskidaRedeemResponse,
    AskidaStoreSummary,
    CollectionAddItemRequest,
    CollectionCreateRequest,
    CollectionDetailResponse,
    CollectionItemResponse,
    CollectionProductSummary,
    CollectionSummaryResponse,
    RedeemAskidaRequest,
    SuspendProductRequest,
    SuspendedItemResponse,
)
from app.utils.slug import slugify_tr

# Suistimale karşı kullanıcı başına haftalık makul askıda ürün talep sınırı
ASKIDA_WEEKLY_CLAIM_LIMIT = 3
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _format_donor_display(donor: User | None, *, is_anonymous: bool) -> str:
    if is_anonymous or donor is None:
        return "Gönüllü Komşu (Anonim)"
    parts = [part for part in (donor.full_name or "").strip().split() if part]
    if not parts:
        return "Gönüllü Komşu"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def _pick_cover_image_url(images: list[ProductImage] | None) -> str | None:
    if not images:
        return None
    sorted_imgs = sorted(
        images,
        key=lambda img: (not bool(img.is_cover), int(img.display_order), int(img.id)),
    )
    return sorted_imgs[0].card_url


def _to_store_summary(store: Store) -> AskidaStoreSummary:
    return AskidaStoreSummary(
        id=store.id,
        name=store.name,
        slug=store.slug,
        city=store.city,
        district=store.district,
        neighborhood=store.neighborhood,
        address=store.address,
    )


def _to_product_summary(product: Product) -> AskidaProductSummary:
    return AskidaProductSummary(
        id=product.id,
        name=product.name,
        slug=product.slug,
        price=Decimal(product.price),
        cover_image_url=_pick_cover_image_url(product.images),
    )


def _to_suspended_item_response(item: SuspendedItem) -> SuspendedItemResponse:
    assert item.store is not None
    assert item.product is not None
    return SuspendedItemResponse(
        id=item.id,
        store_id=item.store_id,
        product_id=item.product_id,
        donor_display=_format_donor_display(item.donor, is_anonymous=bool(item.is_anonymous)),
        is_anonymous=bool(item.is_anonymous),
        quantity_total=int(item.quantity_total),
        quantity_remaining=int(item.quantity_remaining),
        status=item.status,  # type: ignore[arg-type]
        created_at=item.created_at,
        store=_to_store_summary(item.store),
        product=_to_product_summary(item.product),
    )


def _generate_unique_claim_code(db: Session) -> str:
    for _ in range(10):
        suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
        candidate = f"ASK-{suffix}"
        exists = db.scalar(
            select(SuspendedRedemption.id).where(SuspendedRedemption.claim_code == candidate)
        )
        if exists is None:
            return candidate
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Teslim kodu üretilemedi. Lütfen tekrar deneyin.",
    )


def _generate_unique_collection_slug(db: Session, title: str) -> str:
    base_slug = slugify_tr(title, max_length=160, fallback="koleksiyon")
    existing = set(
        db.scalars(
            select(CommunityCollection.slug).where(
                (CommunityCollection.slug == base_slug)
                | (CommunityCollection.slug.like(f"{base_slug}-%"))
            )
        ).all()
    )
    if base_slug not in existing:
        return base_slug
    suffix = 2
    while True:
        candidate = f"{base_slug}-{suffix}"
        if candidate not in existing:
            return candidate
        suffix += 1


# ---------------------------------------------------------------------------
# Askıda Mahalle Servisleri
# ---------------------------------------------------------------------------


def suspend_product(
    db: Session,
    *,
    current_user: User,
    payload: SuspendProductRequest,
) -> SuspendedItemResponse:
    """Doğrulanan ürün stoğundan atomik olarak düşerek askıya ürün bırakır."""
    product = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_suspendable,
                Product.is_deleted,
            )
        )
        .where(Product.id == payload.product_id, Product.is_deleted.is_(False))
        .with_for_update()
    ).first()

    if product is None or product.visibility_status not in ("vitrin", "arka_raf"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Askıya bırakılmak istenen ürün bulunamadı veya satışta değil.",
        )

    if not product.is_suspendable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu ürün esnaf tarafından askıya bırakılmaya uygun olarak işaretlenmemiştir.",
        )

    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.slug,
                Store.is_published,
            )
        )
        .where(Store.id == product.store_id)
    ).first()

    if store is None or not store.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ürünün bağlı olduğu mağaza şu anda yayında değil.",
        )

    if product.stock_quantity < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Stok yetersiz. Bu üründen en fazla {product.stock_quantity} adet "
                "askıya bırakabilirsiniz."
            ),
        )

    product.stock_quantity -= payload.quantity
    suspended_item = SuspendedItem(
        store_id=store.id,
        product_id=product.id,
        donor_user_id=current_user.id,
        is_anonymous=bool(payload.is_anonymous),
        quantity_total=payload.quantity,
        quantity_remaining=payload.quantity,
        status="active",
    )
    db.add(suspended_item)
    db.commit()

    invalidate_store_cache(store.slug)

    loaded = db.scalars(
        select(SuspendedItem)
        .options(
            load_only(
                SuspendedItem.id,
                SuspendedItem.store_id,
                SuspendedItem.product_id,
                SuspendedItem.donor_user_id,
                SuspendedItem.is_anonymous,
                SuspendedItem.quantity_total,
                SuspendedItem.quantity_remaining,
                SuspendedItem.status,
                SuspendedItem.created_at,
            ),
            selectinload(SuspendedItem.store).load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.neighborhood,
                Store.address,
            ),
            selectinload(SuspendedItem.product).options(
                load_only(
                    Product.id,
                    Product.name,
                    Product.slug,
                    Product.price,
                ),
                selectinload(Product.images).load_only(
                    ProductImage.id,
                    ProductImage.card_url,
                    ProductImage.is_cover,
                    ProductImage.display_order,
                ),
            ),
            selectinload(SuspendedItem.donor).load_only(
                User.id,
                User.full_name,
            ),
        )
        .where(SuspendedItem.id == suspended_item.id)
    ).first()
    assert loaded is not None
    return _to_suspended_item_response(loaded)


def list_suspended_items(
    db: Session,
    *,
    city: str | None = None,
    district: str | None = None,
    neighborhood: str | None = None,
    store_id: int | None = None,
    pagination: PaginationParams,
) -> tuple[list[SuspendedItemResponse], AskidaNeighborhoodSummary, PaginationMeta]:
    """İl/ilçe/mahalle filtreli, sayfalı aktif askıda ürün listesi ve şeffaf sayaçlar."""
    location_filters = [
        Store.is_published.is_(True),
        Product.is_deleted.is_(False),
    ]
    if city:
        location_filters.append(func.lower(Store.city) == func.lower(city.strip()))
    if district:
        location_filters.append(func.lower(Store.district) == func.lower(district.strip()))
    if neighborhood:
        location_filters.append(
            func.lower(Store.neighborhood) == func.lower(neighborhood.strip())
        )
    if store_id is not None:
        location_filters.append(SuspendedItem.store_id == store_id)

    active_filters = [
        *location_filters,
        SuspendedItem.status == "active",
        SuspendedItem.quantity_remaining > 0,
    ]

    summary_row = db.execute(
        select(
            func.count(SuspendedItem.id),
            func.coalesce(func.sum(SuspendedItem.quantity_remaining), 0),
        )
        .select_from(SuspendedItem)
        .join(Store, Store.id == SuspendedItem.store_id)
        .join(Product, Product.id == SuspendedItem.product_id)
        .where(*active_filters)
    ).one()

    total_shared = db.scalar(
        select(
            func.coalesce(func.sum(SuspendedItem.quantity_total - SuspendedItem.quantity_remaining), 0)
        )
        .select_from(SuspendedItem)
        .join(Store, Store.id == SuspendedItem.store_id)
        .join(Product, Product.id == SuspendedItem.product_id)
        .where(*location_filters)
    )

    total_items = int(summary_row[0] or 0)
    summary = AskidaNeighborhoodSummary(
        total_active_pools=total_items,
        total_available_units=int(summary_row[1] or 0),
        total_shared_units=int(total_shared or 0),
    )

    rows = db.scalars(
        select(SuspendedItem)
        .join(Store, Store.id == SuspendedItem.store_id)
        .join(Product, Product.id == SuspendedItem.product_id)
        .options(
            load_only(
                SuspendedItem.id,
                SuspendedItem.store_id,
                SuspendedItem.product_id,
                SuspendedItem.donor_user_id,
                SuspendedItem.is_anonymous,
                SuspendedItem.quantity_total,
                SuspendedItem.quantity_remaining,
                SuspendedItem.status,
                SuspendedItem.created_at,
            ),
            selectinload(SuspendedItem.store).load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.neighborhood,
                Store.address,
            ),
            selectinload(SuspendedItem.product).options(
                load_only(
                    Product.id,
                    Product.name,
                    Product.slug,
                    Product.price,
                ),
                selectinload(Product.images).load_only(
                    ProductImage.id,
                    ProductImage.card_url,
                    ProductImage.is_cover,
                    ProductImage.display_order,
                ),
            ),
            selectinload(SuspendedItem.donor).load_only(
                User.id,
                User.full_name,
            ),
        )
        .where(*active_filters)
        .order_by(SuspendedItem.created_at.desc(), SuspendedItem.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_to_suspended_item_response(row) for row in rows]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, summary, meta


def claim_suspended_item(
    db: Session,
    *,
    current_user: User,
    item_id: int,
) -> AskidaClaimResponse:
    """Haftalık talep limiti ve atomik satır kilidi ile tek kullanımlık anonim teslim kodu üretir."""
    week_ago = utc_now() - timedelta(days=7)
    weekly_claims = int(
        db.scalar(
            select(func.count(SuspendedRedemption.id)).where(
                SuspendedRedemption.claimed_by_user_id == current_user.id,
                SuspendedRedemption.created_at >= week_ago,
                SuspendedRedemption.status.in_(("pending", "redeemed")),
            )
        )
        or 0
    )
    if weekly_claims >= ASKIDA_WEEKLY_CLAIM_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Haftalık askıda ürün talep sınırına ({ASKIDA_WEEKLY_CLAIM_LIMIT} adet) ulaştınız. "
                "Dayanışmanın tüm komşularımıza ulaşabilmesi için gelecek hafta tekrar talep oluşturabilirsiniz."
            ),
        )

    item = db.scalars(
        select(SuspendedItem)
        .options(
            load_only(
                SuspendedItem.id,
                SuspendedItem.store_id,
                SuspendedItem.product_id,
                SuspendedItem.quantity_remaining,
                SuspendedItem.status,
            )
        )
        .where(SuspendedItem.id == item_id)
        .with_for_update()
    ).first()

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Talep edilen askıda ürün kaydı bulunamadı.",
        )

    if item.status != "active" or item.quantity_remaining < 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Bu askıda ürün kontenjanı az önce tükenmiştir. "
                "Mahalle panosundaki diğer askıda ürünleri inceleyebilirsiniz."
            ),
        )

    store = db.scalars(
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
            )
        )
        .where(Store.id == item.store_id)
    ).first()
    product = db.scalars(
        select(Product)
        .options(
            load_only(Product.id, Product.name, Product.slug, Product.price),
            selectinload(Product.images).load_only(
                ProductImage.id,
                ProductImage.card_url,
                ProductImage.is_cover,
                ProductImage.display_order,
            ),
        )
        .where(Product.id == item.product_id)
    ).first()
    assert store is not None and product is not None

    update_res = db.execute(
        update(SuspendedItem)
        .where(
            SuspendedItem.id == item.id,
            SuspendedItem.status == "active",
            SuspendedItem.quantity_remaining >= 1,
        )
        .values(
            quantity_remaining=SuspendedItem.quantity_remaining - 1,
            status=case(
                (SuspendedItem.quantity_remaining - 1 <= 0, "completed"),
                else_="active",
            ),
        )
    )
    if (update_res.rowcount or 0) == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Bu askıda ürün kontenjanı az önce tükenmiştir. "
                "Mahalle panosundaki diğer askıda ürünleri inceleyebilirsiniz."
            ),
        )

    claim_code = _generate_unique_claim_code(db)
    redemption = SuspendedRedemption(
        suspended_item_id=item.id,
        claim_code=claim_code,
        claimed_by_user_id=current_user.id,
        status="pending",
    )
    db.add(redemption)
    db.commit()
    db.refresh(redemption)

    return AskidaClaimResponse(
        redemption_id=redemption.id,
        suspended_item_id=item.id,
        claim_code=redemption.claim_code,
        status=redemption.status,  # type: ignore[arg-type]
        created_at=redemption.created_at,
        store=_to_store_summary(store),
        product=_to_product_summary(product),
        instructions=(
            "Bu tek kullanımlık teslim kodunu mağaza esnafıyla paylaşarak ürününüzü "
            "kimlik bilgisi paylaşmadan güvenle teslim alabilirsiniz."
        ),
    )


def redeem_suspended_code(
    db: Session,
    *,
    current_user: User,
    payload: RedeemAskidaRequest,
) -> AskidaRedeemResponse:
    """Esnafın kendi mağazasına ait askıda ürün teslim kodunu doğrulayıp teslimi tamamlaması."""
    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.owner_id, Store.name))
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Teslim kodu doğrulamak için önce mağaza profilinizi oluşturmalısınız.",
        )

    redemption = db.scalars(
        select(SuspendedRedemption)
        .options(
            load_only(
                SuspendedRedemption.id,
                SuspendedRedemption.suspended_item_id,
                SuspendedRedemption.claim_code,
                SuspendedRedemption.status,
                SuspendedRedemption.redeemed_at,
            )
        )
        .where(SuspendedRedemption.claim_code == payload.claim_code)
        .with_for_update()
    ).first()

    if redemption is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Girilen teslim kodu bulunamadı. Lütfen kodu kontrol edip tekrar deneyin.",
        )

    item = db.scalars(
        select(SuspendedItem)
        .options(
            load_only(SuspendedItem.id, SuspendedItem.store_id, SuspendedItem.product_id)
        )
        .where(SuspendedItem.id == redemption.suspended_item_id)
    ).first()
    if item is None or item.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu teslim kodu başka bir mağazaya aittir. Yalnızca kendi mağazanızın kodlarını doğrulayabilirsiniz.",
        )

    if redemption.status == "redeemed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu teslim kodu daha önce kullanılmış ve teslimat tamamlanmıştır.",
        )

    if redemption.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu teslim kodu artık geçerli değil.",
        )

    product_name = (
        db.scalar(select(Product.name).where(Product.id == item.product_id)) or "Askıda Ürün"
    )

    now = utc_now()
    redemption.status = "redeemed"
    redemption.redeemed_at = now
    db.commit()

    return AskidaRedeemResponse(
        redemption_id=redemption.id,
        suspended_item_id=redemption.suspended_item_id,
        claim_code=redemption.claim_code,
        status=redemption.status,  # type: ignore[arg-type]
        redeemed_at=now,
        product_name=product_name,
        store_name=store.name,
    )


# ---------------------------------------------------------------------------
# Yerel Topluluk Koleksiyonları Servisleri
# ---------------------------------------------------------------------------


def list_published_collections(
    db: Session,
    *,
    city: str | None = None,
    district: str | None = None,
    pagination: PaginationParams,
) -> tuple[list[CollectionSummaryResponse], PaginationMeta]:
    """Yayınlanmış yerel topluluk koleksiyonlarını TTL önbellekli ve sayfalı döndürür."""
    cache_key = collection_list_cache_key(
        city=city,
        district=district,
        page=pagination.page,
        limit=pagination.limit,
    )
    cached = collection_cache.get(cache_key)
    if cached is not None:
        return cached

    filters = [CommunityCollection.is_published.is_(True)]
    if city:
        filters.append(func.lower(CommunityCollection.city) == func.lower(city.strip()))
    if district:
        filters.append(
            func.lower(CommunityCollection.district) == func.lower(district.strip())
        )

    total_items = int(
        db.scalar(select(func.count(CommunityCollection.id)).where(*filters)) or 0
    )

    collections = db.scalars(
        select(CommunityCollection)
        .options(
            load_only(
                CommunityCollection.id,
                CommunityCollection.title,
                CommunityCollection.slug,
                CommunityCollection.description,
                CommunityCollection.city,
                CommunityCollection.district,
                CommunityCollection.is_published,
                CommunityCollection.created_at,
            )
        )
        .where(*filters)
        .order_by(CommunityCollection.created_at.desc(), CommunityCollection.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    counts_map: dict[int, int] = {}
    if collections:
        col_ids = [c.id for c in collections]
        count_rows = db.execute(
            select(CollectionItem.collection_id, func.count(CollectionItem.id))
            .where(CollectionItem.collection_id.in_(col_ids))
            .group_by(CollectionItem.collection_id)
        ).all()
        counts_map = {int(cid): int(cnt) for cid, cnt in count_rows}

    items = [
        CollectionSummaryResponse(
            id=col.id,
            title=col.title,
            slug=col.slug,
            description=col.description,
            city=col.city,
            district=col.district,
            is_published=bool(col.is_published),
            item_count=counts_map.get(col.id, 0),
            created_at=col.created_at,
        )
        for col in collections
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    result = (items, meta)
    collection_cache.set(cache_key, result)
    return result


def get_collection_by_slug(db: Session, *, slug: str) -> CollectionDetailResponse:
    """Tekil topluluk koleksiyonunu ve sıralı ürünlerini TTL önbellekli döndürür."""
    cache_key = collection_detail_cache_key(slug)
    cached = collection_cache.get(cache_key)
    if cached is not None:
        return cached

    col = db.scalars(
        select(CommunityCollection)
        .options(
            load_only(
                CommunityCollection.id,
                CommunityCollection.title,
                CommunityCollection.slug,
                CommunityCollection.description,
                CommunityCollection.city,
                CommunityCollection.district,
                CommunityCollection.is_published,
                CommunityCollection.created_at,
            )
        )
        .where(
            CommunityCollection.slug == slug.strip().lower(),
            CommunityCollection.is_published.is_(True),
        )
    ).first()

    if col is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aradığınız topluluk koleksiyonu bulunamadı veya yayında değil.",
        )

    col_items = db.scalars(
        select(CollectionItem)
        .join(Product, Product.id == CollectionItem.product_id)
        .options(
            load_only(
                CollectionItem.id,
                CollectionItem.collection_id,
                CollectionItem.product_id,
                CollectionItem.editor_note,
                CollectionItem.display_order,
            ),
            selectinload(CollectionItem.product).options(
                load_only(
                    Product.id,
                    Product.store_id,
                    Product.name,
                    Product.slug,
                    Product.price,
                    Product.stock_quantity,
                    Product.visibility_status,
                    Product.is_suspendable,
                    Product.is_deleted,
                ),
                selectinload(Product.store).load_only(
                    Store.id,
                    Store.name,
                    Store.slug,
                    Store.city,
                    Store.district,
                ),
                selectinload(Product.images).load_only(
                    ProductImage.id,
                    ProductImage.card_url,
                    ProductImage.is_cover,
                    ProductImage.display_order,
                ),
            ),
        )
        .where(
            CollectionItem.collection_id == col.id,
            Product.is_deleted.is_(False),
        )
        .order_by(CollectionItem.display_order.asc(), CollectionItem.id.asc())
    ).all()

    item_responses: list[CollectionItemResponse] = []
    for ci in col_items:
        prod = ci.product
        if prod is None or prod.store is None:
            continue
        item_responses.append(
            CollectionItemResponse(
                id=ci.id,
                product_id=ci.product_id,
                editor_note=ci.editor_note,
                display_order=int(ci.display_order),
                product=CollectionProductSummary(
                    id=prod.id,
                    name=prod.name,
                    slug=prod.slug,
                    price=Decimal(prod.price),
                    stock_quantity=int(prod.stock_quantity),
                    visibility_status=prod.visibility_status,
                    is_suspendable=bool(prod.is_suspendable),
                    cover_image_url=_pick_cover_image_url(prod.images),
                    store_name=prod.store.name,
                    store_slug=prod.store.slug,
                    city=prod.store.city,
                    district=prod.store.district,
                ),
            )
        )

    detail = CollectionDetailResponse(
        id=col.id,
        title=col.title,
        slug=col.slug,
        description=col.description,
        city=col.city,
        district=col.district,
        is_published=bool(col.is_published),
        item_count=len(item_responses),
        created_at=col.created_at,
        items=item_responses,
    )
    collection_cache.set(cache_key, detail)
    return detail


def create_collection_admin(
    db: Session,
    *,
    current_user: User,
    payload: CollectionCreateRequest,
) -> CollectionSummaryResponse:
    """Admin tarafından yeni yerel topluluk koleksiyonu oluşturur."""
    slug = _generate_unique_collection_slug(db, payload.title)
    col = CommunityCollection(
        title=payload.title,
        slug=slug,
        description=payload.description,
        city=payload.city,
        district=payload.district,
        created_by_admin_id=current_user.id,
        is_published=bool(payload.is_published),
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    invalidate_collection_cache()

    return CollectionSummaryResponse(
        id=col.id,
        title=col.title,
        slug=col.slug,
        description=col.description,
        city=col.city,
        district=col.district,
        is_published=bool(col.is_published),
        item_count=0,
        created_at=col.created_at,
    )


def add_collection_item_admin(
    db: Session,
    *,
    collection_id: int,
    payload: CollectionAddItemRequest,
) -> CollectionItemResponse:
    """Admin tarafından topluluk koleksiyonuna ürün ve editör notu ekler."""
    col = db.scalars(
        select(CommunityCollection)
        .options(load_only(CommunityCollection.id, CommunityCollection.slug))
        .where(CommunityCollection.id == collection_id)
    ).first()
    if col is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Koleksiyon bulunamadı.",
        )

    product = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_suspendable,
                Product.is_deleted,
            ),
            selectinload(Product.store).load_only(
                Store.id, Store.name, Store.slug, Store.city, Store.district
            ),
            selectinload(Product.images).load_only(
                ProductImage.id,
                ProductImage.card_url,
                ProductImage.is_cover,
                ProductImage.display_order,
            ),
        )
        .where(Product.id == payload.product_id, Product.is_deleted.is_(False))
    ).first()
    if product is None or product.store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Koleksiyona eklenmek istenen ürün bulunamadı.",
        )

    existing = db.scalar(
        select(CollectionItem.id).where(
            CollectionItem.collection_id == col.id,
            CollectionItem.product_id == product.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu ürün zaten seçili koleksiyonda yer alıyor.",
        )

    ci = CollectionItem(
        collection_id=col.id,
        product_id=product.id,
        editor_note=payload.editor_note,
        display_order=payload.display_order,
    )
    db.add(ci)
    db.commit()
    db.refresh(ci)
    invalidate_collection_cache(col.slug)

    return CollectionItemResponse(
        id=ci.id,
        product_id=ci.product_id,
        editor_note=ci.editor_note,
        display_order=int(ci.display_order),
        product=CollectionProductSummary(
            id=product.id,
            name=product.name,
            slug=product.slug,
            price=Decimal(product.price),
            stock_quantity=int(product.stock_quantity),
            visibility_status=product.visibility_status,
            is_suspendable=bool(product.is_suspendable),
            cover_image_url=_pick_cover_image_url(product.images),
            store_name=product.store.name,
            store_slug=product.store.slug,
            city=product.store.city,
            district=product.store.district,
        ),
    )


def clear_collections_cache() -> int:
    """Topluluk koleksiyonları TTL önbelleğini manuel olarak temizler."""
    return invalidate_collection_cache()
