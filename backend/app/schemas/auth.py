"""Kimlik doğrulama ve kullanıcı yönetimi için Pydantic 2.10.3 şemaları."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength
from app.schemas.common import StrictSchema

PublicRole = Literal["musteri", "esnaf"]
UserRole = Literal["musteri", "esnaf", "admin"]

_PHONE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,20}$")


class RegisterRequest(StrictSchema):
    """Yeni kullanıcı kayıt isteği (Admin rolü dış kayıtta kesinlikle kapalıdır)."""

    email: EmailStr = Field(..., max_length=191)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    role: PublicRole = Field(default="musteri")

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
                    "Yönetici (admin) rolü dış kayıt ile alınamaz. Lütfen 'musteri' veya 'esnaf' rolünü seçin."
                )
            return normalized
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            if not _PHONE_PATTERN.match(cleaned):
                raise ValueError(
                    "Telefon numarası 7 ile 20 karakter arasında geçerli bir biçimde olmalıdır."
                )
            return cleaned
        return value


class LoginRequest(StrictSchema):
    """Kullanıcı giriş isteği."""

    email: EmailStr = Field(..., max_length=191)
    password: str = Field(..., min_length=1, max_length=128)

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
            raise ValueError("Yeni parola mevcut parolanızdan farklı olmalıdır.")
        return self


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
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., ge=60, description="Access Token geçerlilik süresi (saniye)")
    user: UserPublicResponse
