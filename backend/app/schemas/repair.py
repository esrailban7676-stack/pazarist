"""Yerel Tamir / Bakım / Tadilat Hizmetleri ve Randevu Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text

RepairAppointmentStatus = Literal["talep_edildi", "onaylandi", "tamamlandi", "iptal_edildi"]
RepairAppointmentStatusUpdate = Literal["onaylandi", "tamamlandi", "iptal_edildi"]


class RepairServiceCreateRequest(StrictSchema):
    """Esnafın yeni tamir / bakım / tadilat hizmeti oluşturma isteği."""

    title: str = Field(min_length=3, max_length=150, description="Hizmet başlığı")
    category_id: int = Field(ge=1, description="Hizmetin bağlı olduğu kategori kimliği")
    estimated_min_price: Decimal = Field(ge=0, le=Decimal("999999.99"), description="Tahmini minimum ücret (TL)")
    estimated_max_price: Decimal = Field(ge=0, le=Decimal("999999.99"), description="Tahmini maksimum ücret (TL)")
    turnaround_days: int = Field(default=3, ge=1, le=90, description="Tahmini teslim süresi (gün)")
    description: str | None = Field(default=None, max_length=1000, description="Hizmet açıklaması")
    is_active: bool = Field(default=True, description="Hizmet yayında mı?")

    @field_validator("title", "description")
    @classmethod
    def sanitize_text_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_plain_text(value)
        return cleaned or None

    @model_validator(mode="after")
    def validate_price_range(self) -> "RepairServiceCreateRequest":
        if self.estimated_max_price < self.estimated_min_price:
            raise ValueError("Tahmini maksimum ücret, minimum ücretten küçük olamaz.")
        return self


class RepairServiceUpdateRequest(StrictSchema):
    """Esnafın mevcut tamir hizmetini güncelleme isteği."""

    title: str | None = Field(default=None, min_length=3, max_length=150)
    category_id: int | None = Field(default=None, ge=1)
    estimated_min_price: Decimal | None = Field(default=None, ge=0, le=Decimal("999999.99"))
    estimated_max_price: Decimal | None = Field(default=None, ge=0, le=Decimal("999999.99"))
    turnaround_days: int | None = Field(default=None, ge=1, le=90)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = Field(default=None)

    @field_validator("title", "description")
    @classmethod
    def sanitize_text_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_plain_text(value)
        return cleaned or None

    @model_validator(mode="after")
    def validate_partial_price_range(self) -> "RepairServiceUpdateRequest":
        if (
            self.estimated_min_price is not None
            and self.estimated_max_price is not None
            and self.estimated_max_price < self.estimated_min_price
        ):
            raise ValueError("Tahmini maksimum ücret, minimum ücretten küçük olamaz.")
        return self


class RepairServiceResponse(BaseModel):
    """Tamir / bakım hizmeti yanıtı (mağaza ve konum bilgisiyle)."""

    id: int
    store_id: int
    store_name: str
    store_slug: str
    store_city: str
    store_district: str
    store_neighborhood: str
    store_verified: bool
    category_id: int
    category_name: str
    title: str
    estimated_min_price: float
    estimated_max_price: float
    turnaround_days: int
    description: str | None = None
    is_active: bool
    created_at: datetime


class RepairAppointmentCreateRequest(StrictSchema):
    """Müşterinin tamir randevusu oluşturma isteği."""

    item_description: str = Field(
        min_length=5,
        max_length=500,
        description="Tamir edilecek ürün ve arıza/bakım açıklaması",
    )
    preferred_date: date = Field(description="Tercih edilen teslim/randevu tarihi (YYYY-AA-GG)")

    @field_validator("item_description")
    @classmethod
    def sanitize_item_desc(cls, value: str) -> str:
        cleaned = sanitize_plain_text(value)
        if len(cleaned) < 5:
            raise ValueError("Lütfen ürün ve tamir ihtiyacını en az 5 karakterle açıklayın.")
        return cleaned

    @field_validator("preferred_date")
    @classmethod
    def validate_preferred_date(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("Randevu tarihi bugünden önceki bir tarih olamaz.")
        return value


class RepairAppointmentStatusRequest(StrictSchema):
    """Esnafın tamir randevusu durumunu güncelleme isteği."""

    status: RepairAppointmentStatusUpdate = Field(
        description="Yeni randevu durumu: onaylandi | tamamlandi | iptal_edildi"
    )
    merchant_note: str | None = Field(
        default=None,
        max_length=300,
        description="Esnafın müşteriye kısa notu (opsiyonel)",
    )

    @field_validator("merchant_note")
    @classmethod
    def sanitize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_plain_text(value)
        return cleaned or None


class RepairAppointmentResponse(BaseModel):
    """Tamir randevusu yanıtı."""

    id: int
    service_id: int
    service_title: str
    user_id: int
    customer_name: str
    store_id: int
    store_name: str
    store_slug: str
    item_description: str
    preferred_date: date
    status: RepairAppointmentStatus
    status_label: str
    merchant_note: str | None = None
    estimated_min_price: float
    estimated_max_price: float
    created_at: datetime
    updated_at: datetime
