"""Yerel Esnaf Mağaza, Dijital Vitrin ve Doğrulama için Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_optional_url, sanitize_plain_text

DeliveryOption = Literal["gel_al", "yerel_teslimat"]
VerificationStatus = Literal["beklemede", "onaylandi", "reddedildi"]
VerificationDecision = Literal["onaylandi", "reddedildi"]

_TIME_PATTERN = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
_DAYS_PATTERN = r"^(?:[01]{7})$"
_PHONE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,20}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_HTML_ANGLE_RE = re.compile(r"[<>]")

VERIFICATION_BADGE_MAP: dict[str, tuple[str, str]] = {
    "onaylandi": ("Doğrulanmış Esnaf", "verified_local_merchant"),
    "beklemede": ("Doğrulama Bekliyor", "pending"),
    "reddedildi": ("Doğrulama Reddedildi", "rejected"),
}


def _clean_required_text(value: Any, *, field_label: str, min_len: int, max_len: int, allow_newlines: bool = False) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = sanitize_plain_text(value, allow_newlines=allow_newlines)
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} en az {min_len} karakter olmalıdır.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} en fazla {max_len} karakter olabilir.")
    return cleaned


def _clean_optional_text(value: Any, *, field_label: str, max_len: int, allow_newlines: bool = False) -> Any:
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


def _validate_optional_phone(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _PHONE_PATTERN.match(cleaned):
            raise ValueError(
                "Telefon numarası 7 ile 20 karakter arasında geçerli bir biçimde olmalıdır."
            )
        return cleaned
    return value


def _validate_hours_pair(opens_at: str | None, closes_at: str | None) -> None:
    """Açılış ve kapanış birlikte verilir; kapanış açılıştan küçükse gece yarısını aşar."""
    if (opens_at is None) != (closes_at is None):
        raise ValueError("Açılış ve kapanış saatini birlikte girmelisiniz.")
    if opens_at is not None and opens_at == closes_at:
        raise ValueError("Açılış ve kapanış saati aynı olamaz.")


def _validate_open_days(value: str | None) -> str | None:
    if value is not None and "1" not in value:
        raise ValueError("En az bir açık gün seçmelisiniz.")
    return value


def _dedupe_delivery_options(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, list):
        seen: list[Any] = []
        for item in value:
            norm = item.strip().lower() if isinstance(item, str) else item
            if norm not in seen:
                seen.append(norm)
        return seen
    return value


def _clean_sale_highlights(value: Any) -> Any:
    """Satış etiketlerini temizler: 2-30 karakter, maks. 8 adet, HTML/kontrol yasak, tekilleştirilmiş."""
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("Satış etiketleri liste biçiminde olmalıdır.")

    cleaned_list: list[str] = []
    seen_lower: set[str] = set()
    for raw_tag in value:
        if not isinstance(raw_tag, str):
            raise ValueError("Her satış etiketi metin olmalıdır.")
        stripped = raw_tag.strip()
        if _CONTROL_CHARS_RE.search(stripped) or _HTML_ANGLE_RE.search(stripped):
            raise ValueError("Satış etiketleri HTML veya kontrol karakteri içeremez.")
        cleaned = _clean_optional_text(stripped, field_label="Satış etiketi", max_len=30)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Her satış etiketi en az 2 karakter olmalıdır.")
        key = cleaned.casefold()
        if key not in seen_lower:
            seen_lower.add(key)
            cleaned_list.append(cleaned)

    if len(cleaned_list) > 8:
        raise ValueError("En fazla 8 satış etiketi ekleyebilirsiniz.")
    return cleaned_list


class StoreCreateRequest(StrictSchema):
    """Esnafın yeni dijital mağaza açma isteği (`extra='forbid'`)."""

    name: str = Field(..., min_length=2, max_length=120, description="Mağaza adı")
    primary_category_id: int = Field(..., ge=1, description="Dükkânın ana konu kategorisi kimliği")
    sale_highlights: list[str] | None = Field(
        default=None,
        description="Dükkânda öne çıkan ürün/hizmet etiketleri (en fazla 8 adet)",
    )
    tagline: str | None = Field(default=None, max_length=180, description="Kısa vitrin sloganı")
    description: str | None = Field(default=None, max_length=2000, description="Mağaza tanıtım açıklaması")
    phone: str | None = Field(default=None, max_length=20, description="Mağaza iletişim telefonu")

    city: str = Field(..., min_length=2, max_length=60, description="İl")
    district: str = Field(..., min_length=2, max_length=60, description="İlçe")
    neighborhood: str = Field(..., min_length=2, max_length=60, description="Mahalle")
    address: str = Field(..., min_length=5, max_length=300, description="Açık adres")
    working_hours: str | None = Field(default=None, max_length=200, description="Çalışma saatleri")
    opens_at: str | None = Field(default=None, pattern=_TIME_PATTERN, description="Açılış saati, '09:00'")
    closes_at: str | None = Field(default=None, pattern=_TIME_PATTERN, description="Kapanış saati, '19:00'")
    open_days: str | None = Field(
        default=None,
        pattern=_DAYS_PATTERN,
        description="Pazartesiden pazara açık günler: '1111110' (en az bir gün açık)",
    )

    offers_pickup: bool | None = Field(default=None, description="Mağazadan gel-al seçeneği")
    offers_local_delivery: bool | None = Field(default=None, description="Yerel teslimat seçeneği")
    delivery_options: list[DeliveryOption] | None = Field(
        default=None,
        description="Teslimat seçenekleri listesi ('gel_al', 'yerel_teslimat')",
    )

    logo_url: str | None = Field(default=None, max_length=255, description="Mağaza logo adresi")
    cover_url: str | None = Field(default=None, max_length=255, description="Mağaza kapak görseli adresi")

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Mağaza adı", min_len=2, max_len=120)

    @field_validator("sale_highlights", mode="before")
    @classmethod
    def validate_sale_highlights(cls, value: Any) -> Any:
        return _clean_sale_highlights(value)

    @field_validator("tagline", mode="before")
    @classmethod
    def sanitize_tagline(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Mağaza sloganı", max_len=180)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Mağaza açıklaması", max_len=2000, allow_newlines=True
        )

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: Any) -> Any:
        return _validate_optional_phone(value)

    @field_validator("city", mode="before")
    @classmethod
    def sanitize_city(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="İl", min_len=2, max_len=60)

    @field_validator("district", mode="before")
    @classmethod
    def sanitize_district(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="İlçe", min_len=2, max_len=60)

    @field_validator("neighborhood", mode="before")
    @classmethod
    def sanitize_neighborhood(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Mahalle", min_len=2, max_len=60)

    @field_validator("address", mode="before")
    @classmethod
    def sanitize_address(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Açık adres", min_len=5, max_len=300)

    @field_validator("working_hours", mode="before")
    @classmethod
    def sanitize_working_hours(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Çalışma saatleri", max_len=200)

    @field_validator("open_days")
    @classmethod
    def check_open_days(cls, value: str | None) -> str | None:
        return _validate_open_days(value)

    @field_validator("delivery_options", mode="before")
    @classmethod
    def normalize_delivery_options(cls, value: Any) -> Any:
        return _dedupe_delivery_options(value)

    @field_validator("logo_url", "cover_url", mode="before")
    @classmethod
    def validate_media_urls(cls, value: Any) -> Any:
        if isinstance(value, str) or value is None:
            return sanitize_optional_url(value)
        return value

    @model_validator(mode="after")
    def resolve_and_validate_delivery_options(self) -> "StoreCreateRequest":
        _validate_hours_pair(self.opens_at, self.closes_at)
        if self.delivery_options is not None:
            if len(self.delivery_options) == 0:
                raise ValueError(
                    "En az bir teslimat seçeneği ('gel_al' veya 'yerel_teslimat') seçilmelidir."
                )
            pickup = "gel_al" in self.delivery_options
            local_delivery = "yerel_teslimat" in self.delivery_options
            if self.offers_pickup is not None and self.offers_pickup != pickup:
                raise ValueError(
                    "'offers_pickup' değeri 'delivery_options' listesi ile tutarlı olmalıdır."
                )
            if (
                self.offers_local_delivery is not None
                and self.offers_local_delivery != local_delivery
            ):
                raise ValueError(
                    "'offers_local_delivery' değeri 'delivery_options' listesi ile tutarlı olmalıdır."
                )
            self.offers_pickup = pickup
            self.offers_local_delivery = local_delivery
        else:
            if self.offers_pickup is None and self.offers_local_delivery is None:
                self.offers_pickup = True
                self.offers_local_delivery = False
            else:
                self.offers_pickup = bool(self.offers_pickup)
                self.offers_local_delivery = bool(self.offers_local_delivery)

        if not self.offers_pickup and not self.offers_local_delivery:
            raise ValueError(
                "En az bir teslimat seçeneği (Mağazadan Gel-Al veya Yerel Teslimat) aktif olmalıdır."
            )
        return self


class StoreUpdateRequest(StrictSchema):
    """Esnafın kendi mağazasını kısmi güncelleme isteği (`extra='forbid'`)."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    primary_category_id: int | None = Field(default=None, ge=1)
    sale_highlights: list[str] | None = Field(default=None)
    tagline: str | None = Field(default=None, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    phone: str | None = Field(default=None, max_length=20)

    city: str | None = Field(default=None, min_length=2, max_length=60)
    district: str | None = Field(default=None, min_length=2, max_length=60)
    neighborhood: str | None = Field(default=None, min_length=2, max_length=60)
    address: str | None = Field(default=None, min_length=5, max_length=300)
    working_hours: str | None = Field(default=None, max_length=200)
    opens_at: str | None = Field(default=None, pattern=_TIME_PATTERN, description="Açılış saati, '09:00'")
    closes_at: str | None = Field(default=None, pattern=_TIME_PATTERN, description="Kapanış saati, '19:00'")
    open_days: str | None = Field(
        default=None,
        pattern=_DAYS_PATTERN,
        description="Pazartesiden pazara açık günler: '1111110' (en az bir gün açık)",
    )

    offers_pickup: bool | None = Field(default=None)
    offers_local_delivery: bool | None = Field(default=None)
    delivery_options: list[DeliveryOption] | None = Field(default=None)

    logo_url: str | None = Field(default=None, max_length=255)
    cover_url: str | None = Field(default=None, max_length=255)
    regenerate_slug: bool = Field(
        default=False,
        description="Mağaza adı değiştiğinde vitrin URL slug'ının yenilenip yenilenmeyeceği",
    )

    @field_validator("name", mode="before")
    @classmethod
    def sanitize_name(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="Mağaza adı", min_len=2, max_len=120)

    @field_validator("sale_highlights", mode="before")
    @classmethod
    def validate_sale_highlights(cls, value: Any) -> Any:
        return _clean_sale_highlights(value)

    @field_validator("tagline", mode="before")
    @classmethod
    def sanitize_tagline(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Mağaza sloganı", max_len=180)

    @field_validator("description", mode="before")
    @classmethod
    def sanitize_description(cls, value: Any) -> Any:
        return _clean_optional_text(
            value, field_label="Mağaza açıklaması", max_len=2000, allow_newlines=True
        )

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: Any) -> Any:
        return _validate_optional_phone(value)

    @field_validator("city", mode="before")
    @classmethod
    def sanitize_city(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="İl", min_len=2, max_len=60)

    @field_validator("district", mode="before")
    @classmethod
    def sanitize_district(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="İlçe", min_len=2, max_len=60)

    @field_validator("neighborhood", mode="before")
    @classmethod
    def sanitize_neighborhood(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="Mahalle", min_len=2, max_len=60)

    @field_validator("address", mode="before")
    @classmethod
    def sanitize_address(cls, value: Any) -> Any:
        if value is None:
            return None
        return _clean_required_text(value, field_label="Açık adres", min_len=5, max_len=300)

    @field_validator("working_hours", mode="before")
    @classmethod
    def sanitize_working_hours(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Çalışma saatleri", max_len=200)

    @field_validator("open_days")
    @classmethod
    def check_open_days(cls, value: str | None) -> str | None:
        return _validate_open_days(value)

    @field_validator("delivery_options", mode="before")
    @classmethod
    def normalize_delivery_options(cls, value: Any) -> Any:
        return _dedupe_delivery_options(value)

    @field_validator("logo_url", "cover_url", mode="before")
    @classmethod
    def validate_media_urls(cls, value: Any) -> Any:
        if isinstance(value, str) or value is None:
            return sanitize_optional_url(value)
        return value

    @model_validator(mode="after")
    def validate_patch_payload(self) -> "StoreUpdateRequest":
        editable_fields = self.model_fields_set - {"regenerate_slug"}
        if not editable_fields:
            raise ValueError("Güncellemek için en az bir mağaza bilgisi göndermelisiniz.")
        if {"opens_at", "closes_at"} & self.model_fields_set:
            _validate_hours_pair(self.opens_at, self.closes_at)

        if self.delivery_options is not None:
            if len(self.delivery_options) == 0:
                raise ValueError(
                    "En az bir teslimat seçeneği ('gel_al' veya 'yerel_teslimat') seçilmelidir."
                )
            pickup = "gel_al" in self.delivery_options
            local_delivery = "yerel_teslimat" in self.delivery_options
            if self.offers_pickup is not None and self.offers_pickup != pickup:
                raise ValueError(
                    "'offers_pickup' değeri 'delivery_options' listesi ile tutarlı olmalıdır."
                )
            if (
                self.offers_local_delivery is not None
                and self.offers_local_delivery != local_delivery
            ):
                raise ValueError(
                    "'offers_local_delivery' değeri 'delivery_options' listesi ile tutarlı olmalıdır."
                )
            self.offers_pickup = pickup
            self.offers_local_delivery = local_delivery

        return self


class StoreVisibilityUpdateRequest(StrictSchema):
    """Mağazanın dijital vitrinini yayına alma veya geçici olarak kapatma isteği."""

    is_published: bool = Field(
        ...,
        description="True ise vitrin yayına alınır, False ise geçici kapalı moda çekilir",
    )


class StoreVerificationActionRequest(StrictSchema):
    """Admin mağaza doğrulama (onay / red) karar isteği (`extra='forbid'`)."""

    status: VerificationDecision = Field(
        ...,
        description="Doğrulama kararı: 'onaylandi' veya 'reddedildi'",
    )
    rejection_reason: str | None = Field(
        default=None,
        max_length=300,
        description="Red durumunda esnafa gösterilecek anlaşılır Türkçe açıklama",
    )
    admin_note: str | None = Field(
        default=None,
        max_length=300,
        description="Yönetici iç inceleme notu (opsiyonel)",
    )

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("rejection_reason", mode="before")
    @classmethod
    def sanitize_rejection_reason(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Red sebebi", max_len=300)

    @field_validator("admin_note", mode="before")
    @classmethod
    def sanitize_admin_note(cls, value: Any) -> Any:
        return _clean_optional_text(value, field_label="Yönetici notu", max_len=300)

    @model_validator(mode="after")
    def validate_decision_rules(self) -> "StoreVerificationActionRequest":
        if self.status == "reddedildi":
            if not self.rejection_reason or len(self.rejection_reason) < 10:
                raise ValueError(
                    "Mağaza doğrulama talebi reddedilirken esnafa iletilecek en az 10 karakterlik "
                    "anlaşılır bir Türkçe red sebebi belirtilmelidir."
                )
        else:
            self.rejection_reason = None
        return self


class StoreLocationCard(BaseModel):
    """Ön yüz mağaza başlığı ve konum bilgi kartı için tutarlı konum sözleşmesi."""

    city: str
    district: str
    neighborhood: str
    address: str
    short_label: str
    full_label: str


class StoreVerificationBadge(BaseModel):
    """Ön yüz doğrulama rozeti bileşeni için standart veri sözleşmesi."""

    status: VerificationStatus
    is_verified: bool
    label: str
    badge_code: str


class StoreProductCounts(BaseModel):
    """Mağaza vitrin ve arka raf aktif ürün sayaçları."""

    showcase_count: int = Field(default=0, ge=0, description="Ana Vitrindeki aktif ürün sayısı")
    back_shelf_count: int = Field(default=0, ge=0, description="Arka Raftan Sergilenen ürün sayısı")
    total_active_count: int = Field(default=0, ge=0, description="Toplam aktif ürün sayısı")


class StoreVerificationHistoryItem(BaseModel):
    """Mağaza doğrulama geçmişi kaydı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: VerificationStatus
    rejection_reason: str | None = None
    admin_note: str | None = None
    reviewed_by: int | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class StorePrimaryCategoryItem(BaseModel):
    """Dükkânın ana konu kategorisi özeti."""

    id: int
    name: str
    slug: str


class StoreScorecardResponse(BaseModel):
    """Müşteriye gösterilen şeffaf Dükkân Karnesi (tercih edilme + üyelik süresi)."""

    member_since: datetime
    member_for_label: str
    completed_order_count: int = Field(ge=0)
    average_rating: float = Field(ge=0.0, le=5.0)
    review_count: int = Field(ge=0)
    view_count: int = Field(ge=0)
    repeat_customer_ratio: float = Field(ge=0.0, le=1.0)
    preference_score: int = Field(ge=0, le=100)
    preference_label: str
    in_stock_product_count: int = Field(ge=0)
    total_product_count: int = Field(ge=0)
    fresh_price_ratio: float = Field(ge=0.0, le=1.0)
    primary_category: StorePrimaryCategoryItem | None = None
    sale_highlights: list[str] = Field(default_factory=list)


class StorePublicResponse(BaseModel):
    """Herkese açık dijital vitrin başlığı (`store-header`) ve liste kartı yanıt şeması."""

    id: int
    name: str
    slug: str
    storefront_path: str
    primary_category_id: int | None = None
    primary_category: StorePrimaryCategoryItem | None = None
    sale_highlights: list[str] = Field(default_factory=list)
    tagline: str | None = None
    description: str | None = None
    phone: str | None = None

    city: str
    district: str
    neighborhood: str
    address: str
    working_hours: str | None = None
    opens_at: str | None = None
    closes_at: str | None = None
    open_days: str | None = None
    location: StoreLocationCard

    offers_pickup: bool
    offers_local_delivery: bool
    delivery_options: list[DeliveryOption]

    verification_status: VerificationStatus
    is_verified: bool
    verification_badge: StoreVerificationBadge
    is_published: bool

    logo_url: str | None = None
    cover_url: str | None = None
    average_rating: Decimal
    review_count: int
    product_counts: StoreProductCounts
    scorecard: StoreScorecardResponse | None = None

    created_at: datetime
    updated_at: datetime


class StoreDetailResponse(StorePublicResponse):
    """Esnafın kendi mağaza yönetimi ve Admin incelemesi için ayrıntılı mağaza yanıtı."""

    owner_id: int
    rejection_reason: str | None = None
    view_count: int = 0
    verification_history: list[StoreVerificationHistoryItem] = Field(default_factory=list)


class PendingStoreItemResponse(StoreDetailResponse):
    """Admin onay bekleyen mağazalar kuyruğu için sahip bilgisi eklenmiş yanıt şeması."""

    owner_full_name: str
    owner_email: str
    owner_phone: str | None = None


class StoreAnalyticsResponse(BaseModel):
    """Esnaf paneli için temel vitrin analitik özeti (`GET /api/v1/stores/me/analytics`)."""

    store_id: int
    store_name: str
    slug: str
    storefront_path: str
    view_count: int = Field(ge=0)
    follower_count: int = Field(default=0, ge=0)
    showcase_product_count: int = Field(ge=0)
    back_shelf_product_count: int = Field(ge=0)
    draft_product_count: int = Field(ge=0)
    total_active_product_count: int = Field(ge=0)
    back_shelf_ratio_percent: float = Field(ge=0.0, le=100.0)
    average_rating: Decimal
    review_count: int = Field(ge=0)
    is_published: bool
    verification_status: VerificationStatus
    is_verified: bool
    verification_badge: StoreVerificationBadge
    rejection_reason: str | None = None
    # Faz 7 — Sipariş analitik özeti
    total_orders: int = Field(default=0, ge=0)
    completed_orders: int = Field(default=0, ge=0)
    cancelled_orders: int = Field(default=0, ge=0)
    pending_orders: int = Field(default=0, ge=0)
    pickup_order_count: int = Field(default=0, ge=0)
    local_delivery_order_count: int = Field(default=0, ge=0)
    completed_revenue: Decimal = Field(default=Decimal("0.00"))
    back_shelf_order_item_count: int = Field(default=0, ge=0)
    back_shelf_order_share_percent: float = Field(default=0.0, ge=0.0, le=100.0)
    back_shelf_completed_revenue: Decimal = Field(default=Decimal("0.00"))
    # Faz 11 — QR Köprüsü analitik özeti
    qr_vitrin_scans: int = Field(default=0, ge=0)
    qr_arka_raf_scans: int = Field(default=0, ge=0)
    total_qr_scans: int = Field(default=0, ge=0)


QrTarget = Literal["vitrin", "arka_raf"]
QrFormat = Literal["png", "svg"]
QrMode = Literal["poster", "qr"]
QrSource = Literal["qr_vitrin", "qr_arka_raf"]


class QrPosterQuery(StrictSchema):
    """Mağaza QR afişi üretim parametreleri (`extra='forbid'`)."""

    target: QrTarget = Field(default="vitrin", description="QR hedef vitrin sekmesi")
    format: QrFormat = Field(default="png", description="Çıktı dosya formatı (png veya svg)")
    mode: QrMode = Field(default="poster", description="Yazdırılabilir afiş (poster) veya yalnızca QR")


def build_verification_badge(status_value: str) -> StoreVerificationBadge:
    """Doğrulama durum kodundan standart rozet nesnesi üretir."""
    label, code = VERIFICATION_BADGE_MAP.get(
        status_value, ("Doğrulama Bekliyor", "pending")
    )
    normalized: VerificationStatus = (
        status_value if status_value in ("beklemede", "onaylandi", "reddedildi") else "beklemede"
    )
    return StoreVerificationBadge(
        status=normalized,
        is_verified=(normalized == "onaylandi"),
        label=label,
        badge_code=code,
    )


def build_delivery_options(*, offers_pickup: bool, offers_local_delivery: bool) -> list[DeliveryOption]:
    """Boolean teslimat sütunlarından standart teslimat seçeneği listesi üretir."""
    options: list[DeliveryOption] = []
    if offers_pickup:
        options.append("gel_al")
    if offers_local_delivery:
        options.append("yerel_teslimat")
    return options


def build_location_card(
    *, city: str, district: str, neighborhood: str, address: str
) -> StoreLocationCard:
    """Ön yüz mağaza konum kartı için tutarlı özet üretir."""
    return StoreLocationCard(
        city=city,
        district=district,
        neighborhood=neighborhood,
        address=address,
        short_label=f"{neighborhood}, {district} / {city}",
        full_label=f"{neighborhood} Mah., {district}, {city}",
    )


class DailySales(BaseModel):
    day: str = Field(description="Türkiye saatine göre gün: YYYY-MM-DD")
    revenue: Decimal
    order_count: int = Field(ge=0)


class TopProduct(BaseModel):
    name: str
    quantity: int = Field(ge=0)
    revenue: Decimal


class StoreSalesResponse(BaseModel):
    """Son 14 günün satışı (iptaller hariç) ve en çok satan ürünler."""

    days: list[DailySales]
    total_revenue: Decimal
    order_count: int = Field(ge=0)
    top_products: list[TopProduct]
