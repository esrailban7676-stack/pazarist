"""Akıllı Ürün Süzgeci, 72 Saat Bekleme Listesi ve Bilinçli Tüketim Özeti Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.budget import SmartFilterBudgetContext
from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text

RecommendationCode = Literal["bilincli_ihtiyac", "dusunmeye_deger", "yuksek_risk"]
BadgeToken = Literal["success", "warning", "danger"]
WaitlistStatus = Literal["beklemede", "sure_doldu", "vazgecildi", "satin_alindi"]
WaitlistDecision = Literal["vazgecildi", "satin_alindi"]


class SmartFilterEvaluateRequest(StrictSchema):
    """Bilinçli Satın Alma Skorlama Motoru değerlendirme isteği."""

    product_id: int = Field(ge=1, description="Değerlendirilecek ürün kimliği")
    need_level: int = Field(ge=1, le=5, description="Gerçek ihtiyaç düzeyi (1–5)")
    budget_fit: int = Field(ge=1, le=5, description="Bütçeye uygunluk düzeyi (1–5)")
    usage_frequency: int = Field(ge=1, le=5, description="Beklenen kullanım sıklığı (1–5)")
    already_own_similar: bool = Field(
        description="Halihazırda benzer bir ürüne sahip misiniz?"
    )
    planned_purchase: bool = Field(
        description="Bu alışveriş önceden planlanmış mıydı?"
    )
    user_note: str | None = Field(
        default=None,
        max_length=300,
        description="Kullanıcının kendine bıraktığı kısa düşünme notu (maks. 300 karakter)",
    )

    @field_validator("user_note")
    @classmethod
    def sanitize_user_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_plain_text(value)
        return cleaned or None


class RepairAlternativeHint(BaseModel):
    """Akıllı Ürün Süzgeci yanıtında sunulan yerel tamir ustası önerisi."""

    service_id: int
    store_id: int
    store_name: str
    store_slug: str
    store_district: str
    store_neighborhood: str
    title: str
    estimated_min_price: float
    estimated_max_price: float
    turnaround_days: int
    booking_endpoint: str


class SmartFilterEvaluateResponse(BaseModel):
    """Bilinçli Satın Alma Skoru, gerekçeler ve 72 saat bekleme önerisi yanıtı."""

    score_id: int
    product_id: int
    product_name: str
    product_price: float
    store_name: str
    score: int = Field(ge=0, le=100)
    recommendation_code: RecommendationCode
    recommendation_label: str
    badge_token: BadgeToken
    reasons: list[str]
    savings_suggestion: str
    estimated_savings_tl: float
    suggest_waitlist: bool
    waitlist_action_hint: str
    waitlist_endpoint: str | None = None
    budget_context: SmartFilterBudgetContext | None = None
    repair_alternatives: list[RepairAlternativeHint] = Field(default_factory=list)
    repair_hint_message: str | None = None
    user_note: str | None = None
    created_at: datetime


class SmartFilterHistoryItem(BaseModel):
    """Kullanıcının geçmiş Akıllı Ürün Süzgeci değerlendirme kaydı."""

    score_id: int
    product_id: int
    product_name: str
    product_price: float
    store_name: str
    need_level: int
    budget_fit: int
    usage_frequency: int
    already_own_similar: bool
    planned_purchase: bool
    score: int
    recommendation_code: RecommendationCode
    recommendation_label: str
    badge_token: BadgeToken
    reasons: list[str]
    user_note: str | None = None
    created_at: datetime


class WaitlistCreateRequest(StrictSchema):
    """72 Saat Bekleme Listesine ürün ekleme isteği."""

    product_id: int = Field(ge=1, description="Bekleme listesine eklenecek ürün kimliği")
    score_id: int | None = Field(
        default=None,
        ge=1,
        description="İlişkili Akıllı Ürün Süzgeci değerlendirme kimliği (opsiyonel)",
    )


class WaitlistDecisionRequest(StrictSchema):
    """Bekleme listesindeki ürün için kullanıcı kararı."""

    decision: WaitlistDecision = Field(
        description="Kullanıcı kararı: 'vazgecildi' veya 'satin_alindi'"
    )
    override_confirmed: bool = Field(
        default=False,
        description="72 saat dolmadan satın alma kararı için açık kullanıcı onayı",
    )


class WaitlistItemResponse(BaseModel):
    """72 Saat Bekleme Listesi öğe yanıtı."""

    id: int
    product_id: int
    product_name: str
    product_slug: str
    store_id: int
    store_name: str
    score_id: int | None = None
    initial_price: float
    current_price: float
    stock_quantity: int
    in_stock: bool
    status: WaitlistStatus
    remaining_seconds: int = Field(ge=0)
    is_unlocked: bool
    countdown_label: str
    unlock_at: datetime
    decided_at: datetime | None = None
    created_at: datetime


class WaitlistDecisionResponse(BaseModel):
    """Bekleme listesi kararı sonrası yanıt (tasarruf veya satın alma özeti)."""

    item: WaitlistItemResponse
    saved_amount_tl: float = Field(ge=0)
    feedback_message: str


class SmartFilterSummaryResponse(BaseModel):
    """Kullanıcının Bilinçli Tüketim ve Tasarruf Analitiği özeti."""

    total_evaluated_count: int = Field(ge=0)
    average_score: float = Field(ge=0, le=100)
    active_waitlist_count: int = Field(ge=0)
    abandoned_count: int = Field(ge=0)
    purchased_count: int = Field(ge=0)
    protected_budget_tl: float = Field(ge=0)
    supportive_message: str
