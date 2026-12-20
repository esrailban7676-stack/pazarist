"""Denetim kayıtları, içerik şikâyetleri ve KVKK veri gizliliği şemaları."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import StrictSchema

ReportTargetType = Literal["product", "review", "store"]
ReportReasonCode = Literal[
    "yaniltici_urun",
    "sahte_indirim",
    "uygunsuz_yorum",
    "kural_disi_magaza",
    "diger",
]
ReportStatus = Literal["beklemede", "onaylandi", "reddedildi"]
ReportResolveAction = Literal["pasife_al", "reddet"]


class AuditLogItemResponse(BaseModel):
    """Admin denetim günlüğü satırı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    actor_email: str | None = None
    action: str
    target_type: str | None
    target_id: int | None
    ip_address: str | None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ContentReportCreateRequest(StrictSchema):
    """Kullanıcı içerik şikâyeti oluşturma isteği."""

    target_type: ReportTargetType
    target_id: int = Field(..., ge=1)
    reason_code: ReportReasonCode
    description: str | None = Field(default=None, min_length=5, max_length=600)


class ContentReportResponse(BaseModel):
    """Kullanıcıya dönen şikâyet kaydı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter_id: int
    target_type: ReportTargetType
    target_id: int
    reason_code: ReportReasonCode
    description: str | None
    status: ReportStatus
    resolution_note: str | None
    created_at: datetime


class AdminContentReportResponse(ContentReportResponse):
    """Admin moderasyon kuyruğu için zenginleştirilmiş şikâyet kaydı."""

    reporter_email: str | None = None
    reporter_name: str | None = None
    target_summary: str | None = None
    resolved_by: int | None = None


class ContentReportResolveRequest(StrictSchema):
    """Admin şikâyet çözümleme isteği."""

    action: ReportResolveAction
    resolution_note: str | None = Field(default=None, min_length=3, max_length=400)


class DeleteAccountRequest(StrictSchema):
    """KVKK uyumlu güvenli hesap silme / anonimleştirme isteği."""

    current_password: str = Field(..., min_length=1, max_length=128)


class DeleteAccountResponse(BaseModel):
    """Hesap anonimleştirme sonucu."""

    user_id: int
    anonymized: bool
    tokens_revoked: bool
    message: str


class PrivacyDataExportResponse(BaseModel):
    """KVKK uyumlu kişisel veri dışa aktarma paketi (hassas parola alanları hariç)."""

    exported_at: datetime
    profile: dict[str, Any]
    stores: list[dict[str, Any]]
    orders: list[dict[str, Any]]
    smart_filters: list[dict[str, Any]]
    waitlist_items: list[dict[str, Any]]
    questions: list[dict[str, Any]]
    reviews: list[dict[str, Any]]
    reports: list[dict[str, Any]]
