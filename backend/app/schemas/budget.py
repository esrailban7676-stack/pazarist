"""Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Tasarruf Raporu Pydantic 2.10.3 şemaları."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import StrictSchema

YEAR_MONTH_REGEX = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
BudgetStatusToken = Literal["unset", "success", "warning", "danger"]


def validate_year_month_str(value: Any) -> str | None:
    """YYYY-MM ay formatını doğrular; geçersizse Türkçe hata fırlatır."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Ay bilgisi 'YYYY-MM' biçiminde metin olmalıdır (ör. 2026-12).")
    cleaned = value.strip()
    if not cleaned:
        return None
    if not YEAR_MONTH_REGEX.match(cleaned):
        raise ValueError("Geçersiz ay formatı. Lütfen 'YYYY-MM' biçimini kullanın (ör. 2026-12).")
    return cleaned


class BudgetUpsertRequest(StrictSchema):
    """Aylık kişisel alışveriş bütçesi belirleme/güncelleme isteği (`extra='forbid'`)."""

    year_month: str | None = Field(
        default=None,
        description="Hedef ay (YYYY-MM). Boş bırakılırsa içinde bulunulan ay kullanılır.",
    )
    monthly_limit: Decimal = Field(
        ...,
        gt=Decimal("0.00"),
        le=Decimal("10000000.00"),
        description="Aylık alışveriş bütçe limiti (0 TL'den büyük olmalıdır).",
    )
    warning_threshold_pct: int = Field(
        default=80,
        ge=50,
        le=100,
        description="Bütçe uyarı eşiği yüzdesi (50–100).",
    )

    @field_validator("year_month", mode="before")
    @classmethod
    def check_year_month(cls, value: Any) -> str | None:
        return validate_year_month_str(value)


class BudgetUpsertResponse(BaseModel):
    """Kaydedilen aylık bütçe hedefi yanıtı."""

    id: int
    user_id: int
    year_month: str
    monthly_limit: Decimal
    warning_threshold_pct: int


class BudgetCategoryBreakdown(BaseModel):
    """Kategori bazlı aylık harcama dağılımı kalemi."""

    category_id: int | None = None
    category_name: str
    total_spent: Decimal
    percentage: float = Field(ge=0.0, le=100.0)


class BudgetStatusResponse(BaseModel):
    """Belirtilen ay için harcama, kalan bütçe ve kategori dağılımı özeti."""

    has_budget: bool
    year_month: str
    monthly_limit: Decimal | None = None
    warning_threshold_pct: int | None = None
    total_spent: Decimal = Decimal("0.00")
    remaining_budget: Decimal | None = None
    usage_pct: float = Field(default=0.0, ge=0.0)
    status_token: BudgetStatusToken = "unset"
    is_warning_reached: bool = False
    is_over_budget: bool = False
    status_message: str
    category_breakdown: list[BudgetCategoryBreakdown] = Field(default_factory=list)


class MonthlySavingsItem(BaseModel):
    """Aylık harcama ve önlenen dürtüsel harcama (tasarruf) karşılaştırması."""

    year_month: str
    month_label: str
    total_spent: Decimal
    prevented_impulse_savings: Decimal
    abandoned_count: int = Field(ge=0)
    order_count: int = Field(ge=0)


class SavingsReportResponse(BaseModel):
    """Son N aylık bilinçli tüketim ve dürtüsel alışveriş tasarruf raporu."""

    months: int = Field(ge=1, le=24)
    total_spent: Decimal
    total_prevented_savings: Decimal
    total_abandoned_count: int = Field(ge=0)
    savings_ratio_pct: float = Field(default=0.0, ge=0.0)
    supportive_message: str
    monthly_series: list[MonthlySavingsItem]


class CartBudgetWarning(BaseModel):
    """Sepet özeti içinde sunulan aylık bütçe aşım/uyarı nesnesi."""

    active: bool = True
    exceeds_budget: bool
    warning_reached: bool
    year_month: str
    monthly_limit: Decimal
    current_spent: Decimal
    remaining_budget: Decimal
    cart_total: Decimal
    projected_spent: Decimal
    exceeded_amount: Decimal = Decimal("0.00")
    usage_pct_after_cart: float = Field(ge=0.0)
    badge_token: Literal["success", "warning", "danger"]
    message: str
    waitlist_cta_label: str = "72 Saat Bekleme Listesi'ne Al"


class SmartFilterBudgetContext(BaseModel):
    """Akıllı Ürün Süzgeci değerlendirmesinde sunulan kalan bütçe bağlamı."""

    has_budget: bool
    year_month: str
    monthly_limit: Decimal | None = None
    remaining_budget: Decimal | None = None
    remaining_ratio_pct: float | None = None
    product_share_of_remaining_pct: float | None = None
    fits_remaining_budget: bool | None = None
    advisory_message: str
