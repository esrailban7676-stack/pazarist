"""Şeffaf Dükkân Karnesi (tercih edilme skoru + üyelik süresi) toplu hesaplama servisi."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.commerce import Order
from app.models.store import Store
from app.schemas.store import StorePrimaryCategoryItem, StoreScorecardResponse


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_member_for_label(
    created_at: datetime,
    *,
    now: datetime | None = None,
) -> str:
    """Üyelik başlangıç tarihinden Türkçe okunabilir süre etiketi üretir."""
    ref_now = _ensure_utc(now or utc_now())
    started = _ensure_utc(created_at)
    total_days = max(0, (ref_now - started).days)

    if total_days < 7:
        return "Yeni katıldı" if total_days == 0 else f"{total_days} gündür Pazarist'te"
    if total_days < 30:
        weeks = max(1, total_days // 7)
        return f"{weeks} haftadır Pazarist'te"
    if total_days < 365:
        months = max(1, total_days // 30)
        return f"{months} aydır Pazarist'te"

    years = total_days // 365
    rem_months = (total_days % 365) // 30
    if rem_months > 0:
        return f"{years} yıl {rem_months} aydır Pazarist'te"
    return f"{years} yıldır Pazarist'te"


def compute_preference_score(
    *,
    average_rating: float,
    review_count: int,
    completed_order_count: int,
    repeat_customer_ratio: float,
    view_count: int,
    fresh_price_ratio: float,
    in_stock_ratio: float,
) -> int:
    """Dükkân tercih skorunu (0–100) şeffaf ağırlıklarla hesaplar.

    Ağırlık formülü:
      1. Ortalama puan (Bayes düzeltmeli: m=5, C=4.0) -> %35
         bayesian_rating = (review_count * average_rating + 5 * 4.0) / (review_count + 5)
         rating_norm = bayesian_rating / 5.0
      2. Tamamlanan sipariş (log ölçek, doygunluk=150) -> %25
         orders_norm = min(1.0, log1p(completed_order_count) / log1p(150))
      3. Tekrar eden müşteri oranı (0..1) -> %15
      4. Görüntülenme (log ölçek, doygunluk=3000) -> %10
         views_norm = min(1.0, log1p(view_count) / log1p(3000))
      5. Güncel fiyat oranı (0..1) -> %10
      6. Stok doluluğu oranı (0..1) -> %5
    """
    bayesian_rating = (review_count * average_rating + 5.0 * 4.0) / (review_count + 5.0)
    rating_norm = max(0.0, min(1.0, bayesian_rating / 5.0))
    orders_norm = min(1.0, math.log1p(max(0, completed_order_count)) / math.log1p(150))
    repeat_norm = max(0.0, min(1.0, repeat_customer_ratio))
    views_norm = min(1.0, math.log1p(max(0, view_count)) / math.log1p(3000))
    fresh_norm = max(0.0, min(1.0, fresh_price_ratio))
    stock_norm = max(0.0, min(1.0, in_stock_ratio))

    raw_score = (
        rating_norm * 35.0
        + orders_norm * 25.0
        + repeat_norm * 15.0
        + views_norm * 10.0
        + fresh_norm * 10.0
        + stock_norm * 5.0
    )
    return max(0, min(100, int(round(raw_score))))


def determine_preference_label(
    *,
    preference_score: int,
    created_at: datetime,
    now: datetime | None = None,
) -> str:
    """Puan ve üyelik süresine göre tercih etiketi döndürür."""
    ref_now = _ensure_utc(now or utc_now())
    age_days = max(0, (ref_now - _ensure_utc(created_at)).days)
    if age_days < 30:
        return "Yeni Esnaf"
    if preference_score >= 85:
        return "Mahallenin Gözdesi"
    if preference_score >= 70:
        return "Çok Tercih Edilen"
    if preference_score >= 50:
        return "Güvenilir Esnaf"
    return "Yeni Yükselen"


def compute_store_scorecards_batch(
    db: Session,
    *,
    stores: list[Store],
    now: datetime | None = None,
) -> dict[int, StoreScorecardResponse]:
    """Birden fazla mağaza için Dükkân Karnesini N+1 olmadan toplu GROUP BY sorgularıyla üretir."""
    if not stores:
        return {}

    ref_now = _ensure_utc(now or utc_now())
    settings = get_settings()
    fresh_cutoff = ref_now - timedelta(days=settings.price_fresh_max_days)
    store_ids = [s.id for s in stores]

    # 1. Ana konu kategorileri (toplu)
    cat_ids = {s.primary_category_id for s in stores if s.primary_category_id is not None}
    category_map: dict[int, StorePrimaryCategoryItem] = {}
    if cat_ids:
        cat_rows = db.execute(
            select(Category.id, Category.name, Category.slug).where(Category.id.in_(cat_ids))
        ).all()
        category_map = {
            r.id: StorePrimaryCategoryItem(id=r.id, name=r.name, slug=r.slug)
            for r in cat_rows
        }

    # 2. Tamamlanan sipariş sayısı (GROUP BY store_id)
    order_counts: dict[int, int] = {sid: 0 for sid in store_ids}
    order_rows = db.execute(
        select(Order.store_id, func.count(Order.id))
        .where(Order.store_id.in_(store_ids), Order.status == "tamamlandi")
        .group_by(Order.store_id)
    ).all()
    for sid, cnt in order_rows:
        order_counts[sid] = int(cnt or 0)

    # 3. Tekrar eden müşteri oranı (GROUP BY store_id, user_id)
    repeat_ratios: dict[int, float] = {sid: 0.0 for sid in store_ids}
    cust_rows = db.execute(
        select(Order.store_id, Order.user_id, func.count(Order.id))
        .where(Order.store_id.in_(store_ids), Order.status == "tamamlandi")
        .group_by(Order.store_id, Order.user_id)
    ).all()
    total_cust_by_store: dict[int, int] = {sid: 0 for sid in store_ids}
    repeat_cust_by_store: dict[int, int] = {sid: 0 for sid in store_ids}
    for sid, _uid, cnt in cust_rows:
        total_cust_by_store[sid] += 1
        if int(cnt or 0) >= 2:
            repeat_cust_by_store[sid] += 1
    for sid in store_ids:
        tot = total_cust_by_store[sid]
        repeat_ratios[sid] = round(repeat_cust_by_store[sid] / tot, 2) if tot > 0 else 0.0

    # 4. Ürün stok ve fiyat güncellik sayıları (GROUP BY store_id)
    prod_stats: dict[int, tuple[int, int, int]] = {sid: (0, 0, 0) for sid in store_ids}
    prod_rows = db.execute(
        select(
            Product.store_id,
            func.count(Product.id),
            func.coalesce(func.sum(case((Product.stock_quantity > 0, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Product.price_updated_at >= fresh_cutoff, 1), else_=0)), 0),
        )
        .where(
            Product.store_id.in_(store_ids),
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf")),
        )
        .group_by(Product.store_id)
    ).all()
    for sid, total_p, in_stock_p, fresh_p in prod_rows:
        prod_stats[sid] = (int(total_p or 0), int(in_stock_p or 0), int(fresh_p or 0))

    result: dict[int, StoreScorecardResponse] = {}
    for store in stores:
        total_p, in_stock_p, fresh_p = prod_stats[store.id]
        in_stock_ratio = (in_stock_p / total_p) if total_p > 0 else 0.0
        fresh_price_ratio = round(fresh_p / total_p, 2) if total_p > 0 else 1.0
        avg_rating = float(store.average_rating or 0)
        rev_count = int(store.review_count or 0)
        comp_orders = order_counts[store.id]
        repeat_ratio = repeat_ratios[store.id]
        views = int(store.view_count or 0)

        pref_score = compute_preference_score(
            average_rating=avg_rating,
            review_count=rev_count,
            completed_order_count=comp_orders,
            repeat_customer_ratio=repeat_ratio,
            view_count=views,
            fresh_price_ratio=fresh_price_ratio,
            in_stock_ratio=in_stock_ratio,
        )
        pref_label = determine_preference_label(
            preference_score=pref_score,
            created_at=store.created_at,
            now=ref_now,
        )

        highlights = list(store.sale_highlights) if isinstance(store.sale_highlights, list) else []
        primary_cat = (
            category_map.get(store.primary_category_id)
            if store.primary_category_id is not None
            else None
        )

        result[store.id] = StoreScorecardResponse(
            member_since=store.created_at,
            member_for_label=format_member_for_label(store.created_at, now=ref_now),
            completed_order_count=comp_orders,
            average_rating=round(avg_rating, 2),
            review_count=rev_count,
            view_count=views,
            repeat_customer_ratio=repeat_ratio,
            preference_score=pref_score,
            preference_label=pref_label,
            in_stock_product_count=in_stock_p,
            total_product_count=total_p,
            fresh_price_ratio=fresh_price_ratio,
            primary_category=primary_cat,
            sale_highlights=highlights,
        )

    return result
