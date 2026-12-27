"""İletişim formu ve yönetici özet şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text


class ContactCreateRequest(StrictSchema):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr = Field(..., max_length=191)
    message: str = Field(..., min_length=10, max_length=1000)

    @field_validator("full_name", mode="before")
    @classmethod
    def clean_name(cls, value: Any) -> Any:
        return sanitize_plain_text(value) if isinstance(value, str) else value

    @field_validator("message", mode="before")
    @classmethod
    def clean_message(cls, value: Any) -> Any:
        return sanitize_plain_text(value, allow_newlines=True) if isinstance(value, str) else value


class ContactMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    message: str
    is_read: bool
    created_at: datetime


class AdminSummaryResponse(BaseModel):
    """Yönetici panelinin üstündeki sayılar."""

    customer_count: int = Field(ge=0)
    merchant_count: int = Field(ge=0)
    live_store_count: int = Field(ge=0)
    pending_store_count: int = Field(ge=0)
    product_count: int = Field(ge=0)
    order_count: int = Field(ge=0)
    completed_revenue: Decimal
    unread_message_count: int = Field(ge=0)
