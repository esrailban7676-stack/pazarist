"""Ürün Kataloğu, Kategori Hiyerarşisi, Stok Takibi ve Görsel Yükleme Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PaginatedResponse, StrictSchema
from app.utils.sanitize import sanitize_plain_text

VisibilityStatus = Literal["vitrin", "arka_raf", "taslak", "pasif"]
PublicVisibilityFilter = Literal["vitrin", "arka_raf"]
CategoryViewMode = Literal["tree", "flat"]
StockStatusCode = Literal["in_stock", "low_stock", "out_of_stock"]
StockStatusTR = Literal["stokta", "az_kaldi", "tukendi"]
PriceFreshnessStatus = Literal["guncel", "kontrol_edilmeli", "eski"]
PriceTrendDirection = Literal["down", "up", "flat"]

VISIBILITY_BADGE_MAP: dict[str, tuple[str, str]] = {
    "vitrin": ("Ana Vitrin", "showcase"),
    "arka_raf": ("Arka Raftan Sergile", "back_shelf"),
    "taslak": ("Taslak", "draft"),
    "pasif": ("Pasif", "inactive"),
}


def _clean_required_text(
    value: Any,
    *,
    field_label: str,
    min_len: int,
    max_len: int,
    allow_newlines: bool = False,
) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=allow_newlines)
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} en az {min_len} karakter olmalıdır.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _clean_optional_text(
    value: Any,
    *,
    field_label: str,
    max_len: int,
    allow_newlines: bool = False,
) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=allow_newlines)
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


# ---------------------------------------------------------------------------
# Kategori Şemaları
# ---------------------------------------------------------------------------


class CategoryCreateRequest(StrictSchema):
    """Admin yeni kategori oluşturma isteği (`extra='forbid'`)."""

    name: str = Field(..., min_length=2, max_length=100, description="Kategori adı")
    parent_id: int | None = Field(
        default=None, ge=1, description="Üst kategori kimliği (kök kategori için boş bırakın)"
    )
    description: str | None = Field(default=None, max_length=255, description="Kategori açıklaması")
    display_order: int = Field(default=0, ge=0, le=10000, description="Görüntüleme sırası")
    is_active: bool = Field(default=True, description="Kategorinin aktif olup olmadığı")

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Kategori adı", min_len=2, max_len=100)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Kategori açıklaması", max_len=255)


class CategoryUpdateRequest(StrictSchema):
    """Admin kategori güncelleme isteği (`extra='forbid'`)."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    parent_id: int | None = Field(default=None, ge=1)
    description: str | None = Field(default=None, max_length=255)
    display_order: int | None = Field(default=None, ge=0, le=10000)
    is_active: bool | None = Field(default=None)
    regenerate_slug: bool = Field(
        default=False,
        description="Kategori adı değiştiğinde URL slug'ının yenilenip yenilenmeyeceği",
    )

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="Kategori adı", min_len=2, max_len=100)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Kategori açıklaması", max_len=255)

    @model_validator(mode="after")
    def ensure_has_updates(self) -> "CategoryUpdateRequest":
        editable = self.model_fields_set - {"regenerate_slug"}
        if not editable:
            raise ValueError("Güncellemek için en az bir kategori alanı göndermelisiniz.")
        return self


class CategoryResponse(BaseModel):
    """Düz kategori yanıt şeması."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None = None
    name: str
    slug: str
    description: str | None = None
    display_order: int
    is_active: bool
    created_at: datetime


class CategoryTreeResponse(CategoryResponse):
    """Hiyerarşik kategori ağacı düğüm şeması."""

    children: list["CategoryTreeResponse"] = Field(default_factory=list)


CategoryTreeResponse.model_rebuild()


# ---------------------------------------------------------------------------
# Ürün CRUD, Görünürlük ve Stok Şemaları
# ---------------------------------------------------------------------------


class ProductCreateRequest(StrictSchema):
    """Esnaf yeni ürün ekleme isteği (`extra='forbid'`)."""

    category_id: int = Field(..., ge=1, description="Ürünün bağlı olduğu kategori kimliği")
    name: str = Field(..., min_length=2, max_length=150, description="Ürün adı")
    description: str | None = Field(default=None, max_length=3000, description="Ürün açıklaması")
    price: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=10,
        decimal_places=2,
        description="Ürün satış fiyatı (TL, 0'dan büyük olmalıdır)",
    )
    stock_quantity: int = Field(
        default=0, ge=0, le=1_000_000, description="Mevcut stok adedi (0 veya pozitif)"
    )
    low_stock_threshold: int = Field(
        default=3,
        ge=0,
        le=10_000,
        description="Kritik stok uyarı eşiği (varsayılan 3)",
    )
    visibility_status: VisibilityStatus = Field(
        default="vitrin",
        description="Ürün görünürlüğü: vitrin | arka_raf | taslak | pasif",
    )
    shelf_note: str | None = Field(
        default=None,
        max_length=255,
        description="Arka Raftan Sergile ürünler için opsiyonel fırsat / raf notu",
    )
    is_suspendable: bool = Field(
        default=False,
        description="Ürünün Askıda Mahalle dayanışma sistemine uygun olup olmadığı",
    )

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Ürün adı", min_len=2, max_len=150)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Ürün açıklaması", max_len=3000, allow_newlines=True
        )

    @field_validator("shelf_note", mode="before")
    @classmethod
    def sanitize_shelf_note(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Arka raf notu", max_len=255)

    @field_validator("visibility_status", mode="before")
    @classmethod
    def normalize_visibility(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class ProductUpdateRequest(StrictSchema):
    """Esnaf ürün güncelleme isteği (`extra='forbid'`)."""

    category_id: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=3000)
    price: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    )
    stock_quantity: int | None = Field(default=None, ge=0, le=1_000_000)
    low_stock_threshold: int | None = Field(default=None, ge=0, le=10_000)
    visibility_status: VisibilityStatus | None = Field(default=None)
    shelf_note: str | None = Field(default=None, max_length=255)
    is_suspendable: bool | None = Field(
        default=None,
        description="Ürünün Askıda Mahalle dayanışma sistemine uygun olup olmadığı",
    )
    regenerate_slug: bool = Field(
        default=False,
        description="Ürün adı değiştiğinde ürün URL slug'ının yenilenip yenilenmeyeceği",
    )

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="Ürün adı", min_len=2, max_len=150)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Ürün açıklaması", max_len=3000, allow_newlines=True
        )

    @field_validator("shelf_note", mode="before")
    @classmethod
    def sanitize_shelf_note(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Arka raf notu", max_len=255)

    @field_validator("visibility_status", mode="before")
    @classmethod
    def normalize_visibility(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def ensure_has_updates(self) -> "ProductUpdateRequest":
        editable = self.model_fields_set - {"regenerate_slug"}
        if not editable:
            raise ValueError("Güncellemek için en az bir ürün bilgisi göndermelisiniz.")
        return self


class ProductVisibilityUpdateRequest(StrictSchema):
    """Ürünü tek tıkla Ana Vitrin ↔ Arka Raftan Sergile ↔ Taslak ↔ Pasif arasında taşıma isteği."""

    visibility_status: VisibilityStatus = Field(
        ...,
        description="Yeni görünürlük durumu: vitrin | arka_raf | taslak | pasif",
    )
    shelf_note: str | None = Field(
        default=None,
        max_length=255,
        description="Arka Raftan Sergile geçişinde opsiyonel fırsat / raf notu",
    )

    @field_validator("visibility_status", mode="before")
    @classmethod
    def normalize_visibility(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("shelf_note", mode="before")
    @classmethod
    def sanitize_shelf_note(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Arka raf notu", max_len=255)


class ProductStockUpdateRequest(StrictSchema):
    """Gerçek zamanlı stok artırma/azaltma veya doğrudan değer atama isteği (`extra='forbid'`)."""

    stock_quantity: int | None = Field(
        default=None,
        ge=0,
        le=1_000_000,
        description="Doğrudan atanacak yeni stok adedi (0 veya pozitif)",
    )
    delta: int | None = Field(
        default=None,
        ge=-1_000_000,
        le=1_000_000,
        description="Mevcut stoğa eklenecek (+) veya düşülecek (-) değişim miktarı",
    )
    low_stock_threshold: int | None = Field(
        default=None,
        ge=0,
        le=10_000,
        description="Opsiyonel kritik stok uyarı eşiği",
    )

    @model_validator(mode="after")
    def validate_stock_action(self) -> "ProductStockUpdateRequest":
        if self.stock_quantity is not None and self.delta is not None:
            raise ValueError(
                "'stock_quantity' ve 'delta' alanları aynı anda gönderilemez. "
                "Doğrudan stok atamak için 'stock_quantity', artırma/azaltma için 'delta' kullanın."
            )
        if (
            self.stock_quantity is None
            and self.delta is None
            and self.low_stock_threshold is None
        ):
            raise ValueError(
                "Stok güncellemek için 'stock_quantity', 'delta' veya 'low_stock_threshold' "
                "alanlarından en az birini göndermelisiniz."
            )
        return self


# ---------------------------------------------------------------------------
# Ürün ve Görsel Yanıt Şemaları (Responsive Ön Yüz Kartlarına Hazır)
# ---------------------------------------------------------------------------


class ProductImageResponse(BaseModel):
    """Çok boyutlu optimize WebP ürün görseli ve erişilebilirlik alt metni."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    thumb_url: str
    card_url: str
    detail_url: str
    alt_text: str
    is_cover: bool
    display_order: int
    created_at: datetime


class ProductVisibilityBadge(BaseModel):
    """Ön yüz ürün kartları için görünürlük rozeti sözleşmesi."""

    status: VisibilityStatus
    label: str
    badge_code: str


class ProductStockInfo(BaseModel):
    """Ön yüz stok ve 'Tükendi' / 'Kritik Stok' durum rozeti sözleşmesi."""

    stock_quantity: int = Field(ge=0)
    low_stock_threshold: int = Field(ge=0)
    is_out_of_stock: bool
    is_low_stock: bool
    status_code: StockStatusCode
    status_label: str


class ProductCategorySummary(BaseModel):
    """Ürün kartlarında gösterilecek özet kategori bilgisi."""

    id: int
    name: str
    slug: str


class ProductStoreSummary(BaseModel):
    """Ürün kartlarında gösterilecek özet mağaza bilgisi."""

    id: int
    name: str
    slug: str
    storefront_path: str
    city: str
    district: str
    neighborhood: str
    is_verified: bool


class ProductPriceTrend(BaseModel):
    """Son 30 gün içindeki fiyat eğilimi (sahte indirim korumalı)."""

    direction: PriceTrendDirection = "flat"
    percent: float = 0.0


class ProductResponse(BaseModel):
    """Responsive ürün kartları ve ürün detay sayfası için eksiksiz ürün yanıtı."""

    id: int
    store_id: int
    category_id: int
    name: str
    slug: str
    description: str | None = None
    price: Decimal
    price_updated_at: datetime | None = None
    price_freshness: PriceFreshnessStatus = "guncel"
    price_trend: ProductPriceTrend = Field(default_factory=ProductPriceTrend)
    stock_quantity: int = Field(ge=0)
    low_stock_threshold: int = Field(ge=0)
    is_out_of_stock: bool
    is_low_stock: bool
    stock_status: StockStatusTR = "stokta"
    stock_status_code: StockStatusCode
    stock_status_label: str
    stock_info: ProductStockInfo
    visibility_status: VisibilityStatus
    visibility_badge: ProductVisibilityBadge
    shelf_note: str | None = None
    is_suspendable: bool = False
    view_count: int = Field(ge=0)
    is_discounted: bool = False
    discount_badge: str | None = None
    lowest_30d_price: Decimal | None = None
    category: ProductCategorySummary | None = None
    store: ProductStoreSummary | None = None
    cover_image: ProductImageResponse | None = None
    images: list[ProductImageResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProductListResponse(PaginatedResponse[ProductResponse]):
    """Zorunlu sayfalanmış ürün liste yanıtı."""


def build_visibility_badge(status_value: str) -> ProductVisibilityBadge:
    """Ürün görünürlük durum kodundan ön yüz rozet nesnesi üretir."""
    normalized: VisibilityStatus = (
        status_value
        if status_value in ("vitrin", "arka_raf", "taslak", "pasif")
        else "taslak"
    )
    label, code = VISIBILITY_BADGE_MAP[normalized]
    return ProductVisibilityBadge(
        status=normalized,
        label=label,
        badge_code=code,
    )


def build_stock_info(*, stock_quantity: int, low_stock_threshold: int) -> ProductStockInfo:
    """Stok miktarı ve eşiğinden 'Tükendi' / 'Kritik Stok' / 'Stokta Var' durumunu hesaplar."""
    qty = max(0, int(stock_quantity))
    threshold = max(0, int(low_stock_threshold))
    if qty == 0:
        return ProductStockInfo(
            stock_quantity=qty,
            low_stock_threshold=threshold,
            is_out_of_stock=True,
            is_low_stock=True,
            status_code="out_of_stock",
            status_label="Tükendi",
        )
    if qty <= threshold:
        return ProductStockInfo(
            stock_quantity=qty,
            low_stock_threshold=threshold,
            is_out_of_stock=False,
            is_low_stock=True,
            status_code="low_stock",
            status_label="Kritik Stok",
        )
    return ProductStockInfo(
        stock_quantity=qty,
        low_stock_threshold=threshold,
        is_out_of_stock=False,
        is_low_stock=False,
        status_code="in_stock",
        status_label="Stokta Var",
    )
