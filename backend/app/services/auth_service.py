"""Kimlik doğrulama ve kullanıcı yönetimi iş mantığı servis katmanı."""

from __future__ import annotations

from datetime import timedelta
import hashlib
import hmac
import secrets
from typing import NoReturn

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, load_only

from app.core.config import get_settings
from app.core import totp
from app.core.security import (
    InvalidTokenError,
    TokenExpiredError,
    TokenPayload,
    account_login_limiter,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_dummy_password_hash,
    hash_password,
    is_token_revoked,
    login_rate_limiter,
    password_needs_rehash,
    password_reset_limiter,
    revoke_token,
    verify_password,
    was_rotated_long_ago,
)
from app.db.base import utc_now
from app.models.user import PasswordReset, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserPublicResponse,
    UserRole,
)
from app.schemas.common import PaginationMeta, PaginationParams
from app.services.audit_service import record_audit_log

RESET_CODE_MINUTES = 15
RESET_MAX_ATTEMPTS = 5

INVALID_CREDENTIALS_MSG = "E-posta adresi veya parola hatalı."


def _reject_login(
    db: Session, *, user_id: int | None, email: str, client_ip: str, reason: str, message: str
) -> NoReturn:
    """Başarısız denemeyi sayar, denetim kaydına yazar ve 401 verir."""
    login_rate_limiter.record_failure(f"{client_ip}:{email}")
    account_login_limiter.record_failure(email)
    record_audit_log(
        db,
        actor_user_id=user_id,
        action="auth.login_failed",
        target_type="user",
        target_id=user_id,
        ip_address=client_ip,
        metadata={"email": email, "reason": reason},
    )
    db.commit()
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=message)


def _check_second_step(db: Session, user: User, *, code: str | None, email: str, client_ip: str) -> None:
    """Parola doğruysa telefondaki kodu ister; aynı kod iki kez geçmez."""
    if code is None:
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail="Telefonundaki doğrulama uygulamasının gösterdiği 6 haneli kodu yaz.",
        )
    step = totp.matching_step(user.totp_nonce, code, last_step=user.totp_last_step)
    if step is not None:
        # Koşullu güncelleme: aynı kodla aynı anda gelen iki girişten yalnızca biri geçer
        claimed = db.execute(
            update(User)
            .where(User.id == user.id, or_(User.totp_last_step.is_(None), User.totp_last_step < step))
            .values(totp_last_step=step)
        )
        db.commit()
        if claimed.rowcount == 1:
            return
    _reject_login(
        db, user_id=user.id, email=email, client_ip=client_ip, reason="invalid_code",
        message="Kod hatalı ya da süresi geçmiş. Uygulamadaki yeni kodu yaz.",
    )


def _user_public_load_options():
    """Parola özetini çekmeden kullanıcı genel sütunlarını yükler (SELECT * yasağı)."""
    return load_only(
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


def _user_auth_load_options():
    """Kimlik doğrulama için gerekli kullanıcı sütunlarını açıkça yükler (SELECT * yasağı)."""
    return load_only(
        User.id,
        User.email,
        User.password_hash,
        User.totp_nonce,
        User.totp_last_step,
        User.full_name,
        User.phone,
        User.role,
        User.is_active,
        User.token_version,
        User.created_at,
        User.updated_at,
    )


def _issue_token_response(user: User) -> TokenResponse:
    settings = get_settings()
    access_token, _access_jti, _access_exp = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )
    refresh_token, _refresh_jti, _refresh_exp = create_refresh_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserPublicResponse.model_validate(user),
    )


def register_user(db: Session, payload: RegisterRequest) -> UserPublicResponse:
    """Yeni Müşteri veya Esnaf hesabı oluşturur; dış kayıtta Admin rolünü reddeder."""
    if payload.role not in ("musteri", "esnaf"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yönetici (admin) rolü dış kayıt ile alınamaz. Lütfen 'musteri' veya 'esnaf' seç.",
        )

    normalized_email = payload.email.strip().lower()
    existing_id = db.scalar(
        select(User.id).where(User.email == normalized_email)
    )
    if existing_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu e-posta adresi ile kayıtlı bir hesap zaten bulunuyor. Giriş yapmayı deneyebilirsin.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.role,
        is_active=True,
        token_version=1,
        terms_accepted_at=utc_now() if payload.terms_accepted else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserPublicResponse.model_validate(user)


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    *,
    client_ip: str,
) -> TokenResponse:
    """Sabit zamanlı parola doğrulama, brute-force koruması ve aktiflik kontrolüyle giriş yapar."""
    normalized_email = payload.email.strip().lower()
    rate_key = f"{client_ip}:{normalized_email}"

    retry_after = max(
        login_rate_limiter.get_retry_after(rate_key),
        account_login_limiter.get_retry_after(normalized_email),
    )
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Çok fazla hatalı giriş denemesi yaptın. "
                f"Yaklaşık {retry_after} saniye sonra tekrar dene."
            ),
            headers={"Retry-After": str(retry_after)},
        )

    user = db.scalars(
        select(User)
        .options(_user_auth_load_options())
        .where(User.email == normalized_email)
    ).first()

    if user is None:
        # Zamanlama saldırısıyla hesap varlığını sızdırmamak için sahte Argon2id doğrulaması
        verify_password(payload.password, get_dummy_password_hash())
        _reject_login(
            db, user_id=None, email=normalized_email, client_ip=client_ip,
            reason="invalid_credentials", message=INVALID_CREDENTIALS_MSG,
        )

    if not verify_password(payload.password, user.password_hash):
        _reject_login(
            db, user_id=user.id, email=normalized_email, client_ip=client_ip,
            reason="invalid_credentials", message=INVALID_CREDENTIALS_MSG,
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesabın pasif durumdadır. Destek veya yönetici ile iletişime geç.",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()
        db.refresh(user)

    if user.totp_nonce is not None:
        _check_second_step(db, user, code=payload.code, email=normalized_email, client_ip=client_ip)

    login_rate_limiter.clear_failures(rate_key)
    if user.role == "admin":
        record_audit_log(
            db, actor_user_id=user.id, action="auth.admin_login", target_type="user",
            target_id=user.id, ip_address=client_ip,
        )
        db.commit()
    return _issue_token_response(user)


def refresh_user_session(
    db: Session, refresh_token: str | None, *, client_ip: str | None = None
) -> TokenResponse:
    """Geçerli Refresh Token ile token rotasyonu yaparak yeni oturum anahtarları üretir."""
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturum yenileme anahtarı bulunamadı. Yeniden giriş yap.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturum yenileme süren doldu. Yeniden giriş yap.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz oturum yenileme anahtarı. Yeniden giriş yap.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if is_token_revoked(db, payload.jti):
        if was_rotated_long_ago(db, payload.jti):
            # Kopyalanmış anahtar şüphesi: hesabın açık bütün oturumları kapanır
            db.execute(
                update(User)
                .where(User.id == payload.user_id, User.token_version == payload.token_version)
                .values(token_version=User.token_version + 1)
            )
            record_audit_log(
                db, actor_user_id=payload.user_id, action="auth.refresh_reuse", target_type="user",
                target_id=payload.user_id, ip_address=client_ip,
            )
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bu oturum yenileme anahtarı daha önce kullanılmış veya iptal edilmiş. Yeniden giriş yap.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.scalars(
        select(User)
        .options(_user_public_load_options())
        .where(User.id == payload.user_id)
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturumla ilişkili kullanıcı bulunamadı. Yeniden giriş yap.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesabın pasif durumdadır. Oturum yenilenemez.",
        )

    if payload.token_version != user.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturumun güvenlik nedeniyle geçersiz kılınmış. Yeniden giriş yap.",
        )

    # Refresh token rotasyonu: eski yenileme anahtarını iptal et
    revoke_token(db, payload=payload, reason="refresh_rotation")
    db.commit()

    return _issue_token_response(user)


def logout_user(
    db: Session,
    *,
    access_payload: TokenPayload,
    refresh_token: str | None = None,
) -> None:
    """Mevcut Access Token'ı ve (varsa) Refresh Token'ı iptal eder."""
    revoke_token(db, payload=access_payload, reason="logout")

    if refresh_token:
        try:
            refresh_payload = decode_token(refresh_token, expected_type="refresh")
        except (TokenExpiredError, InvalidTokenError):
            refresh_payload = None
        if refresh_payload is not None and refresh_payload.user_id == access_payload.user_id:
            revoke_token(db, payload=refresh_payload, reason="logout")

    db.commit()


def change_user_password(
    db: Session,
    *,
    current_user_id: int,
    access_payload: TokenPayload,
    payload: ChangePasswordRequest,
    client_ip: str | None = None,
) -> None:
    """Mevcut parolayı doğrular, yeni Argon2id parolayı kaydeder ve tüm oturumları geçersiz kılar."""
    user = db.scalars(
        select(User)
        .options(_user_auth_load_options())
        .where(User.id == current_user_id)
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kullanıcı hesabı bulunamadı.",
        )

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mevcut parolan hatalı. Kontrol edip tekrar dene.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    revoke_token(db, payload=access_payload, reason="password_change")
    record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.password_changed",
        target_type="user",
        target_id=user.id,
        ip_address=client_ip,
    )
    db.commit()


def update_user_profile(
    db: Session, *, current_user_id: int, payload: ProfileUpdateRequest
) -> UserPublicResponse:
    """Kullanıcının kendi ad ve telefon bilgisini günceller."""
    user = db.scalars(
        select(User).options(_user_public_load_options()).where(User.id == current_user_id)
    ).one()
    user.full_name = payload.full_name
    user.phone = payload.phone
    db.commit()
    db.refresh(user)
    return UserPublicResponse.model_validate(user)


def _reset_code_hash(user_id: int, code: str) -> str:
    """Kısa kodun özeti gizli anahtarla alınır; veritabanı sızsa bile kod denenerek bulunamaz."""
    key = get_settings().jwt_secret_key.encode("utf-8")
    return hmac.new(key, f"parola-sifirlama:{user_id}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()


def create_password_reset(db: Session, *, email: str, client_ip: str) -> tuple[str, str, str] | None:
    """Hesap varsa tek kullanımlık kod üretir: (e-posta, ad, kod). Hesap yoksa None döner."""
    for key in (f"{client_ip}:{email}", f"hesap:{email}"):
        retry_after = password_reset_limiter.get_retry_after(key)
        if retry_after > 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Çok fazla kod istedin. Yaklaşık {retry_after // 60 + 1} dakika sonra tekrar dene.",
                headers={"Retry-After": str(retry_after)},
            )
    password_reset_limiter.record_failure(f"{client_ip}:{email}")
    password_reset_limiter.record_failure(f"hesap:{email}")

    user = db.scalars(
        select(User).options(_user_public_load_options()).where(User.email == email)
    ).first()
    if user is None or not user.is_active:
        return None

    now = utc_now()
    # Önceki kodlar geçersiz olur: aynı anda tek kod çalışır
    db.execute(
        update(PasswordReset)
        .where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))
        .values(used_at=now)
    )
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        PasswordReset(
            user_id=user.id,
            code_hash=_reset_code_hash(user.id, code),
            expires_at=now + timedelta(minutes=RESET_CODE_MINUTES),
        )
    )
    db.commit()
    return user.email, user.full_name, code


def reset_password_with_code(db: Session, payload: ResetPasswordRequest) -> None:
    """Kodu doğrular, yeni parolayı kaydeder ve açık bütün oturumları kapatır."""
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Kod hatalı ya da süresi dolmuş. Kodu kontrol et veya yeni kod iste.",
    )
    user = db.scalars(
        select(User).options(_user_auth_load_options()).where(User.email == payload.email)
    ).first()
    if user is None or not user.is_active:
        raise invalid

    now = utc_now()
    reset = db.scalars(
        select(PasswordReset)
        .where(
            PasswordReset.user_id == user.id,
            PasswordReset.used_at.is_(None),
            PasswordReset.expires_at > now,
            PasswordReset.failed_attempts < RESET_MAX_ATTEMPTS,
        )
        .order_by(PasswordReset.id.desc())
        .limit(1)
        .with_for_update()
    ).first()
    if reset is None:
        raise invalid
    if not hmac.compare_digest(reset.code_hash, _reset_code_hash(user.id, payload.code)):
        reset.failed_attempts += 1
        db.commit()
        raise invalid

    reset.used_at = now
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    db.commit()


def list_users_for_admin(
    db: Session,
    *,
    pagination: PaginationParams,
    role: UserRole | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[UserPublicResponse], PaginationMeta]:
    """Admin için sayfalanmış ve filtrelenebilir kullanıcı listesi döndürür."""
    filters = []
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )

    count_stmt = select(func.count(User.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total_items = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(User)
        .options(_user_public_load_options())
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    if filters:
        items_stmt = items_stmt.where(*filters)

    users = db.scalars(items_stmt).all()
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return [UserPublicResponse.model_validate(u) for u in users], meta


def update_user_active_status(
    db: Session,
    *,
    target_user_id: int,
    admin_user_id: int,
    is_active: bool,
    client_ip: str | None = None,
) -> UserPublicResponse:
    """Admin tarafından bir kullanıcının aktif/pasif durumunu günceller."""
    if target_user_id == admin_user_id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kendi yönetici hesabını pasif duruma alamazsın.",
        )

    user = db.scalars(
        select(User)
        .options(_user_public_load_options())
        .where(User.id == target_user_id)
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Belirtilen kullanıcı bulunamadı.",
        )

    user.is_active = is_active
    if not is_active:
        # Pasife alınan hesabın mevcut tüm oturumlarını anında geçersiz kıl
        user.token_version += 1

    record_audit_log(
        db,
        actor_user_id=admin_user_id,
        action="admin.user_status_changed",
        target_type="user",
        target_id=user.id,
        ip_address=client_ip,
        metadata={"is_active": is_active},
    )
    db.commit()
    db.refresh(user)
    return UserPublicResponse.model_validate(user)
