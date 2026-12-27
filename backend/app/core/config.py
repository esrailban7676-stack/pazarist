"""Pazarist ortam yapılandırması (pydantic-settings 2.6.1).

Tüm gizli anahtarlar ve veritabanı bağlantı bilgileri yalnızca `.env`
dosyasından veya ortam değişkenlerinden okunur; kaynak kodda sır tutulmaz.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


_PLACEHOLDER_WORDS = ("degistirin", "girin", "yazin", "buraya", "uretim_icin", "example")


def _looks_like_placeholder(value: str) -> bool:
    """Örnek .env dosyalarından kopyalanıp değiştirilmemiş değeri tanır."""
    lowered = value.lower()
    return any(word in lowered for word in _PLACEHOLDER_WORDS)


class Settings(BaseSettings):
    """Uygulama yapılandırma şeması."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Uygulama
    app_name: str = Field(default="Pazarist API", min_length=2, max_length=100)
    app_env: Literal["development", "test", "production"] = Field(default="development")
    app_debug: bool = Field(default=False)

    # Veritabanı (MySQL 8.0 / MariaDB 10.4.32)
    db_host: str = Field(default="127.0.0.1", min_length=1)
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str = Field(default="pazarist_db", min_length=1)
    db_user: str = Field(default="root", min_length=1)
    db_password: str = Field(default="")
    database_url: str | None = Field(default=None)

    # JWT Güvenliği
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30, ge=5, le=120)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=30)

    # CORS
    cors_origins: str = Field(
        default="http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8000,http://localhost:8000"
    )

    # Yalnızca güvenilen bir ters vekil (nginx vb.) arkasında açılır
    trust_proxy_headers: bool = Field(default=False)
    # Barındırma servisinin kendisinin yazdığı, ziyaretçinin değiştiremediği adres başlığı (Render: CF-Connecting-IP)
    client_ip_header: str = Field(default="")

    # Nginx yoksa siteyi de API sunar (render.yaml)
    serve_frontend: bool = Field(default=False)

    # E-posta (boşsa sıfırlama kodu geliştirme ortamında sunucu penceresine yazılır)
    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    mail_from: str = Field(default="")

    # Dosya Yükleme
    upload_dir: str = Field(default="uploads", min_length=1)
    max_upload_size_mb: int = Field(default=5, ge=1, le=10)

    # Fiyat Güncelliği Eşikleri (Gün)
    price_fresh_max_days: int = Field(default=14, ge=1, le=365)
    price_check_max_days: int = Field(default=45, ge=2, le=365)

    # Demo Veri Parolası (.env'den okunur; üretimde kullanılmaz)
    demo_password: str | None = Field(default=None)

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 32:
            raise ValueError("JWT_SECRET_KEY en az 32 karakter uzunluğunda olmalıdır.")
        return cleaned

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            if not self.database_url and not self.db_password:
                raise ValueError("Üretim ortamında DB_PASSWORD boş bırakılamaz.")
            # Örnek dosyalardaki değerler GitHub'da herkese açık: bilen kişi yönetici anahtarı üretebilir
            if _looks_like_placeholder(self.jwt_secret_key) or len(set(self.jwt_secret_key)) < 16:
                raise ValueError("Üretim ortamında örnek ya da tahmin edilebilir JWT_SECRET_KEY kullanılamaz.")
            if not self.database_url and _looks_like_placeholder(self.db_password):
                raise ValueError("Üretim ortamında örnek DB_PASSWORD kullanılamaz.")
            if "*" in self.cors_origins_list:
                raise ValueError("Üretim ortamında CORS_ORIGINS için '*' kullanılamaz.")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        encoded_user = quote_plus(self.db_user)
        encoded_password = quote_plus(self.db_password)
        return (
            f"mysql+pymysql://{encoded_user}:{encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        return path if path.is_absolute() else (PROJECT_ROOT / path)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Önbellekli uygulama ayarlarını döndürür."""
    return Settings()
