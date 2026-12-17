"""Kişisel aylık bütçe yönetimi ve tasarruf raporu Pydantic 2.10.3 şemaları."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import StrictSchema

YEAR_MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
BudgetStatusLevel = Literal["none", "success", "warning", "danger"]


class BudgetUpsertRequest(StrictSchema):
    """Aylık alışveriş bütçesi belirleme veya güncelleme isteği (`extra='forbid'`)."""

    year_month: str | None = Field(
        default=None,
        max_length=7,
        description="Hedef ay (YYYY-MM). Boş bırakılırsa geçerli ay kullanılır.",
    )
    monthly_limit: Decimal = Field(
        ...,
        gt=Decimal("0"),
        le=Decimal("99999999.99"),
        description="Aylık alışveriş bütçe limiti (TL, 0'dan büyük olmalıdır)",
    )
    warning_threshold_pct: int = Field(
        default=80,
        ge=50,
        le=100,
        description="Bütçe uyarı eşiği yüzdesi (50–100)",
    )

    @field_validator("year_month", mode="before")
    @classmethod
    def validate_year_month(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Ay formatı metin olmalıdır (YYYY-MM).")
        cleaned = value.strip()
        if not cleaned:
            return None
        if not YEAR_MONTH_PATTERN.match(cleaned):
            raise ValueError("Ay formatı 'YYYY-MM' biçiminde olmalıdır (ör. 2026-12).")
        return cleaned


class BudgetCategoryBreakdownItem(BaseModel):
    """Kategori bazlı aylık harcama dağılımı kalemi."""

    category_id: int
    category_name: str
    total_spent: Decimal
    percentage: float = Field(ge=0.0, le=100.0)


class BudgetStatusResponse(BaseModel):
    """Aylık bütçe durumu, kullanım yüzdesi ve kategori harcama dağılımı."""

    year_month: str
    has_budget: bool
    monthly_limit: Decimal | None = None
    warning_threshold_pct: int = Field(default=80, ge=50, le=100)
    total_spent: Decimal = Decimal("0.00")
    remaining_budget: Decimal | None = None
    usage_pct: float = Field(default=0.0, ge=0.0)
    is_warning: bool = False
    is_exceeded: bool = False
    status_level: BudgetStatusLevel = "none"
    status_message: str
    category_breakdown: list[BudgetCategoryBreakdownItem] = Field(default_factory=list)


class MonthlySavingsItem(BaseModel):
    """Tek bir aya ait harcama ve önlenen dürtüsel harcama (tasarruf) özeti."""

    year_month: str
    label: str
    monthly_limit: Decimal | None = None
    spent_amount: Decimal = Decimal("0.00")
    saved_amount: Decimal = Decimal("0.00")
    abandoned_count: int = Field(default=0, ge=0)


class BudgetSavingsReportResponse(BaseModel):
    """Son N aya ait harcama ve dürtüsel alışveriş tasarruf karşılaştırma raporu."""

    months: int = Field(ge=1, le=24)
    total_spent: Decimal = Decimal("0.00")
    total_saved: Decimal = Decimal("0.00")
    abandoned_count: int = Field(default=0, ge=0)
    net_protection_rate_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    supportive_summary: str
    monthly_series: list[MonthlySavingsItem] = Field(default_factory=list)
