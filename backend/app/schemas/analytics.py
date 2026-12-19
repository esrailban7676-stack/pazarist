"""Esnaf İş Zekâsı (BI), Arka Raf Performans ve Ürün İçgörü şemaları."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

InsightFilterType = Literal["all", "top_selling", "low_conversion", "low_stock_runway"]


class AnalyticsDateRangeQuery(BaseModel):
    """Analitik ve rapor uç noktaları için tarih aralığı doğrulama şeması (maks. 365 gün)."""

    model_config = ConfigDict(extra="forbid")

    start_date: date | None = Field(
        default=None,
        description="Başlangıç tarihi (YYYY-AA-GG). Boş bırakılırsa son 30 gün hesaplanır.",
    )
    end_date: date | None = Field(
        default=None,
        description="Bitiş tarihi (YYYY-AA-GG). Boş bırakılırsa bugün alınır.",
    )

    @model_validator(mode="after")
    def validate_and_resolve_range(self) -> "AnalyticsDateRangeQuery":
        today = datetime.now(timezone.utc).date()
        resolved_end = self.end_date or today
        resolved_start = self.start_date or (resolved_end - timedelta(days=29))

        if resolved_start > resolved_end:
            raise ValueError("Başlangıç tarihi bitiş tarihinden büyük olamaz.")

        span_days = (resolved_end - resolved_start).days
        if span_days > 365:
            raise ValueError("Analiz tarih aralığı en fazla 365 gün olabilir.")

        self.start_date = resolved_start
        self.end_date = resolved_end
        return self

    @property
    def period_days(self) -> int:
        assert self.start_date is not None and self.end_date is not None
        return (self.end_date - self.start_date).days + 1


class DailyRevenuePoint(BaseModel):
    """Günlük ciro ve sipariş trend noktası."""

    date: date
    revenue: Decimal
    order_count: int = Field(ge=0)


class MerchantAnalyticsOverviewResponse(BaseModel):
    """Dönem bazlı esnaf BI genel bakış yanıtı."""

    store_id: int
    store_name: str
    start_date: date
    end_date: date
    total_revenue: Decimal
    gross_revenue: Decimal
    order_count: int = Field(ge=0)
    completed_order_count: int = Field(ge=0)
    cancelled_order_count: int = Field(ge=0)
    average_basket_amount: Decimal
    pickup_order_count: int = Field(ge=0)
    local_delivery_order_count: int = Field(ge=0)
    pickup_ratio_percent: float = Field(ge=0.0, le=100.0)
    local_delivery_ratio_percent: float = Field(ge=0.0, le=100.0)
    qr_scan_count: int = Field(ge=0)
    daily_trend: list[DailyRevenuePoint]


class BackShelfImpactResponse(BaseModel):
    """'Arka Raftan Sergile' ürünlerinin dönüşüm ve ek gelir raporu."""

    store_id: int
    start_date: date
    end_date: date
    back_shelf_product_count: int = Field(ge=0)
    total_views: int = Field(ge=0)
    cart_add_count: int = Field(ge=0)
    units_sold: int = Field(ge=0)
    order_count: int = Field(ge=0)
    completed_units_sold: int = Field(ge=0)
    back_shelf_revenue: Decimal
    total_store_revenue: Decimal
    revenue_share_percent: float = Field(ge=0.0, le=100.0)
    conversion_rate_percent: float = Field(ge=0.0, le=100.0)


class ProductInsightItem(BaseModel):
    """Ürün bazlı satış, dönüşüm ve stok devir hızı içgörü öğesi."""

    product_id: int
    name: str
    visibility_status: str
    price: Decimal
    stock_quantity: int = Field(ge=0)
    low_stock_threshold: int = Field(ge=0)
    period_views: int = Field(ge=0)
    units_sold: int = Field(ge=0)
    revenue: Decimal
    conversion_rate_percent: float = Field(ge=0.0, le=100.0)
    estimated_days_to_stockout: float | None = None
    insight_tags: list[str]
    recommendation: str | None = None
