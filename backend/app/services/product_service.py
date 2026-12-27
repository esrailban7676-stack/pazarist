"""Ürün Kataloğu CRUD, 'Arka Raftan Vitrine' Görünürlük, Stok Takibi ve Görsel Yönetimi servisi."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, joinedload, load_only, selectinload

from app.core.cache import invalidate_analytics_cache, invalidate_store_cache
from app.core.config import get_settings
from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.analytics import ProductViewEvent
from app.models.catalog import Category, Product, ProductImage
from app.models.store import Store
from app.models.user import User
from app.schemas.catalog import (
    ProductCategorySummary,
    ProductCreateRequest,
    ProductImageResponse,
    ProductPriceTrend,
    ProductResponse,
    ProductStockUpdateRequest,
    ProductStoreSummary,
    ProductUpdateRequest,
    ProductVisibilityUpdateRequest,
    PublicVisibilityFilter,
    VisibilityStatus,
    build_stock_info,
    build_visibility_badge,
)
from app.services.favorite_service import notify_followers_of_product
from app.schemas.common import PaginationMeta, PaginationParams
from app.services.media_service import (
    delete_product_image_files,
    validate_and_save_product_image,
)
from app.services.notification_service import (
    notify_low_stock,
    notify_product_price_drop,
    notify_product_restocked,
)
from app.services.pricing_stock_service import (
    compute_price_freshness,
    compute_stock_status,
    fetch_price_trends_map,
    record_product_price_history,
)
from app.services.promotion_service import fetch_discount_summary_map, record_price_change
from app.utils.sanitize import sanitize_plain_text
from app.utils.slug import generate_unique_product_slug

MAX_IMAGES_PER_PRODUCT = 5


def _product_query_options():
    """Ürün ve ilişkilerini `SELECT *` ve N+1 olmadan açık kolon listesi + `selectinload` ile yükler."""
    return (
        load_only(
            Product.id,
            Product.store_id,
            Product.category_id,
            Product.name,
            Product.slug,
            Product.description,
            Product.price,
            Product.price_updated_at,
            Product.stock_quantity,
            Product.low_stock_threshold,
            Product.visibility_status,
            Product.shelf_note,
            Product.is_suspendable,
            Product.view_count,
            Product.is_deleted,
            Product.created_at,
            Product.updated_at,
        ),
        joinedload(Product.category).load_only(
            Category.id,
            Category.name,
            Category.slug,
            Category.is_active,
        ),
        joinedload(Product.store).load_only(
            Store.id,
            Store.owner_id,
            Store.name,
            Store.slug,
            Store.city,
            Store.district,
            Store.neighborhood,
            Store.verification_status,
            Store.is_published,
        ),
        selectinload(Product.images).load_only(
            ProductImage.id,
            ProductImage.product_id,
            ProductImage.thumb_url,
            ProductImage.card_url,
            ProductImage.detail_url,
            ProductImage.alt_text,
            ProductImage.is_cover,
            ProductImage.display_order,
            ProductImage.created_at,
        ),
    )


def _to_image_response(image: ProductImage, *, fallback_alt: str) -> ProductImageResponse:
    alt = (image.alt_text or "").strip() or fallback_alt
    return ProductImageResponse(
        id=image.id,
        thumb_url=image.thumb_url,
        card_url=image.card_url,
        detail_url=image.detail_url,
        alt_text=alt,
        is_cover=bool(image.is_cover),
        display_order=int(image.display_order),
        created_at=image.created_at,
    )


def _to_product_response(
    product: Product,
    *,
    discount_summary: dict[str, object] | None = None,
    price_trend: ProductPriceTrend | None = None,
) -> ProductResponse:
    stock_info = build_stock_info(
        stock_quantity=product.stock_quantity,
        low_stock_threshold=product.low_stock_threshold,
    )
    visibility_badge = build_visibility_badge(product.visibility_status)

    category_summary = (
        ProductCategorySummary(
            id=product.category.id,
            name=product.category.name,
            slug=product.category.slug,
        )
        if product.category is not None
        else None
    )

    store_summary = (
        ProductStoreSummary(
            id=product.store.id,
            name=product.store.name,
            slug=product.store.slug,
            storefront_path=f"/magaza/{product.store.slug}",
            city=product.store.city,
            district=product.store.district,
            neighborhood=product.store.neighborhood,
            is_verified=(product.store.verification_status == "onaylandi"),
        )
        if product.store is not None
        else None
    )

    sorted_images = sorted(
        product.images or [],
        key=lambda img: (not bool(img.is_cover), int(img.display_order), int(img.id)),
    )
    image_responses = [
        _to_image_response(img, fallback_alt=product.name) for img in sorted_images
    ]
    cover_image = next((img for img in image_responses if img.is_cover), None)
    if cover_image is None and image_responses:
        cover_image = image_responses[0]

    return ProductResponse(
        id=product.id,
        store_id=product.store_id,
        category_id=product.category_id,
        name=product.name,
        slug=product.slug,
        description=product.description,
        price=Decimal(product.price),
        price_updated_at=product.price_updated_at,
        price_freshness=compute_price_freshness(product.price_updated_at),
        price_trend=price_trend or ProductPriceTrend(),
        stock_quantity=stock_info.stock_quantity,
        low_stock_threshold=stock_info.low_stock_threshold,
        is_out_of_stock=stock_info.is_out_of_stock,
        is_low_stock=stock_info.is_low_stock,
        stock_status=compute_stock_status(
            stock_info.stock_quantity, stock_info.low_stock_threshold
        ),
        stock_status_code=stock_info.status_code,
        stock_status_label=stock_info.status_label,
        stock_info=stock_info,
        visibility_status=visibility_badge.status,
        visibility_badge=visibility_badge,
        shelf_note=product.shelf_note,
        is_suspendable=bool(product.is_suspendable),
        view_count=int(product.view_count),
        is_discounted=bool(discount_summary["is_discounted"]) if discount_summary else False,
        discount_badge=(
            discount_summary["discount_badge"] if discount_summary else None  # type: ignore[arg-type]
        ),
        lowest_30d_price=(
            discount_summary["lowest_30d_price"]  # type: ignore[arg-type]
            if discount_summary
            else Decimal(product.price).quantize(Decimal("0.01"))
        ),
        category=category_summary,
        store=store_summary,
        cover_image=cover_image,
        images=image_responses,
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


def _serialize_products_batch(db: Session, products: list[Product]) -> list[ProductResponse]:
    """Ürün listesini fiyat özeti ve eğilimiyle toplu olarak dönüştürür (N+1 yok)."""
    if not products:
        return []
    summary_map = fetch_discount_summary_map(db, products=products)
    trend_map = fetch_price_trends_map(db, products=products, days=30)
    return [
        _to_product_response(
            product,
            discount_summary=summary_map.get(product.id),
            price_trend=trend_map.get(product.id),
        )
        for product in products
    ]


def _get_merchant_store_or_404(db: Session, *, current_user: User) -> Store:
    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.owner_id,
                Store.name,
                Store.slug,
                Store.verification_status,
                Store.is_published,
            )
        )
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Ürün ekleyebilmek veya yönetebilmek için önce mağaza profilinizi oluşturmalısınız."
            ),
        )
    return store


def _ensure_active_category(db: Session, *, category_id: int) -> Category:
    category = db.scalars(
        select(Category)
        .options(load_only(Category.id, Category.name, Category.slug, Category.is_active))
        .where(Category.id == category_id)
    ).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seçilen kategori bulunamadı. Lütfen geçerli bir kategori seçin.",
        )
    if not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seçilen kategori şu anda pasif durumda. Lütfen aktif bir kategori seçin.",
        )
    return category


def _load_product_by_id(db: Session, *, product_id: int) -> Product | None:
    return db.scalars(
        select(Product)
        .options(*_product_query_options())
        .where(Product.id == product_id, Product.is_deleted.is_(False))
    ).first()


def _get_owned_product_or_error(
    db: Session,
    *,
    product_id: int,
    current_user: User,
) -> Product:
    """Ürünü yükler ve IDOR koruması için sunucu tarafı sahiplik kontrolü (403) uygular."""
    product = _load_product_by_id(db, product_id=product_id)
    if product is None or product.store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aradığınız ürün kaydı bulunamadı veya silinmiş.",
        )
    verify_ownership(
        resource_owner_id=product.store.owner_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="ürün",
    )
    return product


# ---------------------------------------------------------------------------
# Esnaf Ürün CRUD, Görünürlük ve Stok Servisleri
# ---------------------------------------------------------------------------


def create_product_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: ProductCreateRequest,
) -> ProductResponse:
    """Esnafın kendi mağazasına yeni ürün ekler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    _ensure_active_category(db, category_id=payload.category_id)

    slug = generate_unique_product_slug(db, payload.name, store_id=store.id)
    product = Product(
        store_id=store.id,
        category_id=payload.category_id,
        name=payload.name,
        slug=slug,
        description=payload.description,
        price=payload.price,
        price_updated_at=utc_now(),
        stock_quantity=payload.stock_quantity,
        low_stock_threshold=payload.low_stock_threshold,
        visibility_status=payload.visibility_status,
        shelf_note=payload.shelf_note,
        is_suspendable=bool(payload.is_suspendable),
        view_count=0,
        is_deleted=False,
    )
    db.add(product)
    db.flush()
    record_price_change(
        db,
        product_id=product.id,
        new_price=product.price,
        previous_price=None,
    )
    notify_followers_of_product(db, store=store, product=product)
    db.commit()

    invalidate_store_cache(store.slug)
    invalidate_analytics_cache(store.id)
    loaded = _load_product_by_id(db, product_id=product.id)
    assert loaded is not None
    summary_map = fetch_discount_summary_map(db, products=[loaded])
    return _to_product_response(loaded, discount_summary=summary_map.get(loaded.id))


def list_merchant_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    visibility_status: VisibilityStatus | None = None,
    category_id: int | None = None,
    in_stock_only: bool | None = None,
) -> tuple[list[ProductResponse], PaginationMeta]:
    """Esnafın kendi mağazasındaki ürünleri zorunlu sayfalama ve N+1 olmadan listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)

    filters = [Product.store_id == store.id, Product.is_deleted.is_(False)]
    if visibility_status is not None:
        filters.append(Product.visibility_status == visibility_status)
    if category_id is not None:
        filters.append(Product.category_id == category_id)
    if in_stock_only is True:
        filters.append(Product.stock_quantity > 0)
    elif in_stock_only is False:
        filters.append(Product.stock_quantity == 0)

    total_items = int(
        db.scalar(select(func.count(Product.id)).where(*filters)) or 0
    )

    products = db.scalars(
        select(Product)
        .options(*_product_query_options())
        .where(*filters)
        .order_by(Product.created_at.desc(), Product.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = _serialize_products_batch(db, list(products))
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def list_merchant_low_stock_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    include_drafts: bool = True,
) -> tuple[list[ProductResponse], PaginationMeta]:
    """Kritik stok eşiğine düşen (`stock_quantity <= low_stock_threshold`) veya tükenen ürünleri listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)

    filters = [
        Product.store_id == store.id,
        Product.is_deleted.is_(False),
        Product.stock_quantity <= Product.low_stock_threshold,
    ]
    if not include_drafts:
        filters.append(Product.visibility_status.in_(("vitrin", "arka_raf")))

    total_items = int(
        db.scalar(select(func.count(Product.id)).where(*filters)) or 0
    )

    # Önce tamamen tükenenler (stock_quantity == 0), ardından en az stoklu ürünler
    out_of_stock_priority = case((Product.stock_quantity == 0, 0), else_=1)
    products = db.scalars(
        select(Product)
        .options(*_product_query_options())
        .where(*filters)
        .order_by(out_of_stock_priority.asc(), Product.stock_quantity.asc(), Product.id.asc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = _serialize_products_batch(db, list(products))
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def get_merchant_product_detail(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> ProductResponse:
    """Esnafın kendi ürün detayını sahiplik kontrolü ile getirir."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    return _serialize_products_batch(db, [product])[0]


def list_merchant_stale_price_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[ProductResponse], PaginationMeta]:
    """Fiyatı 'kontrol_edilmeli' veya 'eski' olan ürünleri sayfalı listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    settings = get_settings()
    stale_cutoff = utc_now() - timedelta(days=settings.price_fresh_max_days)

    filters = [
        Product.store_id == store.id,
        Product.is_deleted.is_(False),
        Product.price_updated_at < stale_cutoff,
    ]
    total_items = int(db.scalar(select(func.count(Product.id)).where(*filters)) or 0)
    products = db.scalars(
        select(Product)
        .options(*_product_query_options())
        .where(*filters)
        .order_by(Product.price_updated_at.asc(), Product.id.asc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()
    items = _serialize_products_batch(db, list(products))
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    return items, meta


def confirm_merchant_product_price(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> ProductResponse:
    """Fiyatı değiştirmeden 'Fiyat hâlâ doğru' onayıyla `price_updated_at` değerini yeniler."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    product.price_updated_at = utc_now()
    db.commit()
    invalidate_store_cache(product.store.slug)
    loaded = _load_product_by_id(db, product_id=product.id)
    assert loaded is not None
    return _serialize_products_batch(db, [loaded])[0]


def update_merchant_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    payload: ProductUpdateRequest,
) -> ProductResponse:
    """Esnafın kendi ürününü sahiplik doğrulaması (IDOR engeli) ile günceller."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    old_price = Decimal(product.price)
    old_stock = int(product.stock_quantity)
    fields_set = payload.model_fields_set

    if "category_id" in fields_set:
        if payload.category_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Kategori alanı boş bırakılamaz.",
            )
        _ensure_active_category(db, category_id=payload.category_id)
        product.category_id = payload.category_id

    if "name" in fields_set:
        if payload.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Ürün adı boş bırakılamaz.",
            )
        product.name = payload.name
        if payload.regenerate_slug:
            product.slug = generate_unique_product_slug(
                db,
                payload.name,
                store_id=product.store_id,
                exclude_product_id=product.id,
            )

    if "description" in fields_set:
        product.description = payload.description

    if "price" in fields_set:
        if payload.price is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Ürün fiyatı boş bırakılamaz ve 0'dan büyük olmalıdır.",
            )
        old_price = Decimal(product.price).quantize(Decimal("0.01"))
        new_price = Decimal(payload.price).quantize(Decimal("0.01"))
        if new_price != old_price:
            product.price = new_price
            product.price_updated_at = utc_now()
            record_product_price_history(
                db,
                product_id=product.id,
                old_price=old_price,
                new_price=new_price,
            )
            record_price_change(
                db,
                product_id=product.id,
                new_price=new_price,
                previous_price=old_price,
            )

    if "stock_quantity" in fields_set:
        if payload.stock_quantity is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Stok miktarı boş bırakılamaz ve 0 veya daha büyük olmalıdır.",
            )
        product.stock_quantity = payload.stock_quantity

    if "low_stock_threshold" in fields_set:
        if payload.low_stock_threshold is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Kritik stok eşiği boş bırakılamaz.",
            )
        product.low_stock_threshold = payload.low_stock_threshold

    if "visibility_status" in fields_set:
        if payload.visibility_status is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Görünürlük durumu boş bırakılamaz.",
            )
        product.visibility_status = payload.visibility_status

    if "shelf_note" in fields_set:
        product.shelf_note = payload.shelf_note

    if old_stock == 0 and int(product.stock_quantity) > 0:
        notify_product_restocked(
            db,
            product_id=product.id,
            product_name=product.name,
            store_name=product.store.name,
            store_slug=product.store.slug,
            new_stock=int(product.stock_quantity),
        )

    new_price = Decimal(product.price)
    if old_price > 0 and new_price <= old_price * Decimal("0.95"):
        notify_product_price_drop(
            db,
            product_id=product.id,
            product_name=product.name,
            store_name=product.store.name,
            store_slug=product.store.slug,
            old_price=old_price,
            new_price=new_price,
        )
    if "is_suspendable" in fields_set:
        if payload.is_suspendable is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Askıda uygunluk alanı boş bırakılamaz.",
            )
        product.is_suspendable = bool(payload.is_suspendable)

    store_slug = product.store.slug
    store_id = product.store_id
    db.commit()
    invalidate_store_cache(store_slug)
    invalidate_analytics_cache(store_id)

    reloaded = _load_product_by_id(db, product_id=product.id)
    assert reloaded is not None
    summary_map = fetch_discount_summary_map(db, products=[reloaded])
    return _to_product_response(reloaded, discount_summary=summary_map.get(reloaded.id))


def update_merchant_product_visibility(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    payload: ProductVisibilityUpdateRequest,
) -> ProductResponse:
    """Ürünü tek tıkla Ana Vitrin ↔ Arka Raftan Sergile ↔ Taslak ↔ Pasif arasında taşır."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    product.visibility_status = payload.visibility_status
    if "shelf_note" in payload.model_fields_set:
        product.shelf_note = payload.shelf_note

    store_slug = product.store.slug
    store_id = product.store_id
    db.commit()
    invalidate_store_cache(store_slug)
    invalidate_analytics_cache(store_id)

    reloaded = _load_product_by_id(db, product_id=product.id)
    assert reloaded is not None
    summary_map = fetch_discount_summary_map(db, products=[reloaded])
    return _to_product_response(reloaded, discount_summary=summary_map.get(reloaded.id))


def update_merchant_product_stock(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    payload: ProductStockUpdateRequest,
) -> ProductResponse:
    """Gerçek zamanlı stok artırma/azaltma veya doğrudan atama yapar; negatif stoku kesin engeller."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    old_stock = int(product.stock_quantity)

    if payload.delta is not None:
        next_stock = int(product.stock_quantity) + int(payload.delta)
        if next_stock < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Stok miktarı negatif olamaz. Mevcut stok: {product.stock_quantity} adet; "
                    f"en fazla {product.stock_quantity} adet azaltabilirsiniz."
                ),
            )
        product.stock_quantity = next_stock
    elif payload.stock_quantity is not None:
        if payload.stock_quantity < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stok miktarı negatif olamaz. Lütfen 0 veya daha büyük bir sayı girin.",
            )
        product.stock_quantity = int(payload.stock_quantity)

    if payload.low_stock_threshold is not None:
        product.low_stock_threshold = int(payload.low_stock_threshold)

    if int(product.stock_quantity) <= int(product.low_stock_threshold):
        notify_low_stock(
            db,
            merchant_user_id=product.store.owner_id,
            product_id=product.id,
            product_name=product.name,
            stock_quantity=int(product.stock_quantity),
            low_stock_threshold=int(product.low_stock_threshold),
        )

    if old_stock == 0 and int(product.stock_quantity) > 0:
        notify_product_restocked(
            db,
            product_id=product.id,
            product_name=product.name,
            store_name=product.store.name,
            store_slug=product.store.slug,
            new_stock=int(product.stock_quantity),
        )

    store_slug = product.store.slug
    store_id = product.store_id
    db.commit()
    invalidate_store_cache(store_slug)
    invalidate_analytics_cache(store_id)

    reloaded = _load_product_by_id(db, product_id=product.id)
    assert reloaded is not None
    summary_map = fetch_discount_summary_map(db, products=[reloaded])
    return _to_product_response(reloaded, discount_summary=summary_map.get(reloaded.id))


def soft_delete_merchant_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> dict[str, int | str]:
    """Esnafın kendi ürününü güvenli biçimde soft-delete (`is_deleted=True`) eder."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    store_slug = product.store.slug
    deleted_id = product.id
    deleted_name = product.name

    product.is_deleted = True
    product.visibility_status = "pasif"
    store_id = product.store_id
    db.commit()
    invalidate_store_cache(store_slug)
    invalidate_analytics_cache(store_id)
    return {"product_id": deleted_id, "name": deleted_name}


# ---------------------------------------------------------------------------
# Ürün Görseli Yükleme, Kapak Seçimi ve Silme Servisleri
# ---------------------------------------------------------------------------


async def upload_product_image_for_merchant(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    upload_file: UploadFile,
    alt_text: str | None = None,
    is_cover: bool = False,
    display_order: int | None = None,
) -> ProductImageResponse:
    """Ürüne güvenli WebP görsel yükler (maks. 5 görsel, EXIF temiz, UUID adlandırma)."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )

    existing_images = list(product.images or [])
    if len(existing_images) >= MAX_IMAGES_PER_PRODUCT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Bir ürüne en fazla {MAX_IMAGES_PER_PRODUCT} görsel yükleyebilirsiniz. "
                "Yeni görsel eklemek için önce mevcut görsellerden birini silin."
            ),
        )

    cleaned_alt: str
    if alt_text is not None and alt_text.strip():
        sanitized = sanitize_plain_text(alt_text)
        if len(sanitized) > 180:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Görsel alternatif metni (alt_text) en fazla 180 karakter olabilir.",
            )
        cleaned_alt = sanitized or product.name
    else:
        cleaned_alt = product.name

    if display_order is not None and (display_order < 0 or display_order > 100):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Görsel sırası (display_order) 0 ile 100 arasında olmalıdır.",
        )

    saved = await validate_and_save_product_image(
        upload_file=upload_file,
        product_id=product.id,
    )

    # Ürünün ilk görseli otomatik olarak kapak görseli olur
    effective_is_cover = bool(is_cover) or len(existing_images) == 0
    next_order = (
        int(display_order)
        if display_order is not None
        else (max((img.display_order for img in existing_images), default=-1) + 1)
    )

    try:
        if effective_is_cover and existing_images:
            db.execute(
                update(ProductImage)
                .where(ProductImage.product_id == product.id)
                .values(is_cover=False)
            )

        image_row = ProductImage(
            product_id=product.id,
            thumb_url=saved.thumb_url,
            card_url=saved.card_url,
            detail_url=saved.detail_url,
            alt_text=cleaned_alt,
            is_cover=effective_is_cover,
            display_order=next_order,
        )
        db.add(image_row)
        db.commit()
        db.refresh(image_row)
        db.expire(product, ["images"])
    except Exception:
        db.rollback()
        delete_product_image_files(saved.thumb_url, saved.card_url, saved.detail_url)
        raise

    invalidate_store_cache(product.store.slug)
    return _to_image_response(image_row, fallback_alt=product.name)


def set_product_cover_image_for_merchant(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    image_id: int,
) -> ProductImageResponse:
    """Belirli bir ürün görselini ürünün kapak görseli olarak işaretler."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    target = next((img for img in product.images if img.id == image_id), None)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kapak yapılmak istenen ürün görseli bulunamadı.",
        )

    db.execute(
        update(ProductImage)
        .where(ProductImage.product_id == product.id)
        .values(is_cover=False)
    )
    target.is_cover = True
    db.commit()
    db.refresh(target)
    db.expire(product, ["images"])
    invalidate_store_cache(product.store.slug)
    return _to_image_response(target, fallback_alt=product.name)


def delete_product_image_for_merchant(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    image_id: int,
) -> dict[str, int | str]:
    """Ürün görselini veritabanından ve diskten siler; kapak silindiyse sıradakini kapak yapar."""
    product = _get_owned_product_or_error(
        db, product_id=product_id, current_user=current_user
    )
    target = next((img for img in product.images if img.id == image_id), None)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Silinmek istenen ürün görseli bulunamadı.",
        )

    urls_to_remove = (target.thumb_url, target.card_url, target.detail_url)
    was_cover = bool(target.is_cover)

    # `cascade="all, delete-orphan"` ilişkisi yüklü olduğu için önce koleksiyondan çıkar
    product.images.remove(target)
    db.delete(target)
    db.flush()

    if was_cover:
        next_cover = db.scalars(
            select(ProductImage)
            .options(load_only(ProductImage.id, ProductImage.is_cover))
            .where(ProductImage.product_id == product.id)
            .order_by(ProductImage.display_order.asc(), ProductImage.id.asc())
            .limit(1)
        ).first()
        if next_cover is not None:
            next_cover.is_cover = True

    db.commit()
    db.expire(product, ["images"])
    invalidate_store_cache(product.store.slug)
    delete_product_image_files(*urls_to_remove)
    return {"product_id": product.id, "image_id": image_id}


# ---------------------------------------------------------------------------
# Herkese Açık Ürün Detayı ve Mağaza Vitrin Ürün Listesi (N+1 Yok)
# ---------------------------------------------------------------------------


def get_public_product_by_id(db: Session, *, product_id: int) -> ProductResponse:
    """Herkese açık yayındaki ürün detayını `selectinload` ile N+1 olmadan döndürür."""
    product = db.scalars(
        select(Product)
        .join(Store, Store.id == Product.store_id)
        .options(*_product_query_options())
        .where(
            Product.id == product_id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf")),
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Aradığınız ürün bulunamadı veya şu anda satışta değil. "
                "Diğer yerel esnaf ürünlerini inceleyebilirsiniz."
            ),
        )

    next_view_count = int(product.view_count) + 1
    db.execute(
        update(Product)
        .where(Product.id == product.id)
        .values(view_count=Product.view_count + 1)
        .execution_options(synchronize_session=False)
    )
    db.add(
        ProductViewEvent(
            store_id=product.store_id,
            product_id=product.id,
            visibility_snapshot=product.visibility_status,
            source="web",
        )
    )
    db.commit()
    invalidate_analytics_cache(product.store_id)
    db.expire(product, ["view_count"])
    response = _serialize_products_batch(db, [product])[0]
    response.view_count = next_view_count
    return response


def list_public_store_products(
    db: Session,
    *,
    slug: str,
    pagination: PaginationParams,
    visibility_status: PublicVisibilityFilter | None = None,
    category_id: int | None = None,
) -> tuple[list[ProductResponse], PaginationMeta]:
    """Yayındaki mağazanın ürünlerini sayfalama ve görünürlük sekmesi filtresiyle N+1 olmadan listeler."""
    normalized_slug = slug.strip().lower()
    store_id = db.scalar(
        select(Store.id).where(
            Store.slug == normalized_slug,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    )
    if store_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Aradığınız mağaza vitrini bulunamadı veya şu anda yayında değil. "
                "Mağaza adresini kontrol edip tekrar deneyebilirsiniz."
            ),
        )

    filters = [
        Product.store_id == store_id,
        Product.is_deleted.is_(False),
    ]
    if visibility_status is not None:
        filters.append(Product.visibility_status == visibility_status)
    else:
        filters.append(Product.visibility_status.in_(("vitrin", "arka_raf")))

    if category_id is not None:
        filters.append(Product.category_id == category_id)

    total_items = int(
        db.scalar(select(func.count(Product.id)).where(*filters)) or 0
    )

    # Önce stokta olanlar, ardından en yeni ürünler
    in_stock_priority = case((Product.stock_quantity > 0, 0), else_=1)
    products = db.scalars(
        select(Product)
        .options(*_product_query_options())
        .where(*filters)
        .order_by(in_stock_priority.asc(), Product.created_at.desc(), Product.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = _serialize_products_batch(db, list(products))
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta
