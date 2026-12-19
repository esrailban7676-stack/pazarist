"""Esnaf İş Zekâsı (BI), Arka Raf Performans Raporu, Stok Devir Hızı ve Güvenli CSV Dışa Aktarım Servisi."""

from __future__ import annotations

from collections import defaultdict
import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import io
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.cache import (
    analytics_back_shelf_cache_key,
    analytics_cache,
    analytics_overview_cache_key,
)
from app.models.analytics import ProductViewEvent, QrScanEvent
from app.models.catalog import Category, Product
from app.models.commerce import CartItem, Order, OrderItem
from app.models.store import Store
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsDateRangeQuery,
    BackShelfImpactResponse,
    DailyRevenuePoint,
    InsightFilterType,
    MerchantAnalyticsOverviewResponse,
    ProductInsightItem,
)
from app.schemas.commerce import ORDER_STATUS_LABELS
from app.schemas.common import PaginationMeta, PaginationParams

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """CSV Formula Injection (CWE-1236) koruması uygular."""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    stripped = text.lstrip()
    if text[0] in _CSV_FORMULA_PREFIXES or (stripped and stripped[0] in _CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def _get_owned_store(db: Session, *, current_user: User) -> Store:
    """Oturumdaki esnafa ait mağazayı yalnızca gerekli sütunlarla getirir."""
    store = db.scalars(
        select(Store).where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Henüz bir mağaza profiliniz bulunmuyor. "
                "Analitik verilerini görebilmek için önce mağaza profilinizi oluşturun."
            ),
        )
    return store


def _range_datetimes(query: AnalyticsDateRangeQuery) -> tuple[datetime, datetime]:
    assert query.start_date is not None and query.end_date is not None
    start_dt = datetime.combine(query.start_date, time.min, tzinfo=timezone.utc)
    end_dt_exclusive = datetime.combine(
        query.end_date + timedelta(days=1), time.min, tzinfo=timezone.utc
    )
    return start_dt, end_dt_exclusive


def _normalize_to_utc_date(dt: datetime) -> date:
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(timezone.utc).date()


def get_merchant_analytics_overview(
    db: Session,
    *,
    current_user: User,
    query: AnalyticsDateRangeQuery,
) -> MerchantAnalyticsOverviewResponse:
    """Seçilen tarih aralığı için ciro, sipariş, teslimat dağılımı ve QR tarama özetini döndürür."""
    store = _get_owned_store(db, current_user=current_user)
    assert query.start_date is not None and query.end_date is not None

    cache_key = analytics_overview_cache_key(
        store_id=store.id,
        start_date=query.start_date.isoformat(),
        end_date=query.end_date.isoformat(),
    )
    cached = analytics_cache.get(cache_key)
    if cached is not None:
        return MerchantAnalyticsOverviewResponse(**cached)

    start_dt, end_dt_exclusive = _range_datetimes(query)

    order_rows = db.execute(
        select(
            Order.status,
            Order.delivery_method,
            Order.total_amount,
            Order.created_at,
        ).where(
            Order.store_id == store.id,
            Order.created_at >= start_dt,
            Order.created_at < end_dt_exclusive,
        )
    ).all()

    total_revenue = Decimal("0.00")
    gross_revenue = Decimal("0.00")
    order_count = 0
    completed_order_count = 0
    cancelled_order_count = 0
    pickup_order_count = 0
    local_delivery_order_count = 0

    daily_revenue_map: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    daily_orders_map: dict[date, int] = defaultdict(int)

    for order_status, delivery_method, total_amount, created_at in order_rows:
        amount = Decimal(total_amount).quantize(Decimal("0.01"))
        if order_status == "iptal":
            cancelled_order_count += 1
            continue

        order_count += 1
        gross_revenue += amount
        if delivery_method == "magazadan_teslim":
            pickup_order_count += 1
        elif delivery_method == "yerel_teslimat":
            local_delivery_order_count += 1

        day_key = _normalize_to_utc_date(created_at)
        daily_orders_map[day_key] += 1

        if order_status == "tamamlandi":
            completed_order_count += 1
            total_revenue += amount
            daily_revenue_map[day_key] += amount

    total_revenue = total_revenue.quantize(Decimal("0.01"))
    gross_revenue = gross_revenue.quantize(Decimal("0.01"))

    if completed_order_count > 0:
        avg_basket = (total_revenue / Decimal(completed_order_count)).quantize(Decimal("0.01"))
    elif order_count > 0:
        avg_basket = (gross_revenue / Decimal(order_count)).quantize(Decimal("0.01"))
    else:
        avg_basket = Decimal("0.00")

    delivery_total = pickup_order_count + local_delivery_order_count
    pickup_ratio = round((pickup_order_count / delivery_total) * 100.0, 2) if delivery_total > 0 else 0.0
    delivery_ratio = round((local_delivery_order_count / delivery_total) * 100.0, 2) if delivery_total > 0 else 0.0

    qr_scan_count = int(
        db.scalar(
            select(func.count(QrScanEvent.id)).where(
                QrScanEvent.store_id == store.id,
                QrScanEvent.created_at >= start_dt,
                QrScanEvent.created_at < end_dt_exclusive,
            )
        )
        or 0
    )

    daily_trend: list[DailyRevenuePoint] = []
    cursor = query.start_date
    while cursor <= query.end_date:
        daily_trend.append(
            DailyRevenuePoint(
                date=cursor,
                revenue=daily_revenue_map[cursor].quantize(Decimal("0.01")),
                order_count=daily_orders_map[cursor],
            )
        )
        cursor += timedelta(days=1)

    response = MerchantAnalyticsOverviewResponse(
        store_id=store.id,
        store_name=store.name,
        start_date=query.start_date,
        end_date=query.end_date,
        total_revenue=total_revenue,
        gross_revenue=gross_revenue,
        order_count=order_count,
        completed_order_count=completed_order_count,
        cancelled_order_count=cancelled_order_count,
        average_basket_amount=avg_basket,
        pickup_order_count=pickup_order_count,
        local_delivery_order_count=local_delivery_order_count,
        pickup_ratio_percent=pickup_ratio,
        local_delivery_ratio_percent=delivery_ratio,
        qr_scan_count=qr_scan_count,
        daily_trend=daily_trend,
    )
    analytics_cache.set(cache_key, response.model_dump(mode="json"))
    return response


def get_back_shelf_impact_analytics(
    db: Session,
    *,
    current_user: User,
    query: AnalyticsDateRangeQuery,
) -> BackShelfImpactResponse:
    """'Arka Raftan Sergile' ürünlerinin görüntülenme, sepete eklenme ve satış dönüşüm etkisini hesaplar."""
    store = _get_owned_store(db, current_user=current_user)
    assert query.start_date is not None and query.end_date is not None

    cache_key = analytics_back_shelf_cache_key(
        store_id=store.id,
        start_date=query.start_date.isoformat(),
        end_date=query.end_date.isoformat(),
    )
    cached = analytics_cache.get(cache_key)
    if cached is not None:
        return BackShelfImpactResponse(**cached)

    start_dt, end_dt_exclusive = _range_datetimes(query)

    back_shelf_product_count = int(
        db.scalar(
            select(func.count(Product.id)).where(
                Product.store_id == store.id,
                Product.visibility_status == "arka_raf",
                Product.is_deleted.is_(False),
            )
        )
        or 0
    )

    total_views = int(
        db.scalar(
            select(func.count(ProductViewEvent.id)).where(
                ProductViewEvent.store_id == store.id,
                ProductViewEvent.visibility_snapshot == "arka_raf",
                ProductViewEvent.created_at >= start_dt,
                ProductViewEvent.created_at < end_dt_exclusive,
            )
        )
        or 0
    )

    active_cart_qty = int(
        db.scalar(
            select(func.coalesce(func.sum(CartItem.quantity), 0))
            .join(Product, Product.id == CartItem.product_id)
            .where(
                Product.store_id == store.id,
                Product.visibility_status == "arka_raf",
                Product.is_deleted.is_(False),
            )
        )
        or 0
    )

    item_rows = db.execute(
        select(
            Order.id,
            Order.status,
            OrderItem.visibility_snapshot,
            OrderItem.quantity,
            OrderItem.line_total,
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.store_id == store.id,
            Order.status != "iptal",
            Order.created_at >= start_dt,
            Order.created_at < end_dt_exclusive,
        )
    ).all()

    units_sold = 0
    completed_units_sold = 0
    back_shelf_revenue = Decimal("0.00")
    total_store_revenue = Decimal("0.00")
    back_shelf_order_ids: set[int] = set()

    for order_id, order_status, vis_snap, qty, line_total in item_rows:
        line_dec = Decimal(line_total).quantize(Decimal("0.01"))
        if order_status == "tamamlandi":
            total_store_revenue += line_dec
        if vis_snap == "arka_raf":
            units_sold += int(qty)
            back_shelf_order_ids.add(int(order_id))
            if order_status == "tamamlandi":
                completed_units_sold += int(qty)
                back_shelf_revenue += line_dec

    back_shelf_revenue = back_shelf_revenue.quantize(Decimal("0.01"))
    total_store_revenue = total_store_revenue.quantize(Decimal("0.01"))
    revenue_share = (
        round(float(back_shelf_revenue / total_store_revenue) * 100.0, 2)
        if total_store_revenue > 0
        else 0.0
    )
    cart_add_count = active_cart_qty + units_sold
    order_count = len(back_shelf_order_ids)
    conversion_rate = (
        round(min(100.0, (order_count / total_views) * 100.0), 2)
        if total_views > 0
        else 0.0
    )

    response = BackShelfImpactResponse(
        store_id=store.id,
        start_date=query.start_date,
        end_date=query.end_date,
        back_shelf_product_count=back_shelf_product_count,
        total_views=total_views,
        cart_add_count=cart_add_count,
        units_sold=units_sold,
        order_count=order_count,
        completed_units_sold=completed_units_sold,
        back_shelf_revenue=back_shelf_revenue,
        total_store_revenue=total_store_revenue,
        revenue_share_percent=revenue_share,
        conversion_rate_percent=conversion_rate,
    )
    analytics_cache.set(cache_key, response.model_dump(mode="json"))
    return response


def get_product_insights(
    db: Session,
    *,
    current_user: User,
    query: AnalyticsDateRangeQuery,
    pagination: PaginationParams,
    insight_type: InsightFilterType = "all",
) -> tuple[list[ProductInsightItem], PaginationMeta]:
    """En çok satan, çok görüntülenip satılmayan ve stok tükenme hızı kritik ürünleri sayfalı listeler."""
    store = _get_owned_store(db, current_user=current_user)
    start_dt, end_dt_exclusive = _range_datetimes(query)
    period_days = query.period_days

    product_rows = db.execute(
        select(
            Product.id,
            Product.name,
            Product.visibility_status,
            Product.price,
            Product.stock_quantity,
            Product.low_stock_threshold,
            Product.view_count,
        ).where(
            Product.store_id == store.id,
            Product.is_deleted.is_(False),
        )
    ).all()

    view_rows = db.execute(
        select(
            ProductViewEvent.product_id,
            func.count(ProductViewEvent.id),
        )
        .where(
            ProductViewEvent.store_id == store.id,
            ProductViewEvent.created_at >= start_dt,
            ProductViewEvent.created_at < end_dt_exclusive,
        )
        .group_by(ProductViewEvent.product_id)
    ).all()
    views_by_product = {int(pid): int(cnt) for pid, cnt in view_rows}

    sales_rows = db.execute(
        select(
            OrderItem.product_id,
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(func.sum(OrderItem.line_total), Decimal("0.00")),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.store_id == store.id,
            Order.status != "iptal",
            Order.created_at >= start_dt,
            Order.created_at < end_dt_exclusive,
        )
        .group_by(OrderItem.product_id)
    ).all()
    sales_by_product = {
        int(pid): (int(qty), Decimal(rev).quantize(Decimal("0.01")))
        for pid, qty, rev in sales_rows
    }

    insights: list[ProductInsightItem] = []
    for pid, name, vis_status, price, stock_qty, threshold, lifetime_views in product_rows:
        product_id = int(pid)
        period_views = views_by_product.get(product_id, 0)
        if period_views == 0 and int(lifetime_views) > 0:
            period_views = int(lifetime_views)

        units_sold, revenue = sales_by_product.get(product_id, (0, Decimal("0.00")))
        conversion = (
            round(min(100.0, (units_sold / period_views) * 100.0), 2)
            if period_views > 0
            else 0.0
        )

        days_to_stockout: float | None = None
        if units_sold > 0 and period_days > 0:
            daily_velocity = units_sold / period_days
            days_to_stockout = round(int(stock_qty) / daily_velocity, 1)

        tags: list[str] = []
        recommendations: list[str] = []

        if units_sold > 0:
            tags.append("en_cok_satan")

        if period_views >= 5 and units_sold == 0:
            tags.append("fiyat_gozden_gecir")
            recommendations.append("Yüksek görüntülenmeye rağmen satış yok; fiyat veya açıklamayı gözden geçirin.")

        if (days_to_stockout is not None and days_to_stockout <= 7.0) or int(stock_qty) <= int(threshold):
            tags.append("kritik_stok_hizi")
            recommendations.append("Stok devir hızı yüksek veya kritik eşikte; stok yenilemesi planlayın.")

        if insight_type == "top_selling" and units_sold == 0:
            continue
        if insight_type == "low_conversion" and "fiyat_gozden_gecir" not in tags:
            continue
        if insight_type == "low_stock_runway" and "kritik_stok_hizi" not in tags:
            continue

        insights.append(
            ProductInsightItem(
                product_id=product_id,
                name=name,
                visibility_status=vis_status,
                price=Decimal(price).quantize(Decimal("0.01")),
                stock_quantity=int(stock_qty),
                low_stock_threshold=int(threshold),
                period_views=period_views,
                units_sold=units_sold,
                revenue=revenue,
                conversion_rate_percent=conversion,
                estimated_days_to_stockout=days_to_stockout,
                insight_tags=tags,
                recommendation=" ".join(recommendations) if recommendations else None,
            )
        )

    if insight_type == "low_conversion":
        insights.sort(key=lambda item: (-item.period_views, item.units_sold, item.product_id))
    elif insight_type == "low_stock_runway":
        insights.sort(
            key=lambda item: (
                item.estimated_days_to_stockout if item.estimated_days_to_stockout is not None else 9999.0,
                item.stock_quantity,
                item.product_id,
            )
        )
    else:
        insights.sort(key=lambda item: (-item.units_sold, -item.revenue, -item.period_views, item.product_id))

    total_items = len(insights)
    paged_items = insights[pagination.offset : pagination.offset + pagination.limit]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return paged_items, meta


def generate_orders_csv_content(
    db: Session,
    *,
    current_user: User,
    query: AnalyticsDateRangeQuery,
) -> tuple[str, str]:
    """UTF-8 BOM ve Formula Injection korumalı sipariş CSV içeriğini ve dosya adını üretir."""
    store = _get_owned_store(db, current_user=current_user)
    start_dt, end_dt_exclusive = _range_datetimes(query)
    assert query.start_date is not None and query.end_date is not None

    rows = db.execute(
        select(
            Order.order_number,
            Order.created_at,
            Order.status,
            Order.delivery_method,
            Order.total_amount,
            Order.customer_note,
            User.full_name,
        )
        .join(User, User.id == Order.user_id)
        .where(
            Order.store_id == store.id,
            Order.created_at >= start_dt,
            Order.created_at < end_dt_exclusive,
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
    ).all()

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Siparis No",
            "Tarih",
            "Musteri",
            "Durum",
            "Teslimat Yontemi",
            "Tutar (TL)",
            "Musteri Notu",
        ]
    )

    for order_no, created_at, order_status, delivery_method, total_amount, note, customer_name in rows:
        delivery_label = "Mağazadan Gel-Al" if delivery_method == "magazadan_teslim" else "Yerel Teslimat"
        status_label = ORDER_STATUS_LABELS.get(order_status, order_status)
        writer.writerow(
            [
                sanitize_csv_cell(order_no),
                sanitize_csv_cell(_normalize_to_utc_date(created_at).isoformat()),
                sanitize_csv_cell(customer_name),
                sanitize_csv_cell(status_label),
                sanitize_csv_cell(delivery_label),
                sanitize_csv_cell(f"{Decimal(total_amount):.2f}"),
                sanitize_csv_cell(note or ""),
            ]
        )

    filename = f"pazarist-siparisler-{query.start_date.isoformat()}_{query.end_date.isoformat()}.csv"
    return buf.getvalue(), filename


def generate_inventory_csv_content(
    db: Session,
    *,
    current_user: User,
) -> tuple[str, str]:
    """UTF-8 BOM ve Formula Injection korumalı mağaza envanter CSV içeriğini üretir."""
    store = _get_owned_store(db, current_user=current_user)

    rows = db.execute(
        select(
            Product.id,
            Product.name,
            Category.name,
            Product.visibility_status,
            Product.price,
            Product.stock_quantity,
            Product.low_stock_threshold,
            Product.view_count,
            Product.shelf_note,
        )
        .join(Category, Category.id == Product.category_id)
        .where(
            Product.store_id == store.id,
            Product.is_deleted.is_(False),
        )
        .order_by(Product.visibility_status.asc(), Product.stock_quantity.asc(), Product.id.asc())
    ).all()

    vis_labels = {
        "vitrin": "Ana Vitrin",
        "arka_raf": "Arka Raftan Sergile",
        "taslak": "Taslak",
        "pasif": "Pasif",
    }

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Urun ID",
            "Urun Adi",
            "Kategori",
            "Vitrin Konumu",
            "Fiyat (TL)",
            "Mevcut Stok",
            "Kritik Stok Esigi",
            "Goruntulenme",
            "Raf Notu",
        ]
    )

    for pid, name, cat_name, vis_status, price, stock_qty, threshold, views, shelf_note in rows:
        writer.writerow(
            [
                sanitize_csv_cell(pid),
                sanitize_csv_cell(name),
                sanitize_csv_cell(cat_name),
                sanitize_csv_cell(vis_labels.get(vis_status, vis_status)),
                sanitize_csv_cell(f"{Decimal(price):.2f}"),
                sanitize_csv_cell(stock_qty),
                sanitize_csv_cell(threshold),
                sanitize_csv_cell(views),
                sanitize_csv_cell(shelf_note or ""),
            ]
        )

    today_str = datetime.now(timezone.utc).date().isoformat()
    filename = f"pazarist-envanter-{today_str}.csv"
    return buf.getvalue(), filename
