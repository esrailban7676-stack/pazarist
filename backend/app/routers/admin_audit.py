"""Admin denetim kayıtları (`audit_logs`) uç noktaları (`/api/v1/admin/audit-logs`)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationParams
from app.schemas.security import AuditLogItemResponse
from app.services.audit_service import list_audit_logs_for_admin

router = APIRouter(
    prefix="/api/v1/admin/audit-logs",
    tags=["Yönetim — Denetim Kayıtları"],
)


@router.get(
    "",
    response_model=PaginatedResponse[AuditLogItemResponse],
    summary="Admin için tarih, aksiyon ve aktör filtreli denetim kayıtlarını listeler",
)
def admin_list_audit_logs_endpoint(
    pagination: PaginationParams = Depends(),
    action: str | None = Query(
        default=None,
        min_length=2,
        max_length=80,
        description="Olay/aksiyon kodu filtresi (örn: auth.login_failed)",
    ),
    actor_user_id: int | None = Query(
        default=None,
        ge=1,
        description="İşlemi yapan kullanıcı kimliği filtresi",
    ),
    date_from: date | None = Query(
        default=None,
        description="Başlangıç tarihi (YYYY-MM-DD)",
    ),
    date_to: date | None = Query(
        default=None,
        description="Bitiş tarihi (YYYY-MM-DD)",
    ),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogItemResponse]:
    items, meta = list_audit_logs_for_admin(
        db,
        pagination=pagination,
        action=action,
        actor_user_id=actor_user_id,
        date_from=date_from,
        date_to=date_to,
    )
    message = (
        "Denetim kayıtları başarıyla getirildi."
        if items
        else "Seçilen filtrelere uygun denetim kaydı bulunamadı."
    )
    return PaginatedResponse[AuditLogItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
