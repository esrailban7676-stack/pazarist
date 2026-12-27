"""Parola sıfırlama, profil, iletişim, ödeme seçimi, yönetici özeti, satış grafiği ve örnek veri testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db import demo
from app.db.base import utc_now
from app.db.seed_locations import TURKEY_DISTRICTS
from app.models.commerce import Order
from app.models.demand import DemandRequest
from app.models.store import Store
from app.models.user import PasswordReset, User
from app.utils.money import format_tl

EMAIL = "ayse@ornek.com"
PASSWORD = "EskiParola1"


def _auth(user: User) -> dict[str, str]:
    token = create_access_token(user_id=user.id, role=user.role, token_version=user.token_version)[0]
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, **extra) -> dict:
    body = {"email": EMAIL, "password": PASSWORD, "full_name": "Ayşe Kaya", "terms_accepted": True, **extra}
    return client.post("/api/v1/auth/register", json=body)


def _login(client: TestClient, password: str):
    return client.post("/api/v1/auth/login", json={"email": EMAIL, "password": password})


@pytest.fixture()
def codes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    sent: list[str] = []
    monkeypatch.setattr(
        "app.routers.auth.send_password_reset_code", lambda _email, _name, code: sent.append(code)
    )
    return sent


@pytest.fixture()
def demo_db(db_session: Session) -> Session:
    assert demo.seed_demo(db_session) is True
    return db_session


def _user(db: Session, email: str) -> User:
    return db.scalars(select(User).where(User.email == email)).one()


def test_register_records_terms(client: TestClient, db_session: Session) -> None:
    assert _register(client, terms_accepted=False).status_code == 422
    assert _register(client).status_code == 201
    assert _user(db_session, EMAIL).terms_accepted_at is not None


def test_full_name_cannot_carry_html(client: TestClient) -> None:
    assert _register(client, full_name="<b></b>").status_code == 422
    assert _register(client, full_name="<b>Ayşe</b> Kaya").json()["data"]["full_name"] == "Ayşe Kaya"


def test_password_reset_flow(client: TestClient, codes: list[str], db_session: Session) -> None:
    _register(client)
    old_token = _login(client, PASSWORD).json()["data"]["access_token"]
    known = client.post("/api/v1/auth/forgot-password", json={"email": EMAIL})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "yok@ornek.com"})
    # Yanıt, hesabın var olup olmadığını ele vermez
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert len(codes) == 1 and codes[0] not in known.text
    assert db_session.scalars(select(PasswordReset)).one().code_hash != codes[0]

    body = {"email": EMAIL, "code": codes[0], "new_password": "YeniParola2"}
    assert client.post("/api/v1/auth/reset-password", json={**body, "new_password": "kisa"}).status_code == 422
    assert client.post("/api/v1/auth/reset-password", json=body).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json=body).status_code == 400  # tek kullanımlık
    assert _login(client, PASSWORD).status_code == 401
    assert _login(client, "YeniParola2").status_code == 200
    # Eski oturumlar kapanır
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401


def test_password_reset_code_limits(client: TestClient, codes: list[str], db_session: Session) -> None:
    _register(client)
    ask = lambda: client.post("/api/v1/auth/forgot-password", json={"email": EMAIL})  # noqa: E731
    use = lambda code: client.post(  # noqa: E731
        "/api/v1/auth/reset-password", json={"email": EMAIL, "code": code, "new_password": "YeniParola2"}
    )
    ask()
    wrong = "000000" if codes[0] != "000000" else "111111"
    for _ in range(5):
        assert use(wrong).status_code == 400
    assert use(codes[0]).status_code == 400  # beş yanlıştan sonra doğru kod da çalışmaz

    ask()
    ask()
    assert use(codes[1]).status_code == 400 or codes[1] == codes[2]  # yeni kod eskisini geçersiz kılar
    db_session.execute(PasswordReset.__table__.update().values(expires_at=utc_now() - timedelta(minutes=1)))
    db_session.commit()
    assert use(codes[2]).status_code == 400  # süresi doldu
    assert ask().status_code == 429


def test_login_limit_cannot_be_bypassed_with_header(client: TestClient) -> None:
    _register(client)
    for i in range(6):
        last = client.post(
            "/api/v1/auth/login",
            json={"email": EMAIL, "password": "Yanlis123"},
            headers={"X-Forwarded-For": f"10.0.0.{i}"},
        )
    assert last.status_code == 429


def test_profile_update(client: TestClient) -> None:
    _register(client)
    assert client.patch("/api/v1/auth/me", json={"full_name": "Ayşe"}).status_code == 401
    headers = {"Authorization": f"Bearer {_login(client, PASSWORD).json()['data']['access_token']}"}
    res = client.patch("/api/v1/auth/me", json={"full_name": "Ayşe Nur", "phone": "0555 111 22 33"}, headers=headers)
    assert res.json()["data"]["full_name"] == "Ayşe Nur"
    assert client.get("/api/v1/auth/me", headers=headers).json()["data"]["phone"] == "0555 111 22 33"
    for bad in ({"full_name": "A"}, {"full_name": "Ayşe", "phone": "abc"}, {"full_name": "Ayşe", "role": "admin"}):
        assert client.patch("/api/v1/auth/me", json=bad, headers=headers).status_code == 422, bad


def test_contact_messages(client: TestClient, demo_db: Session) -> None:
    admin = User(email="y@ornek.com", password_hash="x", full_name="Yönetici", role="admin")
    demo_db.add(admin)
    demo_db.commit()
    body = {"full_name": "Can", "email": "can@ornek.com", "message": "<script>x</script>Merhaba, bir sorum var."}
    assert client.post("/api/v1/contact", json={**body, "message": "kısa"}).status_code == 422
    assert client.post("/api/v1/contact", json=body).status_code == 201
    assert client.get("/api/v1/admin/messages").status_code == 401
    assert client.get("/api/v1/admin/messages", headers=_auth(_user(demo_db, demo.DEMO_CUSTOMER))).status_code == 403

    first = client.get("/api/v1/admin/messages", headers=_auth(admin)).json()["items"][0]
    assert first["message"] == "Merhaba, bir sorum var." and first["is_read"] is False
    before = client.get("/api/v1/admin/summary", headers=_auth(admin)).json()["data"]
    assert client.patch(f"/api/v1/admin/messages/{first['id']}/read", headers=_auth(admin)).status_code == 200
    after = client.get("/api/v1/admin/summary", headers=_auth(admin)).json()["data"]
    assert (before["unread_message_count"], after["unread_message_count"]) == (2, 1)
    assert after["live_store_count"] == len(demo.STORES) and after["pending_store_count"] == 1
    for _ in range(4):
        client.post("/api/v1/contact", json=body)
    assert client.post("/api/v1/contact", json=body).status_code == 429


def test_order_payment_method(client: TestClient, demo_db: Session) -> None:
    headers = _auth(_user(demo_db, demo.DEMO_CUSTOMER))
    product = client.get("/api/v1/search/products?q=ihlamur").json()["items"][0]
    order = {"delivery_method": "magazadan_teslim"}
    for method, label in (("kart", "Teslimde kart"), (None, "Teslimde nakit")):
        assert client.post("/api/v1/cart/items", json={"product_id": product["id"]}, headers=headers).status_code in (200, 201)
        assert client.post("/api/v1/orders", json={**order, "payment_method": "havale"}, headers=headers).status_code == 422
        body = {**order, "payment_method": method} if method else order
        data = client.post("/api/v1/orders", json=body, headers=headers).json()["data"]
        assert data["payment_method_label"] == label


def test_merchant_sales(client: TestClient, demo_db: Session) -> None:
    assert client.get("/api/v1/stores/me/sales").status_code == 401
    owner = _user(demo_db, demo.DEMO_MERCHANT)
    data = client.get("/api/v1/stores/me/sales", headers=_auth(owner)).json()["data"]
    store_id = demo_db.scalar(select(Store.id).where(Store.owner_id == owner.id))
    since = utc_now() - timedelta(days=12)
    recent = demo_db.scalar(
        select(func.sum(Order.total_amount)).where(Order.store_id == store_id, Order.created_at >= since)
    )
    assert len(data["days"]) == 14 and data["days"] == sorted(data["days"], key=lambda d: d["day"])
    assert Decimal(data["total_revenue"]) == sum(Decimal(d["revenue"]) for d in data["days"]) >= recent
    assert data["top_products"][0]["name"] == "El dövmesi bakır cezve"

    order = demo_db.scalars(select(Order).where(Order.store_id == store_id, Order.status == "beklemede")).first()
    order.status = "iptal"
    demo_db.commit()
    less = client.get("/api/v1/stores/me/sales", headers=_auth(owner)).json()["data"]
    assert Decimal(data["total_revenue"]) - Decimal(less["total_revenue"]) == order.total_amount


def test_demo_seed_is_safe(client: TestClient, demo_db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    before = demo_db.scalar(select(func.count(Store.id)))
    assert demo.seed_demo(demo_db) is False
    assert demo_db.scalar(select(func.count(Store.id))) == before
    login = client.post(
        "/api/v1/auth/login", json={"email": demo.DEMO_CUSTOMER, "password": demo.DEMO_PASSWORD}
    )
    assert login.status_code == 200
    assert client.get("/api/v1/discover/stores").json()["total_count"] == len(demo.STORES)

    monkeypatch.setattr(demo, "get_settings", lambda: type("S", (), {"app_env": "production"})())
    with pytest.raises(RuntimeError):
        demo.seed_demo(demo_db)


def test_search_handles_turkish_letters(client: TestClient, demo_db: Session) -> None:
    for term, expected in (
        ("ıhlamur", "Ihlamur 100 g"), ("IHLAMUR", "Ihlamur 100 g"), ("çiçek balı", "Çiçek balı 850 g"),
        ("ÇİÇEK", "Çiçek balı 850 g"), ("DEĞİRMENİ", "Eski tip kahve değirmeni"),
    ):
        items = client.get("/api/v1/search/products", params={"q": term}).json()["items"]
        assert expected in [item["name"] for item in items], term
    assert client.get("/api/v1/search/products", params={"q": "%"}).json()["items"] == []
    assert client.get("/api/v1/discover/stores", params={"q": "tık tık"}).json()["total_count"] == 1


def test_all_provinces_and_districts_are_listed(client: TestClient, demo_db: Session) -> None:
    cities = client.get("/api/v1/locations/cities").json()["data"]
    assert len(cities) == 81
    assert sum(len(districts) for districts in TURKEY_DISTRICTS.values()) == 973
    assert next(c for c in cities if c["city"] == "İstanbul")["district_count"] == 39
    districts = client.get("/api/v1/locations/districts", params={"city": "Rize"}).json()["data"]
    assert "Çamlıhemşin" in [d["district"] for d in districts]
    # Mahallesi bilinmeyen ilçe boş satır göstermez
    empty = client.get("/api/v1/locations/neighborhoods", params={"city": "Rize", "district": "Pazar"})
    assert empty.json()["data"] == []


def test_older_demo_database_gets_later_stores(client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    all_stores, all_owners = demo.STORES, demo.OWNERS
    monkeypatch.setattr(demo, "STORES", all_stores[:8])
    monkeypatch.setattr(demo, "OWNERS", all_owners[:8])
    assert demo.seed_demo(db_session) is True
    monkeypatch.setattr(demo, "STORES", all_stores)
    monkeypatch.setattr(demo, "OWNERS", all_owners)
    assert demo.seed_demo(db_session) is True
    assert demo.seed_demo(db_session) is False
    assert client.get("/api/v1/discover/stores").json()["total_count"] == len(all_stores)


def test_expired_demo_demands_reopen(client: TestClient, demo_db: Session) -> None:
    before = client.get("/api/v1/demands").json()
    demo_db.execute(update(DemandRequest).values(expires_at=utc_now() - timedelta(days=1)))
    demo_db.commit()
    assert demo.seed_demo(demo_db) is False
    after = client.get("/api/v1/demands").json()
    assert after["pagination"]["total_items"] == before["pagination"]["total_items"] > 0


def test_order_shows_whether_it_is_reviewed(client: TestClient, demo_db: Session) -> None:
    headers = _auth(_user(demo_db, demo.DEMO_CUSTOMER))
    orders = client.get("/api/v1/orders/me", headers=headers).json()["items"]
    done = [o for o in orders if o["status"] == "tamamlandi"]
    assert {o["has_review"] for o in done} == {True, False}


@pytest.mark.parametrize(("value", "text"), [(Decimal("1250.5"), "1.250,50 TL"), (0, "0,00 TL"), ("89.995", "90,00 TL")])
def test_money_is_written_the_turkish_way(value: object, text: str) -> None:
    assert format_tl(value) == text
