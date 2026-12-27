"""Faz 1 test fikstürleri (pytest 8.3.4 + httpx 0.28.1)."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Test ortamı değişkenleri (gerçek .env dosyasına bağlı kalmadan izole çalışır)
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "test_icin_en_az_32_karakterli_guvenli_anahtar_12345"
os.environ["DB_HOST"] = "127.0.0.1"
os.environ["DB_PORT"] = "3306"
os.environ["DB_NAME"] = "pazarist_test_db"
os.environ["DB_USER"] = "test_user"
os.environ["DB_PASSWORD"] = "test_pass"

from app.core.cache import analytics_cache, category_cache, location_cache, search_cache, storefront_cache
from app.core.cache import (
    category_cache,
    impact_cache,
    location_cache,
    repair_cache,
    search_cache,
    storefront_cache,
)
from app.core.cache import category_cache, collection_cache, location_cache, search_cache, storefront_cache
from app.core.config import get_settings
from app.core.middleware import endpoint_rate_limiter
from app.core.security import (
    account_login_limiter,
    contact_rate_limiter,
    login_rate_limiter,
    password_reset_limiter,
    revoked_token_cache,
)
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture(autouse=True)
def reset_security_state() -> Generator[None, None, None]:
    """Her test öncesi/sonrası bellek içi hız sınırlayıcı, iptal, vitrin, kategori, konum ve arama önbelleklerini sıfırlar."""
    login_rate_limiter.reset()
    account_login_limiter.reset()
    password_reset_limiter.reset()
    contact_rate_limiter.reset()
    endpoint_rate_limiter.reset()
    revoked_token_cache.clear()
    storefront_cache.clear()
    category_cache.clear()
    collection_cache.clear()
    location_cache.clear()
    search_cache.clear()
    analytics_cache.clear()
    repair_cache.clear()
    impact_cache.clear()
    yield
    login_rate_limiter.reset()
    account_login_limiter.reset()
    password_reset_limiter.reset()
    contact_rate_limiter.reset()
    endpoint_rate_limiter.reset()
    revoked_token_cache.clear()
    storefront_cache.clear()
    category_cache.clear()
    collection_cache.clear()
    location_cache.clear()
    search_cache.clear()
    analytics_cache.clear()
    repair_cache.clear()
    impact_cache.clear()


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    """Her test için izole geçici SQLite test veritabanı URL'si üretir."""
    db_file = tmp_path / "pazarist_test.db"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def db_session(test_db_url: str) -> Generator[Session, None, None]:
    """Çekirdek şemalı temiz SQLAlchemy oturumu döndürür."""
    engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """FastAPI test istemcisi (httpx 0.28.1 tabanlı TestClient, izole geçici upload diziniyle)."""
    test_upload_dir = tmp_path / "uploads"
    test_upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(test_upload_dir))
    get_settings.cache_clear()
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()
