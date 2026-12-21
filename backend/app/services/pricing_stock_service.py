"""Tek kaynak stok durumu, fiyat güncelliği ve sahte indirim korumalı fiyat eğilimi servisi."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.core.config import get_settings
from app.db.base import utc_now
from app.models.catalog import Product, ProductPriceHistory
from app.schemas.catalog import (
    PriceFreshnessStatus,
    ProductPriceTrend,
    StockStatusTR,
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_stock_status(stock_quantity: int, low_stock_threshold: int) -> StockStatusTR:
    """Tüm ürün yanıtları için tek kaynak stok durumu hesabı."""
    if stock_quantity <= 0:
        return "tukendi"
    if stock_quantity <= low_stock_threshold:
        return "az_kaldi"
    return "stokta"


def compute_price_freshness(
    price_updated_at: datetime | None,
    *,
    now: datetime | None = None,
) -> PriceFreshnessStatus:
    """Fiyat güncelliği durumunu config eşiklerine göre hesaplar."""
    if price_updated_at is None:
        return "guncel"
    settings = get_settings()
    ref_now = _ensure_utc(now or utc_now())
    updated = _ensure_utc(price_updated_at)
    age_days = max(0.0, (ref_now - updated).total_seconds() / 86400.0)
    if age_days <= settings.price_fresh_max_days:
        return "guncel"
    if age_days <= settings.price_check_max_days:
        return "kontrol_edilmeli"
    return "eski"


def record_product_price_history(
    db: Session,
    *,
    product_id: int,
    old_price: Decimal,
    new_price: Decimal,
    changed_at: datetime | None = None,
) -> ProductPriceHistory:
    """Fiyat gerçekten değiştiğinde `product_price_history` tablosuna kayıt ekler."""
    entry = ProductPriceHistory(
        product_id=product_id,
        old_price=old_price,
        new_price=new_price,
        changed_at=changed_at or utc_now(),
    )
    db.add(entry)
    return entry


def compute_price_trend_from_history(
    rows: list[ProductPriceHistory],
    *,
    current_price: Decimal,
    product_created_at: datetime | None = None,
    now: datetime | None = None,
    days: int = 30,
) -> ProductPriceTrend:
    """Son N gün içindeki fiyat eğilimini sahte indirim korumasıyla hesaplar.

    Kural: İndirim/artış yüzdesi yalnızca son 30 gün içinde en az 7 gün boyunca
    geçerli kalmış bir önceki fiyata göre hesaplanır. Örneğin 2 gün önce artırılıp
    bugün düşürülen fiyat 'indirim' olarak gösterilmez (7 gün öncesi baz alınır
    veya 'flat' döner).
    """
    if not rows:
        return ProductPriceTrend(direction="flat", percent=0.0)

    ref_now = _ensure_utc(now or utc_now())
    window_start = ref_now - timedelta(days=days)
    sorted_rows = sorted(rows, key=lambda r: (_ensure_utc(r.changed_at), r.id))

    # Penceredeki her fiyat segmentinin ne kadar süre geçerli kaldığını hesapla
    # İlk değişimden önceki başlangıç fiyatı (window_start veya product_created_at'tan ilk değişime kadar)
    first_change_at = _ensure_utc(sorted_rows[0].changed_at)
    baseline_start = window_start
    if product_created_at is not None:
        created_utc = _ensure_utc(product_created_at)
        if created_utc > baseline_start:
            baseline_start = created_utc

    segments: list[tuple[Decimal, float]] = []
    # İlk değişimden önceki segment
    initial_duration_days = max(0.0, (first_change_at - baseline_start).total_seconds() / 86400.0)
    segments.append((Decimal(sorted_rows[0].old_price), initial_duration_days))

    # Ara değişim segmentleri (son değişim hariç; son değişim güncel fiyattır)
    for idx in range(len(sorted_rows) - 1):
        seg_start = _ensure_utc(sorted_rows[idx].changed_at)
        seg_end = _ensure_utc(sorted_rows[idx + 1].changed_at)
        dur_days = max(0.0, (seg_end - seg_start).total_seconds() / 86400.0)
        segments.append((Decimal(sorted_rows[idx].new_price), dur_days))

    # En az 7 gün geçerli kalmış en eski/ilk taban fiyatı seç
    qualified_prices = [price for price, dur in segments if dur >= 7.0 and price > 0]
    if not qualified_prices:
        return ProductPriceTrend(direction="flat", percent=0.0)

    baseline_price = qualified_prices[0]
    curr = Decimal(current_price)
    if curr == baseline_price or baseline_price <= 0:
        return ProductPriceTrend(direction="flat", percent=0.0)

    diff_pct = float(((curr - baseline_price) / baseline_price) * Decimal("100"))
    rounded_pct = round(abs(diff_pct), 1)
    if rounded_pct == 0.0:
        return ProductPriceTrend(direction="flat", percent=0.0)
    direction = "down" if curr < baseline_price else "up"
    return ProductPriceTrend(direction=direction, percent=rounded_pct)


def fetch_price_trends_map(
    db: Session,
    *,
    products: list[Product],
    days: int = 30,
    now: datetime | None = None,
) -> dict[int, ProductPriceTrend]:
    """Birden fazla ürün için fiyat eğilimini tek toplu sorguyla hesaplar (N+1 yok)."""
    if not products:
        return {}
    ref_now = _ensure_utc(now or utc_now())
    cutoff = ref_now - timedelta(days=days)
    product_ids = [p.id for p in products]

    rows = list(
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
            .where(
                ProductPriceHistory.product_id.in_(product_ids),
                ProductPriceHistory.changed_at >= cutoff,
            )
            .order_by(
                ProductPriceHistory.product_id.asc(),
                ProductPriceHistory.changed_at.asc(),
                ProductPriceHistory.id.asc(),
            )
        ).all()
    )

    grouped: dict[int, list[ProductPriceHistory]] = {pid: [] for pid in product_ids}
    for row in rows:
        grouped[row.product_id].append(row)

    return {
        p.id: compute_price_trend_from_history(
            grouped[p.id],
            current_price=Decimal(p.price),
            product_created_at=p.created_at,
            now=ref_now,
            days=days,
        )
        for p in products
    }


def get_product_price_history_rows(
    db: Session,
    *,
    product_id: int,
    days: int = 30,
) -> tuple[Product, list[ProductPriceHistory], PriceFreshnessStatus, ProductPriceTrend]:
    """Herkese açık fiyat geçmişi uç noktası için ürün ve tarih aralığı kayıtlarını döndürür."""
    product = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.name,
                Product.price,
                Product.price_updated_at,
                Product.created_at,
                Product.is_deleted,
            )
        )
        .where(Product.id == product_id, Product.is_deleted.is_(False))
    ).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fiyat geçmişi istenen ürün bulunamadı.",
        )

    now = utc_now()
    cutoff = _ensure_utc(now) - timedelta(days=days)
    rows = list(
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
            .where(
                ProductPriceHistory.product_id == product.id,
                ProductPriceHistory.changed_at >= cutoff,
            )
            .order_by(ProductPriceHistory.changed_at.asc(), ProductPriceHistory.id.asc())
        ).all()
    )
    freshness = compute_price_freshness(product.price_updated_at, now=now)
    trend = compute_price_trend_from_history(
        rows,
        current_price=Decimal(product.price),
        product_created_at=product.created_at,
        now=now,
        days=days,
    )
    return product, rows, freshness, trend
