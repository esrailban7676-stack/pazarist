"""Admin kullanıcı yönetimi uç noktaları (`/api/v1/admin/users`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles, resolve_client_ip
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import UserPublicResponse, UserRole, UserStatusUpdateRequest
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.services.auth_service import list_users_for_admin, update_user_active_status

router = APIRouter(prefix="/api/v1/admin", tags=["Yönetim — Kullanıcılar"])


@router.get(
    "/users",
    response_model=PaginatedResponse[UserPublicResponse],
    summary="Admin için tüm kullanıcıları zorunlu sayfalama ile listeler",
)
def admin_list_users_endpoint(
    pagination: PaginationParams = Depends(),
    role: UserRole | None = Query(default=None, description="Rol filtresi (musteri, esnaf, admin)"),
    is_active: bool | None = Query(default=None, description="Aktiflik durumu filtresi"),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
        description="E-posta veya ad-soyad arama metni",
    ),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserPublicResponse]:
    items, meta = list_users_for_admin(
        db,
        pagination=pagination,
        role=role,
        is_active=is_active,
        search=search,
    )
    message = (
        "Kullanıcı listesi başarıyla getirildi."
        if items
        else "Seçilen filtrelere uygun kullanıcı kaydı bulunamadı."
    )
    return PaginatedResponse[UserPublicResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.patch(
    "/users/{user_id}/status",
    response_model=ApiResponse[UserPublicResponse],
    summary="Admin tarafından kullanıcının aktif/pasif durumunu günceller",
)
def admin_update_user_status_endpoint(
    payload: UserStatusUpdateRequest,
    request: Request,
    user_id: int = Path(..., ge=1, description="Güncellenecek kullanıcı kimliği"),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[UserPublicResponse]:
    updated = update_user_active_status(
        db,
        target_user_id=user_id,
        admin_user_id=admin_user.id,
        is_active=payload.is_active,
        client_ip=resolve_client_ip(request),
    )
    status_label = "aktif" if updated.is_active else "pasif"
    return ApiResponse[UserPublicResponse](
        success=True,
        message=f"Kullanıcı hesabı başarıyla {status_label} duruma alındı.",
        data=updated,
    )
