"""Faz 2 — Kimlik Doğrulama, JWT Oturum Yönetimi, Token İptali ve RBAC Testleri."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.core.dependencies import require_roles, verify_ownership
from app.core.security import (
    REFRESH_COOKIE_NAME,
    create_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.db.session import get_db
from app.main import create_app
from app.models.user import User


def _create_user_in_db(
    db_session: Session,
    *,
    email: str,
    password: str = "GucluParola2026",
    full_name: str = "Test Kullanıcısı",
    role: str = "musteri",
    is_active: bool = True,
) -> User:
    user = User(
        email=email.strip().lower(),
        password_hash=hash_password(password),
        full_name=full_name,
        role=role,
        is_active=is_active,
        token_version=1,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _login_and_get_tokens(
    client: TestClient,
    *,
    email: str,
    password: str = "GucluParola2026",
) -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return _tokens(resp)


def _tokens(resp) -> dict:
    """Yanıt gövdesi ile HttpOnly çerezdeki yenileme anahtarını birleştirir."""
    return {**resp.json()["data"], "refresh_token": resp.cookies[REFRESH_COOKIE_NAME]}


# ---------------------------------------------------------------------------
# 1. Parola Güvenliği ve Argon2id
# ---------------------------------------------------------------------------


def test_argon2id_hashing_and_password_complexity_rules() -> None:
    """Parolalar Argon2id ile özetlenmeli ve zayıf parolalar Türkçe mesajla reddedilmelidir."""
    hashed = hash_password("Mahalle2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password("Mahalle2026", hashed) is True
    assert verify_password("YanlisParola1", hashed) is False

    with pytest.raises(ValueError, match="en az 8 karakter"):
        validate_password_strength("Ab123")

    with pytest.raises(ValueError, match="harf ve bir rakam"):
        validate_password_strength("sadeceharfler")

    with pytest.raises(ValueError, match="harf ve bir rakam"):
        validate_password_strength("12345678")


# ---------------------------------------------------------------------------
# 2. Kayıt (/api/v1/auth/register)
# ---------------------------------------------------------------------------


def test_register_musteri_and_esnaf_success_and_duplicate_conflict(client: TestClient) -> None:
    """Müşteri ve Esnaf kayıtları e-posta normalizasyonuyla çalışır; mükerrer kayıt 409 döner."""
    res_musteri = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Ayse.Yilmaz@Example.COM  ",
            "password": "Parola2026",
            "full_name": "Ayşe Yılmaz",
            "phone": "+90 555 111 22 33",
            "role": "musteri",
        },
    )
    assert res_musteri.status_code == 201
    body = res_musteri.json()
    assert body["success"] is True
    assert body["data"]["email"] == "ayse.yilmaz@example.com"
    assert body["data"]["role"] == "musteri"
    assert body["data"]["is_active"] is True
    assert "password_hash" not in body["data"]

    res_esnaf = client.post(
        "/api/v1/auth/register",
        json={
            "email": "esnaf@example.com",
            "password": "EsnafParola9",
            "full_name": "Mehmet Usta",
            "role": "esnaf",
        },
    )
    assert res_esnaf.status_code == 201
    assert res_esnaf.json()["data"]["role"] == "esnaf"

    # Büyük/küçük harf farkıyla mükerrer kayıt 409 Conflict dönmelidir
    res_dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "AYSE.YILMAZ@example.com",
            "password": "YeniParola99",
            "full_name": "Başka Kişi",
            "role": "musteri",
        },
    )
    assert res_dup.status_code == 409
    dup_body = res_dup.json()
    assert dup_body["success"] is False
    assert "zaten bulunuyor" in dup_body["message"].lower()


def test_register_blocks_admin_role_and_extra_fields_and_weak_password(client: TestClient) -> None:
    """Dış kayıt ile admin rolü alınamaz; extra='forbid' ve zayıf parola 422 Türkçe hata döner."""
    res_admin = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hack@example.com",
            "password": "GucluParola2026",
            "full_name": "Sahte Admin",
            "role": "admin",
        },
    )
    assert res_admin.status_code == 422
    admin_msgs = " ".join(d["message"] for d in res_admin.json()["details"])
    assert "admin" in admin_msgs.lower()

    res_extra = client.post(
        "/api/v1/auth/register",
        json={
            "email": "extra@example.com",
            "password": "GucluParola2026",
            "full_name": "Fazla Alan",
            "role": "musteri",
            "is_superuser": True,
        },
    )
    assert res_extra.status_code == 422
    extra_msgs = " ".join(d["message"] for d in res_extra.json()["details"])
    assert "desteklenmiyor" in extra_msgs.lower()

    res_weak = client.post(
        "/api/v1/auth/register",
        json={
            "email": "gecersiz-eposta",
            "password": "zayif",
            "full_name": "Zayıf Şifre",
            "role": "musteri",
        },
    )
    assert res_weak.status_code == 422
    weak_msgs = " ".join(d["message"] for d in res_weak.json()["details"])
    assert "e-posta" in weak_msgs.lower()
    assert "en az 8 karakter" in weak_msgs.lower()


# ---------------------------------------------------------------------------
# 3. Giriş, Brute-Force Koruması ve Hesap Pasiflik Kontrolü
# ---------------------------------------------------------------------------


def test_login_success_sets_httponly_cookie_and_prevents_account_enumeration(
    client: TestClient,
    db_session: Session,
) -> None:
    """Başarılı giriş JWT + HttpOnly çerez verir; yanlış e-posta/parola aynı genel Türkçe hatayı döner."""
    _create_user_in_db(db_session, email="komsu@example.com", password="KomsuParola1", role="musteri")

    res_wrong_pass = client.post(
        "/api/v1/auth/login",
        json={"email": "komsu@example.com", "password": "YanlisParola1"},
    )
    res_no_user = client.post(
        "/api/v1/auth/login",
        json={"email": "yok@example.com", "password": "YanlisParola1"},
    )
    assert res_wrong_pass.status_code == 401
    assert res_no_user.status_code == 401
    assert res_wrong_pass.json()["message"] == "E-posta adresi veya parola hatalı."
    assert res_no_user.json()["message"] == res_wrong_pass.json()["message"]

    res_ok = client.post(
        "/api/v1/auth/login",
        json={"email": "KOMSU@example.com", "password": "KomsuParola1"},
    )
    assert res_ok.status_code == 200
    data = res_ok.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["refresh_token"] is None  # yalnızca HttpOnly çerezle gider
    assert data["expires_in"] >= 300
    assert data["user"]["email"] == "komsu@example.com"

    set_cookie_header = res_ok.headers.get("set-cookie", "")
    assert REFRESH_COOKIE_NAME in set_cookie_header
    assert "httponly" in set_cookie_header.lower()
    assert "samesite=lax" in set_cookie_header.lower()


def test_login_blocks_inactive_account_and_brute_force_attempts(
    client: TestClient,
    db_session: Session,
) -> None:
    """Pasif hesap 403 ile reddedilir; 5 hatalı deneme sonrası brute-force koruması 429 döner."""
    _create_user_in_db(
        db_session,
        email="pasif@example.com",
        password="PasifParola1",
        is_active=False,
    )
    res_inactive = client.post(
        "/api/v1/auth/login",
        json={"email": "pasif@example.com", "password": "PasifParola1"},
    )
    assert res_inactive.status_code == 403
    assert "pasif" in res_inactive.json()["message"].lower()

    _create_user_in_db(db_session, email="hedef@example.com", password="DogruParola1")
    for _ in range(5):
        attempt = client.post(
            "/api/v1/auth/login",
            json={"email": "hedef@example.com", "password": "YanlisParola1"},
        )
        assert attempt.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "hedef@example.com", "password": "DogruParola1"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert "fazla" in blocked.json()["message"].lower()


# ---------------------------------------------------------------------------
# 4. Token Yenileme, Çıkış Sonrası Token Reddi, /me ve Parola Değiştirme
# ---------------------------------------------------------------------------


def test_refresh_rotation_and_logout_revokes_access_and_refresh_tokens(
    client: TestClient,
    db_session: Session,
) -> None:
    """Refresh token yenileme rotasyon yapar; çıkış sonrası hem access hem refresh token 401 döner."""
    _create_user_in_db(db_session, email="oturum@example.com", password="OturumParola1", role="esnaf")
    tokens = _login_and_get_tokens(client, email="oturum@example.com", password="OturumParola1")

    # Access token ile /me doğrulama
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["data"]["email"] == "oturum@example.com"
    assert me_res.json()["data"]["role"] == "esnaf"

    # Access token'ı /refresh'te kullanmak reddedilmeli
    wrong_type = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["access_token"]},
    )
    assert wrong_type.status_code == 401

    # Refresh token ile yenileme (eski refresh token rotasyonla iptal edilir)
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = _tokens(refreshed)
    assert new_tokens["access_token"] != tokens["access_token"]
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # HttpOnly çerez üzerinden gövdesiz yenileme de çalışmalıdır
    cookie_refreshed = client.post("/api/v1/auth/refresh")
    assert cookie_refreshed.status_code == 200
    new_tokens = _tokens(cookie_refreshed)
    assert new_tokens["access_token"]
    assert new_tokens["refresh_token"]

    # Eski refresh token tekrar kullanılamamalı
    replay = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert replay.status_code == 401

    # Çıkış yap (hem yeni access hem yeni refresh token iptal edilir)
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200
    assert "sonlandırıldı" in logout_res.json()["message"].lower()

    # Çıkış sonrası aynı access token 401 dönmelidir
    me_after_logout = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert me_after_logout.status_code == 401
    assert "sonlandırılmış" in me_after_logout.json()["message"].lower()

    # Çıkış sonrası aynı refresh token da 401 dönmelidir
    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert refresh_after_logout.status_code == 401


def test_invalid_missing_and_expired_tokens_return_turkish_401(
    client: TestClient,
    db_session: Session,
) -> None:
    """Eksik, bozuk veya süresi dolmuş token'lar yönlendirici Türkçe 401 yanıtı verir."""
    user = _create_user_in_db(db_session, email="sureli@example.com")

    res_missing = client.get("/api/v1/auth/me")
    assert res_missing.status_code == 401
    assert "oturum açman" in res_missing.json()["message"].lower()

    res_invalid = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer bozuk.jwt.metni"},
    )
    assert res_invalid.status_code == 401
    assert "geçersiz" in res_invalid.json()["message"].lower()

    expired_token, _jti, _exp = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        expires_delta=timedelta(seconds=-5),
    )
    res_expired = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res_expired.status_code == 401
    assert "süresi doldu" in res_expired.json()["message"].lower()


def test_change_password_invalidates_existing_sessions(
    client: TestClient,
    db_session: Session,
) -> None:
    """Parola değiştiğinde önceki token'lar geçersiz olur ve yeni parolayla giriş yapılabilir."""
    _create_user_in_db(db_session, email="sifre@example.com", password="EskiParola1")
    tokens = _login_and_get_tokens(client, email="sifre@example.com", password="EskiParola1")

    # Yanlış mevcut parola -> 400
    bad_current = client.patch(
        "/api/v1/auth/password",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"current_password": "HataliParola1", "new_password": "YeniParola2026"},
    )
    assert bad_current.status_code == 400
    assert "mevcut parolan hatalı" in bad_current.json()["message"].lower()

    # Aynı parola -> 422
    same_pw = client.patch(
        "/api/v1/auth/password",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"current_password": "EskiParola1", "new_password": "EskiParola1"},
    )
    assert same_pw.status_code == 422

    # Başarılı değişiklik -> 200
    changed = client.patch(
        "/api/v1/auth/password",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"current_password": "EskiParola1", "new_password": "YeniParola2026"},
    )
    assert changed.status_code == 200

    # Eski access ve refresh token artık reddedilmelidir
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )

    # Eski parolayla giriş başarısız, yeni parolayla başarılı
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "sifre@example.com", "password": "EskiParola1"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "sifre@example.com", "password": "YeniParola2026"},
        ).status_code
        == 200
    )


# ---------------------------------------------------------------------------
# 5. RBAC (require_roles), Sahiplik Doğrulama (IDOR) ve Admin Uç Noktaları
# ---------------------------------------------------------------------------


def test_rbac_require_roles_and_ownership_idor_protection(db_session: Session) -> None:
    """require_roles ve verify_ownership tüm rol kombinasyonlarında ve IDOR senaryolarında 403 uygular."""
    musteri = _create_user_in_db(db_session, email="m1@example.com", role="musteri")
    esnaf_1 = _create_user_in_db(db_session, email="e1@example.com", role="esnaf")
    esnaf_2 = _create_user_in_db(db_session, email="e2@example.com", role="esnaf")
    admin = _create_user_in_db(db_session, email="a1@example.com", role="admin")

    app = create_app()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    @app.get("/api/v1/_test/esnaf-only")
    def _esnaf_only(user: User = Depends(require_roles("esnaf"))):
        return {"user_id": user.id}

    @app.get("/api/v1/_test/musteri-only")
    def _musteri_only(user: User = Depends(require_roles("musteri"))):
        return {"user_id": user.id}

    @app.get("/api/v1/_test/esnaf-or-admin")
    def _esnaf_or_admin(user: User = Depends(require_roles("esnaf", "admin"))):
        return {"user_id": user.id}

    @app.get("/api/v1/_test/store-owned-by/{owner_id}")
    def _owned_resource(owner_id: int, user: User = Depends(require_roles("esnaf", "admin"))):
        verify_ownership(
            resource_owner_id=owner_id,
            current_user=user,
            resource_label="mağaza",
        )
        return {"owner_id": owner_id}

    with TestClient(app) as local_client:
        tok_m = _login_and_get_tokens(local_client, email=musteri.email)["access_token"]
        tok_e1 = _login_and_get_tokens(local_client, email=esnaf_1.email)["access_token"]
        tok_e2 = _login_and_get_tokens(local_client, email=esnaf_2.email)["access_token"]
        tok_a = _login_and_get_tokens(local_client, email=admin.email)["access_token"]

        # Esnaf-only
        assert local_client.get("/api/v1/_test/esnaf-only", headers={"Authorization": f"Bearer {tok_e1}"}).status_code == 200
        res_403 = local_client.get("/api/v1/_test/esnaf-only", headers={"Authorization": f"Bearer {tok_m}"})
        assert res_403.status_code == 403
        assert "yetkin bulunmuyor" in res_403.json()["message"].lower()

        # Musteri-only
        assert local_client.get("/api/v1/_test/musteri-only", headers={"Authorization": f"Bearer {tok_m}"}).status_code == 200
        assert local_client.get("/api/v1/_test/musteri-only", headers={"Authorization": f"Bearer {tok_e1}"}).status_code == 403

        # Multi-role (esnaf, admin)
        assert local_client.get("/api/v1/_test/esnaf-or-admin", headers={"Authorization": f"Bearer {tok_e1}"}).status_code == 200
        assert local_client.get("/api/v1/_test/esnaf-or-admin", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
        assert local_client.get("/api/v1/_test/esnaf-or-admin", headers={"Authorization": f"Bearer {tok_m}"}).status_code == 403

        # IDOR koruması (verify_ownership)
        assert (
            local_client.get(
                f"/api/v1/_test/store-owned-by/{esnaf_1.id}",
                headers={"Authorization": f"Bearer {tok_e1}"},
            ).status_code
            == 200
        )
        assert (
            local_client.get(
                f"/api/v1/_test/store-owned-by/{esnaf_1.id}",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 200
        )
        idor_res = local_client.get(
            f"/api/v1/_test/store-owned-by/{esnaf_1.id}",
            headers={"Authorization": f"Bearer {tok_e2}"},
        )
        assert idor_res.status_code == 403
        assert "mağaza" in idor_res.json()["message"].lower()
        assert "kendi kayıtlarına" in idor_res.json()["message"].lower()


def test_admin_users_list_pagination_and_status_toggle(
    client: TestClient,
    db_session: Session,
) -> None:
    """Admin kullanıcı listesi zorunlu sayfalamalıdır; pasife alınan hesabın mevcut oturumu düşer."""
    admin = _create_user_in_db(db_session, email="admin@pazarist.com", role="admin", full_name="Sistem Yöneticisi")
    esnaf = _create_user_in_db(db_session, email="esnaf1@pazarist.com", role="esnaf", full_name="Kadıköy Kırtasiye")
    musteri = _create_user_in_db(db_session, email="musteri1@pazarist.com", role="musteri", full_name="Ali Demir")

    tok_admin = _login_and_get_tokens(client, email=admin.email)["access_token"]
    tok_esnaf = _login_and_get_tokens(client, email=esnaf.email)["access_token"]
    tok_musteri = _login_and_get_tokens(client, email=musteri.email)["access_token"]

    # Admin olmayan roller 403 almalıdır
    assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {tok_esnaf}"}).status_code == 403
    assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {tok_musteri}"}).status_code == 403

    # Zorunlu sayfalama (limit=2, page=1)
    list_res = client.get(
        "/api/v1/admin/users?page=1&limit=2",
        headers={"Authorization": f"Bearer {tok_admin}"},
    )
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["success"] is True
    assert len(body["items"]) == 2
    assert body["pagination"]["total_items"] == 3
    assert body["pagination"]["total_pages"] == 2
    assert body["pagination"]["has_next"] is True
    assert all("password_hash" not in item for item in body["items"])

    # Maksimum sayfa limiti (50) aşılırsa 422 dönmeli
    over_limit = client.get(
        "/api/v1/admin/users?page=1&limit=51",
        headers={"Authorization": f"Bearer {tok_admin}"},
    )
    assert over_limit.status_code == 422

    # Rol ve arama filtresi
    filtered = client.get(
        "/api/v1/admin/users?role=esnaf&search=Kadıköy",
        headers={"Authorization": f"Bearer {tok_admin}"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1
    assert filtered.json()["items"][0]["email"] == esnaf.email

    # Admin kendi hesabını pasife alamamalı (400)
    self_disable = client.patch(
        f"/api/v1/admin/users/{admin.id}/status",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"is_active": False},
    )
    assert self_disable.status_code == 400

    # Admin esnaf hesabını pasife alınca mevcut oturum anında 403 ile düşmeli
    disable_res = client.patch(
        f"/api/v1/admin/users/{esnaf.id}/status",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"is_active": False},
    )
    assert disable_res.status_code == 200
    assert disable_res.json()["data"]["is_active"] is False

    esnaf_me_after = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tok_esnaf}"},
    )
    assert esnaf_me_after.status_code == 403

    # Tekrar aktifleştirme -> 200
    enable_res = client.patch(
        f"/api/v1/admin/users/{esnaf.id}/status",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"is_active": True},
    )
    assert enable_res.status_code == 200
    assert enable_res.json()["data"]["is_active"] is True

    # Olmayan kullanıcı -> 404
    not_found = client.patch(
        "/api/v1/admin/users/999999/status",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"is_active": False},
    )
    assert not_found.status_code == 404


# ---------------------------------------------------------------------------
# 6. Front-End Auth API İstemci Sözleşmesi Güvenlik Kontrolü
# ---------------------------------------------------------------------------


def test_frontend_auth_client_exists_and_avoids_xss_sinks() -> None:
    """frontend/js/api/auth.js mevcut olmalı ve XSS riskli DOM/localStorage ham HTML basımı içermemelidir."""
    auth_js_path: Path = PROJECT_ROOT / "frontend" / "js" / "api" / "auth.js"
    assert auth_js_path.is_file()

    content = auth_js_path.read_text(encoding="utf-8")
    for fn_name in (
        "export async function registerUser",
        "export async function loginUser",
        "export async function refreshSession",
        "export async function logoutUser",
        "export async function getCurrentUser",
        "export async function changePassword",
        "export async function authorizedFetch",
    ):
        assert fn_name in content

    code_lines = "\n".join(
        line
        for line in content.splitlines()
        if not line.strip().startswith(("*", "/*", "//"))
    )
    assert "innerHTML" not in code_lines
    assert "outerHTML" not in code_lines
    assert "localStorage" not in code_lines
    assert 'credentials: "include"' in code_lines
