"""KVKK uyumlu veri gizliliği ve hesap yönetimi uç noktaları (`/api/v1/privacy`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import (
    get_current_token_payload,
    get_current_user,
    resolve_client_ip,
)
from app.core.security import REFRESH_COOKIE_NAME, TokenPayload
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.security import (
    DeleteAccountRequest,
    DeleteAccountResponse,
    PrivacyDataExportResponse,
)
from app.services.privacy_service import (
    delete_and_anonymize_account,
    export_my_personal_data,
)

router = APIRouter(prefix="/api/v1/privacy", tags=["KVKK — Veri Gizliliği"])


@router.get(
    "/me/export",
    response_model=ApiResponse[PrivacyDataExportResponse],
    summary="Kullanıcının kişisel verilerini yapılandırılmış JSON olarak dışa aktarır",
)
def export_my_data_endpoint(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[PrivacyDataExportResponse]:
    export_payload = export_my_personal_data(
        db,
        current_user=current_user,
        client_ip=resolve_client_ip(request),
    )
    return ApiResponse[PrivacyDataExportResponse](
        success=True,
        message="Kişisel verileriniz KVKK kapsamında başarıyla hazırlandı.",
        data=export_payload,
    )


@router.post(
    "/me/delete-account",
    response_model=ApiResponse[DeleteAccountResponse],
    summary="Mevcut parola teyidiyle hesabı anonimleştirir ve tüm JWT oturumlarını iptal eder",
)
def delete_my_account_endpoint(
    payload: DeleteAccountRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    token_payload: TokenPayload = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> ApiResponse[DeleteAccountResponse]:
    result = delete_and_anonymize_account(
        db,
        current_user_id=current_user.id,
        access_payload=token_payload,
        payload=payload,
        client_ip=resolve_client_ip(request),
    )
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=(settings.app_env == "production"),
        samesite="lax",
    )
    return ApiResponse[DeleteAccountResponse](
        success=True,
        message=result.message,
        data=result,
    )
