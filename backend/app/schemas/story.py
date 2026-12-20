"""Ustanın Hikâyesi / Zanaat Kartları için Pydantic 2.10.3 istek ve yanıt şemaları."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta, StrictSchema


class CraftStoryCreateRequest(StrictSchema):
    """Yeni zanaat hikâyesi oluşturma isteği."""

    title: str = Field(
        min_length=3,
        max_length=140,
        description="Hikâye başlığı (3–140 karakter)",
    )
    story_text: str = Field(
        min_length=20,
        max_length=3000,
        description="Dükkânın veya arka raftaki ürünün emeğini anlatan hikâye (20–3000 karakter)",
    )
    care_tip: str | None = Field(
        default=None,
        max_length=300,
        description="Ürünün ömrünü uzatan bakım veya kullanım önerisi",
    )
    years_of_craft: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Ustanın veya atölyenin zanaat deneyimi (yıl)",
    )
    product_id: int | None = Field(
        default=None,
        ge=1,
        description="İlişkili ürün kimliği (isteğe bağlı)",
    )
    is_published: bool = Field(
        default=True,
        description="True ise hikâye mağaza vitrininde herkese açık yayınlanır",
    )


class CraftStoryUpdateRequest(StrictSchema):
    """Mevcut zanaat hikâyesini güncelleme isteği."""

    title: str | None = Field(default=None, min_length=3, max_length=140)
    story_text: str | None = Field(default=None, min_length=20, max_length=3000)
    care_tip: str | None = Field(default=None, max_length=300)
    years_of_craft: int | None = Field(default=None, ge=0, le=100)
    product_id: int | None = Field(default=None, ge=1)
    is_published: bool | None = None


class CraftStoryResponse(BaseModel):
    """Zanaat hikâyesi kartı yanıt şeması."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    store_name: str | None = None
    store_slug: str | None = None
    store_city: str | None = None
    store_district: str | None = None
    product_id: int | None = None
    product_name: str | None = None
    title: str
    story_text: str
    care_tip: str | None = None
    years_of_craft: int | None = None
    image_url: str | None = None
    is_published: bool
    created_at: datetime
    updated_at: datetime


class CraftStoryListResponse(BaseModel):
    """Sayfalanmış zanaat hikâyeleri yanıt zarfı."""

    success: bool = True
    message: str
    items: list[CraftStoryResponse]
    pagination: PaginationMeta
