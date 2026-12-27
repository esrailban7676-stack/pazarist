"""Dükkân türü/saatleri, Mahallede Var mı?, favoriler ve kumbara testleri."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.budget import SavingsGoal
from app.models.catalog import Category, Product
from app.models.engagement import FavoriteStore
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User

PLACE = {"city": "İstanbul", "district": "Kadıköy", "neighborhood": "Moda"}


def _auth(user: User) -> dict[str, str]:
    token = create_access_token(user_id=user.id, role=user.role, token_version=user.token_version)[0]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def world(db_session: Session) -> dict:
    pw = hash_password("TestSifre!123")

    def user(key: str, role: str, name: str) -> User:
        u = User(email=f"{key}@pazarist.test", password_hash=pw, full_name=name, role=role)
        db_session.add(u)
        return u

    w = {
        "ayse": user("ayse", "musteri", "Ayşe Nur Kaya"),
        "can": user("can", "musteri", "Can Yılmaz"),
        "e1": user("e1", "esnaf", "Hasan Usta"),
        "e2": user("e2", "esnaf", "Elif Hanım"),
        "e3": user("e3", "esnaf", "Onaysız Esnaf"),
        "yeni": user("yeni", "esnaf", "Yeni Esnaf"),
    }
    w["cat"] = Category(name="Züccaciye", slug="zuccaciye-ve-ev-esyasi", is_active=True)
    w["pasif"] = Category(name="Pasif", slug="pasif", is_active=False)
    db_session.add_all([w["cat"], w["pasif"]])
    db_session.flush()
    for key, status in (("e1", "onaylandi"), ("e2", "onaylandi"), ("e3", "beklemede")):
        w[f"s_{key}"] = Store(
            owner_id=w[key].id, name=f"Dükkân {key}", slug=f"dukkan-{key}", address="Moda Cad. 1",
            verification_status=status, is_published=status == "onaylandi", **PLACE,
        )
        db_session.add(w[f"s_{key}"])
    db_session.commit()
    return w


def test_store_category_and_hours_flow(client: TestClient, world: dict) -> None:
    body = {
        "name": "Bakırcı", "address": "Moda Caddesi 5", **PLACE,
        "primary_category_id": world["cat"].id, "opens_at": "09:00", "closes_at": "19:00", "open_days": "1111110",
    }
    headers = _auth(world["yeni"])
    for bad in (
        {"primary_category_id": 9999}, {"primary_category_id": world["pasif"].id}, {"opens_at": "25:00"},
        {"closes_at": None}, {"closes_at": "09:00"}, {"open_days": "0000000"}, {"open_days": "111"},
    ):
        assert client.post("/api/v1/stores", json={**body, **bad}, headers=headers).status_code == 422, bad

    data = client.post("/api/v1/stores", json=body, headers=headers).json()["data"]
    assert data["primary_category"]["slug"] == "zuccaciye-ve-ev-esyasi"
    assert (data["opens_at"], data["closes_at"], data["open_days"]) == ("09:00", "19:00", "1111110")

    patched = client.patch(
        "/api/v1/stores/me", json={"opens_at": "20:00", "closes_at": "02:00"}, headers=headers
    ).json()["data"]
    assert patched["closes_at"] == "02:00"
    # Dükkân türü değiştirilebilir ama boşaltılamaz
    assert client.patch("/api/v1/stores/me", json={"primary_category_id": None}, headers=headers).status_code == 422
    assert client.patch("/api/v1/stores/me", json={"opens_at": "08:00"}, headers=headers).status_code == 422


def test_discover_exposes_category_and_hours(client: TestClient, world: dict, db_session: Session) -> None:
    world["s_e1"].primary_category_id = world["cat"].id
    world["s_e1"].opens_at, world["s_e1"].closes_at = "09:00", "18:00"
    db_session.commit()
    items = {i["slug"]: i for i in client.get("/api/v1/discover/stores").json()["items"]}
    assert set(items) == {"dukkan-e1", "dukkan-e2"}
    assert items["dukkan-e1"]["primary_category"]["slug"] == "zuccaciye-ve-ev-esyasi"
    assert items["dukkan-e1"]["opens_at"] == "09:00"
    assert items["dukkan-e2"]["primary_category"] is None


def test_demand_board_privacy_and_offer_update(client: TestClient, world: dict) -> None:
    ayse, can, e1, e2 = (_auth(world[k]) for k in ("ayse", "can", "e1", "e2"))
    created = client.post(
        "/api/v1/demands",
        json={"title": "<b>40 cm bakır tepsi</b>", "category_id": world["cat"].id, "max_budget": "900", **PLACE},
        headers=ayse,
    )
    assert created.status_code == 201
    demand = created.json()["data"]
    assert "<" not in demand["title"] and demand["category_slug"] == "zuccaciye-ve-ev-esyasi"
    url = f"/api/v1/demands/{demand['id']}"

    offer = {"offered_price": "890", "pickup_ready_minutes": 30, "note": "Elimde var"}
    assert client.put(f"{url}/offers/mine", json=offer, headers=e1).status_code == 404
    assert client.post(f"{url}/offers", json=offer, headers=e1).status_code == 201
    assert client.post(f"{url}/offers", json={**offer, "offered_price": "950"}, headers=e2).status_code == 201
    assert client.post(f"{url}/offers", json=offer, headers=e1).status_code == 409
    changed = client.put(f"{url}/offers/mine", json={**offer, "offered_price": "850"}, headers=e1)
    assert changed.json()["data"]["offered_price"] == "850.00"
    assert client.put(f"{url}/offers/mine", json=offer, headers=ayse).status_code == 403

    # Teklifleri yalnızca talep sahibi görür; rakip esnaf, başka müşteri ve ziyaretçi göremez
    def board(headers: dict | None) -> dict:
        return client.get("/api/v1/demands", headers=headers or {}).json()["items"][0]

    assert [len(board(h)["offers"]) for h in (ayse, e1, e2, can, None)] == [2, 1, 1, 0, 0]
    assert board(ayse)["is_mine"] is True and board(can)["is_mine"] is False
    public = client.get("/api/v1/demands")
    assert public.json()["items"][0]["requester_name"] == "Ayşe K." and "Kaya" not in public.text
    assert public.json()["items"][0]["user_id"] is None

    mine = client.get("/api/v1/demands/me", headers=ayse).json()["items"][0]
    offer_id = mine["offers"][0]["id"]
    assert mine["offers"][0]["store_address"] == "Moda Cad. 1"
    assert client.patch(f"{url}/offers/{offer_id}/accept", headers=can).status_code == 403
    assert client.patch(f"{url}/offers/9999/accept", headers=ayse).status_code == 404
    done = client.patch(f"{url}/offers/{offer_id}/accept", headers=ayse).json()["data"]
    assert done["demand_status"] == "karsilandi"
    assert client.get("/api/v1/demands").json()["items"] == []
    assert client.put(f"{url}/offers/mine", json=offer, headers=e1).status_code == 400


def test_demand_can_be_asked_with_one_sentence(client: TestClient, world: dict) -> None:
    ayse, e1, e3, yeni = (_auth(world[k]) for k in ("ayse", "e1", "e3", "yeni"))
    body = {"title": "Eski model fiş", **PLACE}
    assert client.post("/api/v1/demands", json=body).status_code == 401
    assert client.post("/api/v1/demands", json=body, headers=e1).status_code == 403
    assert client.post("/api/v1/demands", json={**body, "max_budget": "-5"}, headers=ayse).status_code == 422
    assert client.post("/api/v1/demands", json={**body, "category_id": 999}, headers=ayse).status_code == 404
    data = client.post("/api/v1/demands", json=body, headers=ayse).json()["data"]
    assert data["description"] is None and data["category_id"] is None and data["max_budget"] is None
    offer = {"offered_price": "10", "pickup_ready_minutes": 15}
    url = f"/api/v1/demands/{data['id']}"
    assert client.post(f"{url}/offers", json=offer, headers=e3).status_code == 403
    assert client.post(f"{url}/offers", json=offer, headers=yeni).status_code == 404
    # Kategori seçilmediyse ilçedeki onaylı esnafın tamamı haberdar edilir
    assert client.get("/api/v1/notifications", headers=e1).json()["items"][0]["notification_type"] == "demand_nearby"
    assert client.patch(f"{url}/close", headers=ayse).json()["data"]["status"] == "kapali"


def test_favorites_and_new_product_notification(client: TestClient, world: dict) -> None:
    ayse, e1 = _auth(world["ayse"]), _auth(world["e1"])
    sid = world["s_e1"].id
    for _ in range(2):  # tekrar basmak hata vermez, kopya üretmez
        assert client.post(f"/api/v1/favorites/stores/{sid}", headers=ayse).json()["data"]["is_favorite"] is True
    assert client.post(f"/api/v1/favorites/stores/{world['s_e3'].id}", headers=ayse).status_code == 404
    listed = client.get("/api/v1/favorites", headers=ayse).json()
    assert [i["id"] for i in listed["items"]] == [sid] and listed["pagination"]["total_items"] == 1
    assert client.get("/api/v1/stores/me/analytics", headers=e1).json()["data"]["follower_count"] == 1

    product = {"name": "Yeni cezve", "category_id": world["cat"].id, "price": "450", "stock_quantity": 3}
    for vis in ("vitrin", "taslak"):
        r = client.post("/api/v1/stores/me/products", json={**product, "visibility_status": vis}, headers=e1)
        assert r.status_code == 201
    notes = client.get("/api/v1/notifications", headers=ayse).json()["items"]
    assert len(notes) == 1 and "rafa yeni ürün koydu" in notes[0]["title"]

    assert client.delete(f"/api/v1/favorites/stores/{sid}", headers=ayse).json()["data"]["is_favorite"] is False
    assert client.get("/api/v1/favorites", headers=ayse).json()["items"] == []


def test_savings_jar(client: TestClient, world: dict, db_session: Session) -> None:
    ayse, can = _auth(world["ayse"]), _auth(world["can"])
    product = Product(
        store_id=world["s_e1"].id, category_id=world["cat"].id, name="Vazo", slug="vazo",
        price=Decimal("999"), stock_quantity=1, visibility_status="vitrin",
    )
    db_session.add(product)
    db_session.flush()
    for state, price in (("vazgecildi", "320.00"), ("vazgecildi", "80.50"), ("beklemede", "50"), ("satin_alindi", "70")):
        db_session.add(
            WaitlistItem(user_id=world["ayse"].id, product_id=product.id, initial_price=Decimal(price),
                         status=state, unlock_at=utc_now(), decided_at=utc_now())
        )
    db_session.commit()
    data = client.get("/api/v1/savings", headers=ayse).json()["data"]
    assert data["total_saved"] == "400.50" and data["entry_count"] == 2 and data["goal"] is None
    assert client.get("/api/v1/savings", headers=can).json()["data"]["total_saved"] == "0.00"
    assert client.get("/api/v1/savings", headers=_auth(world["e1"])).status_code == 403
    assert client.put("/api/v1/savings/goal", json={"title": "Bisiklet", "target_amount": "0"}, headers=ayse).status_code == 422
    for target in ("5000", "6000"):
        saved = client.put("/api/v1/savings/goal", json={"title": "Bisiklet", "target_amount": target}, headers=ayse)
    assert saved.json()["data"]["goal"] == {"title": "Bisiklet", "target_amount": "6000.00"}


def test_deleting_account_removes_personal_records(client: TestClient, world: dict, db_session: Session) -> None:
    ayse = _auth(world["ayse"])
    uid = world["ayse"].id
    client.post(f"/api/v1/favorites/stores/{world['s_e1'].id}", headers=ayse)
    client.put("/api/v1/savings/goal", json={"title": "Bisiklet", "target_amount": "5000"}, headers=ayse)
    client.post("/api/v1/demands", json={"title": "Eski model fiş", **PLACE}, headers=ayse)
    gone = client.post("/api/v1/privacy/me/delete-account", json={"current_password": "TestSifre!123"}, headers=ayse)
    assert gone.status_code == 200
    for model in (FavoriteStore, SavingsGoal):
        assert db_session.scalars(select(model).where(model.user_id == uid)).all() == []
    assert client.get("/api/v1/demands").json()["items"] == []


def test_product_search_accepts_empty_sort(client: TestClient, world: dict) -> None:
    """Boş sıralama hata vermez; en yeni ürünlerden başlar."""
    assert client.get("/api/v1/search/products", params={"sort": ""}).status_code == 200


def test_no_endpoint_is_registered_twice(client: TestClient) -> None:
    routes = [(r.path, m) for r in client.app.routes for m in getattr(r, "methods", None) or ()]
    assert len(routes) == len(set(routes))
