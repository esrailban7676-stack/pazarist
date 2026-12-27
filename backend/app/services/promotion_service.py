"""Faz 12 — Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri servisi."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only, selectinload

from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Product, ProductImage, ProductPriceHistory
from app.models.commerce import Cart, CartItem
from app.models.promotions import Bundle, BundleItem, Coupon, CouponUsage, PriceHistory
from app.models.store import Store
from app.models.user import User
from app.services.pricing_stock_service import (
    compute_price_freshness,
    compute_price_trend_from_history,
)
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.promotions import (
    BundleCreateRequest,
    BundleItemResponse,
    BundleResponse,
    CartApplyCouponRequest,
    CartApplyCouponResponse,
    CouponCreateRequest,
    CouponResponse,
    PriceHistoryPointResponse,
    ProductPriceHistoryResponse,
)
from app.utils.money import format_tl

PUBLISHED_PRODUCT_STATUSES: tuple[str, ...] = ("vitrin", "arka_raf")


def _ensure_utc(dt: datetime) -> datetime:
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
                Store.verification_status,
                Store.is_published,
            )
        )
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kampanya veya fırsat paketi yönetmek için önce mağaza profilini oluşturmalısın.",
        )
    return store


# ---------------------------------------------------------------------------
# 1. Şeffaf Fiyat Geçmişi & Sahte İndirim Koruması
# ---------------------------------------------------------------------------


def record_price_change(
    db: Session,
    *,
    product_id: int,
    new_price: Decimal,
    previous_price: Decimal | None = None,
) -> PriceHistory:
    """Ürün fiyatı oluşturulduğunda veya değiştiğinde fiyat geçmişine kayıt ekler."""
    entry = PriceHistory(
        product_id=product_id,
        price=Decimal(new_price).quantize(Decimal("0.01")),
        previous_price=(
            Decimal(previous_price).quantize(Decimal("0.01"))
            if previous_price is not None
            else None
        ),
        changed_at=utc_now(),
    )
    db.add(entry)
    return entry


def _evaluate_price_history(
    *,
    current_price: Decimal,
    rows: list[PriceHistory],
) -> dict[str, object]:
    """Son 30 günlük fiyat kayıtlarından indirim rozeti ve sahte indirim denetimini hesaplar."""
    curr = Decimal(current_price).quantize(Decimal("0.01"))
    if not rows:
        return {
            "lowest_30d_price": curr,
            "highest_30d_price": curr,
            "reference_lowest_30d_price": None,
            "previous_price": None,
            "is_discounted": False,
            "discount_badge": None,
            "discount_percent": 0,
            "fake_discount_detected": False,
            "transparency_note": "Bu ürün için son 30 günde fiyat değişikliği kaydedilmedi.",
        }

    all_prices = [Decimal(r.price).quantize(Decimal("0.01")) for r in rows] + [curr]
    lowest_30d = min(all_prices)
    highest_30d = max(all_prices)

    # Son kayıt güncel fiyata eşitse önceki kayıtları referans al; aksi halde tüm geçmişi al
    last_row = rows[-1]
    last_row_price = Decimal(last_row.price).quantize(Decimal("0.01"))
    prior_rows = rows[:-1] if last_row_price == curr else rows
    previous_price = (
        Decimal(last_row.previous_price).quantize(Decimal("0.01"))
        if last_row_price == curr and last_row.previous_price is not None
        else (last_row_price if last_row_price != curr else None)
    )

    if not prior_rows:
        return {
            "lowest_30d_price": lowest_30d,
            "highest_30d_price": highest_30d,
            "reference_lowest_30d_price": None,
            "previous_price": previous_price,
            "is_discounted": False,
            "discount_badge": None,
            "discount_percent": 0,
            "fake_discount_detected": False,
            "transparency_note": "Son 30 günde yalnızca tek fiyat kaydı bulunuyor.",
        }

    reference_lowest = min(Decimal(r.price).quantize(Decimal("0.01")) for r in prior_rows)
    is_discounted = curr < reference_lowest

    if is_discounted:
        pct = int(
            (((reference_lowest - curr) / reference_lowest) * Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        return {
            "lowest_30d_price": lowest_30d,
            "highest_30d_price": highest_30d,
            "reference_lowest_30d_price": reference_lowest,
            "previous_price": previous_price,
            "is_discounted": True,
            "discount_badge": "İndirimde",
            "discount_percent": max(1, min(100, pct)),
            "fake_discount_detected": False,
            "transparency_note": (
                f"Gerçek indirim doğrulandı: Güncel fiyat ({format_tl(curr)}), "
                f"son 30 günün önceki en düşük fiyatından ({format_tl(reference_lowest)}) daha düşük."
            ),
        }

    # Önceki fiyata göre düşüş var gibi görünse de son 30 günün en düşük fiyatının altına inmemişse sahte indirim
    fake_discount = previous_price is not None and curr < previous_price and curr >= reference_lowest
    note = (
        f"Sahte indirim koruması: Güncel fiyat ({format_tl(curr)}), son 30 günün en düşük fiyatı olan "
        f"{format_tl(reference_lowest)}'nin altında olmadığı için 'İndirimde' rozeti verilmedi."
        if fake_discount
        else f"Son 30 günün en düşük fiyatı {format_tl(lowest_30d)} olarak kaydedildi."
    )
    return {
        "lowest_30d_price": lowest_30d,
        "highest_30d_price": highest_30d,
        "reference_lowest_30d_price": reference_lowest,
        "previous_price": previous_price,
        "is_discounted": False,
        "discount_badge": None,
        "discount_percent": 0,
        "fake_discount_detected": fake_discount,
        "transparency_note": note,
    }


def fetch_discount_summary_map(
    db: Session,
    *,
    products: list[Product],
) -> dict[int, dict[str, object]]:
    """Ürün listesi için N+1 oluşturmadan toplu son 30 gün indirim doğrulaması yapar."""
    if not products:
        return {}
    product_ids = [p.id for p in products]
    cutoff = utc_now() - timedelta(days=30)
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
        .where(PriceHistory.product_id.in_(product_ids), PriceHistory.changed_at >= cutoff)
        .order_by(PriceHistory.product_id.asc(), PriceHistory.changed_at.asc(), PriceHistory.id.asc())
    ).all()

    grouped: dict[int, list[PriceHistory]] = {pid: [] for pid in product_ids}
    for row in rows:
        grouped.setdefault(row.product_id, []).append(row)

    result: dict[int, dict[str, object]] = {}
    for p in products:
        result[p.id] = _evaluate_price_history(
            current_price=Decimal(p.price),
            rows=grouped.get(p.id, []),
        )
    return result


def get_product_price_history(
    db: Session,
    *,
    product_id: int,
    days: int = 30,
) -> ProductPriceHistoryResponse:
    """Herkese açık ürünün son N günlük şeffaf fiyat geçmişini döndürür."""
    row = db.execute(
        select(Product, Store)
        .join(Store, Store.id == Product.store_id)
        .options(
            load_only(
                Product.id,
                Product.name,
                Product.price,
                Product.price_updated_at,
                Product.created_at,
                Product.visibility_status,
                Product.is_deleted,
            ),
            load_only(Store.id, Store.is_published, Store.verification_status),
        )
        .where(Product.id == product_id, Product.is_deleted.is_(False))
    ).first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fiyat geçmişi istenen ürün bulunamadı.",
        )

    product, store = row[0], row[1]
    if (
        product.visibility_status not in PUBLISHED_PRODUCT_STATUSES
        or not store.is_published
        or store.verification_status != "onaylandi"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu ürün şu anda herkese açık vitrinde yer almıyor.",
        )

    cutoff = utc_now() - timedelta(days=days)
    history_rows = db.scalars(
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
        .where(PriceHistory.product_id == product.id, PriceHistory.changed_at >= cutoff)
        .order_by(PriceHistory.changed_at.asc(), PriceHistory.id.asc())
    ).all()

    pph_rows = list(
        db.scalars(
            select(ProductPriceHistory)
            .options(
                load_only(
                    ProductPriceHistory.id,
                    ProductPriceHistory.product_id,
                    ProductPriceHistory.old_price,
                    ProductPriceHistory.new_price,
                    ProductPriceHistory.changed_at,
                )
            )
            .where(ProductPriceHistory.product_id == product.id, ProductPriceHistory.changed_at >= cutoff)
            .order_by(ProductPriceHistory.changed_at.asc(), ProductPriceHistory.id.asc())
        ).all()
    )

    summary = _evaluate_price_history(
        current_price=Decimal(product.price),
        rows=list(history_rows),
    )
    freshness = compute_price_freshness(product.price_updated_at)
    trend = compute_price_trend_from_history(
        pph_rows,
        current_price=Decimal(product.price),
        product_created_at=product.created_at,
        days=days,
    )

    return ProductPriceHistoryResponse(
        product_id=product.id,
        product_name=product.name,
        current_price=Decimal(product.price).quantize(Decimal("0.01")),
        lowest_30d_price=summary["lowest_30d_price"],  # type: ignore[arg-type]
        highest_30d_price=summary["highest_30d_price"],  # type: ignore[arg-type]
        reference_lowest_30d_price=summary["reference_lowest_30d_price"],  # type: ignore[arg-type]
        previous_price=summary["previous_price"],  # type: ignore[arg-type]
        is_discounted=bool(summary["is_discounted"]),
        discount_badge=summary["discount_badge"],  # type: ignore[arg-type]
        discount_percent=int(summary["discount_percent"]),  # type: ignore[arg-type]
        fake_discount_detected=bool(summary["fake_discount_detected"]),
        transparency_note=str(summary["transparency_note"]),
        days=days,
        price_updated_at=product.price_updated_at,
        price_freshness=freshness,
        price_trend=trend,
        history=[PriceHistoryPointResponse.model_validate(item) for item in history_rows],
    )


# ---------------------------------------------------------------------------
# 2. Esnaf Sadakat Kuponları
# ---------------------------------------------------------------------------


def create_coupon_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: CouponCreateRequest,
) -> CouponResponse:
    """Esnafın kendi mağazası için yeni sadakat kuponu oluşturur."""
    store = _get_merchant_store_or_404(db, current_user=current_user)

    existing = db.scalar(
        select(Coupon.id).where(Coupon.store_id == store.id, Coupon.code == payload.code)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{payload.code}' kupon kodu mağazanda zaten tanımlı.",
        )

    coupon = Coupon(
        store_id=store.id,
        code=payload.code,
        title=payload.title,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        min_cart_amount=payload.min_cart_amount,
        usage_limit=payload.usage_limit,
        per_user_limit=payload.per_user_limit,
        used_count=0,
        starts_at=payload.starts_at,
        expires_at=payload.expires_at,
        is_active=True,
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return CouponResponse.model_validate(coupon)


def list_merchant_coupons(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[CouponResponse], PaginationMeta]:
    """Esnafın kendi mağazasındaki kuponları sayfalı listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)

    total_items = int(
        db.scalar(select(func.count(Coupon.id)).where(Coupon.store_id == store.id)) or 0
    )
    rows = db.scalars(
        select(Coupon)
        .options(
            load_only(
                Coupon.id,
                Coupon.store_id,
                Coupon.code,
                Coupon.title,
                Coupon.discount_type,
                Coupon.discount_value,
                Coupon.min_cart_amount,
                Coupon.usage_limit,
                Coupon.per_user_limit,
                Coupon.used_count,
                Coupon.starts_at,
                Coupon.expires_at,
                Coupon.is_active,
                Coupon.created_at,
                Coupon.updated_at,
            )
        )
        .where(Coupon.store_id == store.id)
        .order_by(Coupon.created_at.desc(), Coupon.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    return [CouponResponse.model_validate(c) for c in rows], meta


def deactivate_merchant_coupon(
    db: Session,
    *,
    current_user: User,
    coupon_id: int,
) -> CouponResponse:
    """Esnafın kendi kuponunu sahiplik kontrolüyle pasife çeker."""
    coupon = db.scalars(
        select(Coupon)
        .options(
            load_only(
                Coupon.id,
                Coupon.store_id,
                Coupon.code,
                Coupon.title,
                Coupon.discount_type,
                Coupon.discount_value,
                Coupon.min_cart_amount,
                Coupon.usage_limit,
                Coupon.per_user_limit,
                Coupon.used_count,
                Coupon.starts_at,
                Coupon.expires_at,
                Coupon.is_active,
                Coupon.created_at,
                Coupon.updated_at,
            ),
            selectinload(Coupon.store).load_only(Store.id, Store.owner_id),
        )
        .where(Coupon.id == coupon_id)
    ).first()

    if coupon is None or coupon.store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pasife alınmak istenen kupon bulunamadı.",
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
    return CouponResponse.model_validate(coupon)


def validate_and_calculate_coupon(
    db: Session,
    *,
    user_id: int,
    store_id: int,
    coupon_code: str,
    subtotal_amount: Decimal,
    lock_for_update: bool = False,
) -> tuple[Coupon, Decimal]:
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
                Coupon.per_user_limit,
                Coupon.used_count,
                Coupon.starts_at,
                Coupon.expires_at,
                Coupon.is_active,
            )
        )
        .where(Coupon.code == normalized_code)
    )
    if lock_for_update:
        stmt = stmt.with_for_update()

    # Önce mağaza eşleşmesi olan kuponu ara; yoksa başka mağazaya ait olup olmadığını kontrol et
    matching_coupons = list(db.scalars(stmt).all())
    if not matching_coupons:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"'{normalized_code}' kupon kodu bulunamadı. Kodu kontrol edip tekrar dene.",
        )

    coupon = next((c for c in matching_coupons if c.store_id == store_id), None)
    if coupon is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bu kupon kodu seçili mağaza için geçerli değil; yalnızca tanımlandığı mağazada kullanılabilir.",
        )

    if not coupon.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bu kupon kampanyası esnaf tarafından sonlandırılmıştır.",
        )

    now = utc_now()
    if now < _ensure_utc(coupon.starts_at):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bu kuponun kullanım başlangıç tarihi henüz gelmedi.",
        )
    if now > _ensure_utc(coupon.expires_at):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Bu kuponun geçerlilik süresi dolmuştur.",
        )

    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu kuponun toplam kullanım limiti dolmuştur.",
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
    if user_usage_count >= coupon.per_user_limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bu kuponu en fazla {coupon.per_user_limit} kez kullanabilirsin.",
        )

    subtotal = Decimal(subtotal_amount).quantize(Decimal("0.01"))
    min_amount = Decimal(coupon.min_cart_amount).quantize(Decimal("0.01"))
    if subtotal < min_amount:
        missing = (min_amount - subtotal).quantize(Decimal("0.01"))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Bu kupon en az {format_tl(min_amount)} tutarındaki sepetlerde geçerlidir. "
                f"Kuponu kullanabilmek için sepetine {format_tl(missing)} daha ürün ekle."
            ),
        )

    if coupon.discount_type == "yuzde":
        raw_discount = (subtotal * Decimal(coupon.discount_value) / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        raw_discount = Decimal(coupon.discount_value).quantize(Decimal("0.01"))

    discount_amount = min(raw_discount, subtotal).quantize(Decimal("0.01"))
    return coupon, discount_amount


def apply_coupon_to_cart(
    db: Session,
    *,
    current_user: User,
    payload: CartApplyCouponRequest,
) -> CartApplyCouponResponse:
    """Müşterinin sepetindeki ilgili mağaza kalemlerine kupon uygular ve indirimi hesaplar."""
    cart = db.scalars(
        select(Cart).options(load_only(Cart.id, Cart.user_id)).where(Cart.user_id == current_user.id)
    ).first()
    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kupon uygulamak için önce sepetine ürün eklemelisin.",
        )

    cart_rows = db.execute(
        select(CartItem, Product, Store)
        .join(Product, Product.id == CartItem.product_id)
        .join(Store, Store.id == Product.store_id)
        .options(
            load_only(CartItem.id, CartItem.quantity),
            load_only(Product.id, Product.store_id, Product.price, Product.is_deleted, Product.visibility_status),
            load_only(Store.id, Store.name),
        )
        .where(CartItem.cart_id == cart.id)
    ).all()

    if not cart_rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sepetin boş. Kupon uygulamak için önce sepete ürün ekle.",
        )

    distinct_store_ids = sorted({row[2].id for row in cart_rows})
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
                detail="Sepetinde birden fazla mağaza var. Kuponun uygulanacağı mağazayı seç.",
            )
        target_store_id = distinct_store_ids[0]

    target_rows = [row for row in cart_rows if row[2].id == target_store_id]
    store_name = target_rows[0][2].name
    subtotal = sum(
        (Decimal(prod.price) * item.quantity for item, prod, _store in target_rows),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    coupon, discount_amount = validate_and_calculate_coupon(
        db,
        user_id=current_user.id,
        store_id=target_store_id,
        coupon_code=payload.code,
        subtotal_amount=subtotal,
        lock_for_update=False,
    )
    final_amount = max(Decimal("0.00"), subtotal - discount_amount).quantize(Decimal("0.01"))

    return CartApplyCouponResponse(
        valid=True,
        coupon_id=coupon.id,
        coupon_code=coupon.code,
        store_id=target_store_id,
        store_name=store_name,
        discount_type=coupon.discount_type,  # type: ignore[arg-type]
        discount_value=Decimal(coupon.discount_value).quantize(Decimal("0.01")),
        subtotal_amount=subtotal,
        discount_amount=discount_amount,
        final_amount=final_amount,
        message=f"'{coupon.code}' kuponu uygulandı: {format_tl(discount_amount)} indirim kazandın.",
    )


# ---------------------------------------------------------------------------
# 3. Arka Raf Fırsat Paketleri
# ---------------------------------------------------------------------------


def _fetch_cover_urls(db: Session, product_ids: list[int]) -> dict[int, str]:
    if not product_ids:
        return {}
    rows = db.execute(
        select(
            ProductImage.product_id,
            ProductImage.card_url,
            ProductImage.thumb_url,
        )
        .where(ProductImage.product_id.in_(product_ids))
        .order_by(
            ProductImage.product_id.asc(),
            ProductImage.is_cover.desc(),
            ProductImage.display_order.asc(),
            ProductImage.id.asc(),
        )
    ).all()
    covers: dict[int, str] = {}
    for pid, card_url, thumb_url in rows:
        if pid not in covers:
            covers[pid] = card_url or thumb_url
    return covers


def _to_bundle_response(
    bundle: Bundle,
    *,
    cover_map: dict[int, str],
) -> BundleResponse:
    item_responses: list[BundleItemResponse] = []
    normal_total = Decimal("0.00")
    available_counts: list[int] = []

    for bi in bundle.items:
        prod = bi.product
        if prod is None:
            continue
        unit_price = Decimal(prod.price).quantize(Decimal("0.01"))
        normal_total += (unit_price * bi.quantity).quantize(Decimal("0.01"))
        if prod.is_deleted or prod.visibility_status not in PUBLISHED_PRODUCT_STATUSES:
            available_counts.append(0)
        else:
            available_counts.append(max(0, int(prod.stock_quantity) // max(1, int(bi.quantity))))
        item_responses.append(
            BundleItemResponse(
                product_id=prod.id,
                product_name=prod.name,
                product_slug=prod.slug,
                unit_price=unit_price,
                quantity=bi.quantity,
                stock_quantity=int(prod.stock_quantity),
                visibility_status=prod.visibility_status,
                cover_image_url=cover_map.get(prod.id),
            )
        )

    bundle_price = Decimal(bundle.bundle_price).quantize(Decimal("0.01"))
    normal_total = normal_total.quantize(Decimal("0.01"))
    savings_amount = max(Decimal("0.00"), normal_total - bundle_price).quantize(Decimal("0.01"))
    savings_percent = (
        int(
            ((savings_amount / normal_total) * Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        if normal_total > 0 and savings_amount > 0
        else 0
    )
    available_stock = min(available_counts) if available_counts else 0

    return BundleResponse(
        id=bundle.id,
        store_id=bundle.store_id,
        store_name=bundle.store.name if bundle.store else "",
        store_slug=bundle.store.slug if bundle.store else "",
        title=bundle.title,
        description=bundle.description,
        bundle_price=bundle_price,
        normal_total_price=normal_total,
        savings_amount=savings_amount,
        savings_percent=max(0, min(100, savings_percent)),
        available_stock=available_stock,
        is_in_stock=available_stock > 0,
        is_active=bool(bundle.is_active),
        items=item_responses,
        created_at=bundle.created_at,
    )


def create_bundle_for_merchant(
    db: Session,
    *,
    current_user: User,
    payload: BundleCreateRequest,
) -> BundleResponse:
    """Esnafın kendi mağazasındaki 2-4 ürünü birleştirerek Arka Raf Fırsat Paketi oluşturur."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    product_ids = [item.product_id for item in payload.items]

    products = db.scalars(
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
                Product.is_deleted,
            )
        )
        .where(Product.id.in_(product_ids), Product.is_deleted.is_(False))
    ).all()
    product_map = {p.id: p for p in products}

    normal_total = Decimal("0.00")
    bundle_items: list[BundleItem] = []

    for item in payload.items:
        prod = product_map.get(item.product_id)
        if prod is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Paket için seçilen ürün (#{item.product_id}) bulunamadı.",
            )
        if prod.store_id != store.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Fırsat paketine yalnızca kendi mağazana ait ürünleri ekleyebilirsin.",
            )
        if prod.visibility_status not in PUBLISHED_PRODUCT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{prod.name}' ürünü yayında (Ana Vitrin / Arka Raf) olmadığı için pakete eklenemez.",
            )
        if prod.stock_quantity < item.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{prod.name}' ürününde paket için yeterli stok bulunmuyor (mevcut: {prod.stock_quantity}).",
            )
        normal_total += (Decimal(prod.price) * item.quantity).quantize(Decimal("0.01"))
        bundle_items.append(BundleItem(product_id=prod.id, quantity=item.quantity))

    if Decimal(payload.bundle_price) >= normal_total:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Fırsat paketi fiyatı ({format_tl(payload.bundle_price)}), ürünlerin tekil toplamından "
                f"({format_tl(normal_total)}) düşük olmalıdır."
            ),
        )

    bundle = Bundle(
        store_id=store.id,
        title=payload.title,
        description=payload.description,
        bundle_price=Decimal(payload.bundle_price).quantize(Decimal("0.01")),
        is_active=True,
    )
    bundle.items = bundle_items
    db.add(bundle)
    db.commit()

    loaded = db.scalars(
        select(Bundle)
        .options(
            load_only(
                Bundle.id,
                Bundle.store_id,
                Bundle.title,
                Bundle.description,
                Bundle.bundle_price,
                Bundle.is_active,
                Bundle.created_at,
            ),
            selectinload(Bundle.store).load_only(Store.id, Store.name, Store.slug),
            selectinload(Bundle.items).selectinload(BundleItem.product).load_only(
                Product.id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            ),
        )
        .where(Bundle.id == bundle.id)
    ).first()
    assert loaded is not None
    cover_map = _fetch_cover_urls(db, product_ids)
    return _to_bundle_response(loaded, cover_map=cover_map)


def list_store_bundles(
    db: Session,
    *,
    store_slug: str,
    pagination: PaginationParams,
) -> tuple[list[BundleResponse], PaginationMeta]:
    """Mağazanın aktif Arka Raf Fırsat Paketlerini herkese açık olarak sayfalı listeler."""
    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.slug, Store.is_published, Store.verification_status))
        .where(Store.slug == store_slug)
    ).first()
    if store is None or not store.is_published or store.verification_status != "onaylandi":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mağaza bulunamadı veya henüz yayında değil.",
        )

    filters = [Bundle.store_id == store.id, Bundle.is_active.is_(True)]
    total_items = int(db.scalar(select(func.count(Bundle.id)).where(*filters)) or 0)

    bundles = db.scalars(
        select(Bundle)
        .options(
            load_only(
                Bundle.id,
                Bundle.store_id,
                Bundle.title,
                Bundle.description,
                Bundle.bundle_price,
                Bundle.is_active,
                Bundle.created_at,
            ),
            selectinload(Bundle.store).load_only(Store.id, Store.name, Store.slug),
            selectinload(Bundle.items).selectinload(BundleItem.product).load_only(
                Product.id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            ),
        )
        .where(*filters)
        .order_by(Bundle.created_at.desc(), Bundle.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    all_product_ids = sorted(
        {bi.product_id for b in bundles for bi in b.items if bi.product_id is not None}
    )
    cover_map = _fetch_cover_urls(db, all_product_ids)
    items = [_to_bundle_response(b, cover_map=cover_map) for b in bundles]
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    return items, meta


def list_merchant_bundles(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[BundleResponse], PaginationMeta]:
    """Esnafın kendi mağazasındaki fırsat paketlerini listeler."""
    store = _get_merchant_store_or_404(db, current_user=current_user)
    filters = [Bundle.store_id == store.id]
    total_items = int(db.scalar(select(func.count(Bundle.id)).where(*filters)) or 0)

    bundles = db.scalars(
        select(Bundle)
        .options(
            load_only(
                Bundle.id,
                Bundle.store_id,
                Bundle.title,
                Bundle.description,
                Bundle.bundle_price,
                Bundle.is_active,
                Bundle.created_at,
            ),
            selectinload(Bundle.store).load_only(Store.id, Store.name, Store.slug),
            selectinload(Bundle.items).selectinload(BundleItem.product).load_only(
                Product.id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            ),
        )
        .where(*filters)
        .order_by(Bundle.created_at.desc(), Bundle.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    all_product_ids = sorted(
        {bi.product_id for b in bundles for bi in b.items if bi.product_id is not None}
    )
    cover_map = _fetch_cover_urls(db, all_product_ids)
    items = [_to_bundle_response(b, cover_map=cover_map) for b in bundles]
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    return items, meta
