"""Tasarruf kumbarası şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import StrictSchema
from app.schemas.store import _clean_required_text


class SavingsGoalRequest(StrictSchema):
    title: str = Field(..., min_length=2, max_length=80)
    target_amount: Decimal = Field(..., gt=Decimal("0"), max_digits=10, decimal_places=2)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        return _clean_required_text(value, field_label="Hedef adı", min_len=2, max_len=80)


class SavingsGoalResponse(BaseModel):
    title: str
    target_amount: Decimal


class SavingsEntry(BaseModel):
    waitlist_id: int
    product_name: str
    amount: Decimal
    decided_at: datetime | None = None


class SavingsResponse(BaseModel):
    total_saved: Decimal
    entry_count: int = Field(ge=0)
    entries: list[SavingsEntry]
    goal: SavingsGoalResponse | None = None
