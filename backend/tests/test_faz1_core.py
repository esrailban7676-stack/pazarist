"""Faz 1 — Çekirdek Altyapı, Veritabanı Şeması, İndeksler ve Güvenlik Testleri."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, Settings
from app.db.base import Base
from app.db.seed import DEFAULT_CATEGORIES, DEFAULT_LOCATIONS, seed_database
from app.main import create_app
from app.models.catalog import Category
from app.models.location import Location
from app.schemas.common import PaginationMeta, PaginationParams, StrictSchema


def test_health_endpoint_and_security_headers(client: TestClient) -> None:
    """GET /api/v1/health DB bağlantısını doğrular ve güvenlik başlıklarını döndürür."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] == "connected"
    assert "sağlıklı" in body["message"].lower()

    # Güvenlik başlıkları
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_not_found_returns_turkish_standard_error(client: TestClient) -> None:
    """Bulunamayan rotalar standart Türkçe JSON hata zarfıyla döner."""
    response = client.get("/api/v1/olmayan-uc-nokta")
    assert response.status_code == 404

    body = response.json()
    assert body["success"] is False
    assert body["error_code"] == "HTTP_404"
    assert "bulunamadı" in body["message"].lower()
    assert "Not Found" not in body["message"]


def test_validation_error_returns_turkish_messages(db_session: Session) -> None:
    """Pydantic 2.10.3 doğrulama hataları İngilizce yerine sade Türkçe mesajlarla döner."""
    app = create_app()

    class SampleBody(StrictSchema):
        page_size: int

    @app.post("/api/v1/_test_validation")
    def _sample(payload: SampleBody, _pagination: PaginationParams = Depends()):
        return {"ok": True}

    with TestClient(app) as local_client:
        # extra="forbid" ihlali ve limit > 50 ihlali
        response = local_client.post(
            "/api/v1/_test_validation?page=0&limit=99",
            json={"page_size": "sayi_degil", "beklenmeyen_alan": 1},
        )
        assert response.status_code == 422
        body = response.json()
        assert body["success"] is False
        assert body["error_code"] == "VALIDATION_ERROR"
        assert "doğrulama" in body["message"].lower() or "hata" in body["message"].lower()
        assert len(body["details"]) >= 2
        combined_msgs = " ".join(item["message"] for item in body["details"])
        assert "desteklenmiyor" in combined_msgs or "en az" in combined_msgs


def test_all_core_tables_and_indexes_exist() -> None:
    """Faz 1'de tanımlanan tüm çekirdek tablolar ve performans indeksleri mevcut olmalıdır."""
    expected_tables = {
        "users",
        "locations",
        "stores",
        "categories",
        "products",
        "product_images",
        "smart_filter_scores",
        "waitlist_items",
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "questions",
        "reviews",
        "notifications",
    }
    actual_tables = set(Base.metadata.tables.keys())
    assert expected_tables.issubset(actual_tables)

    def index_names(table_name: str) -> set[str]:
        return {idx.name for idx in Base.metadata.tables[table_name].indexes if idx.name}

    assert "ix_users_email" in index_names("users")
    assert "ix_stores_slug" in index_names("stores")
    assert "ix_stores_location" in index_names("stores")
    assert "ix_products_store_visibility" in index_names("products")
    assert "ix_products_category_id" in index_names("products")
    assert "ix_products_price" in index_names("products")
    assert "ix_orders_user_status" in index_names("orders")
    assert "ix_waitlist_user_unlock" in index_names("waitlist_items")


def test_alembic_upgrade_and_downgrade_cycle(tmp_path: Path) -> None:
    """Alembic 1.14.0 ilk migration'ı temiz biçimde upgrade ve downgrade çalışmalıdır."""
    migration_db = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{migration_db.as_posix()}"

    backend_dir = PROJECT_ROOT / "backend"
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.attributes["configure_logger"] = False

    # env.py içindeki -x url=... desteği için cmd_opts benzeri ortam override'ı
    import os

    prev_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(alembic_cfg, "head")
        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert "users" in tables
        assert "stores" in tables
        assert "products" in tables
        assert "waitlist_items" in tables
        assert "orders" in tables
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine_after = create_engine(db_url)
        tables_after = set(inspect(engine_after).get_table_names())
        assert "users" not in tables_after
        assert "products" not in tables_after
        engine_after.dispose()
    finally:
        if prev_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_db_url
        get_settings.cache_clear()


def test_seed_script_is_idempotent(db_session: Session) -> None:
    """seed.py iki kez çalıştırıldığında mükerrer kayıt oluşturmamalıdır."""
    first = seed_database(db_session)
    assert first["added_categories"] == len(DEFAULT_CATEGORIES)
    assert first["added_locations"] == len(DEFAULT_LOCATIONS)

    second = seed_database(db_session)
    assert second["added_categories"] == 0
    assert second["added_locations"] == 0

    cat_count = len(db_session.scalars(select(Category.id)).all())
    loc_count = len(db_session.scalars(select(Location.id)).all())
    assert cat_count == len(DEFAULT_CATEGORIES)
    assert loc_count == len(DEFAULT_LOCATIONS)


def test_settings_rejects_short_jwt_secret() -> None:
    """Eksik veya kısa JWT_SECRET_KEY güvenlik gereği reddedilmelidir."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key="kisa_anahtar")


def test_pagination_schema_limits() -> None:
    """Sayfalama şeması varsayılan limit=20 ve maks. limit=50 kurallarını uygular."""
    default_params = PaginationParams()
    assert default_params.page == 1
    assert default_params.limit == 20
    assert default_params.offset == 0

    meta = PaginationMeta.from_query(page=2, limit=20, total_items=45)
    assert meta.total_pages == 3
    assert meta.has_next is True
    assert meta.has_prev is True

    with pytest.raises(ValidationError):
        PaginationParams(page=1, limit=51)


def test_gitignore_protects_env_at_top() -> None:
    """.gitignore en üstünde .env ve .env.* koruması bulunmalıdır."""
    gitignore_lines = [
        line.strip()
        for line in (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert gitignore_lines[0] == ".env"
    assert gitignore_lines[1] == ".env.*"
