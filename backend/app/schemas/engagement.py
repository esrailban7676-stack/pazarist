"""Faz 8 — Soru-Cevap, Doğrulanmış Değerlendirme/Yorum ve Bildirim Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PaginationMeta, StrictSchema
from app.utils.sanitize import sanitize_plain_text

QuestionStatus = Literal["yanit_bekleyen", "yanitlandi"]


def _sanitize_and_validate_text(
    value: str,
    *,
    field_label: str,
    min_length: int,
    max_length: int,
    allow_newlines: bool = True,
) -> str:
    """Kullanıcı metnini XSS kalıplarından temizler ve uzunluk sınırlarını doğrular."""
    cleaned = sanitize_plain_text(value, allow_newlines=allow_newlines)
    if len(cleaned) < min_length:
        raise ValueError(
            f"{field_label} güvenlik temizliği sonrası en az {min_length} karakter olmalıdır."
        )
    if len(cleaned) > max_length:
        raise ValueError(f"{field_label} en fazla {max_length} karakter olabilir.")
    return cleaned


# ---------------------------------------------------------------------------
# 1. Esnaf-Müşteri Soru-Cevap Şemaları
# ---------------------------------------------------------------------------


class QuestionCreateRequest(StrictSchema):
    """Müşterinin ürün veya arka raf detayı hakkında esnafa soru gönderme şeması."""

    question_text: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description="Sorunuz (10–500 karakter)",
    )

    @field_validator("question_text")
    @classmethod
    def validate_question_text(cls, v: str) -> str:
        return _sanitize_and_validate_text(
            v,
            field_label="Soru metni",
            min_length=10,
            max_length=500,
            allow_newlines=True,
        )


class QuestionAnswerRequest(StrictSchema):
    """Esnafın ürün sorusunu yanıtlama şeması."""

    answer_text: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Esnaf yanıtı (5–1000 karakter)",
    )
    is_public: bool = Field(
        default=True,
        description="Yanıtın ürün sayfasında herkese açık gösterilip gösterilmeyeceği",
    )

    @field_validator("answer_text")
    @classmethod
    def validate_answer_text(cls, v: str) -> str:
        return _sanitize_and_validate_text(
            v,
            field_label="Yanıt metni",
            min_length=5,
            max_length=1000,
            allow_newlines=True,
        )


class QuestionResponse(BaseModel):
    """Soru-cevap kaydı API yanıt şeması."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    product_slug: str
    store_id: int
    store_name: str
    store_slug: str
    user_id: int
    customer_name: str
    question_text: str
    answer_text: str | None = None
    is_public: bool
    status: QuestionStatus
    answered_at: datetime | None = None
    created_at: datetime


# ---------------------------------------------------------------------------
# 2. Doğrulanmış Sipariş Tabanlı Değerlendirme ve Yorum Şemaları
# ---------------------------------------------------------------------------


class ReviewCreateRequest(StrictSchema):
    """Tamamlanmış sipariş için değerlendirme/yorum oluşturma şeması."""

    rating: int = Field(
        ...,
        ge=1,
        le=5,
        description="Mağaza puanı (1 ile 5 arası)",
    )
    comment: str = Field(
        ...,
        min_length=5,
        max_length=800,
        description="Deneyim yorumunuz (5–800 karakter)",
    )

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, v: str) -> str:
        return _sanitize_and_validate_text(
            v,
            field_label="Değerlendirme yorumu",
            min_length=5,
            max_length=800,
            allow_newlines=True,
        )


class ReviewResponse(BaseModel):
    """Mağaza değerlendirme/yorum API yanıt şeması."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    store_id: int
    user_id: int
    reviewer_name: str
    rating: int = Field(ge=1, le=5)
    comment: str
    is_visible: bool
    created_at: datetime


class RatingDistributionItem(BaseModel):
    """Yıldız puanı bazlı adet ve yüzde özeti."""

    stars: int = Field(ge=1, le=5)
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)


class StoreReviewsSummary(BaseModel):
    """Mağaza değerlendirme özeti ve yıldız dağılımı."""

    store_id: int
    store_name: str
    store_slug: str
    average_rating: float = Field(ge=0.0, le=5.0)
    review_count: int = Field(ge=0)
    distribution: list[RatingDistributionItem]


class StoreReviewsPaginatedResponse(BaseModel):
    """Mağaza yorumları için özet + yıldız dağılımı + sayfalanmış liste zarfı."""

    success: bool = True
    message: str
    summary: StoreReviewsSummary
    items: list[ReviewResponse]
    pagination: PaginationMeta


# ---------------------------------------------------------------------------
# 3. Platform Bildirim Şemaları
# ---------------------------------------------------------------------------


class NotificationResponse(BaseModel):
    """Bildirim öğesi: kategori, ikon, okunma durumu ve göreli zaman damgasıyla."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_type: str
    category: str
    icon: str
    title: str
    message: str
    target_url: str | None = None
    is_read: bool
    relative_time: str
    created_at: datetime


class UnreadNotificationCountResponse(BaseModel):
    """Okunmamış bildirim sayısı yanıtı."""

    unread_count: int = Field(ge=0)


class NotificationsReadAllResponse(BaseModel):
    """Tüm bildirimleri okundu işaretleme yanıtı."""

    updated_count: int = Field(ge=0)


# ---------------------------------------------------------------------------
# 4. Faz 11 — Favori Mağazalar, Favori Ürünler ve Tekrar Stokta Uyarı Şemaları
# ---------------------------------------------------------------------------


class FavoriteStoreActionResponse(BaseModel):
    """Favori mağaza ekleme/çıkarma yanıt şeması."""

    store_id: int
    is_favorite: bool


class FavoriteStoreItemResponse(BaseModel):
    """Sayfalı favori mağaza listesi öğesi."""

    favorite_id: int
    store_id: int
    store_name: str
    store_slug: str
    tagline: str | None = None
    city: str
    district: str
    neighborhood: str
    logo_url: str | None = None
    average_rating: Decimal
    review_count: int = Field(ge=0)
    is_published: bool
    offers_pickup: bool
    offers_local_delivery: bool
    favorited_at: datetime


class FavoriteProductActionResponse(BaseModel):
    """Favori ürün ekleme/çıkarma yanıt şeması."""

    product_id: int
    is_favorite: bool


class FavoriteProductItemResponse(BaseModel):
    """Sayfalı favori ürün listesi öğesi."""

    favorite_id: int
    product_id: int
    product_name: str
    product_slug: str
    store_id: int
    store_name: str
    store_slug: str
    price: Decimal
    stock_quantity: int = Field(ge=0)
    visibility_status: str
    cover_image_url: str | None = None
    favorited_at: datetime


class StockAlertResponse(BaseModel):
    """Tekrar stokta bildirim talebi yanıt şeması."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    product_id: int
    product_name: str
    is_active: bool
    created_at: datetime
