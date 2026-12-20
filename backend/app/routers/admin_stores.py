"""Admin mağaza doğrulama uç noktaları (`/api/v1/admin/stores`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Request
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles, resolve_client_ip
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.store import (
    PendingStoreItemResponse,
    StoreDetailResponse,
    StoreVerificationActionRequest,
)
from app.services.store_service import (
    list_pending_stores_for_admin,
    verify_store_by_admin,
)

router = APIRouter(prefix="/api/v1/admin/stores", tags=["Yönetim — Mağaza Doğrulama"])


@router.get(
    "/pending",
    response_model=PaginatedResponse[PendingStoreItemResponse],
    summary="Admin için onay bekleyen yerel esnaf mağazalarını sayfalama ile listeler",
)
def admin_list_pending_stores_endpoint(
    pagination: PaginationParams = Depends(),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PendingStoreItemResponse]:
    items, meta = list_pending_stores_for_admin(db, pagination=pagination)
    message = (
        "Onay bekleyen mağaza başvuruları başarıyla listelendi."
        if items
        else "Şu anda onay bekleyen mağaza başvurusu bulunmuyor."
    )
    return PaginatedResponse[PendingStoreItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.patch(
    "/{store_id}/verify",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Admin tarafından mağaza doğrulama başvurusunu onaylar veya reddeder",
)
def admin_verify_store_endpoint(
    payload: StoreVerificationActionRequest,
    request: Request,
    store_id: int = Path(..., ge=1, description="Doğrulanacak mağaza kimliği"),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store = verify_store_by_admin(
        db,
        store_id=store_id,
        admin_user=admin_user,
        payload=payload,
        client_ip=resolve_client_ip(request),
    )
    message = (
        "Mağaza başarıyla onaylandı; 'Doğrulanmış Esnaf' rozeti aktif edildi ve vitrin yayına alındı."
        if store.verification_status == "onaylandi"
        else "Mağaza doğrulama başvurusu reddedildi ve açıklama esnafa iletildi."
    )
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=message,
        data=store,
    )
