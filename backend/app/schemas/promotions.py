"""Faz 12 — Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri Pydantic şemaları."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalog import PriceFreshnessStatus, ProductPriceTrend
from app.schemas.common import PaginatedResponse, StrictSchema
from app.utils.sanitize import sanitize_plain_text

CouponDiscountType = Literal["yuzde", "sabit_tutar"]
COUPON_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{3,32}$")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean_required(value: Any, *, label: str, min_len: int, max_len: int) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value)
    if len(cleaned) < min_len:
        raise ValueError(f"{label} en az {min_len} karakter olmalıdır.")
    if len(cleaned) > max_len:
        raise ValueError(f"{label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _clean_optional(value: Any, *, label: str, max_len: int) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value)
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"{label} en fazla {max_len} karakter olabilir.")
    return cleaned


# ---------------------------------------------------------------------------
# Şeffaf Fiyat Geçmişi Şemaları
# ---------------------------------------------------------------------------


class PriceHistoryPointResponse(BaseModel):
    """Tekil fiyat değişim noktası."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    price: Decimal
    previous_price: Decimal | None = None
    changed_at: datetime


class ProductPriceHistoryResponse(BaseModel):
    """Son 30 gün şeffaf fiyat geçmişi ve sahte indirim denetimi yanıtı."""

    product_id: int
    product_name: str
    current_price: Decimal
    lowest_30d_price: Decimal
    highest_30d_price: Decimal
    reference_lowest_30d_price: Decimal | None = None
    previous_price: Decimal | None = None
    is_discounted: bool = False
    discount_badge: str | None = None
    discount_percent: int = Field(default=0, ge=0, le=100)
    fake_discount_detected: bool = False
    transparency_note: str
    days: int = 30
    price_updated_at: datetime | None = None
    price_freshness: PriceFreshnessStatus = "guncel"
    price_trend: ProductPriceTrend = Field(default_factory=ProductPriceTrend)
    history: list[PriceHistoryPointResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Esnaf Sadakat Kuponu Şemaları
# ---------------------------------------------------------------------------


class CouponCreateRequest(StrictSchema):
    """Esnaf sadakat kuponu oluşturma isteği (`extra='forbid'`)."""

    code: str = Field(..., min_length=3, max_length=32, description="Kupon kodu (örn. MAHALLE10)")
    title: str | None = Field(default=None, max_length=120, description="Kampanya başlığı")
    discount_type: CouponDiscountType = Field(
        ..., description="İndirim tipi: yuzde | sabit_tutar"
    )
    discount_value: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Yüzde oranı (1-100) veya sabit TL tutarı",
    )
    min_cart_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Kuponun geçerli olacağı minimum sepet tutarı (TL)",
    )
    usage_limit: int | None = Field(
        default=None,
        ge=1,
        le=100_000,
        description="Toplam maksimum kullanım adedi (boş bırakılırsa sınırsız)",
    )
    per_user_limit: int = Field(
        default=1,
        ge=1,
        le=100,
        description="Kullanıcı başına maksimum kullanım hakkı",
    )
    starts_at: datetime = Field(..., description="Kupon başlangıç tarihi (UTC)")
    expires_at: datetime = Field(..., description="Kupon bitiş tarihi (UTC)")

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        normalized = sanitize_plain_text(value).upper().replace(" ", "")
        if not COUPON_CODE_PATTERN.match(normalized):
            raise ValueError(
                "Kupon kodu 3-32 karakter uzunluğunda olmalı; yalnızca büyük harf, rakam, '-' ve '_' içerebilir."
            )
        return normalized

    @field_validator("title", mode="before")
    @classmethod
    def sanitize_title(cls, value: Any) -> Any:
        return _clean_optional(value, label="Kupon başlığı", max_len=120)

    @field_validator("discount_type", mode="before")
    @classmethod
    def normalize_discount_type(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def validate_coupon_rules(self) -> "CouponCreateRequest":
        if self.discount_type == "yuzde" and self.discount_value > Decimal("100"):
            raise ValueError("Yüzde indirim oranı en fazla %100 olabilir.")
        starts = _ensure_utc(self.starts_at)
        expires = _ensure_utc(self.expires_at)
        if expires <= starts:
            raise ValueError("Kupon bitiş tarihi başlangıç tarihinden sonra olmalıdır.")
        self.starts_at = starts
        self.expires_at = expires
        return self


class CouponResponse(BaseModel):
    """Esnaf kupon yönetim yanıtı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    code: str
    title: str | None = None
    discount_type: CouponDiscountType
    discount_value: Decimal
    min_cart_amount: Decimal
    usage_limit: int | None = None
    per_user_limit: int
    used_count: int
    starts_at: datetime
    expires_at: datetime
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CouponListResponse(PaginatedResponse[CouponResponse]):
    """Sayfalı kupon listesi yanıtı."""


class CartApplyCouponRequest(StrictSchema):
    """Sepete kupon kodu uygulama isteği (`extra='forbid'`)."""

    code: str = Field(..., min_length=3, max_length=32, description="Uygulanacak kupon kodu")
    store_id: int | None = Field(
        default=None,
        ge=1,
        description="Sepette birden fazla mağaza varsa kuponun uygulanacağı mağaza kimliği",
    )

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        normalized = sanitize_plain_text(value).upper().replace(" ", "")
        if not normalized:
            raise ValueError("Lütfen geçerli bir kupon kodu girin.")
        return normalized


class CartApplyCouponResponse(BaseModel):
    """Sunucu tarafında doğrulanmış ve hesaplanmış kupon indirim özeti."""

    valid: bool = True
    coupon_id: int
    coupon_code: str
    store_id: int
    store_name: str
    discount_type: CouponDiscountType
    discount_value: Decimal
    subtotal_amount: Decimal
    discount_amount: Decimal
    final_amount: Decimal
    message: str


# ---------------------------------------------------------------------------
# Arka Raf Fırsat Paketleri Şemaları
# ---------------------------------------------------------------------------


class BundleItemInput(StrictSchema):
    """Fırsat paketi içindeki ürün kalemi girdisi."""

    product_id: int = Field(..., ge=1)
    quantity: int = Field(default=1, ge=1, le=20)


class BundleCreateRequest(StrictSchema):
    """Esnafın 2-4 ürünü birleştirerek Arka Raf Fırsat Paketi oluşturma isteği."""

    title: str = Field(..., min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    bundle_price: Decimal = Field(..., gt=Decimal("0"), max_digits=10, decimal_places=2)
    items: list[BundleItemInput] = Field(..., min_length=2, max_length=4)

    @field_validator("title", mode="before")
    @classmethod
    def sanitize_title(cls, value: Any) -> Any:
        return _clean_required(value, label="Paket başlığı", min_len=3, max_len=150)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional(value, label="Paket açıklaması", max_len=500)

    @model_validator(mode="after")
    def ensure_unique_products(self) -> "BundleCreateRequest":
        product_ids = [item.product_id for item in self.items]
        if len(set(product_ids)) != len(product_ids):
            raise ValueError("Aynı ürün bir fırsat paketine birden fazla kez eklenemez.")
        return self


class BundleItemResponse(BaseModel):
    """Fırsat paketi ürün kalemi yanıtı."""

    product_id: int
    product_name: str
    product_slug: str
    unit_price: Decimal
    quantity: int
    stock_quantity: int
    visibility_status: str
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
    normal_total_price: Decimal
    savings_amount: Decimal
    savings_percent: int = Field(ge=0, le=100)
    available_stock: int = Field(ge=0)
    is_in_stock: bool
    is_active: bool
    items: list[BundleItemResponse]
    created_at: datetime


class BundleListResponse(PaginatedResponse[BundleResponse]):
    """Sayfalı fırsat paketi listesi yanıtı."""
