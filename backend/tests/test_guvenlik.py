"""Güvenlik taramasında bulunan açıkların geri gelmediğini denetler (docs/GUVENLIK_RAPORU.md)."""

from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.middleware import CSP_POLICY, MAX_JSON_BODY_BYTES, EndpointRateLimiter, RateLimitRule
from app.db import demo
from app.db.create_admin import create_admin
from app.main import create_app

STRONG_KEY = "q7Zt0vXbN4mLr9KpWc2Hs8YgEd5Ju1TfAo6RiBx3QnMkUhVw"


def _production(**extra: str) -> Settings:
    values = {"app_env": "production", "jwt_secret_key": STRONG_KEY, "db_password": "c9Rk-41xTq", **extra}
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize("name", [".env.example", ".env.production.example"])
def test_example_secrets_are_refused_in_production(name: str) -> None:
    lines = (PROJECT_ROOT / name).read_text(encoding="utf-8").splitlines()
    example = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    assert _production().app_env == "production"
    for bad in ({"jwt_secret_key": example["JWT_SECRET_KEY"]}, {"db_password": example["DB_PASSWORD"]}, {"jwt_secret_key": "a1" * 24}):
        with pytest.raises(ValidationError):
            _production(**bad)


def test_rate_limit_ignores_forged_address(client: TestClient) -> None:
    codes = [
        client.post(
            "/api/v1/auth/login", json={"email": f"yok{i}@ornek.com", "password": "Yanlis123"},
            headers={"X-Forwarded-For": f"9.9.{i}.1"},
        ).status_code
        for i in range(25)
    ]
    assert codes[-1] == 429


def test_rate_limiter_forgets_old_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.middleware.PRUNE_AT_BUCKETS", 10)
    clock = [0.0]
    monkeypatch.setattr("app.core.middleware.time.monotonic", lambda: clock[0])
    limiter = EndpointRateLimiter()
    rule = RateLimitRule("deneme", max_requests=5, window_seconds=60)
    for i in range(10):
        limiter.check_and_consume(rule, f"ip:{i}")
    clock[0] = 120.0
    limiter.check_and_consume(rule, "ip:yeni")
    assert len(limiter._buckets) == 1


def test_large_bodies_are_refused(client: TestClient) -> None:
    body = b'{"email": "' + b"a" * MAX_JSON_BODY_BYTES + b'"}'
    headers = {"Content-Type": "application/json"}
    assert client.post("/api/v1/auth/login", content=body, headers=headers).status_code == 413
    # Boyunu söylemeden parça parça gönderen de geçemez
    chunks = (body[i : i + 65536] for i in range(0, len(body), 65536))
    assert client.post("/api/v1/auth/login", content=chunks, headers=headers).status_code in (400, 413)


def test_uploads_serve_only_our_images_without_ranges(client: TestClient) -> None:
    folder = get_settings().upload_path / "products" / "987654321"
    folder.mkdir(parents=True, exist_ok=True)
    good = folder / f"{'ab' * 16}_card.webp"
    secret = folder / "notlar.txt"
    try:
        buffer = BytesIO()
        Image.new("RGB", (8, 8)).save(buffer, format="WEBP")
        good.write_bytes(buffer.getvalue())
        secret.write_text("gizli", encoding="utf-8")
        ranged = client.get(f"/uploads/products/987654321/{good.name}", headers={"Range": "bytes=0-1,2-3"})
        assert ranged.status_code == 200 and ranged.content == buffer.getvalue()
        for path in ("products/987654321/notlar.txt", "%5C%5Ckotu.com%5Cpaylasim", "../.env", ""):
            assert client.get(f"/uploads/{path}").status_code == 404
    finally:
        good.unlink(missing_ok=True)
        secret.unlink(missing_ok=True)
        folder.rmdir()


def test_api_map_is_hidden_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    production = _production(upload_dir=str(get_settings().upload_path))
    monkeypatch.setattr("app.main.get_settings", lambda: production)
    live = TestClient(create_app())
    assert [live.get(path).status_code for path in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]


def test_admin_account_needs_long_password(db_session: Session) -> None:
    with pytest.raises(ValueError):
        create_admin(db_session, email="yonetici@ornek.com", password="Kisa1234")
    admin = create_admin(db_session, email="Yonetici@Ornek.com", password="UzunBirParola2026")
    assert (admin.role, admin.email) == ("admin", "yonetici@ornek.com")
    with pytest.raises(ValueError):
        create_admin(db_session, email="yonetici@ornek.com", password="UzunBirParola2026")


def test_deploy_files_send_the_same_policy() -> None:
    policy = CSP_POLICY.replace("; frame-ancestors", "; object-src 'none'; frame-ancestors")
    nginx = (PROJECT_ROOT / "deploy" / "guvenlik-basliklari.conf").read_text(encoding="utf-8")
    caddy = (PROJECT_ROOT / "deploy" / "Caddyfile.example").read_text(encoding="utf-8")
    assert policy in nginx and policy in caddy


def test_demo_accounts_never_use_the_known_password_live(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(demo, "get_settings", _production)
    with pytest.raises(RuntimeError):
        demo.seed_demo(db_session)
    assert demo.seed_demo(db_session, password="rastgele-Uzun-7a") is True
    login = {"email": demo.DEMO_CUSTOMER, "password": demo.DEMO_PASSWORD}
    assert client.post("/api/v1/auth/login", json=login).status_code == 401
    assert client.post("/api/v1/auth/login", json={**login, "password": "rastgele-Uzun-7a"}).status_code == 200
