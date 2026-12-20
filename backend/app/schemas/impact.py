"""Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CustomerImpactResponse(BaseModel):
    """Müşterinin çevresel ve yerel ekonomi etki kartı özeti."""

    pickup_orders_count: int = Field(ge=0, description="Tamamlanan veya aktif Gel-Al sipariş sayısı")
    prevented_cargo_co2_kg: float = Field(ge=0, description="Gel-Al ile önlenen tahmini kargo karbon salımı (kg CO₂)")
    local_spend_tl: float = Field(ge=0, description="Mahalle esnafında kalan toplam harcama (TL)")
    repaired_items_count: int = Field(ge=0, description="Tamamlanan tamir randevularıyla kurtarılan ürün adedi")
    waitlist_prevented_count: int = Field(ge=0, description="72 Saat Bekleme Listesi'nde vazgeçilen dürtüsel harcama adedi")
    waitlist_saved_tl: float = Field(ge=0, description="72 Saat Bekleme Listesi ile korunan bütçe (TL)")
    impact_badge: str
    summary_message: str


class MerchantImpactResponse(BaseModel):
    """Esnafın çevresel ve yerel ekonomi etki kartı özeti."""

    store_id: int
    store_name: str
    rescued_back_shelf_units: int = Field(ge=0, description="Arka raftan sergilenerek satılan ürün adedi")
    active_back_shelf_count: int = Field(ge=0, description="Şu anda arka rafta sergilenen aktif ürün sayısı")
    completed_repairs_count: int = Field(ge=0, description="Tamamlanan tamir/bakım hizmeti adedi")
    total_valid_orders_count: int = Field(ge=0, description="İptal edilmemiş toplam sipariş adedi")
    pickup_orders_count: int = Field(ge=0, description="Gel-Al teslimatlı sipariş adedi")
    pickup_ratio_percent: float = Field(ge=0, le=100, description="Yerel Gel-Al sipariş oranı (%)")
    prevented_cargo_co2_kg: float = Field(ge=0, description="Gel-Al ve tamirlerle önlenen tahmini karbon salımı (kg CO₂)")
    local_revenue_tl: float = Field(ge=0, description="Yerel ekonomide tutulan toplam ciro (TL)")
    impact_badge: str
    summary_message: str
