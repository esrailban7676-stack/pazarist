"""Kimlik doğrulama ve kullanıcı yönetimi için Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength
from app.schemas.common import StrictSchema
from app.utils.sanitize import sanitize_plain_text

PublicRole = Literal["musteri", "esnaf"]
UserRole = Literal["musteri", "esnaf", "admin"]

_PHONE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,20}$")


def _clean_full_name(value: str) -> str:
    cleaned = sanitize_plain_text(value)
    if len(cleaned) < 2:
        raise ValueError("Ad soyad en az 2 karakter olmalıdır.")
    return cleaned


def _clean_phone(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = value.strip()
    if not cleaned:
        return None
    if not _PHONE_PATTERN.match(cleaned):
        raise ValueError(
            "Telefon numarası 7 ile 20 karakter arasında geçerli bir biçimde olmalıdır."
        )
    return cleaned


class RegisterRequest(StrictSchema):
    """Yeni kullanıcı kayıt isteği (Admin rolü dış kayıtta kesinlikle kapalıdır)."""

    email: EmailStr = Field(..., max_length=191)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    role: PublicRole = Field(default="musteri")
    terms_accepted: bool | None = Field(
        default=None,
        description="Kullanım koşulları ve KVKK metni onayı; kayıt formu her zaman gönderir",
    )

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        return _clean_full_name(value)

    @field_validator("terms_accepted")
    @classmethod
    def require_terms(cls, value: bool | None) -> bool | None:
        if value is False:
            raise ValueError("Kayıt olmak için kullanım koşullarını ve KVKK metnini onaylamalısın.")
        return value

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("role", mode="before")
    @classmethod
    def prevent_admin_registration(cls, value: Any) -> Any:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized == "admin":
                raise ValueError(
                    "Yönetici (admin) rolü dış kayıt ile alınamaz. Lütfen 'musteri' veya 'esnaf' rolünü seç."
                )
            return normalized
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: Any) -> Any:
        return _clean_phone(value)


class LoginRequest(StrictSchema):
    """Kullanıcı giriş isteği."""

    email: EmailStr = Field(..., max_length=191)
    password: str = Field(..., min_length=1, max_length=128)
    code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(StrictSchema):
    """Oturum yenileme isteği (body boşsa HttpOnly çerezden okunur)."""

    refresh_token: str | None = Field(default=None, min_length=10, max_length=2048)


class LogoutRequest(StrictSchema):
    """Çıkış isteği (opsiyonel olarak refresh token gövdeden de iletilebilir)."""

    refresh_token: str | None = Field(default=None, min_length=10, max_length=2048)


class ChangePasswordRequest(StrictSchema):
    """Parola değiştirme isteği."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def ensure_different_password(self) -> "ChangePasswordRequest":
        if self.new_password == self.current_password:
            raise ValueError("Yeni parola mevcut parolandan farklı olmalıdır.")
        return self


class ProfileUpdateRequest(StrictSchema):
    """Kullanıcının kendi ad ve telefonunu güncelleme isteği."""

    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        return _clean_full_name(value)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: Any) -> Any:
        return _clean_phone(value)


class ForgotPasswordRequest(StrictSchema):
    """Parola sıfırlama kodu isteği."""

    email: EmailStr = Field(..., max_length=191)

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResetPasswordRequest(ForgotPasswordRequest):
    """E-postaya gelen kodla yeni parola belirleme isteği."""

    code: str = Field(..., pattern=r"^[0-9]{6}$")
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class UserStatusUpdateRequest(StrictSchema):
    """Admin kullanıcı aktif/pasif durumu güncelleme isteği."""

    is_active: bool


class UserPublicResponse(BaseModel):
    """Kullanıcının parola özetini içermeyen güvenli genel profil yanıtı."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: str | None = None
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    """Giriş ve yenileme sonrası dönen JWT oturum yanıtı."""

    access_token: str
    refresh_token: str | None = Field(default=None, description="Yanıtta boştur; anahtar HttpOnly çerezdedir")
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., ge=60, description="Access Token geçerlilik süresi (saniye)")
    user: UserPublicResponse
