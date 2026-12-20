"""Kimlik doğrulama uç noktaları (`/api/v1/auth`)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_token_payload, get_current_user, resolve_client_ip
from app.core.security import REFRESH_COOKIE_NAME, TokenPayload
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserPublicResponse,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    logout_user,
    refresh_user_session,
    register_user,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Kimlik Doğrulama"])


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Refresh Token'ı HttpOnly + SameSite=Lax güvenlik bayraklarıyla çereze yazar."""
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=(settings.app_env == "production"),
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Refresh Token çerezini güvenli biçimde temizler."""
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=(settings.app_env == "production"),
        samesite="lax",
    )


def _resolve_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post(
    "/register",
    response_model=ApiResponse[UserPublicResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Yeni Müşteri veya Esnaf hesabı oluşturur",
)
def register_endpoint(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[UserPublicResponse]:
    user = register_user(db, payload)
    return ApiResponse[UserPublicResponse](
        success=True,
        message="Hesabınız başarıyla oluşturuldu. Şimdi giriş yapabilirsiniz.",
        data=user,
    )


@router.post(
    "/login",
    response_model=ApiResponse[TokenResponse],
    summary="E-posta ve parola ile giriş yaparak JWT oturumu başlatır",
)
def login_endpoint(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    token_data = authenticate_user(
        db,
        payload,
        client_ip=resolve_client_ip(request),
    )
    _set_refresh_cookie(response, token_data.refresh_token)
    return ApiResponse[TokenResponse](
        success=True,
        message="Giriş başarılı. Pazarist'e hoş geldiniz.",
        data=token_data,
    )


@router.post(
    "/refresh",
    response_model=ApiResponse[TokenResponse],
    summary="Refresh Token ile yeni Access/Refresh Token çifti üretir",
)
def refresh_endpoint(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    raw_refresh = (
        payload.refresh_token
        if payload and payload.refresh_token
        else request.cookies.get(REFRESH_COOKIE_NAME)
    )
    token_data = refresh_user_session(db, raw_refresh)
    _set_refresh_cookie(response, token_data.refresh_token)
    return ApiResponse[TokenResponse](
        success=True,
        message="Oturumunuz başarıyla yenilendi.",
        data=token_data,
    )


@router.post(
    "/logout",
    response_model=ApiResponse[None],
    summary="Mevcut oturumu sonlandırır ve token'ları iptal eder",
)
def logout_endpoint(
    request: Request,
    response: Response,
    payload: LogoutRequest | None = Body(default=None),
    _current_user: User = Depends(get_current_user),
    token_payload: TokenPayload = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    raw_refresh = (
        payload.refresh_token
        if payload and payload.refresh_token
        else request.cookies.get(REFRESH_COOKIE_NAME)
    )
    logout_user(
        db,
        access_payload=token_payload,
        refresh_token=raw_refresh,
    )
    _clear_refresh_cookie(response)
    return ApiResponse[None](
        success=True,
        message="Oturumunuz güvenli bir şekilde sonlandırıldı.",
        data=None,
    )


@router.get(
    "/me",
    response_model=ApiResponse[UserPublicResponse],
    summary="Oturum açmış kullanıcının profil bilgilerini döndürür",
)
def me_endpoint(
    current_user: User = Depends(get_current_user),
) -> ApiResponse[UserPublicResponse]:
    return ApiResponse[UserPublicResponse](
        success=True,
        message="Kullanıcı profili başarıyla getirildi.",
        data=UserPublicResponse.model_validate(current_user),
    )


@router.patch(
    "/password",
    response_model=ApiResponse[None],
    summary="Oturum açmış kullanıcının parolasını günceller ve eski oturumları kapatır",
)
def change_password_endpoint(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    token_payload: TokenPayload = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    change_user_password(
        db,
        current_user_id=current_user.id,
        access_payload=token_payload,
        payload=payload,
        client_ip=resolve_client_ip(request),
    )
    _clear_refresh_cookie(response)
    return ApiResponse[None](
        success=True,
        message=(
            "Parolanız başarıyla güncellendi. Güvenliğiniz için mevcut oturumlarınız "
            "sonlandırıldı; lütfen yeni parolanızla tekrar giriş yapın."
        ),
        data=None,
    )
