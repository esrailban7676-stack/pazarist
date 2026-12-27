"""Sepet ve Sipariş akışları için Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.budget import CartBudgetWarning
from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text

DeliveryMethod = Literal["magazadan_teslim", "yerel_teslimat"]
OrderStatus = Literal[
    "beklemede",
    "onaylandi",
    "hazirlaniyor",
    "teslime_hazir",
    "tamamlandi",
    "iptal",
]

DELIVERY_METHOD_LABELS: dict[str, str] = {
    "magazadan_teslim": "Mağazadan Teslim Alma (Gel-Al)",
    "yerel_teslimat": "Yerel Teslimat",
}

PaymentMethod = Literal["nakit", "kart"]

PAYMENT_METHOD_LABELS: dict[str, str] = {
    "nakit": "Teslimde nakit",
    "kart": "Teslimde kart",
}

ORDER_STATUS_LABELS: dict[str, str] = {
    "beklemede": "Sipariş Alındı (Onay Bekliyor)",
    "onaylandi": "Esnaf Tarafından Onaylandı",
    "hazirlaniyor": "Sipariş Hazırlanıyor",
    "teslime_hazir": "Teslime Hazır",
    "tamamlandi": "Tamamlandı",
    "iptal": "İptal Edildi",
}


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


class CartItemAddRequest(StrictSchema):
    """Sepete ürün ekleme isteği (`extra='forbid'`)."""

    product_id: int = Field(..., ge=1, description="Sepete eklenecek ürünün kimliği")
    quantity: int = Field(default=1, ge=1, le=99, description="Eklenecek adet (en az 1)")


class CartItemUpdateRequest(StrictSchema):
    """Sepetteki ürün adedini güncelleme isteği (`extra='forbid'`)."""

    quantity: int = Field(..., ge=1, le=99, description="Yeni ürün adedi (en az 1)")


class CartCoolingOffNotice(BaseModel):
    """72 Saat Bekleme Listesi'ndeki ürün sepete eklendiğinde gösterilen bilgilendirme bayrağı."""

    active: bool = True
    waitlist_item_id: int
    product_id: int
    product_name: str
    unlock_at: datetime
    remaining_hours: float = Field(ge=0.0)
    message: str


class CartItemResponse(BaseModel):
    """Sepetteki tekil ürün kalemi yanıtı."""

    id: int
    product_id: int
    product_name: str
    product_slug: str
    visibility_status: str
    unit_price: Decimal
    quantity: int = Field(ge=1)
    line_total: Decimal
    stock_quantity: int = Field(ge=0)
    is_available: bool
    availability_message: str | None = None
    cover_image_url: str | None = None
    cooling_off_notice: CartCoolingOffNotice | None = None


class CartStoreGroupResponse(BaseModel):
    """Mağaza bazında gruplanmış sepet kalemleri."""

    store_id: int
    store_name: str
    store_slug: str
    store_city: str
    store_district: str
    offers_pickup: bool
    offers_local_delivery: bool
    item_count: int = Field(ge=0)
    subtotal: Decimal
    items: list[CartItemResponse]


class CartResponse(BaseModel):
    """Mağaza bazında gruplu güncel sepet özeti."""

    cart_id: int | None = None
    total_items: int = Field(default=0, ge=0)
    unique_product_count: int = Field(default=0, ge=0)
    store_count: int = Field(default=0, ge=0)
    grand_total: Decimal = Field(default=Decimal("0.00"))
    has_unavailable_items: bool = False
    has_cooling_off_notice: bool = False
    cooling_off_notice: CartCoolingOffNotice | None = None
    cooling_off_notices: list[CartCoolingOffNotice] = Field(default_factory=list)
    budget_warning: CartBudgetWarning | None = None
    stores: list[CartStoreGroupResponse] = Field(default_factory=list)


class OrderCreateRequest(StrictSchema):
    """Atomik sipariş oluşturma isteği (`extra='forbid'`)."""

    store_id: int | None = Field(
        default=None,
        ge=1,
        description="Sepette birden fazla mağaza varsa sipariş verilecek mağaza kimliği",
    )
    delivery_method: DeliveryMethod = Field(
        ...,
        description="Teslimat yöntemi: 'magazadan_teslim' veya 'yerel_teslimat'",
    )
    delivery_address: str | None = Field(
        default=None,
        max_length=300,
        description="Yerel teslimat seçiliyse zorunlu açık teslimat adresi",
    )
    pickup_time_slot: str | None = Field(
        default=None,
        max_length=60,
        description="Mağazadan teslim alma (Gel-Al) için tercih edilen saat aralığı",
    )
    customer_note: str | None = Field(
        default=None,
        max_length=300,
        description="Esnafa iletilecek sipariş notu (opsiyonel)",
    )
    payment_method: PaymentMethod = Field(
        default="nakit",
        description="Teslimde ödeme yöntemi: 'nakit' veya 'kart'",
    )
    coupon_code: str | None = Field(
        default=None,
        max_length=40,
        description="Siparişte kullanılacak mağaza sadakat kuponu kodu (opsiyonel)",
    )

    @field_validator("delivery_method", mode="before")
    @classmethod
    def normalize_delivery_method(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("delivery_address", mode="before")
    @classmethod
    def sanitize_delivery_address(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Teslimat adresi", max_len=300, allow_newlines=True
        )

    @field_validator("pickup_time_slot", mode="before")
    @classmethod
    def sanitize_pickup_time_slot(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Teslim alma saat aralığı", max_len=60
        )

    @field_validator("customer_note", mode="before")
    @classmethod
    def sanitize_customer_note(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Müşteri notu", max_len=300, allow_newlines=True
        )

    @field_validator("coupon_code", mode="before")
    @classmethod
    def normalize_coupon_code(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        cleaned = sanitize_plain_text(value).upper().replace(" ", "")
        return cleaned or None

    @model_validator(mode="after")
    def validate_delivery_fields(self) -> "OrderCreateRequest":
        if self.delivery_method == "yerel_teslimat":
            if not self.delivery_address or len(self.delivery_address) < 10:
                raise ValueError(
                    "Yerel teslimat seçeneği için en az 10 karakterlik açık bir teslimat adresi girilmelidir."
                )
            self.pickup_time_slot = None
        else:
            self.delivery_address = None
        return self


class OrderStatusUpdateRequest(StrictSchema):
    """Esnafın sipariş durumunu güncelleme isteği (`extra='forbid'`)."""

    status: OrderStatus = Field(
        ...,
        description="Yeni sipariş durumu",
    )

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class OrderItemResponse(BaseModel):
    """Sipariş kalemi yanıtı (sipariş anındaki fiyat ve görünürlük anlık görüntüsüyle)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name_snapshot: str
    visibility_snapshot: str
    unit_price_snapshot: Decimal
    quantity: int
    line_total: Decimal


class OrderTimelineStep(BaseModel):
    """Ön yüz adım adım sipariş durum göstergesi (timeline) öğesi."""

    step: OrderStatus
    label: str
    completed: bool
    is_current: bool


class PickupCodeCard(BaseModel):
    """Mağazadan Teslim Alma (Gel-Al) siparişleri için teslim kodu kartı."""

    pickup_code: str
    pickup_time_slot: str | None = None
    store_name: str
    store_address: str
    instructions: str


class OrderResponse(BaseModel):
    """Müşteri ve esnaf panelleri için eksiksiz sipariş yanıtı."""

    id: int
    order_number: str
    user_id: int
    customer_name: str
    store_id: int
    store_name: str
    store_slug: str
    delivery_method: DeliveryMethod
    delivery_method_label: str
    delivery_address: str | None = None
    pickup_time_slot: str | None = None
    pickup_code: str | None = None
    pickup_card: PickupCodeCard | None = None
    payment_method: PaymentMethod | None = None
    payment_method_label: str | None = None
    customer_note: str | None = None
    coupon_code: str | None = None
    subtotal_amount: Decimal | None = None
    discount_amount: Decimal = Decimal("0.00")
    total_amount: Decimal
    status: OrderStatus
    status_label: str
    can_customer_cancel: bool
    allowed_next_statuses: list[OrderStatus]
    timeline: list[OrderTimelineStep]
    items: list[OrderItemResponse]
    created_at: datetime
    updated_at: datetime
