"""FastAPI kimlik doğrulama, RBAC ve kaynak sahipliği (IDOR koruması) bağımlılıkları."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.core.security import (
    InvalidTokenError,
    TokenExpiredError,
    TokenPayload,
    decode_token,
    is_token_revoked,
)
from app.db.session import get_db
from app.models.user import User

VALID_ROLES: frozenset[str] = frozenset({"esnaf", "musteri", "admin"})

ROLE_LABELS_TR: dict[str, str] = {
    "esnaf": "Esnaf",
    "musteri": "Müşteri",
    "admin": "Yönetici (Admin)",
}

_bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_token_payload(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> TokenPayload:
    """Authorization Bearer başlığındaki Access Token'ı doğrular ve iptal kontrolü yapar."""
    cached: TokenPayload | None = getattr(request.state, "auth_token_payload", None)
    if cached is not None:
        return cached

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized(
            "Bu işlem için oturum açmanız gerekiyor. Lütfen geçerli bir Bearer erişim anahtarı gönderin."
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except TokenExpiredError as exc:
        raise _unauthorized(str(exc)) from exc
    except InvalidTokenError as exc:
        raise _unauthorized(str(exc)) from exc

    if is_token_revoked(db, payload.jti):
        raise _unauthorized("Bu oturum sonlandırılmış. Lütfen yeniden giriş yapın.")

    request.state.auth_token_payload = payload
    return payload


def get_current_user(
    token_payload: TokenPayload = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> User:
    """Doğrulanmış kullanıcıyı `SELECT *` yerine yalnızca gerekli sütunlarla yükler."""
    stmt = (
        select(User)
        .options(
            load_only(
                User.id,
                User.email,
                User.full_name,
                User.phone,
                User.role,
                User.is_active,
                User.token_version,
                User.created_at,
                User.updated_at,
            )
        )
        .where(User.id == token_payload.user_id)
    )
    user = db.scalars(stmt).first()
    if user is None:
        raise _unauthorized("Oturumunuzla ilişkili kullanıcı bulunamadı. Lütfen yeniden giriş yapın.")

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesabınız pasif durumdadır. Bu işlem için erişiminiz kapatılmıştır.",
        )

    if token_payload.token_version != user.token_version:
        raise _unauthorized(
            "Oturumunuz güvenlik nedeniyle geçersiz kılınmış. Lütfen yeniden giriş yapın."
        )

    return user


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    """Belirtilen rollere sahip kullanıcıları kabul eden RBAC FastAPI bağımlılığı üretir.

    Örnek kullanım:
        Depends(require_roles("esnaf"))
        Depends(require_roles("musteri"))
        Depends(require_roles("admin"))
        Depends(require_roles("esnaf", "admin"))
    """
    normalized_roles = tuple(role.strip().lower() for role in allowed_roles if role.strip())
    if not normalized_roles:
        raise ValueError("require_roles en az bir rol adı almalıdır.")

    invalid_roles = [role for role in normalized_roles if role not in VALID_ROLES]
    if invalid_roles:
        raise ValueError(f"Geçersiz rol tanımı: {', '.join(invalid_roles)}")

    allowed_set = frozenset(normalized_roles)
    readable_roles = ", ".join(ROLE_LABELS_TR[r] for r in normalized_roles)

    def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Bu işlemi gerçekleştirmek için yetkiniz bulunmuyor. "
                    f"Gerekli yetki: {readable_roles}."
                ),
            )
        return current_user

    return _role_checker


def verify_ownership(
    *,
    resource_owner_id: int,
    current_user: User,
    allow_admin: bool = True,
    resource_label: str = "kaynak",
) -> None:
    """IDOR saldırılarına karşı sunucu tarafı kaynak sahipliği doğrulaması yapar.

    Kaynak sahibi olmayan kullanıcılar (admin istisnası hariç) standart 403 Forbidden
    Türkçe hata yanıtı ile engellenir.
    """
    if current_user.id == resource_owner_id:
        return
    if allow_admin and current_user.role == "admin":
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            f"Bu {resource_label} üzerinde işlem yapma yetkiniz bulunmuyor. "
            "Yalnızca kendi kayıtlarınıza erişebilirsiniz."
        ),
    )


def resolve_client_ip(request: Request) -> str:
    """İstemci IP adresini X-Forwarded-For veya bağlantı bilgisinden çözer."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
