"""Askıda Mahalle sosyal dayanışma ve Yerel Topluluk Koleksiyonları Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import PaginationMeta, StrictSchema
from app.utils.sanitize import sanitize_plain_text

SuspendedItemStatus = Literal["active", "completed", "cancelled"]
RedemptionStatus = Literal["pending", "redeemed", "expired", "cancelled"]


def _clean_text(
    value: Any,
    *,
    field_label: str,
    min_len: int | None = None,
    max_len: int,
    allow_newlines: bool = False,
) -> Any:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=allow_newlines)
    if min_len is not None and len(cleaned) < min_len:
        raise ValueError(f"{field_label} en az {min_len} karakter olmalıdır.")
    if not cleaned and min_len is None:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


# ---------------------------------------------------------------------------
# Askıda Mahalle Şemaları
# ---------------------------------------------------------------------------


class SuspendProductRequest(StrictSchema):
    """Askıya ürün bırakma isteği (`POST /api/v1/askida`)."""

    product_id: int = Field(..., ge=1, description="Askıya bırakılacak ürün kimliği")
    quantity: int = Field(default=1, ge=1, le=20, description="Askıya bırakılacak adet (1-20)")
    is_anonymous: bool = Field(
        default=True,
        description="Bağışçı kimliğinin panoda anonim gösterilip gösterilmeyeceği",
    )


class RedeemAskidaRequest(StrictSchema):
    """Esnafın tek kullanımlık teslim kodunu doğrulama isteği."""

    claim_code: str = Field(
        ...,
        min_length=6,
        max_length=24,
        description="Komşunun paylaştığı tek kullanımlık teslim kodu",
    )

    @field_validator("claim_code", mode="before")
    @classmethod
    def normalize_claim_code(cls, value: Any) -> Any:
        if isinstance(value, str):
            return sanitize_plain_text(value).strip().upper()
        return value


class AskidaStoreSummary(BaseModel):
    """Askıda ürün kartında gösterilen mağaza özeti."""

    id: int
    name: str
    slug: str
    city: str
    district: str
    neighborhood: str
    address: str | None = None


class AskidaProductSummary(BaseModel):
    """Askıda ürün kartında gösterilen ürün özeti."""

    id: int
    name: str
    slug: str
    price: Decimal
    cover_image_url: str | None = None


class SuspendedItemResponse(BaseModel):
    """Askıda Mahalle panosunda listelenen şeffaf dayanışma kalemi."""

    id: int
    store_id: int
    product_id: int
    donor_display: str
    is_anonymous: bool
    quantity_total: int = Field(ge=1)
    quantity_remaining: int = Field(ge=0)
    status: SuspendedItemStatus
    created_at: datetime
    store: AskidaStoreSummary
    product: AskidaProductSummary


class AskidaNeighborhoodSummary(BaseModel):
    """Filtrelenen bölgedeki şeffaf askıda ürün sayaç özeti."""

    total_active_pools: int = Field(ge=0)
    total_available_units: int = Field(ge=0)
    total_shared_units: int = Field(ge=0)


class AskidaListResponse(BaseModel):
    """Sayfalı Askıda Mahalle listesi ve dayanışma sayaçları."""

    success: bool = True
    message: str
    summary: AskidaNeighborhoodSummary
    items: list[SuspendedItemResponse]
    pagination: PaginationMeta


class AskidaClaimResponse(BaseModel):
    """Askıdan ürün talep edildiğinde üretilen gizlilik dostu tek kullanımlık teslim kodu yanıtı."""

    redemption_id: int
    suspended_item_id: int
    claim_code: str
    status: RedemptionStatus
    created_at: datetime
    store: AskidaStoreSummary
    product: AskidaProductSummary
    instructions: str


class AskidaRedeemResponse(BaseModel):
    """Esnaf teslim kodunu doğruladığında dönen anonim teslim onayı."""

    redemption_id: int
    suspended_item_id: int
    claim_code: str
    status: RedemptionStatus
    redeemed_at: datetime
    product_name: str
    store_name: str


# ---------------------------------------------------------------------------
# Yerel Topluluk Koleksiyonları Şemaları
# ---------------------------------------------------------------------------


class CollectionCreateRequest(StrictSchema):
    """Admin yeni yerel topluluk koleksiyonu oluşturma isteği."""

    title: str = Field(..., min_length=3, max_length=150, description="Koleksiyon başlığı")
    description: str | None = Field(
        default=None, max_length=2000, description="Koleksiyon hikayesi ve açıklaması"
    )
    city: str | None = Field(default=None, max_length=80, description="Hedef il (opsiyonel)")
    district: str | None = Field(default=None, max_length=80, description="Hedef ilçe (opsiyonel)")
    is_published: bool = Field(default=True, description="Yayında olup olmadığı")

    @field_validator("title", mode="before")
    @classmethod
    def sanitize_title(cls, value: Any) -> Any:
        return _clean_text(value, field_label="Koleksiyon başlığı", min_len=3, max_len=150)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_text(
            value, field_label="Koleksiyon açıklaması", max_len=2000, allow_newlines=True
        )

    @field_validator("city", mode="before")
    @classmethod
    def sanitize_city(cls, value: Any) -> Any:
        return _clean_text(value, field_label="İl", max_len=80)

    @field_validator("district", mode="before")
    @classmethod
    def sanitize_district(cls, value: Any) -> Any:
        return _clean_text(value, field_label="İlçe", max_len=80)


class CollectionAddItemRequest(StrictSchema):
    """Koleksiyona ürün ekleme isteği."""

    product_id: int = Field(..., ge=1, description="Eklenecek ürün kimliği")
    editor_note: str | None = Field(
        default=None, max_length=255, description="Editörün mahalle notu"
    )
    display_order: int = Field(default=0, ge=0, le=10000, description="Sıralama değeri")

    @field_validator("editor_note", mode="before")
    @classmethod
    def sanitize_editor_note(cls, value: Any) -> Any:
        return _clean_text(value, field_label="Editör notu", max_len=255)


class CollectionProductSummary(BaseModel):
    """Koleksiyon içindeki ürün kartı verisi."""

    id: int
    name: str
    slug: str
    price: Decimal
    stock_quantity: int
    visibility_status: str
    is_suspendable: bool
    cover_image_url: str | None = None
    store_name: str
    store_slug: str
    city: str
    district: str


class CollectionItemResponse(BaseModel):
    """Koleksiyon içindeki tekil seçki kalemi."""

    id: int
    product_id: int
    editor_note: str | None = None
    display_order: int
    product: CollectionProductSummary


class CollectionSummaryResponse(BaseModel):
    """Koleksiyon liste/vitrin şeridi kartı."""

    id: int
    title: str
    slug: str
    description: str | None = None
    city: str | None = None
    district: str | None = None
    is_published: bool
    item_count: int = Field(ge=0)
    created_at: datetime


class CollectionDetailResponse(CollectionSummaryResponse):
    """Tekil koleksiyon detayı ve sıralı ürünleri."""

    items: list[CollectionItemResponse] = Field(default_factory=list)
