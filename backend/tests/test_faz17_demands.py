"""Faz 17 — "Mahallede Var mı?" Ters Talep (İhtiyaç Panosu) ve Esnaf Teklif Eşleştirme testleri."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.catalog import Category, Product
from app.models.engagement import Notification
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_demands_fixture(db: Session) -> dict[str, object]:
    password_hash = hash_password("TestSifre!123")
    musteri_1 = User(
        email="musteri1_f17@pazarist.test",
        password_hash=password_hash,
        full_name="Zeynep Demir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f17@pazarist.test",
        password_hash=password_hash,
        full_name="Mert Kaya",
        role="musteri",
        is_active=True,
    )
    esnaf_verified = User(
        email="esnaf1_f17@pazarist.test",
        password_hash=password_hash,
        full_name="Ahmet Usta",
        role="esnaf",
        is_active=True,
    )
    esnaf_unverified = User(
        email="esnaf2_f17@pazarist.test",
        password_hash=password_hash,
        full_name="Yeni Esnaf",
        role="esnaf",
        is_active=True,
    )
    esnaf_other_district = User(
        email="esnaf3_f17@pazarist.test",
        password_hash=password_hash,
        full_name="Beşiktaş Esnafı",
        role="esnaf",
        is_active=True,
    )
    db.add_all(
        [musteri_1, musteri_2, esnaf_verified, esnaf_unverified, esnaf_other_district]
    )
    db.flush()

    cat_seramik = Category(
        name="El Sanatları & Seramik",
        slug="el-sanatlari-seramik",
        display_order=1,
        is_active=True,
    )
    db.add(cat_seramik)
    db.flush()

    store_verified = Store(
        owner_id=esnaf_verified.id,
        name="Kadıköy Çini Atölyesi",
        slug="kadikoy-cini-atolyesi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Moda Cad. No: 12",
        verification_status="onaylandi",
        is_published=True,
    )
    store_unverified = Store(
        owner_id=esnaf_unverified.id,
        name="Onaysız Dükkan",
        slug="onaysiz-dukkan",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Bahariye Cad. No: 4",
        verification_status="beklemede",
        is_published=False,
    )
    store_other_district = Store(
        owner_id=esnaf_other_district.id,
        name="Beşiktaş Antikacı",
        slug="besiktas-antikaci",
        city="İstanbul",
        district="Beşiktaş",
        neighborhood="Sinanpaşa",
        address="Çarşı Cad. No: 8",
        verification_status="onaylandi",
        is_published=True,
    )
    db.add_all([store_verified, store_unverified, store_other_district])
    db.flush()

    product_arka_raf = Product(
        store_id=store_verified.id,
        category_id=cat_seramik.id,
        name="12 Numara Doğal Seramik Hamuru (5 kg)",
        slug="12-numara-dogal-seramik-hamuru",
        price=Decimal("320.00"),
        stock_quantity=4,
        visibility_status="arka_raf",
        shelf_note="Depo üst rafta 4 paket mevcut",
    )
    product_other_store = Product(
        store_id=store_other_district.id,
        category_id=cat_seramik.id,
        name="Beşiktaş Özel Çini",
        slug="besiktas-ozel-cini",
        price=Decimal("500.00"),
        stock_quantity=2,
        visibility_status="vitrin",
    )
    db.add_all([product_arka_raf, product_other_store])
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf_verified": esnaf_verified,
        "esnaf_unverified": esnaf_unverified,
        "esnaf_other_district": esnaf_other_district,
        "cat_seramik": cat_seramik,
        "store_verified": store_verified,
        "store_unverified": store_unverified,
        "store_other_district": store_other_district,
        "product_arka_raf": product_arka_raf,
        "product_other_store": product_other_store,
    }


def test_demand_and_offer_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    demand_indexes = {idx["name"] for idx in inspector.get_indexes("demand_requests")}
    offer_indexes = {idx["name"] for idx in inspector.get_indexes("merchant_offers")}
    offer_uniques = {uq["name"] for uq in inspector.get_unique_constraints("merchant_offers")}

    assert "ix_demand_requests_location_cat_status" in demand_indexes
    assert "ix_merchant_offers_demand_status" in offer_indexes
    assert "uq_merchant_offers_demand_store" in offer_uniques


def test_create_demand_notifies_nearby_verified_merchant_and_enforces_limit(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_demands_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    esnaf_verified: User = fx["esnaf_verified"]  # type: ignore[assignment]
    esnaf_other: User = fx["esnaf_other_district"]  # type: ignore[assignment]
    cat: Category = fx["cat_seramik"]  # type: ignore[assignment]

    # XSS içeren metin temizlenmeli
    res = client.post(
        "/api/v1/demands",
        headers=_auth_header(musteri_1),
        json={
            "title": "<script>alert(1)</script>12 numara seramik hamuru arıyorum",
            "description": "Hafta sonu atölye çalışması için acil lazım <b>temiz</b> ürün olsun.",
            "category_id": cat.id,
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "max_budget": "400.00",
            "urgency": "bugun_lazim",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()["data"]
    assert "<script>" not in data["title"]
    assert "<b>" not in data["description"]
    assert data["status"] == "acik"
    assert data["urgency"] == "bugun_lazim"

    # Kadıköy'deki doğrulanmış esnaf bildirim almalı, Beşiktaş'taki almamalı
    notif_verified = db_session.scalars(
        select(Notification).where(
            Notification.user_id == esnaf_verified.id,
            Notification.notification_type == "demand_nearby",
        )
    ).all()
    notif_other = db_session.scalars(
        select(Notification).where(
            Notification.user_id == esnaf_other.id,
            Notification.notification_type == "demand_nearby",
        )
    ).all()
    assert len(notif_verified) == 1
    assert len(notif_other) == 0

    # Aktif talep limiti (maks. 5)
    for idx in range(4):
        r = client.post(
            "/api/v1/demands",
            headers=_auth_header(musteri_1),
            json={
                "title": f"Ekstra Seramik Talebi {idx + 2}",
                "description": "En az on karakterlik test açıklamasıdır.",
                "category_id": cat.id,
                "city": "İstanbul",
                "district": "Kadıköy",
                "neighborhood": "Caferağa",
                "max_budget": "250.00",
                "urgency": "normal",
            },
        )
        assert r.status_code == 201

    limit_res = client.post(
        "/api/v1/demands",
        headers=_auth_header(musteri_1),
        json={
            "title": "Altıncı Talep Engellenmeli",
            "description": "Spam koruması gereği 6. aktif talep reddedilmelidir.",
            "category_id": cat.id,
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "max_budget": "250.00",
            "urgency": "normal",
        },
    )
    assert limit_res.status_code == 429


def test_nearby_demands_matching_and_offer_security_guards(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_demands_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    esnaf_verified: User = fx["esnaf_verified"]  # type: ignore[assignment]
    esnaf_unverified: User = fx["esnaf_unverified"]  # type: ignore[assignment]
    esnaf_other: User = fx["esnaf_other_district"]  # type: ignore[assignment]
    cat: Category = fx["cat_seramik"]  # type: ignore[assignment]
    product_arka_raf: Product = fx["product_arka_raf"]  # type: ignore[assignment]
    product_other: Product = fx["product_other_store"]  # type: ignore[assignment]

    create_res = client.post(
        "/api/v1/demands",
        headers=_auth_header(musteri_1),
        json={
            "title": "Acil 12 numara seramik hamuru",
            "description": "Caferağa civarından bugün gel-al yapabilirim.",
            "category_id": cat.id,
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "max_budget": "380.00",
            "urgency": "bugun_lazim",
        },
    )
    assert create_res.status_code == 201
    demand_id = create_res.json()["data"]["id"]

    # Kadıköy esnafı talebi görür, Beşiktaş esnafı görmez
    nearby_kadikoy = client.get(
        "/api/v1/stores/me/nearby-demands",
        headers=_auth_header(esnaf_verified),
    )
    assert nearby_kadikoy.status_code == 200
    assert len(nearby_kadikoy.json()["items"]) == 1
    assert nearby_kadikoy.json()["items"][0]["same_neighborhood"] is True

    nearby_besiktas = client.get(
        "/api/v1/stores/me/nearby-demands",
        headers=_auth_header(esnaf_other),
    )
    assert nearby_besiktas.status_code == 200
    assert len(nearby_besiktas.json()["items"]) == 0

    # Doğrulanmamış esnaf teklif gönderemez
    unverified_offer = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_unverified),
        json={
            "offered_price": "300.00",
            "pickup_ready_minutes": 20,
            "note": "Elimde var.",
        },
    )
    assert unverified_offer.status_code == 403

    # Farklı ilçedeki esnaf teklif gönderemez
    other_district_offer = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_other),
        json={
            "offered_price": "310.00",
            "pickup_ready_minutes": 45,
        },
    )
    assert other_district_offer.status_code == 403

    # Başka mağazanın ürününü teklife bağlama (IDOR) engellenir
    idor_product_offer = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_verified),
        json={
            "product_id": product_other.id,
            "offered_price": "310.00",
            "pickup_ready_minutes": 20,
        },
    )
    assert idor_product_offer.status_code == 403

    # Doğrulanmış esnaf arka raf ürünüyle teklif gönderir
    valid_offer = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_verified),
        json={
            "product_id": product_arka_raf.id,
            "offered_price": "320.00",
            "pickup_ready_minutes": 15,
            "note": "Arka raftan hemen hazırlayabilirim.",
        },
    )
    assert valid_offer.status_code == 201, valid_offer.text
    offer_data = valid_offer.json()["data"]
    assert offer_data["product_visibility"] == "arka_raf"

    # Mükerrer teklif reddedilir (409)
    duplicate_offer = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_verified),
        json={
            "offered_price": "300.00",
            "pickup_ready_minutes": 10,
        },
    )
    assert duplicate_offer.status_code == 409


def test_offer_accept_flow_and_idor_protection(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_demands_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    esnaf_verified: User = fx["esnaf_verified"]  # type: ignore[assignment]
    cat: Category = fx["cat_seramik"]  # type: ignore[assignment]
    store_verified: Store = fx["store_verified"]  # type: ignore[assignment]
    product_arka_raf: Product = fx["product_arka_raf"]  # type: ignore[assignment]

    demand_res = client.post(
        "/api/v1/demands",
        headers=_auth_header(musteri_1),
        json={
            "title": "Seramik hamuru 5 kg",
            "description": "Bugün Kadıköy içinden teslim alabilirim.",
            "category_id": cat.id,
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "max_budget": "400.00",
            "urgency": "bugun_lazim",
        },
    )
    demand_id = demand_res.json()["data"]["id"]

    offer_res = client.post(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(esnaf_verified),
        json={
            "product_id": product_arka_raf.id,
            "offered_price": "320.00",
            "pickup_ready_minutes": 20,
            "note": "Gel-Al için 20 dakikada hazır.",
        },
    )
    offer_id = offer_res.json()["data"]["id"]

    # Başka müşteri teklifleri göremez / onaylayamaz / talebi kapatamaz (IDOR)
    assert (
        client.get(
            f"/api/v1/demands/{demand_id}/offers",
            headers=_auth_header(musteri_2),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/demands/{demand_id}/offers/{offer_id}/accept",
            headers=_auth_header(musteri_2),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/demands/{demand_id}/close",
            headers=_auth_header(musteri_2),
        ).status_code
        == 403
    )

    # Talep sahibi teklifleri listeler ve onaylar
    offers_list = client.get(
        f"/api/v1/demands/{demand_id}/offers",
        headers=_auth_header(musteri_1),
    )
    assert offers_list.status_code == 200
    assert len(offers_list.json()["items"]) == 1

    accept_res = client.patch(
        f"/api/v1/demands/{demand_id}/offers/{offer_id}/accept",
        headers=_auth_header(musteri_1),
    )
    assert accept_res.status_code == 200, accept_res.text
    accepted = accept_res.json()["data"]
    assert accepted["demand_status"] == "karsilandi"
    assert accepted["offer"]["status"] == "kabul_edildi"
    assert accepted["store_slug"] == store_verified.slug
    assert accepted["redirect_url"] == (
        f"./magaza.html?slug={store_verified.slug}&product_id={product_arka_raf.id}"
    )

    # Esnafa teklif onay bildirimi gitmiş olmalı
    merchant_notifs = db_session.scalars(
        select(Notification).where(
            Notification.user_id == esnaf_verified.id,
            Notification.notification_type == "demand_offer_accepted",
        )
    ).all()
    assert len(merchant_notifs) == 1
