"""Sepet yönetimi iş mantığı (mağaza bazlı gruplama, stok/yayın kontrolü ve 72 saat uyarısı)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Product, ProductImage
from app.models.commerce import Cart, CartItem
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.schemas.commerce import (
    CartCoolingOffNotice,
    CartItemAddRequest,
    CartItemResponse,
    CartItemUpdateRequest,
    CartResponse,
    CartStoreGroupResponse,
)
from app.services.budget_service import evaluate_cart_budget_warning

PUBLISHED_PRODUCT_STATUSES: tuple[str, ...] = ("vitrin", "arka_raf")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_or_create_cart(db: Session, *, user_id: int) -> Cart:
    cart = db.scalars(
        select(Cart)
        .options(load_only(Cart.id, Cart.user_id))
        .where(Cart.user_id == user_id)
    ).first()
    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()
    return cart


def _validate_product_for_cart(
    db: Session,
    *,
    product_id: int,
) -> tuple[Product, Store]:
    row = db.execute(
        select(Product, Store)
        .join(Store, Store.id == Product.store_id)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            ),
            load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.is_published,
                Store.verification_status,
            ),
        )
        .where(Product.id == product_id)
    ).first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sepete eklenmek istenen ürün bulunamadı.",
        )

    product, store = row[0], row[1]

    if product.is_deleted or product.visibility_status not in PUBLISHED_PRODUCT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"'{product.name}' ürünü şu anda yayında olmadığı için sepete eklenemez."
            ),
        )

    if not store.is_published or store.verification_status != "onaylandi":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"'{store.name}' mağazası şu anda aktif olmadığı için sepete ürün eklenemez."
            ),
        )

    if product.stock_quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{product.name}' ürünü şu anda tükenmiş durumda.",
        )

    return product, store


def _fetch_cover_images_map(db: Session, product_ids: list[int]) -> dict[int, str]:
    if not product_ids:
        return {}
    rows = db.execute(
        select(
            ProductImage.product_id,
            ProductImage.thumb_url,
            ProductImage.card_url,
            ProductImage.is_cover,
            ProductImage.display_order,
        )
        .where(ProductImage.product_id.in_(product_ids))
        .order_by(
            ProductImage.product_id.asc(),
            ProductImage.is_cover.desc(),
            ProductImage.display_order.asc(),
            ProductImage.id.asc(),
        )
    ).all()
    cover_map: dict[int, str] = {}
    for product_id, thumb_url, card_url, _is_cover, _order in rows:
        if product_id not in cover_map:
            cover_map[product_id] = card_url or thumb_url
    return cover_map


def _fetch_active_waitlist_map(
    db: Session,
    *,
    user_id: int,
    product_ids: list[int],
) -> dict[int, WaitlistItem]:
    if not product_ids:
        return {}
    now = utc_now()
    rows = db.scalars(
        select(WaitlistItem)
        .options(
            load_only(
                WaitlistItem.id,
                WaitlistItem.user_id,
                WaitlistItem.product_id,
                WaitlistItem.status,
                WaitlistItem.unlock_at,
            )
        )
        .where(
            WaitlistItem.user_id == user_id,
            WaitlistItem.product_id.in_(product_ids),
            WaitlistItem.status == "beklemede",
        )
        .order_by(WaitlistItem.unlock_at.desc(), WaitlistItem.id.desc())
    ).all()

    waitlist_map: dict[int, WaitlistItem] = {}
    for item in rows:
        if item.product_id not in waitlist_map and _ensure_utc(item.unlock_at) > now:
            waitlist_map[item.product_id] = item
    return waitlist_map


def _build_cooling_off_notice(
    *,
    waitlist_item: WaitlistItem,
    product_name: str,
) -> CartCoolingOffNotice:
    now = utc_now()
    unlock_at = _ensure_utc(waitlist_item.unlock_at)
    remaining_seconds = max(0, int((unlock_at - now).total_seconds()))
    remaining_hours = round(remaining_seconds / 3600.0, 1)
    return CartCoolingOffNotice(
        active=True,
        waitlist_item_id=waitlist_item.id,
        product_id=waitlist_item.product_id,
        product_name=product_name,
        unlock_at=unlock_at,
        remaining_hours=remaining_hours,
        message=(
            f"'{product_name}' ürünü 72 Saat Bekleme Listenizde yer alıyor "
            f"(yaklaşık {remaining_hours} saat kaldı). İsterseniz dürtüsel harcamayı "
            "önlemek için bekleme sürenizin dolmasını bekleyebilirsiniz."
        ),
    )


def get_cart(
    db: Session,
    *,
    current_user: User,
    highlighted_product_id: int | None = None,
) -> CartResponse:
    """Kullanıcının sepetini mağaza bazında gruplu, güncel fiyat/stok kontrolüyle döndürür."""
    cart = db.scalars(
        select(Cart)
        .options(load_only(Cart.id, Cart.user_id))
        .where(Cart.user_id == current_user.id)
    ).first()

    if cart is None:
        return CartResponse()

    rows = db.execute(
        select(
            CartItem.id,
            CartItem.product_id,
            CartItem.quantity,
            Product.name,
            Product.slug,
            Product.visibility_status,
            Product.price,
            Product.stock_quantity,
            Product.is_deleted,
            Store.id,
            Store.name,
            Store.slug,
            Store.city,
            Store.district,
            Store.offers_pickup,
            Store.offers_local_delivery,
            Store.is_published,
            Store.verification_status,
        )
        .join(Product, Product.id == CartItem.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(CartItem.cart_id == cart.id)
        .order_by(Store.name.asc(), CartItem.created_at.asc(), CartItem.id.asc())
    ).all()

    if not rows:
        return CartResponse(cart_id=cart.id)

    product_ids = [row[1] for row in rows]
    cover_map = _fetch_cover_images_map(db, product_ids)
    waitlist_map = _fetch_active_waitlist_map(
        db, user_id=current_user.id, product_ids=product_ids
    )

    store_groups: dict[int, CartStoreGroupResponse] = {}
    cooling_notices: list[CartCoolingOffNotice] = []
    highlighted_notice: CartCoolingOffNotice | None = None
    total_items = 0
    grand_total = Decimal("0.00")
    has_unavailable_items = False

    for row in rows:
        (
            item_id,
            product_id,
            quantity,
            product_name,
            product_slug,
            visibility_status,
            unit_price,
            stock_quantity,
            is_deleted,
            store_id,
            store_name,
            store_slug,
            store_city,
            store_district,
            offers_pickup,
            offers_local_delivery,
            store_is_published,
            store_verification_status,
        ) = row

        availability_message: str | None = None
        is_available = True
        if not store_is_published or store_verification_status != "onaylandi":
            is_available = False
            availability_message = "Bu mağaza şu anda aktif değil."
        elif is_deleted or visibility_status not in PUBLISHED_PRODUCT_STATUSES:
            is_available = False
            availability_message = "Bu ürün şu anda yayında değil."
        elif stock_quantity <= 0:
            is_available = False
            availability_message = "Bu ürün şu anda tükenmiş durumda."
        elif quantity > stock_quantity:
            is_available = False
            availability_message = (
                f"Stok yetersiz: mevcut stok {stock_quantity} adet, sepetinizde {quantity} adet var."
            )

        if not is_available:
            has_unavailable_items = True

        price_dec = Decimal(unit_price)
        line_total = (price_dec * quantity).quantize(Decimal("0.01"))
        total_items += quantity
        grand_total += line_total

        notice: CartCoolingOffNotice | None = None
        if product_id in waitlist_map:
            notice = _build_cooling_off_notice(
                waitlist_item=waitlist_map[product_id],
                product_name=product_name,
            )
            cooling_notices.append(notice)
            if highlighted_product_id == product_id:
                highlighted_notice = notice

        item_resp = CartItemResponse(
            id=item_id,
            product_id=product_id,
            product_name=product_name,
            product_slug=product_slug,
            visibility_status=visibility_status,
            unit_price=price_dec,
            quantity=quantity,
            line_total=line_total,
            stock_quantity=int(stock_quantity),
            is_available=is_available,
            availability_message=availability_message,
            cover_image_url=cover_map.get(product_id),
            cooling_off_notice=notice,
        )

        if store_id not in store_groups:
            store_groups[store_id] = CartStoreGroupResponse(
                store_id=store_id,
                store_name=store_name,
                store_slug=store_slug,
                store_city=store_city,
                store_district=store_district,
                offers_pickup=bool(offers_pickup),
                offers_local_delivery=bool(offers_local_delivery),
                item_count=0,
                subtotal=Decimal("0.00"),
                items=[],
            )
        group = store_groups[store_id]
        group.items.append(item_resp)
        group.item_count += quantity
        group.subtotal = (group.subtotal + line_total).quantize(Decimal("0.01"))

    if highlighted_notice is None and cooling_notices:
        highlighted_notice = cooling_notices[0]

    grand_total_dec = grand_total.quantize(Decimal("0.01"))
    budget_warning = evaluate_cart_budget_warning(
        db,
        user_id=current_user.id,
        cart_total=grand_total_dec,
    )

    return CartResponse(
        cart_id=cart.id,
        total_items=total_items,
        unique_product_count=len(rows),
        store_count=len(store_groups),
        grand_total=grand_total_dec,
        has_unavailable_items=has_unavailable_items,
        has_cooling_off_notice=bool(cooling_notices),
        cooling_off_notice=highlighted_notice,
        cooling_off_notices=cooling_notices,
        budget_warning=budget_warning,
        stores=list(store_groups.values()),
    )


def add_cart_item(
    db: Session,
    *,
    current_user: User,
    payload: CartItemAddRequest,
) -> CartResponse:
    """Sepete ürün ekler veya mevcut kalemin miktarını stok sınırları içinde artırır."""
    product, _store = _validate_product_for_cart(db, product_id=payload.product_id)
    cart = _get_or_create_cart(db, user_id=current_user.id)

    existing = db.scalars(
        select(CartItem)
        .options(load_only(CartItem.id, CartItem.cart_id, CartItem.product_id, CartItem.quantity))
        .where(
            CartItem.cart_id == cart.id,
            CartItem.product_id == product.id,
        )
    ).first()

    target_quantity = (existing.quantity + payload.quantity) if existing else payload.quantity
    if target_quantity > product.stock_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"'{product.name}' ürünü için mevcut stok ({product.stock_quantity} adet) yetersiz. "
                f"İstenen toplam miktar: {target_quantity} adet."
            ),
        )

    if existing is not None:
        existing.quantity = target_quantity
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=payload.quantity,
            )
        )

    db.commit()
    return get_cart(db, current_user=current_user, highlighted_product_id=product.id)


def _get_owned_cart_item_or_error(
    db: Session,
    *,
    item_id: int,
    current_user: User,
) -> CartItem:
    row = db.execute(
        select(CartItem, Cart.user_id)
        .join(Cart, Cart.id == CartItem.cart_id)
        .options(
            load_only(CartItem.id, CartItem.cart_id, CartItem.product_id, CartItem.quantity)
        )
        .where(CartItem.id == item_id)
    ).first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Güncellenmek veya silinmek istenen sepet kalemi bulunamadı.",
        )

    cart_item, owner_user_id = row[0], row[1]
    verify_ownership(
        resource_owner_id=owner_user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="sepet kalemi",
    )
    return cart_item


def update_cart_item(
    db: Session,
    *,
    current_user: User,
    item_id: int,
    payload: CartItemUpdateRequest,
) -> CartResponse:
    """Sepetteki bir ürünün miktarını stok ve yayın kontrolleriyle günceller."""
    cart_item = _get_owned_cart_item_or_error(db, item_id=item_id, current_user=current_user)
    product, _store = _validate_product_for_cart(db, product_id=cart_item.product_id)

    if payload.quantity > product.stock_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"'{product.name}' ürünü için mevcut stok ({product.stock_quantity} adet) yetersiz. "
                f"En fazla {product.stock_quantity} adet seçebilirsiniz."
            ),
        )

    cart_item.quantity = payload.quantity
    db.commit()
    return get_cart(db, current_user=current_user, highlighted_product_id=product.id)


def delete_cart_item(
    db: Session,
    *,
    current_user: User,
    item_id: int,
) -> CartResponse:
    """Sepetten ilgili kalemi kaldırır."""
    cart_item = _get_owned_cart_item_or_error(db, item_id=item_id, current_user=current_user)
    db.delete(cart_item)
    db.commit()
    return get_cart(db, current_user=current_user)
