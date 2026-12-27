"""Mahallede Var mı? Ters Talep ve Esnaf Teklif Eşleştirme Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text

DemandUrgency = Literal["normal", "bugun_lazim"]
DemandStatus = Literal["acik", "karsilandi", "kapali", "suresi_doldu"]
OfferStatus = Literal["beklemede", "kabul_edildi", "reddedildi"]


class DemandCreateRequest(StrictSchema):
    """Müşterinin yeni ters ihtiyaç talebi oluşturma isteği."""

    title: str = Field(
        min_length=5,
        max_length=120,
        description="Aranan ürün başlığı (5-120 karakter)",
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="İhtiyaç detayı, marka/ölçü/özellik beklentisi",
    )
    category_id: int | None = Field(default=None, ge=1, description="İlgili kategori ID")
    city: str = Field(min_length=2, max_length=60, description="İl")
    district: str = Field(min_length=2, max_length=60, description="İlçe")
    neighborhood: str = Field(min_length=2, max_length=60, description="Mahalle")
    max_budget: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Maksimum bütçe (TL)",
    )
    urgency: DemandUrgency = Field(
        default="normal",
        description="Aciliyet: normal | bugun_lazim",
    )

    @field_validator("title", "city", "district", "neighborhood")
    @classmethod
    def sanitize_short_fields(cls, value: str) -> str:
        cleaned = sanitize_plain_text(value, allow_newlines=False)
        if not cleaned:
            raise ValueError("Bu alan boş bırakılamaz.")
        return cleaned

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_plain_text(value, allow_newlines=True) or None


class DemandResponse(BaseModel):
    """İhtiyaç talebi standart yanıt şeması."""

    id: int
    user_id: int | None = Field(default=None, description="Herkese açık panoda gizlenir")
    title: str
    description: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    category_slug: str | None = None
    city: str
    district: str
    neighborhood: str
    max_budget: Decimal | None = None
    urgency: str
    status: str
    offer_count: int = 0
    same_neighborhood: bool | None = None
    already_offered: bool | None = None
    requester_name: str | None = Field(default=None, description="Kısaltılmış ad: 'Ayşe K.'")
    is_mine: bool = False
    offers: list["MerchantOfferResponse"] = Field(
        default_factory=list,
        description="Yalnızca talep sahibine (tümü) ve teklifi veren esnafa (kendi teklifi) gösterilir",
    )
    expires_at: datetime
    created_at: datetime


class MerchantOfferCreateRequest(StrictSchema):
    """Doğrulanmış esnafın ihtiyaç talebine teklif gönderme isteği."""

    product_id: int | None = Field(
        default=None,
        ge=1,
        description="Varsa arka raftan veya vitrinden bağlanacak ürün ID",
    )
    offered_price: Decimal = Field(
        gt=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Teklif edilen fiyat (TL)",
    )
    pickup_ready_minutes: int = Field(
        ge=5,
        le=2880,
        description="Gel-Al veya teslimat için hazır olma süresi (dakika)",
    )
    note: str | None = Field(
        default=None,
        max_length=500,
        description="Esnafın özel stok veya ürün durum notu",
    )

    @field_validator("note")
    @classmethod
    def sanitize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_plain_text(value, allow_newlines=True)
        return cleaned or None


class MerchantOfferUpdateRequest(StrictSchema):
    """Esnafın bekleyen teklifini değiştirme isteği."""

    offered_price: Decimal = Field(gt=Decimal("0"), max_digits=10, decimal_places=2)
    pickup_ready_minutes: int = Field(ge=5, le=2880)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def sanitize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_plain_text(value, allow_newlines=True) or None


class MerchantOfferResponse(BaseModel):
    """Esnaf teklif kartı ve karşılaştırma yanıt şeması."""

    id: int
    demand_id: int
    store_id: int
    store_name: str
    store_slug: str
    store_city: str
    store_district: str
    store_neighborhood: str
    store_address: str | None = None
    store_category_slug: str | None = None
    same_neighborhood: bool
    product_id: int | None = None
    product_name: str | None = None
    product_visibility: str | None = None
    offered_price: Decimal
    pickup_ready_minutes: int
    note: str | None = None
    status: str
    created_at: datetime


class OfferAcceptResponse(BaseModel):
    """Teklif onaylandıktan sonra yönlendirme bilgisini içeren yanıt şeması."""

    offer: MerchantOfferResponse
    demand_status: str
    store_slug: str
    product_id: int | None = None
    redirect_url: str


DemandResponse.model_rebuild()
