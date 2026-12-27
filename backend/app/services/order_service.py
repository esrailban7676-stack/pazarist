"""Atomik sipariş oluşturma, Gel-Al kodu üretimi, durum makinesi ve stok iadesi servisleri."""

from __future__ import annotations

from decimal import Decimal
import secrets

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload, load_only, selectinload

from app.core.cache import invalidate_analytics_cache
from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Product
from app.models.commerce import Cart, CartItem, Order, OrderItem
from app.models.engagement import Review
from app.models.promotions import Coupon, CouponUsage
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.services.notification_service import (
    notify_low_stock,
    notify_new_order,
    notify_order_cancelled_by_customer,
    notify_order_status_updated,
)
from app.services.promotion_service import validate_and_calculate_coupon
from app.schemas.commerce import (
    DELIVERY_METHOD_LABELS,
    ORDER_STATUS_LABELS,
    PAYMENT_METHOD_LABELS,
    DeliveryMethod,
    OrderCreateRequest,
    OrderItemResponse,
    OrderResponse,
    OrderStatus,
    OrderStatusUpdateRequest,
    OrderTimelineStep,
    PickupCodeCard,
)
from app.schemas.common import PaginationMeta, PaginationParams

PUBLISHED_PRODUCT_STATUSES: tuple[str, ...] = ("vitrin", "arka_raf")

ORDER_STATUS_TRANSITIONS: dict[str, tuple[OrderStatus, ...]] = {
    "beklemede": ("onaylandi", "iptal"),
    "onaylandi": ("hazirlaniyor", "iptal"),
    "hazirlaniyor": ("teslime_hazir", "iptal"),
    "teslime_hazir": ("tamamlandi", "iptal"),
    "tamamlandi": (),
    "iptal": (),
}

TIMELINE_FLOW: tuple[OrderStatus, ...] = (
    "beklemede",
    "onaylandi",
    "hazirlaniyor",
    "teslime_hazir",
    "tamamlandi",
)


def _order_load_options():
    return (
        load_only(
            Order.id,
            Order.order_number,
            Order.user_id,
            Order.store_id,
            Order.delivery_method,
            Order.delivery_address,
            Order.pickup_time_slot,
            Order.pickup_code,
            Order.customer_note,
            Order.payment_method,
            Order.coupon_id,
            Order.coupon_code,
            Order.subtotal_amount,
            Order.discount_amount,
            Order.total_amount,
            Order.status,
            Order.created_at,
            Order.updated_at,
        ),
        selectinload(Order.items).load_only(
            OrderItem.id,
            OrderItem.order_id,
            OrderItem.product_id,
            OrderItem.product_name_snapshot,
            OrderItem.visibility_snapshot,
            OrderItem.unit_price_snapshot,
            OrderItem.quantity,
            OrderItem.line_total,
        ),
        joinedload(Order.store).load_only(
            Store.id,
            Store.name,
            Store.slug,
            Store.address,
            Store.neighborhood,
            Store.district,
            Store.city,
        ),
        joinedload(Order.user).load_only(
            User.id,
            User.full_name,
        ),
    )


def _build_timeline(current_status: str) -> list[OrderTimelineStep]:
    if current_status == "iptal":
        return [
            OrderTimelineStep(
                step="beklemede",
                label=ORDER_STATUS_LABELS["beklemede"],
                completed=True,
                is_current=False,
            ),
            OrderTimelineStep(
                step="iptal",
                label=ORDER_STATUS_LABELS["iptal"],
                completed=True,
                is_current=True,
            ),
        ]

    current_idx = TIMELINE_FLOW.index(current_status) if current_status in TIMELINE_FLOW else 0
    steps: list[OrderTimelineStep] = []
    for idx, step in enumerate(TIMELINE_FLOW):
        steps.append(
            OrderTimelineStep(
                step=step,
                label=ORDER_STATUS_LABELS[step],
                completed=idx <= current_idx,
                is_current=idx == current_idx,
            )
        )
    return steps


def _to_order_response(order: Order) -> OrderResponse:
    store = order.store
    customer = order.user
    delivery_method: DeliveryMethod = (
        "magazadan_teslim"
        if order.delivery_method == "magazadan_teslim"
        else "yerel_teslimat"
    )
    status_val: OrderStatus = (
        order.status
        if order.status in ORDER_STATUS_LABELS
        else "beklemede"
    )  # type: ignore[assignment]

    pickup_card: PickupCodeCard | None = None
    if delivery_method == "magazadan_teslim" and order.pickup_code:
        store_full_address = f"{store.address}, {store.neighborhood}, {store.district}/{store.city}"
        pickup_card = PickupCodeCard(
            pickup_code=order.pickup_code,
            pickup_time_slot=order.pickup_time_slot,
            store_name=store.name,
            store_address=store_full_address,
            instructions=(
                f"Mağazada teslim alırken '{order.pickup_code}' kodunu esnafa göstermen yeterlidir."
            ),
        )

    allowed_next = list(ORDER_STATUS_TRANSITIONS.get(status_val, ()))
    return OrderResponse(
        id=order.id,
        order_number=order.order_number,
        user_id=order.user_id,
        customer_name=customer.full_name if customer else "Müşteri",
        store_id=order.store_id,
        store_name=store.name if store else "",
        store_slug=store.slug if store else "",
        delivery_method=delivery_method,
        delivery_method_label=DELIVERY_METHOD_LABELS[delivery_method],
        delivery_address=order.delivery_address,
        pickup_time_slot=order.pickup_time_slot,
        pickup_code=order.pickup_code,
        pickup_card=pickup_card,
        customer_note=order.customer_note,
        payment_method=order.payment_method,
        payment_method_label=PAYMENT_METHOD_LABELS.get(order.payment_method or ""),
        coupon_code=order.coupon_code,
        subtotal_amount=(
            Decimal(order.subtotal_amount)
            if order.subtotal_amount is not None
            else Decimal(order.total_amount)
        ),
        discount_amount=Decimal(order.discount_amount or 0),
        total_amount=Decimal(order.total_amount),
        status=status_val,
        status_label=ORDER_STATUS_LABELS[status_val],
        can_customer_cancel=(status_val == "beklemede"),
        allowed_next_statuses=allowed_next,
        timeline=_build_timeline(status_val),
        items=[OrderItemResponse.model_validate(item) for item in order.items],
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def _generate_unique_order_number(db: Session) -> str:
    date_part = utc_now().strftime("%Y%m%d")
    for _ in range(10):
        suffix = f"{secrets.randbelow(900000) + 100000}"
        candidate = f"PZR-{date_part}-{suffix}"
        exists = db.scalar(
            select(Order.id).where(Order.order_number == candidate)
        )
        if exists is None:
            return candidate
    return f"PZR-{date_part}-{secrets.token_hex(3).upper()}"


def _generate_unique_pickup_code(db: Session, *, store_id: int) -> str:
    for _ in range(15):
        digits = f"{secrets.randbelow(9000) + 1000}"
        candidate = f"PZR-{digits}"
        exists = db.scalar(
            select(Order.id).where(
                Order.store_id == store_id,
                Order.pickup_code == candidate,
                Order.status.notin_(("tamamlandi", "iptal")),
            )
        )
        if exists is None:
            return candidate
    return f"PZR-{secrets.token_hex(2).upper()}"


def _restore_order_stock(db: Session, *, order: Order) -> None:
    """İptal edilen siparişin ürün stoklarını satır kilidiyle atomik olarak geri yükler."""
    if not order.items:
        return
    product_ids = sorted({item.product_id for item in order.items})
    products = db.scalars(
        select(Product)
        .options(load_only(Product.id, Product.stock_quantity))
        .where(Product.id.in_(product_ids))
        .order_by(Product.id.asc())
        .with_for_update()
    ).all()
    product_map = {p.id: p for p in products}
    for item in order.items:
        product = product_map.get(item.product_id)
        if product is not None:
            product.stock_quantity += item.quantity


def create_order_from_cart(
    db: Session,
    *,
    current_user: User,
    payload: OrderCreateRequest,
) -> OrderResponse:
    """Sepetteki ürünleri tek bir ACID transaction ve satır kilidiyle siparişe dönüştürür."""
    try:
        cart = db.scalars(
            select(Cart)
            .options(load_only(Cart.id, Cart.user_id))
            .where(Cart.user_id == current_user.id)
        ).first()
        if cart is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Sipariş oluşturmak için sepetinde en az bir ürün bulunmalıdır.",
            )

        cart_rows = db.execute(
            select(CartItem, Product.store_id)
            .join(Product, Product.id == CartItem.product_id)
            .options(
                load_only(CartItem.id, CartItem.cart_id, CartItem.product_id, CartItem.quantity)
            )
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.id.asc())
        ).all()

        if not cart_rows:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Sepetin boş. Sipariş vermek için önce sepete ürün ekle.",
            )

        distinct_store_ids = sorted({row[1] for row in cart_rows})
        if payload.store_id is not None:
            if payload.store_id not in distinct_store_ids:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Seçilen mağazaya ait ürün sepetinde bulunamadı.",
                )
            target_store_id = payload.store_id
        else:
            if len(distinct_store_ids) > 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        "Sepetinde birden fazla mağazaya ait ürün bulunuyor. "
                        "Sipariş vermek istediğin mağazayı (`store_id`) seç."
                    ),
                )
            target_store_id = distinct_store_ids[0]

        target_cart_items = [row[0] for row in cart_rows if row[1] == target_store_id]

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
                    Store.offers_pickup,
                    Store.offers_local_delivery,
                )
            )
            .where(Store.id == target_store_id)
        ).first()

        if store is None or not store.is_published or store.verification_status != "onaylandi":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Sipariş verilmek istenen mağaza şu anda aktif değil.",
            )

        if payload.delivery_method == "magazadan_teslim" and not store.offers_pickup:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{store.name}' mağazası Mağazadan Teslim Alma (Gel-Al) seçeneği sunmuyor.",
            )
        if payload.delivery_method == "yerel_teslimat" and not store.offers_local_delivery:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{store.name}' mağazası Yerel Teslimat seçeneği sunmuyor.",
            )

        product_ids = sorted({item.product_id for item in target_cart_items})
        locked_products = db.scalars(
            select(Product)
            .options(
                load_only(
                    Product.id,
                    Product.store_id,
                    Product.name,
                    Product.price,
                    Product.stock_quantity,
                    Product.low_stock_threshold,
                    Product.visibility_status,
                    Product.is_deleted,
                )
            )
            .where(Product.id.in_(product_ids))
            .order_by(Product.id.asc())
            .with_for_update()
        ).all()
        product_map = {p.id: p for p in locked_products}

        order_items_to_create: list[OrderItem] = []
        low_stock_alerts: list[tuple[int, str, int, int]] = []
        total_amount = Decimal("0.00")

        for cart_item in target_cart_items:
            product = product_map.get(cart_item.product_id)
            if (
                product is None
                or product.is_deleted
                or product.visibility_status not in PUBLISHED_PRODUCT_STATUSES
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Sepetindeki bir ürün artık satışta değil. Sepetini güncelle.",
                )

            if product.stock_quantity < cart_item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"'{product.name}' ürünü için stok yetersiz "
                        f"(mevcut: {product.stock_quantity} adet, istenen: {cart_item.quantity} adet). "
                        "Siparişin oluşturulmadı."
                    ),
                )

            # Koşullu atomik stok düşümü (eşzamanlı siparişlerde negatif stoku önler)
            decrement_stmt = (
                update(Product)
                .where(
                    Product.id == product.id,
                    Product.stock_quantity >= cart_item.quantity,
                )
                .values(stock_quantity=Product.stock_quantity - cart_item.quantity)
            )
            decrement_result = db.execute(decrement_stmt)
            if decrement_result.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"'{product.name}' ürünü için stok yetersiz. "
                        "Siparişin oluşturulmadı."
                    ),
                )
            db.refresh(product, attribute_names=["stock_quantity"])
            previous_stock = int(product.stock_quantity) + cart_item.quantity
            if (
                previous_stock > int(product.low_stock_threshold)
                and int(product.stock_quantity) <= int(product.low_stock_threshold)
            ):
                low_stock_alerts.append(
                    (
                        product.id,
                        product.name,
                        int(product.stock_quantity),
                        int(product.low_stock_threshold),
                    )
                )
            unit_price = Decimal(product.price).quantize(Decimal("0.01"))
            line_total = (unit_price * cart_item.quantity).quantize(Decimal("0.01"))
            total_amount += line_total

            order_items_to_create.append(
                OrderItem(
                    product_id=product.id,
                    product_name_snapshot=product.name,
                    visibility_snapshot=product.visibility_status,
                    unit_price_snapshot=unit_price,
                    quantity=cart_item.quantity,
                    line_total=line_total,
                )
            )

        subtotal_amount = total_amount.quantize(Decimal("0.01"))
        applied_coupon_id: int | None = None
        applied_coupon_code: str | None = None
        discount_amount = Decimal("0.00")

        if payload.coupon_code:
            coupon, discount_amount = validate_and_calculate_coupon(
                db,
                user_id=current_user.id,
                store_id=store.id,
                coupon_code=payload.coupon_code,
                subtotal_amount=subtotal_amount,
                lock_for_update=True,
            )
            coupon_update = db.execute(
                update(Coupon)
                .where(
                    Coupon.id == coupon.id,
                    or_(
                        Coupon.usage_limit.is_(None),
                        Coupon.used_count < Coupon.usage_limit,
                    ),
                )
                .values(used_count=Coupon.used_count + 1)
            )
            if coupon_update.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bu kuponun toplam kullanım limiti dolmuştur.",
                )
            applied_coupon_id = coupon.id
            applied_coupon_code = coupon.code

        final_total = max(Decimal("0.00"), subtotal_amount - discount_amount).quantize(
            Decimal("0.01")
        )

        pickup_code = (
            _generate_unique_pickup_code(db, store_id=store.id)
            if payload.delivery_method == "magazadan_teslim"
            else None
        )
        order_number = _generate_unique_order_number(db)

        order = Order(
            order_number=order_number,
            user_id=current_user.id,
            store_id=store.id,
            delivery_method=payload.delivery_method,
            delivery_address=payload.delivery_address,
            pickup_time_slot=payload.pickup_time_slot,
            pickup_code=pickup_code,
            customer_note=payload.customer_note,
            payment_method=payload.payment_method,
            coupon_id=applied_coupon_id,
            coupon_code=applied_coupon_code,
            subtotal_amount=subtotal_amount,
            discount_amount=discount_amount,
            total_amount=final_total,
            status="beklemede",
        )
        order.items = order_items_to_create
        db.add(order)
        db.flush()

        if applied_coupon_id is not None:
            db.add(
                CouponUsage(
                    coupon_id=applied_coupon_id,
                    user_id=current_user.id,
                    order_id=order.id,
                    discount_amount=discount_amount,
                )
            )

        # Sepetten sipariş verilen kalemleri temizle
        for cart_item in target_cart_items:
            db.delete(cart_item)

        # Varsa ilgili 72 Saat Bekleme Listesi kayıtlarını 'satin_alindi' olarak güncelle
        db.execute(
            update(WaitlistItem)
            .where(
                WaitlistItem.user_id == current_user.id,
                WaitlistItem.product_id.in_(product_ids),
                WaitlistItem.status.in_(("beklemede", "sure_doldu")),
            )
            .values(status="satin_alindi", decided_at=utc_now())
        )

        # Esnafa yeni sipariş bildirimi ve varsa kritik stok uyarısı gönder
        delivery_text = (
            f"Gel-Al (Kod: {pickup_code})"
            if pickup_code
            else "Yerel Teslimat"
        )
        notify_new_order(
            db,
            merchant_user_id=store.owner_id,
            order_id=order.id,
            order_number=order.order_number,
            delivery_text=delivery_text,
            total_amount=order.total_amount,
        )
        for prod_id, prod_name, rem_stock, threshold in low_stock_alerts:
            notify_low_stock(
                db,
                merchant_user_id=store.owner_id,
                product_id=prod_id,
                product_name=prod_name,
                stock_quantity=rem_stock,
                low_stock_threshold=threshold,
            )

        db.commit()
        invalidate_analytics_cache(store.id)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    created_order = db.scalars(
        select(Order)
        .options(*_order_load_options())
        .where(Order.id == order.id)
    ).first()
    assert created_order is not None
    return _to_order_response(created_order)


def list_customer_orders(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    status_filter: OrderStatus | None = None,
) -> tuple[list[OrderResponse], PaginationMeta]:
    """Oturumdaki müşterinin siparişlerini zorunlu sayfalama ile listeler."""
    filters = [Order.user_id == current_user.id]
    if status_filter is not None:
        filters.append(Order.status == status_filter)

    total_items = int(
        db.scalar(select(func.count(Order.id)).where(*filters)) or 0
    )

    orders = db.scalars(
        select(Order)
        .options(*_order_load_options())
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    reviewed = set(
        db.scalars(select(Review.order_id).where(Review.order_id.in_([order.id for order in orders])))
    )
    items = [
        _to_order_response(order).model_copy(update={"has_review": order.id in reviewed})
        for order in orders
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def get_customer_order_detail(
    db: Session,
    *,
    current_user: User,
    order_id: int,
) -> OrderResponse:
    """Müşterinin kendi sipariş detayını IDOR korumasıyla döndürür."""
    order = db.scalars(
        select(Order)
        .options(*_order_load_options())
        .where(Order.id == order_id)
    ).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aradığın sipariş kaydı bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=order.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="sipariş",
    )
    return _to_order_response(order)


def cancel_customer_order(
    db: Session,
    *,
    current_user: User,
    order_id: int,
) -> OrderResponse:
    """Müşterinin 'beklemede' aşamasındaki siparişini iptal eder ve stokları geri iade eder."""
    try:
        order = db.scalars(
            select(Order)
            .options(*_order_load_options())
            .where(Order.id == order_id)
        ).first()
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="İptal edilmek istenen sipariş kaydı bulunamadı.",
            )

        verify_ownership(
            resource_owner_id=order.user_id,
            current_user=current_user,
            allow_admin=False,
            resource_label="sipariş",
        )

        if order.status != "beklemede":
            current_label = ORDER_STATUS_LABELS.get(order.status, order.status)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Siparişin '{current_label}' aşamasında olduğu için iptal edilemez. "
                    "Yalnızca onay bekleyen siparişler müşteri tarafından iptal edilebilir."
                ),
            )

        _restore_order_stock(db, order=order)
        order.status = "iptal"

        notify_order_cancelled_by_customer(
            db,
            merchant_user_id=order.store.owner_id,
            order_id=order.id,
            order_number=order.order_number,
        )
        db.commit()
        invalidate_analytics_cache(order.store_id)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    return _to_order_response(order)


def _get_owned_store_id(db: Session, *, current_user: User) -> int:
    store_id = db.scalar(
        select(Store.id).where(Store.owner_id == current_user.id)
    )
    if store_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Henüz bir mağaza profilin bulunmuyor.",
        )
    return int(store_id)


def list_merchant_orders(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    status_filter: OrderStatus | None = None,
) -> tuple[list[OrderResponse], PaginationMeta]:
    """Esnafın kendi mağazasına gelen siparişleri duruma göre filtreli ve sayfalı listeler."""
    store_id = _get_owned_store_id(db, current_user=current_user)
    filters = [Order.store_id == store_id]
    if status_filter is not None:
        filters.append(Order.status == status_filter)

    total_items = int(
        db.scalar(select(func.count(Order.id)).where(*filters)) or 0
    )

    orders = db.scalars(
        select(Order)
        .options(*_order_load_options())
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_to_order_response(order) for order in orders]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def update_merchant_order_status(
    db: Session,
    *,
    current_user: User,
    order_id: int,
    payload: OrderStatusUpdateRequest,
) -> OrderResponse:
    """Esnafın kendi mağazasındaki siparişin durumunu geçerli matrise göre günceller."""
    try:
        store_id = _get_owned_store_id(db, current_user=current_user)
        order = db.scalars(
            select(Order)
            .options(*_order_load_options())
            .where(Order.id == order_id)
        ).first()
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Durumu güncellenmek istenen sipariş kaydı bulunamadı.",
            )

        if order.store_id != store_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Başka bir mağazaya ait siparişi yönetme yetkin bulunmuyor.",
            )

        allowed = ORDER_STATUS_TRANSITIONS.get(order.status, ())
        if payload.status not in allowed:
            current_label = ORDER_STATUS_LABELS.get(order.status, order.status)
            target_label = ORDER_STATUS_LABELS.get(payload.status, payload.status)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"'{current_label}' durumundaki bir sipariş doğrudan '{target_label}' "
                    "durumuna geçirilemez."
                ),
            )

        if payload.status == "iptal":
            _restore_order_stock(db, order=order)

        order.status = payload.status
        target_label = ORDER_STATUS_LABELS.get(payload.status, payload.status)
        notify_order_status_updated(
            db,
            customer_user_id=order.user_id,
            order_id=order.id,
            order_number=order.order_number,
            status_label=target_label,
        )
        db.commit()
        invalidate_analytics_cache(order.store_id)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    return _to_order_response(order)
