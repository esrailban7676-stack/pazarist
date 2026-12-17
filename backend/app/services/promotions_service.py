"""Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri servisleri."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, load_only, selectinload

from app.core.cache import invalidate_store_cache, storefront_cache
from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import PriceHistory, Product, ProductImage
from app.models.commerce import Cart, CartItem
from app.models.promotions import Bundle, BundleItem, Coupon, CouponUsage
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.promotions import (
    BundleCreateRequest,
    BundleItemResponse,
    BundleResponse,
    CartApplyCouponRequest,
    CartApplyCouponResponse,
    CouponCreateRequest,
    CouponResponse,
    PriceHistoryEntryResponse,
    ProductPriceHistoryResponse,
)

PUBLISHED_PRODUCT_STATUSES: tuple[str, ...] = ("vitrin", "arka_raf")


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_merchant_store(db: Session, *, current_user: User) -> Store:
    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.owner_id,
                Store.name,
                Store.slug,
                Store.is_published,
                Store.verification_status,
            )
        )
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kampanya veya fırsat paketi oluşturmak için önce mağazanızı oluşturmalısınız.",
        )
    return store


# ---------------------------------------------------------------------------
# 1. Son 30 Gün Şeffaf Fiyat Geçmişi & Sahte İndirim Koruması
# ---------------------------------------------------------------------------


def get_product_price_history(
    db: Session,
    *,
    product_id: int,
) -> ProductPriceHistoryResponse:
    """Ürünün son 30 günlük fiyat geçmişini ve sunucu tarafı sahte indirim denetimini döndürür."""
    product = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.price,
                Product.visibility_status,
                Product.is_deleted,
                Product.created_at,
            ),
            joinedload(Product.store).load_only(
                Store.id,
                Store.is_published,
                Store.verification_status,
            ),
        )
        .where(Product.id == product_id, Product.is_deleted.is_(False))
    ).first()

    if (
        product is None
        or product.store is None
        or not product.store.is_published
        or product.store.verification_status != "onaylandi"
        or product.visibility_status not in PUBLISHED_PRODUCT_STATUSES
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fiyat geçmişi sorgulanan ürün bulunamadı veya yayında değil.",
        )

    now = utc_now()
    cutoff = now - timedelta(days=30)

    rows = db.scalars(
        select(PriceHistory)
        .options(
            load_only(
                PriceHistory.id,
                PriceHistory.product_id,
                PriceHistory.price,
                PriceHistory.previous_price,
                PriceHistory.changed_at,
            )
        )
        .where(
            PriceHistory.product_id == product.id,
            PriceHistory.changed_at >= cutoff,
        )
        .order_by(PriceHistory.changed_at.asc(), PriceHistory.id.asc())
    ).all()

    current_price = Decimal(product.price).quantize(Decimal("0.01"))

    if not rows:
        entries = [
            PriceHistoryEntryResponse(
                id=None,
                price=current_price,
                previous_price=None,
                changed_at=product.created_at or now,
            )
        ]
    else:
        entries = [
            PriceHistoryEntryResponse(
                id=row.id,
                price=Decimal(row.price).quantize(Decimal("0.01")),
                previous_price=(
                    Decimal(row.previous_price).quantize(Decimal("0.01"))
                    if row.previous_price is not None
                    else None
                ),
                changed_at=row.changed_at,
            )
            for row in rows
        ]

    all_prices = [entry.price for entry in entries] + [current_price]
    lowest_30d_price = min(all_prices)
    highest_30d_price = max(all_prices)

    # Sahte indirim koruması:
    # Güncel fiyatın "İndirimde" rozeti alabilmesi için son 30 günde güncel fiyat
    # öncesinde görülen en düşük fiyattan gerçekten (kesin olarak) düşük olması gerekir.
    prior_entries = entries[:-1] if len(entries) >= 2 and entries[-1].price == current_price else entries
    prior_prices = [entry.price for entry in prior_entries] if len(entries) >= 2 else []
    previous_lowest_30d_price = min(prior_prices) if prior_prices else None

    is_discounted = (
        previous_lowest_30d_price is not None
        and current_price < previous_lowest_30d_price
    )

    discount_percentage: float | None = None
    if is_discounted and previous_lowest_30d_price and previous_lowest_30d_price > Decimal("0.00"):
        diff = previous_lowest_30d_price - current_price
        discount_percentage = round(float((diff / previous_lowest_30d_price) * Decimal("100")), 1)

    if is_discounted and previous_lowest_30d_price is not None:
        transparency_note = (
            f"Doğrulanmış İndirim: Güncel fiyat ({current_price} TL), "
            f"son 30 günün önceki en düşük fiyatı olan {previous_lowest_30d_price} TL'nin altındadır."
        )
    elif previous_lowest_30d_price is not None:
        transparency_note = (
            f"Şeffaf Fiyat Denetimi: Son 30 günün en düşük fiyatı {lowest_30d_price} TL'dir. "
            "Güncel fiyat bu seviyenin altında olmadığı için 'İndirimde' rozeti uygulanmaz."
        )
    else:
        transparency_note = (
            f"Son 30 günde ürün fiyatı sabit kalmıştır ({current_price} TL)."
        )

    return ProductPriceHistoryResponse(
        product_id=product.id,
        product_name=product.name,
        current_price=current_price,
        lowest_30d_price=lowest_30d_price,
        previous_lowest_30d_price=previous_lowest_30d_price,
        highest_30d_price=highest_30d_price,
        is_discounted=is_discounted,
        discount_badge="İndirimde" if is_discounted else None,
        discount_percentage=discount_percentage,
        transparency_note=transparency_note,
        history=entries,
    )


# ---------------------------------------------------------------------------
# 2. Esnaf Sadakat Kuponları
# ---------------------------------------------------------------------------


def _to_coupon_response(coupon: Coupon) -> CouponResponse:
    now = utc_now()
    starts = _as_utc(coupon.starts_at)
    ends = _as_utc(coupon.ends_at)
    remaining = max(0, int(coupon.usage_limit) - int(coupon.used_count))
    currently_valid = bool(
        coupon.is_active
        and remaining > 0
        and starts <= now <= ends
    )
    return CouponResponse(
        id=coupon.id,
        store_id=coupon.store_id,
        code=coupon.code,
        discount_type=coupon.discount_type,  # type: ignore[arg-type]
        discount_value=Decimal(coupon.discount_value).quantize(Decimal("0.01")),
        min_cart_amount=Decimal(coupon.min_cart_amount).quantize(Decimal("0.01")),
        usage_limit=int(coupon.usage_limit),
        used_count=int(coupon.used_count),
        remaining_uses=remaining,
        per_user_limit=int(coupon.per_user_limit),
        starts_at=coupon.starts_at,
        ends_at=coupon.ends_at,
        is_active=bool(coupon.is_active),
        is_currently_valid=currently_valid,
        created_at=coupon.created_at,
    )


def create_coupon_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: CouponCreateRequest,
) -> CouponResponse:
    """Esnafın kendi mağazası için sadakat kuponu oluşturur."""
    store = _get_merchant_store(db, current_user=current_user)

    existing_id = db.scalar(
        select(Coupon.id).where(
            Coupon.store_id == store.id,
            Coupon.code == payload.code,
        )
    )
    if existing_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{payload.code}' kupon kodu mağazanızda zaten mevcut. Lütfen farklı bir kod seçin.",
        )

    coupon = Coupon(
        store_id=store.id,
        code=payload.code,
        discount_type=payload.discount_type,
        discount_value=Decimal(payload.discount_value).quantize(Decimal("0.01")),
        min_cart_amount=Decimal(payload.min_cart_amount).quantize(Decimal("0.01")),
        usage_limit=payload.usage_limit,
        used_count=0,
        per_user_limit=payload.per_user_limit,
        starts_at=_as_utc(payload.starts_at),
        ends_at=_as_utc(payload.ends_at),
        is_active=True,
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return _to_coupon_response(coupon)


def list_merchant_coupons(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    active_only: bool | None = None,
) -> tuple[list[CouponResponse], PaginationMeta]:
    """Esnafın mağazasına ait kuponları sayfalı olarak listeler."""
    store = _get_merchant_store(db, current_user=current_user)

    filters = [Coupon.store_id == store.id]
    if active_only is True:
        filters.append(Coupon.is_active.is_(True))
    elif active_only is False:
        filters.append(Coupon.is_active.is_(False))

    total_items = int(db.scalar(select(func.count(Coupon.id)).where(*filters)) or 0)
    coupons = db.scalars(
        select(Coupon)
        .options(
            load_only(
                Coupon.id,
                Coupon.store_id,
                Coupon.code,
                Coupon.discount_type,
                Coupon.discount_value,
                Coupon.min_cart_amount,
                Coupon.usage_limit,
                Coupon.used_count,
                Coupon.per_user_limit,
                Coupon.starts_at,
                Coupon.ends_at,
                Coupon.is_active,
                Coupon.created_at,
            )
        )
        .where(*filters)
        .order_by(Coupon.created_at.desc(), Coupon.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_to_coupon_response(c) for c in coupons]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def deactivate_merchant_coupon(
    db: Session,
    *,
    current_user: User,
    coupon_id: int,
) -> CouponResponse:
    """Esnafın kendi mağazasına ait kuponu pasifleştirir (IDOR korumalı)."""
    coupon = db.scalars(
        select(Coupon)
        .options(
            load_only(
                Coupon.id,
                Coupon.store_id,
                Coupon.code,
                Coupon.discount_type,
                Coupon.discount_value,
                Coupon.min_cart_amount,
                Coupon.usage_limit,
                Coupon.used_count,
                Coupon.per_user_limit,
                Coupon.starts_at,
                Coupon.ends_at,
                Coupon.is_active,
                Coupon.created_at,
            ),
            joinedload(Coupon.store).load_only(Store.id, Store.owner_id),
        )
        .where(Coupon.id == coupon_id)
    ).first()

    if coupon is None or coupon.store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pasifleştirilmek istenen kupon bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=coupon.store.owner_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="kupon",
    )

    coupon.is_active = False
    db.commit()
    db.refresh(coupon)
    return _to_coupon_response(coupon)


def validate_and_calculate_coupon(
    db: Session,
    *,
    user_id: int,
    store_id: int,
    subtotal: Decimal,
    coupon_code: str,
    lock_for_update: bool = False,
) -> tuple[Coupon, Decimal, Decimal]:
    """Kuponu sunucu tarafında doğrular ve indirim tutarını hesaplar."""
    normalized_code = coupon_code.strip().upper()
    stmt = (
        select(Coupon)
        .options(
            load_only(
                Coupon.id,
                Coupon.store_id,
                Coupon.code,
                Coupon.discount_type,
                Coupon.discount_value,
                Coupon.min_cart_amount,
                Coupon.usage_limit,
                Coupon.used_count,
                Coupon.per_user_limit,
                Coupon.starts_at,
                Coupon.ends_at,
                Coupon.is_active,
            )
        )
        .where(
            Coupon.store_id == store_id,
            Coupon.code == normalized_code,
        )
    )
    if lock_for_update:
        stmt = stmt.with_for_update()

    coupon = db.scalars(stmt).first()
    if coupon is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{normalized_code}' kupon kodu seçili mağazada bulunamadı.",
        )

    if not coupon.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"'{coupon.code}' kuponu esnaf tarafından pasifleştirilmiş.",
        )

    now = utc_now()
    starts_at = _as_utc(coupon.starts_at)
    ends_at = _as_utc(coupon.ends_at)
    if now < starts_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"'{coupon.code}' kuponu henüz aktif değil.",
        )
    if now > ends_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"'{coupon.code}' kuponunun geçerlilik süresi dolmuş.",
        )

    if int(coupon.used_count) >= int(coupon.usage_limit):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{coupon.code}' kuponunun toplam kullanım limiti dolmuş.",
        )

    user_usage_count = int(
        db.scalar(
            select(func.count(CouponUsage.id)).where(
                CouponUsage.coupon_id == coupon.id,
                CouponUsage.user_id == user_id,
            )
        )
        or 0
    )
    if user_usage_count >= int(coupon.per_user_limit):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{coupon.code}' kuponunu kişisel kullanım limitiniz ({coupon.per_user_limit}) kadar kullandınız.",
        )

    min_amount = Decimal(coupon.min_cart_amount).quantize(Decimal("0.01"))
    if subtotal < min_amount:
        missing = (min_amount - subtotal).quantize(Decimal("0.01"))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"'{coupon.code}' kuponu en az {min_amount} TL'lik sepetlerde geçerlidir. "
                f"Sepetinize {missing} TL tutarında ürün daha ekleyebilirsiniz."
            ),
        )

    if coupon.discount_type == "yuzde":
        discount_amount = (
            subtotal * Decimal(coupon.discount_value) / Decimal("100")
        ).quantize(Decimal("0.01"))
    else:
        discount_amount = Decimal(coupon.discount_value).quantize(Decimal("0.01"))

    if discount_amount > subtotal:
        discount_amount = subtotal

    final_total = max(Decimal("0.00"), (subtotal - discount_amount).quantize(Decimal("0.01")))
    return coupon, discount_amount, final_total


def apply_coupon_to_cart(
    db: Session,
    *,
    current_user: User,
    payload: CartApplyCouponRequest,
) -> CartApplyCouponResponse:
    """Müşterinin sepetindeki hedef mağaza tutarına sunucu tarafında kupon uygular."""
    cart = db.scalars(
        select(Cart)
        .options(load_only(Cart.id, Cart.user_id))
        .where(Cart.user_id == current_user.id)
    ).first()
    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kupon uygulamak için sepetinizde en az bir ürün bulunmalıdır.",
        )

    cart_rows = db.execute(
        select(CartItem, Product.store_id, Product.price)
        .join(Product, Product.id == CartItem.product_id)
        .options(load_only(CartItem.id, CartItem.quantity, CartItem.product_id))
        .where(
            CartItem.cart_id == cart.id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(PUBLISHED_PRODUCT_STATUSES),
        )
    ).all()

    if not cart_rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sepetinizde kupon uygulanabilecek aktif ürün bulunmuyor.",
        )

    distinct_store_ids = sorted({int(row[1]) for row in cart_rows})
    if payload.store_id is not None:
        if payload.store_id not in distinct_store_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Seçilen mağazaya ait ürün sepetinizde bulunamadı.",
            )
        target_store_id = payload.store_id
    else:
        if len(distinct_store_ids) > 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Sepetinizde birden fazla mağazaya ait ürün bulunuyor. "
                    "Lütfen kupon uygulamak istediğiniz mağazayı (`store_id`) seçin."
                ),
            )
        target_store_id = distinct_store_ids[0]

    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.name))
        .where(Store.id == target_store_id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mağaza bulunamadı.",
        )

    subtotal = Decimal("0.00")
    for cart_item, item_store_id, unit_price in cart_rows:
        if int(item_store_id) == target_store_id:
            subtotal += (Decimal(unit_price) * int(cart_item.quantity)).quantize(Decimal("0.01"))

    coupon, discount_amount, final_total = validate_and_calculate_coupon(
        db,
        user_id=current_user.id,
        store_id=target_store_id,
        subtotal=subtotal,
        coupon_code=payload.code,
        lock_for_update=False,
    )

    return CartApplyCouponResponse(
        coupon_id=coupon.id,
        coupon_code=coupon.code,
        store_id=store.id,
        store_name=store.name,
        discount_type=coupon.discount_type,  # type: ignore[arg-type]
        discount_value=Decimal(coupon.discount_value).quantize(Decimal("0.01")),
        min_cart_amount=Decimal(coupon.min_cart_amount).quantize(Decimal("0.01")),
        subtotal=subtotal,
        discount_amount=discount_amount,
        final_total=final_total,
        message=f"'{coupon.code}' kuponu uygulandı: {discount_amount} TL indirim sağlandı.",
    )


# ---------------------------------------------------------------------------
# 3. Arka Raf Fırsat Paketleri (2–4 Ürün Birleştirme)
# ---------------------------------------------------------------------------


def _bundle_query_options():
    return (
        load_only(
            Bundle.id,
            Bundle.store_id,
            Bundle.title,
            Bundle.description,
            Bundle.bundle_price,
            Bundle.is_active,
            Bundle.created_at,
        ),
        joinedload(Bundle.store).load_only(
            Store.id,
            Store.name,
            Store.slug,
        ),
        selectinload(Bundle.items)
        .load_only(BundleItem.id, BundleItem.bundle_id, BundleItem.product_id, BundleItem.quantity)
        .joinedload(BundleItem.product)
        .load_only(
            Product.id,
            Product.name,
            Product.slug,
            Product.price,
            Product.stock_quantity,
            Product.visibility_status,
            Product.is_deleted,
        )
        .selectinload(Product.images)
        .load_only(
            ProductImage.id,
            ProductImage.product_id,
            ProductImage.thumb_url,
            ProductImage.card_url,
            ProductImage.is_cover,
            ProductImage.display_order,
        ),
    )


def _to_bundle_response(bundle: Bundle) -> BundleResponse:
    regular_total = Decimal("0.00")
    item_responses: list[BundleItemResponse] = []
    all_in_stock = True

    for item in bundle.items:
        p = item.product
        if p is None:
            all_in_stock = False
            continue
        unit_price = Decimal(p.price).quantize(Decimal("0.01"))
        regular_total += (unit_price * int(item.quantity)).quantize(Decimal("0.01"))

        if p.is_deleted or p.visibility_status not in PUBLISHED_PRODUCT_STATUSES or p.stock_quantity < item.quantity:
            all_in_stock = False

        sorted_imgs = sorted(
            p.images or [],
            key=lambda img: (not bool(img.is_cover), int(img.display_order), int(img.id)),
        )
        cover_url = sorted_imgs[0].card_url if sorted_imgs else None

        item_responses.append(
            BundleItemResponse(
                product_id=p.id,
                product_name=p.name,
                product_slug=p.slug,
                visibility_status=p.visibility_status,
                unit_price=unit_price,
                quantity=int(item.quantity),
                stock_quantity=int(p.stock_quantity),
                cover_image_url=cover_url,
            )
        )

    bundle_price = Decimal(bundle.bundle_price).quantize(Decimal("0.01"))
    savings_amount = max(Decimal("0.00"), (regular_total - bundle_price).quantize(Decimal("0.01")))
    savings_pct = (
        round(float((savings_amount / regular_total) * Decimal("100")), 1)
        if regular_total > Decimal("0.00")
        else 0.0
    )

    return BundleResponse(
        id=bundle.id,
        store_id=bundle.store_id,
        store_name=bundle.store.name if bundle.store else "",
        store_slug=bundle.store.slug if bundle.store else "",
        title=bundle.title,
        description=bundle.description,
        bundle_price=bundle_price,
        regular_total_price=regular_total,
        savings_amount=savings_amount,
        savings_percentage=savings_pct,
        is_active=bool(bundle.is_active),
        is_in_stock=all_in_stock and bool(item_responses),
        items=item_responses,
        created_at=bundle.created_at,
    )


def create_bundle_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: BundleCreateRequest,
) -> BundleResponse:
    """Esnafın 2–4 ürünü birleştirerek Arka Raf Fırsat Paketi oluşturmasını sağlar."""
    store = _get_merchant_store(db, current_user=current_user)
    product_ids = [item.product_id for item in payload.items]

    products = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            )
        )
        .where(Product.id.in_(product_ids), Product.is_deleted.is_(False))
    ).all()
    product_map = {p.id: p for p in products}

    regular_total = Decimal("0.00")
    for item in payload.items:
        p = product_map.get(item.product_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pakete eklenmek istenen ürün (ID: {item.product_id}) bulunamadı.",
            )
        if p.store_id != store.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Fırsat paketine yalnızca kendi mağazanıza ait ürünleri ekleyebilirsiniz.",
            )
        if p.visibility_status not in PUBLISHED_PRODUCT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{p.name}' ürünü taslak veya pasif durumda olduğu için pakete eklenemez.",
            )
        if int(p.stock_quantity) < int(item.quantity):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"'{p.name}' ürünü için yeterli stok yok "
                    f"(mevcut: {p.stock_quantity}, paket adedi: {item.quantity})."
                ),
            )
        regular_total += (Decimal(p.price) * int(item.quantity)).quantize(Decimal("0.01"))

    bundle_price = Decimal(payload.bundle_price).quantize(Decimal("0.01"))
    if bundle_price >= regular_total:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Fırsat paketi fiyatı ({bundle_price} TL), ürünlerin tekil toplamından "
                f"({regular_total} TL) mutlaka düşük olmalıdır."
            ),
        )

    bundle = Bundle(
        store_id=store.id,
        title=payload.title,
        description=payload.description,
        bundle_price=bundle_price,
        is_active=True,
    )
    bundle.items = [
        BundleItem(product_id=item.product_id, quantity=item.quantity)
        for item in payload.items
    ]
    db.add(bundle)
    db.commit()

    invalidate_store_cache(store.slug)
    loaded = db.scalars(
        select(Bundle)
        .options(*_bundle_query_options())
        .where(Bundle.id == bundle.id)
    ).first()
    assert loaded is not None
    return _to_bundle_response(loaded)


def list_public_store_bundles(
    db: Session,
    *,
    slug: str,
    pagination: PaginationParams,
) -> tuple[list[BundleResponse], PaginationMeta]:
    """Mağazanın aktif Arka Raf Fırsat Paketlerini önbellek ve sayfalama ile listeler."""
    cache_key = f"store:{slug}:bundles:p{pagination.page}:l{pagination.limit}"
    cached = storefront_cache.get(cache_key)
    if cached is not None:
        return cached

    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.slug, Store.is_published, Store.verification_status))
        .where(
            Store.slug == slug,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mağaza bulunamadı veya şu anda yayında değil.",
        )

    filters = [Bundle.store_id == store.id, Bundle.is_active.is_(True)]
    total_items = int(db.scalar(select(func.count(Bundle.id)).where(*filters)) or 0)

    bundles = db.scalars(
        select(Bundle)
        .options(*_bundle_query_options())
        .where(*filters)
        .order_by(Bundle.created_at.desc(), Bundle.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_to_bundle_response(b) for b in bundles]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    storefront_cache.set(cache_key, (items, meta))
    return items, meta


def list_merchant_bundles(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[BundleResponse], PaginationMeta]:
    """Esnafın kendi mağazasındaki fırsat paketlerini sayfalı listeler."""
    store = _get_merchant_store(db, current_user=current_user)
    filters = [Bundle.store_id == store.id]
    total_items = int(db.scalar(select(func.count(Bundle.id)).where(*filters)) or 0)

    bundles = db.scalars(
        select(Bundle)
        .options(*_bundle_query_options())
        .where(*filters)
        .order_by(Bundle.created_at.desc(), Bundle.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_to_bundle_response(b) for b in bundles]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def deactivate_merchant_bundle(
    db: Session,
    *,
    current_user: User,
    bundle_id: int,
) -> BundleResponse:
    """Esnafın kendi fırsat paketini pasifleştirir (IDOR korumalı)."""
    bundle = db.scalars(
        select(Bundle)
        .options(*_bundle_query_options(), joinedload(Bundle.store).load_only(Store.id, Store.owner_id, Store.name, Store.slug))
        .where(Bundle.id == bundle_id)
    ).first()

    if bundle is None or bundle.store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pasifleştirilmek istenen fırsat paketi bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=bundle.store.owner_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="fırsat paketi",
    )

    bundle.is_active = False
    db.commit()
    invalidate_store_cache(bundle.store.slug)
    return _to_bundle_response(bundle)
