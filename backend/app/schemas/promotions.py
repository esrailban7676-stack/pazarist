"""Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PaginatedResponse, StrictSchema
from app.utils.sanitize import sanitize_plain_text

DiscountType = Literal["yuzde", "sabit_tutar"]
COUPON_CODE_RE = re.compile(r"^[A-Z0-9_-]{3,32}$")


def _clean_text(value: Any, *, field_label: str, min_len: int, max_len: int) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=False)
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} en az {min_len} karakter olmalıdır.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _clean_optional_text(value: Any, *, field_label: str, max_len: int) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=False)
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _normalize_coupon_code(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=False).upper()
    if not COUPON_CODE_RE.match(cleaned):
        raise ValueError(
            "Kupon kodu 3-32 karakter uzunluğunda olmalı ve yalnızca büyük harf, rakam, '-' veya '_' içermelidir."
        )
    return cleaned


# ---------------------------------------------------------------------------
# Şeffaf Fiyat Geçmişi Şemaları
# ---------------------------------------------------------------------------


class PriceHistoryEntryResponse(BaseModel):
    """Tekil fiyat değişim kaydı."""

    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    price: Decimal
    previous_price: Decimal | None = None
    changed_at: datetime


class ProductPriceHistoryResponse(BaseModel):
    """Son 30 gün şeffaf fiyat geçmişi ve sahte indirim denetimi yanıtı."""

    product_id: int
    product_name: str
    current_price: Decimal
    lowest_30d_price: Decimal
    previous_lowest_30d_price: Decimal | None = None
    highest_30d_price: Decimal
    is_discounted: bool
    discount_badge: str | None = None
    discount_percentage: float | None = None
    transparency_note: str
    history: list[PriceHistoryEntryResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Esnaf Sadakat Kuponu Şemaları
# ---------------------------------------------------------------------------


class CouponCreateRequest(StrictSchema):
    """Esnaf sadakat kuponu oluşturma isteği (`extra='forbid'`)."""

    code: str = Field(..., min_length=3, max_length=32, description="Benzersiz kupon kodu")
    discount_type: DiscountType = Field(
        ...,
        description="İndirim tipi: 'yuzde' veya 'sabit_tutar'",
    )
    discount_value: Decimal = Field(
        ...,
        gt=Decimal("0"),
        le=Decimal("100000.00"),
        decimal_places=2,
        description="İndirim oranı (%) veya sabit TL tutarı",
    )
    min_cart_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("1000000.00"),
        decimal_places=2,
        description="Kuponun uygulanabilmesi için gereken minimum sepet tutarı (TL)",
    )
    usage_limit: int = Field(
        ...,
        ge=1,
        le=100000,
        description="Kuponun toplam maksimum kullanım sayısı",
    )
    per_user_limit: int = Field(
        default=1,
        ge=1,
        le=100,
        description="Kullanıcı başına maksimum kullanım sayısı",
    )
    starts_at: datetime = Field(..., description="Kupon geçerlilik başlangıç tarihi (UTC)")
    ends_at: datetime = Field(..., description="Kupon geçerlilik bitiş tarihi (UTC)")

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: Any) -> Any:
        return _normalize_coupon_code(value)

    @field_validator("discount_type", mode="before")
    @classmethod
    def normalize_discount_type(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def validate_coupon_rules(self) -> "CouponCreateRequest":
        if self.discount_type == "yuzde" and self.discount_value > Decimal("90.00"):
            raise ValueError("Yüzde indirim oranı en fazla %90 olabilir.")
        if self.ends_at <= self.starts_at:
            raise ValueError("Kupon bitiş tarihi, başlangıç tarihinden sonra olmalıdır.")
        if self.per_user_limit > self.usage_limit:
            raise ValueError("Kullanıcı başına kullanım limiti toplam kullanım limitini aşamaz.")
        return self


class CouponResponse(BaseModel):
    """Kupon detay yanıtı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    code: str
    discount_type: DiscountType
    discount_value: Decimal
    min_cart_amount: Decimal
    usage_limit: int
    used_count: int
    remaining_uses: int
    per_user_limit: int
    starts_at: datetime
    ends_at: datetime
    is_active: bool
    is_currently_valid: bool
    created_at: datetime


class CouponListResponse(PaginatedResponse[CouponResponse]):
    """Sayfalı esnaf kupon listesi yanıtı."""


class CartApplyCouponRequest(StrictSchema):
    """Sepete kupon uygulama isteği (`extra='forbid'`)."""

    code: str = Field(..., min_length=3, max_length=32, description="Uygulanacak kupon kodu")
    store_id: int | None = Field(
        default=None,
        ge=1,
        description="Sepette birden fazla mağaza varsa kuponun uygulanacağı mağaza kimliği",
    )

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: Any) -> Any:
        return _normalize_coupon_code(value)


class CartApplyCouponResponse(BaseModel):
    """Sunucu tarafında hesaplanan kupon indirim özeti."""

    coupon_id: int
    coupon_code: str
    store_id: int
    store_name: str
    discount_type: DiscountType
    discount_value: Decimal
    min_cart_amount: Decimal
    subtotal: Decimal
    discount_amount: Decimal
    final_total: Decimal
    message: str


# ---------------------------------------------------------------------------
# Arka Raf Fırsat Paketi Şemaları
# ---------------------------------------------------------------------------


class BundleItemInput(StrictSchema):
    """Fırsat paketine eklenecek ürün kalemi (`extra='forbid'`)."""

    product_id: int = Field(..., ge=1, description="Pakete eklenecek ürün kimliği")
    quantity: int = Field(default=1, ge=1, le=20, description="Paket içindeki ürün adedi")


class BundleCreateRequest(StrictSchema):
    """Arka Raf Fırsat Paketi oluşturma isteği (`extra='forbid'`)."""

    title: str = Field(..., min_length=3, max_length=140, description="Fırsat paketi başlığı")
    description: str | None = Field(
        default=None,
        max_length=300,
        description="Paket açıklaması (opsiyonel)",
    )
    bundle_price: Decimal = Field(
        ...,
        gt=Decimal("0"),
        le=Decimal("1000000.00"),
        decimal_places=2,
        description="Paketin avantajlı toplam satış fiyatı (TL)",
    )
    items: list[BundleItemInput] = Field(
        ...,
        min_length=2,
        max_length=4,
        description="Paketi oluşturan 2–4 adet ürün listesi",
    )

    @field_validator("title", mode="before")
    @classmethod
    def sanitize_title(cls, value: Any) -> Any:
        return _clean_text(value, field_label="Paket başlığı", min_len=3, max_len=140)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Paket açıklaması", max_len=300)

    @model_validator(mode="after")
    def validate_unique_products(self) -> "BundleCreateRequest":
        product_ids = [item.product_id for item in self.items]
        if len(set(product_ids)) != len(product_ids):
            raise ValueError("Bir fırsat paketinde aynı ürün birden fazla kez yer alamaz.")
        return self


class BundleItemResponse(BaseModel):
    """Fırsat paketi içindeki ürün kalemi yanıtı."""

    product_id: int
    product_name: str
    product_slug: str
    visibility_status: str
    unit_price: Decimal
    quantity: int
    stock_quantity: int
    cover_image_url: str | None = None


class BundleResponse(BaseModel):
    """Arka Raf Fırsat Paketi yanıtı."""

    id: int
    store_id: int
    store_name: str
    store_slug: str
    title: str
    description: str | None = None
    bundle_price: Decimal
    regular_total_price: Decimal
    savings_amount: Decimal
    savings_percentage: float
    is_active: bool
    is_in_stock: bool
    items: list[BundleItemResponse]
    created_at: datetime


class BundleListResponse(PaginatedResponse[BundleResponse]):
    """Sayfalı Arka Raf Fırsat Paketi listesi yanıtı."""
