"""Ortak Pydantic 2.10.3 sayfalama, yanıt zarfı ve hata şemaları."""

from __future__ import annotations

from datetime import datetime
from math import ceil
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class StrictSchema(BaseModel):
    """Faz 1+ tüm istek şemaları için katı doğrulama tabanı (extra='forbid')."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PaginationParams(StrictSchema):
    """Zorunlu sayfalama parametreleri (varsayılan limit=20, maks. 50)."""

    page: int = Field(default=1, ge=1, description="Sayfa numarası (1'den başlar)")
    limit: int = Field(default=20, ge=1, le=50, description="Sayfa başına kayıt sayısı (maks. 50)")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


class PaginationMeta(BaseModel):
    """Sayfalanmış liste yanıtları için metadata."""

    page: int = Field(ge=1)
    limit: int = Field(ge=1, le=50)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool

    @classmethod
    def from_query(cls, *, page: int, limit: int, total_items: int) -> "PaginationMeta":
        total_pages = ceil(total_items / limit) if total_items > 0 else 0
        return cls(
            page=page,
            limit=limit,
            total_items=total_items,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1,
        )


class ApiResponse(BaseModel, Generic[T]):
    """Tekil API yanıtları için standart zarf."""

    success: bool = True
    message: str
    data: T | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    """Listeleme ve arama uç noktaları için zorunlu sayfalanmış yanıt zarfı."""

    success: bool = True
    message: str
    items: list[T]
    pagination: PaginationMeta


class ErrorDetail(BaseModel):
    """Alan bazlı Türkçe doğrulama hatası detayı."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Tüm hata durumları için standart Türkçe JSON yanıtı."""

    success: bool = False
    error_code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class HealthData(BaseModel):
    """Sağlık kontrolü yanıt verisi."""

    status: str
    app_name: str
    environment: str
    database: str
    timestamp: datetime
