"""Güvenlik taramasında bulunan açıkların geri gelmediğini denetler (docs/GUVENLIK_RAPORU.md)."""

from __future__ import annotations

from io import BytesIO
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import security, totp
from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.middleware import CSP_POLICY, MAX_JSON_BODY_BYTES, EndpointRateLimiter, RateLimitRule, endpoint_rate_limiter
from app.db import bulut, demo
from app.db.create_admin import create_admin, set_two_factor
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
    nginx = (PROJECT_ROOT / "deploy" / "guvenlik-basliklari.conf").read_text(encoding="utf-8")
    caddy = (PROJECT_ROOT / "deploy" / "Caddyfile.example").read_text(encoding="utf-8")
    assert CSP_POLICY in nginx and CSP_POLICY in caddy
    for name in ("Cross-Origin-Opener-Policy", "Cross-Origin-Resource-Policy"):
        assert name in nginx and name in caddy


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


def test_totp_matches_the_published_examples() -> None:
    """RFC 6238 ek B'deki örnek değerlerin son 6 hanesi."""
    secret = b"12345678901234567890"
    for moment, code in ((59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (20000000000, "353130")):
        assert totp.code_at(secret, moment // 30) == code


def _phone_code(nonce: str, drift: int = 0) -> str:
    return totp.code_at(totp._secret(nonce), int(time.time() // 30) + drift)


def test_admin_login_asks_for_the_phone_code(client: TestClient, db_session: Session) -> None:
    login = {"email": "yonetici@ornek.com", "password": "UzunBirParola2026"}
    create_admin(db_session, **login)
    nonce = totp.new_nonce()
    with pytest.raises(ValueError):
        set_two_factor(db_session, email=login["email"], nonce=nonce, code="abc")
    assert client.post("/api/v1/auth/login", json=login).status_code == 200
    set_two_factor(db_session, email=login["email"], nonce=nonce, code=_phone_code(nonce, -1))

    first = client.post("/api/v1/auth/login", json=login)
    assert (first.status_code, first.json().get("data")) == (428, None)
    # Parola yanlışken kodun gerektiği belli edilmez
    assert client.post("/api/v1/auth/login", json={**login, "password": "Yanlis12345678"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={**login, "code": _phone_code(nonce, 40)}).status_code == 401
    good = {**login, "code": _phone_code(nonce)}
    assert client.post("/api/v1/auth/login", json=good).status_code == 200
    assert client.post("/api/v1/auth/login", json=good).status_code == 401, "aynı kod ikinci kez geçti"

    set_two_factor(db_session, email=login["email"], nonce=None)
    assert client.post("/api/v1/auth/login", json=login).status_code == 200


def _register(client: TestClient, email: str) -> dict[str, str]:
    login = {"email": email, "password": "GucluParola2026"}
    person = {**login, "full_name": "Deneme Kişi", "role": "musteri", "terms_accepted": True}
    assert client.post("/api/v1/auth/register", json=person).status_code == 201
    return login


def test_stolen_refresh_token_closes_every_session(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    login = _register(client, "calinan@ornek.com")
    client.post("/api/v1/auth/login", json=login)
    stolen = client.cookies.get(security.REFRESH_COOKIE_NAME)
    access = client.post("/api/v1/auth/refresh", json={}).json()["data"]["access_token"]
    me = {"Authorization": f"Bearer {access}"}

    client.cookies.clear()
    # Birkaç saniye içinde gelen eski anahtar (iki sekme) oturumu kapatmaz
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": stolen}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=me).status_code == 200
    monkeypatch.setattr(security.was_rotated_long_ago, "__kwdefaults__", {"grace_seconds": -1})
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": stolen}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=me).status_code == 401


def test_many_addresses_cannot_guess_one_account(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    login = _register(client, "hedef@ornek.com")
    address = [""]
    monkeypatch.setattr("app.routers.auth.resolve_client_ip", lambda _request: address[0])
    endpoint_rate_limiter.set_override("auth_login", max_requests=1000, window_seconds=60)
    codes = []
    for i in range(21):
        address[0] = f"10.0.0.{i}"
        codes.append(client.post("/api/v1/auth/login", json={**login, "password": "Yanlis123"}).status_code)
    assert codes == [401] * 20 + [429]


def test_login_counters_do_not_fill_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [0.0]
    monkeypatch.setattr("app.core.security.time.monotonic", lambda: clock[0])
    limiter = security.LoginRateLimiter(window_seconds=60, prune_at=10)
    for i in range(10):
        limiter.record_failure(f"kisi{i}")
    clock[0] = 120.0
    limiter.record_failure("yeni")
    assert len(limiter._attempts) == 1


@pytest.mark.parametrize("password", ["qwerty123", "Parola123", "GALATASARAY1905", "aaaaaaa1"])
def test_well_known_passwords_are_refused(password: str) -> None:
    with pytest.raises(ValueError):
        security.validate_password_strength(password)


def test_personal_answers_are_not_cached(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").headers["Cache-Control"] == "no-store"


def test_single_service_serves_site_and_api(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERVE_FRONTEND", "true")
    monkeypatch.setenv("CLIENT_IP_HEADER", "CF-Connecting-IP")
    get_settings.cache_clear()
    try:
        site = TestClient(create_app())
        home = site.get("/")
        assert home.status_code == 200 and "Pazarist" in home.text
        assert home.headers["Content-Security-Policy"] == CSP_POLICY
        assert "max-age" in home.headers["Strict-Transport-Security"]
        assert site.get("/yok.html").status_code == 404
        assert "Pazarist" in site.get("/yok.html").text
        assert site.get("/api/v1/yok").json()["success"] is False
        for path in ("/.env", "/../.env", "/%2e%2e/.env", "/../backend/app/main.py", "/%2e%2e/render.yaml"):
            assert site.get(path).status_code == 404
        # Ziyaretçinin yazdığı adres değil, servisin yazdığı adres sayılır
        codes = [
            site.post("/api/v1/auth/refresh", json={}, headers={"X-Forwarded-For": f"9.9.9.{i}", "CF-Connecting-IP": "5.5.5.5"}).status_code
            for i in range(121)
        ]
        assert codes[-1] == 429
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_cloud_setup_needs_private_passwords(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "yonetici@ornek.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "UzunBirParola2026")
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    assert bulut.main() == 1
    for bad in (demo.DEMO_PASSWORD, "UzunBirParola2026"):
        monkeypatch.setenv("DEMO_PASSWORD", bad)
        assert bulut.main() == 1
