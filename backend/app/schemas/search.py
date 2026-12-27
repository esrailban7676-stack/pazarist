"""Konum (İl/İlçe/Mahalle) Referans, Esnaf Keşfi ve Çok Kriterli Ürün Arama Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.catalog import ProductResponse
from app.schemas.common import PaginatedResponse, StrictSchema
from app.schemas.store import (
    DeliveryOption,
    StorePrimaryCategoryItem,
    StoreScorecardResponse,
    StoreVerificationBadge,
)
from app.utils.sanitize import sanitize_plain_text

ProductSearchVisibility = Literal["vitrin", "arka_raf", "all"]
ProductSortOption = Literal["newest", "price_asc", "price_desc", "rating_desc"]
StoreDiscoverSort = Literal["rating", "popular", "newest", "preferred"]

SORT_LABEL_MAP: dict[ProductSortOption, str] = {
    "newest": "En Yeniler",
    "price_asc": "Fiyat: Artan",
    "price_desc": "Fiyat: Azalan",
    "rating_desc": "En Yüksek Mağaza Puanı",
}

DELIVERY_LABEL_MAP: dict[DeliveryOption, str] = {
    "gel_al": "Mağazadan Gel-Al",
    "yerel_teslimat": "Yerel Teslimat",
}

VISIBILITY_SEARCH_LABEL_MAP: dict[ProductSearchVisibility, str] = {
    "vitrin": "Ana Vitrin",
    "arka_raf": "Arka Raftan Sergile",
    "all": "Tümü (Ana Vitrin + Arka Raf)",
}


def _clean_optional_search_text(
    value: Any,
    *,
    field_label: str,
    max_len: int,
    min_len: int | None = None,
) -> Any:
    """Sorgu metinlerini XSS'e karşı temizler, boşsa None döndürür ve uzunluk sınırını doğrular."""
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    raw_stripped = value.strip()
    if not raw_stripped:
        return None
    if len(raw_stripped) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    cleaned = sanitize_plain_text(raw_stripped)
    if not cleaned:
        return None
    if min_len is not None and len(cleaned) < min_len:
        raise ValueError(f"{field_label} en az {min_len} karakter olmalıdır.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _normalize_optional_literal(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip().lower()
        return cleaned if cleaned else None
    return value


# ---------------------------------------------------------------------------
# 1. Konum Referans Yanıt Şemaları
# ---------------------------------------------------------------------------


class LocationCityItem(BaseModel):
    """İl seçici ve konum filtresi için il özeti."""

    city: str
    district_count: int = Field(default=0, ge=0)
    active_store_count: int = Field(default=0, ge=0)


class LocationDistrictItem(BaseModel):
    """İlçe seçici ve konum filtresi için ilçe özeti."""

    city: str
    district: str
    neighborhood_count: int = Field(default=0, ge=0)
    active_store_count: int = Field(default=0, ge=0)


class LocationNeighborhoodItem(BaseModel):
    """Mahalle seçici ve konum filtresi için mahalle özeti."""

    city: str
    district: str
    neighborhood: str
    active_store_count: int = Field(default=0, ge=0)


# ---------------------------------------------------------------------------
# 2. Ön Yüz Aktif Filtre Etiketi (Chips) Sözleşmesi
# ---------------------------------------------------------------------------


class ActiveFilterChip(BaseModel):
    """Mobil çekmece filtreleri ve aktif filtre etiketleri (chips) için standart sözleşme."""

    key: str
    label: str
    value: str
    removable: bool = True


# ---------------------------------------------------------------------------
# 3. Konum Bazlı Esnaf Keşfi Şemaları
# ---------------------------------------------------------------------------


class StoreDiscoverQuery(StrictSchema):
    """Konum bazlı yerel esnaf keşif sorgu parametreleri (`extra='forbid'`)."""

    city: str | None = Field(default=None, min_length=2, max_length=60, description="İl filtresi")
    district: str | None = Field(
        default=None, min_length=2, max_length=60, description="İlçe filtresi"
    )
    neighborhood: str | None = Field(
        default=None, min_length=2, max_length=60, description="Mahalle filtresi"
    )
    verified_only: bool = Field(
        default=True,
        description="Yalnızca doğrulanmış esnafları listeler",
    )
    delivery_type: DeliveryOption | None = Field(
        default=None,
        description="Teslimat seçeneği: 'gel_al' veya 'yerel_teslimat'",
    )
    q: str | None = Field(
        default=None,
        max_length=100,
        description="Mağaza adı veya sloganında arama terimi (maks. 100 karakter)",
    )
    category_id: int | None = Field(default=None, ge=1, description="Ana konu kategorisi filtresi")
    sort: StoreDiscoverSort = Field(
        default="rating",
        description="Sıralama ölçütü: 'rating' | 'popular' | 'newest' | 'preferred'",
    )
    page: int = Field(default=1, ge=1, description="Sayfa numarası (1'den başlar)")
    limit: int = Field(default=20, ge=1, le=50, description="Sayfa başına kayıt sayısı (maks. 50)")

    @field_validator("city", mode="before")
    @classmethod
    def sanitize_city(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="İl", min_len=2, max_len=60)

    @field_validator("district", mode="before")
    @classmethod
    def sanitize_district(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="İlçe", min_len=2, max_len=60)

    @field_validator("neighborhood", mode="before")
    @classmethod
    def sanitize_neighborhood(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="Mahalle", min_len=2, max_len=60)

    @field_validator("q", mode="before")
    @classmethod
    def sanitize_q(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="Arama terimi", max_len=100)

    @field_validator("delivery_type", mode="before")
    @classmethod
    def normalize_delivery_type(cls, value: Any) -> Any:
        return _normalize_optional_literal(value)

    @field_validator("sort", mode="before")
    @classmethod
    def normalize_sort(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "rating"
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


class StoreDiscoverLocation(BaseModel):
    """Keşif kartları için hafif konum özeti (yalnızca gerekli alanlar)."""

    city: str
    district: str
    neighborhood: str
    short_label: str
    full_label: str


class StoreDiscoverItem(BaseModel):
    """Esnaf keşif yanıtı kartı (yalnızca gerekli sütunlar, `SELECT *` yok)."""

    id: int
    name: str
    slug: str
    storefront_path: str
    tagline: str | None = None
    city: str
    district: str
    neighborhood: str
    location: StoreDiscoverLocation
    verification_badge: StoreVerificationBadge
    is_verified: bool
    logo_url: str | None = None
    delivery_options: list[DeliveryOption]
    active_product_count: int = Field(default=0, ge=0)
    showcase_product_count: int = Field(default=0, ge=0)
    back_shelf_product_count: int = Field(default=0, ge=0)
    average_rating: Decimal
    review_count: int = Field(default=0, ge=0)
    primary_category: StorePrimaryCategoryItem | None = None
    opens_at: str | None = None
    closes_at: str | None = None
    open_days: str | None = None
    sale_highlights: list[str] = Field(default_factory=list)
    scorecard: StoreScorecardResponse | None = None


class StoreDiscoverResponse(PaginatedResponse[StoreDiscoverItem]):
    """Sayfalı, filtre özetli ve boş durum önerili esnaf keşif yanıtı."""

    total_count: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    applied_filters: dict[str, Any]
    active_filter_chips: list[ActiveFilterChip] = Field(default_factory=list)
    empty_suggestion: str | None = None


# ---------------------------------------------------------------------------
# 4. Çok Kriterli Ürün Arama Şemaları
# ---------------------------------------------------------------------------


class ProductSearchQuery(StrictSchema):
    """Çok kriterli ürün arama ve filtreleme sorgu şeması (`extra='forbid'`)."""

    q: str | None = Field(
        default=None,
        max_length=100,
        description="Ürün adı, açıklaması veya arka raf notunda arama terimi (maks. 100 karakter)",
    )
    city: str | None = Field(default=None, min_length=2, max_length=60, description="İl filtresi")
    district: str | None = Field(
        default=None, min_length=2, max_length=60, description="İlçe filtresi"
    )
    neighborhood: str | None = Field(
        default=None, min_length=2, max_length=60, description="Mahalle filtresi"
    )
    category_id: int | None = Field(default=None, ge=1, description="Kategori kimliği")
    min_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Minimum fiyat (TL)",
    )
    max_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Maksimum fiyat (TL)",
    )
    visibility: ProductSearchVisibility = Field(
        default="all",
        description="Görünürlük tipi: 'vitrin' | 'arka_raf' | 'all'",
    )
    in_stock_only: bool = Field(
        default=False,
        description="True ise yalnızca stoğu 0'dan büyük ürünler listelenir",
    )
    verified_store_only: bool = Field(
        default=True,
        description="True ise yalnızca doğrulanmış esnafların ürünleri listelenir",
    )
    delivery_type: DeliveryOption | None = Field(
        default=None,
        description="Mağaza teslimat seçeneği: 'gel_al' | 'yerel_teslimat'",
    )
    sort: ProductSortOption = Field(
        default="newest",
        description="Sıralama ölçütü: 'newest' | 'price_asc' | 'price_desc' | 'rating_desc'",
    )
    page: int = Field(default=1, ge=1, description="Sayfa numarası (1'den başlar)")
    limit: int = Field(default=20, ge=1, le=50, description="Sayfa başına kayıt sayısı (maks. 50)")

    @field_validator("q", mode="before")
    @classmethod
    def sanitize_q(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="Arama terimi", max_len=100)

    @field_validator("city", mode="before")
    @classmethod
    def sanitize_city(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="İl", min_len=2, max_len=60)

    @field_validator("district", mode="before")
    @classmethod
    def sanitize_district(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="İlçe", min_len=2, max_len=60)

    @field_validator("neighborhood", mode="before")
    @classmethod
    def sanitize_neighborhood(cls, value: Any) -> Any:
        return _clean_optional_search_text(value, field_label="Mahalle", min_len=2, max_len=60)

    @field_validator("visibility", mode="before")
    @classmethod
    def normalize_visibility(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "all"
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("sort", mode="before")
    @classmethod
    def normalize_sort(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "newest"
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("delivery_type", mode="before")
    @classmethod
    def normalize_delivery_type(cls, value: Any) -> Any:
        return _normalize_optional_literal(value)

    @field_validator("sort", mode="before")
    @classmethod
    def normalize_sort(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "rating"
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def validate_price_range(self) -> "ProductSearchQuery":
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError(
                "Minimum fiyat, maksimum fiyattan büyük olamaz. "
                "Lütfen geçerli bir fiyat aralığı girin."
            )
        return self

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


class ProductSearchResponse(PaginatedResponse[ProductResponse]):
    """Sayfalı, aktif filtre etiketli ve boş durum önerili ürün arama yanıtı."""

    total_count: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    applied_filters: dict[str, Any]
    active_filter_chips: list[ActiveFilterChip] = Field(default_factory=list)
    empty_suggestion: str | None = None
