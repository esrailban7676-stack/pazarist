"""Faz 11 — QR Kodlu Fiziksel-Dijital Mağaza Köprüsü, Favoriler ve Stok/Fiyat Uyarı testleri."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.catalog import Category, Product
from app.models.engagement import Notification, StockAlert
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_bridge_fixture(db: Session) -> dict[str, object]:
    password_hash = hash_password("TestSifre!123")
    esnaf = User(
        email="esnaf_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Ahmet Usta",
        role="esnaf",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Zeynep Demir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Emre Kaya",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf, musteri_1, musteri_2])
    db.flush()

    category = Category(name="El Sanatları", slug="el-sanatlari-f11", is_active=True)
    db.add(category)
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Kadıköy Seramik Atölyesi",
        slug="kadikoy-seramik-atolyesi",
        tagline="El yapımı mahalle seramikleri",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Moda Cad. No: 18",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add(store)
    db.flush()

    product_in_stock = Product(
        store_id=store.id,
        category_id=category.id,
        name="El Yapımı Çini Kase",
        slug="el-yapimi-cini-kase",
        price=Decimal("200.00"),
        stock_quantity=8,
        low_stock_threshold=2,
        visibility_status="vitrin",
    )
    product_out_of_stock = Product(
        store_id=store.id,
        category_id=category.id,
        name="Arka Raf Sınırlı Fincan",
        slug="arka-raf-sinirli-fincan",
        price=Decimal("150.00"),
        stock_quantity=0,
        low_stock_threshold=2,
        visibility_status="arka_raf",
        shelf_note="Sadece 3 adet kaldı",
    )
    db.add_all([product_in_stock, product_out_of_stock])
    db.commit()

    return {
        "esnaf": esnaf,
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "store": store,
        "product_in_stock": product_in_stock,
        "product_out_of_stock": product_out_of_stock,
    }


def test_faz11_tables_and_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {"favorite_stores", "favorite_products", "stock_alerts", "qr_scan_events"} <= tables

    fav_store_uqs = {uq["name"] for uq in inspector.get_unique_constraints("favorite_stores")}
    assert "uq_favorite_stores_user_store" in fav_store_uqs

    fav_prod_uqs = {uq["name"] for uq in inspector.get_unique_constraints("favorite_products")}
    assert "uq_favorite_products_user_product" in fav_prod_uqs

    stock_alert_indexes = {idx["name"] for idx in inspector.get_indexes("stock_alerts")}
    assert "ix_stock_alerts_product_active" in stock_alert_indexes


def test_qr_poster_generation_png_and_svg_with_rbac_and_validation(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_bridge_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]

    # Müşteri erişemez (403)
    forbidden = client.get("/api/v1/stores/me/qr-poster", headers=_auth_header(musteri_1))
    assert forbidden.status_code == 403

    # Geçersiz parametre reddi (422)
    invalid = client.get(
        "/api/v1/stores/me/qr-poster?target=gecersiz&format=pdf",
        headers=_auth_header(esnaf),
    )
    assert invalid.status_code == 422

    # Vitrin PNG afiş
    png_res = client.get(
        "/api/v1/stores/me/qr-poster?target=vitrin&format=png&mode=poster",
        headers=_auth_header(esnaf),
    )
    assert png_res.status_code == 200
    assert png_res.headers["content-type"].startswith("image/png")
    assert png_res.content.startswith(b"\x89PNG")
    img = Image.open(BytesIO(png_res.content))
    assert img.size == (800, 1080)

    # Arka Raf SVG afiş
    svg_res = client.get(
        "/api/v1/stores/me/qr-poster?target=arka_raf&format=svg&mode=poster",
        headers=_auth_header(esnaf),
    )
    assert svg_res.status_code == 200
    assert svg_res.headers["content-type"].startswith("image/svg+xml")
    assert "<svg" in svg_res.text
    assert "Arka Raftaki Ürünlerimizi Keşfet" in svg_res.text
    assert "tab=arka_raf&amp;src=qr_arka_raf" in svg_res.text


def test_qr_scan_events_recorded_and_reflected_in_analytics(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_bridge_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]

    # İlk çağrı cache doldurur + qr_vitrin sayar, ikinci çağrı cache'ten döner + qr_arka_raf sayar
    r1 = client.get(f"/api/v1/stores/{store.slug}?src=qr_vitrin")
    assert r1.status_code == 200
    r2 = client.get(f"/api/v1/stores/{store.slug}?src=qr_arka_raf")
    assert r2.status_code == 200
    r3 = client.get(f"/api/v1/stores/{store.slug}?src=qr_arka_raf")
    assert r3.status_code == 200

    # Geçersiz src değeri reddedilir
    bad = client.get(f"/api/v1/stores/{store.slug}?src=bilinmeyen")
    assert bad.status_code == 422

    analytics = client.get("/api/v1/stores/me/analytics", headers=_auth_header(esnaf))
    assert analytics.status_code == 200
    data = analytics.json()["data"]
    assert data["qr_vitrin_scans"] == 1
    assert data["qr_arka_raf_scans"] == 2
    assert data["total_qr_scans"] == 3


def test_favorites_crud_pagination_and_user_isolation(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_bridge_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    product: Product = fx["product_in_stock"]  # type: ignore[assignment]

    # Mağaza favorileme (idempotent)
    add_s = client.post(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_s.status_code == 201
    assert add_s.json()["data"]["is_favorite"] is True

    add_s_dup = client.post(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_s_dup.status_code == 201

    # Ürün favorileme
    add_p = client.post(
        f"/api/v1/favorites/products/{product.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_p.status_code == 201
    assert add_p.json()["data"]["is_favorite"] is True

    # Sayfalı listeleme (musteri_1 görür, musteri_2 görmez)
    list_s_1 = client.get("/api/v1/favorites/stores?page=1&limit=10", headers=_auth_header(musteri_1))
    assert list_s_1.status_code == 200
    assert list_s_1.json()["pagination"]["total_items"] == 1
    assert list_s_1.json()["items"][0]["store_id"] == store.id

    list_p_1 = client.get("/api/v1/favorites/products?page=1&limit=10", headers=_auth_header(musteri_1))
    assert list_p_1.status_code == 200
    assert list_p_1.json()["pagination"]["total_items"] == 1
    assert list_p_1.json()["items"][0]["product_id"] == product.id

    # IDOR / izolasyon: musteri_2 kendi DELETE isteğiyle musteri_1'in favorisini silemez
    del_by_other = client.delete(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_2),
    )
    assert del_by_other.status_code == 200
    still_there = client.get("/api/v1/favorites/stores", headers=_auth_header(musteri_1))
    assert still_there.json()["pagination"]["total_items"] == 1

    # musteri_1 kendi favorisini siler
    del_s = client.delete(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert del_s.status_code == 200
    assert del_s.json()["data"]["is_favorite"] is False

    del_p = client.delete(
        f"/api/v1/favorites/products/{product.id}",
        headers=_auth_header(musteri_1),
    )
    assert del_p.status_code == 200
    assert del_p.json()["data"]["is_favorite"] is False


def test_stock_alert_and_restock_plus_price_drop_notifications(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_bridge_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    p_in: Product = fx["product_in_stock"]  # type: ignore[assignment]
    p_out: Product = fx["product_out_of_stock"]  # type: ignore[assignment]

    # Stoktaki ürün için stock-alert reddedilir (400)
    bad_alert = client.post(
        f"/api/v1/products/{p_in.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert bad_alert.status_code == 400

    # Tükenen ürün için stock-alert (musteri_1) ve favori (musteri_2)
    ok_alert = client.post(
        f"/api/v1/products/{p_out.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert ok_alert.status_code == 201
    assert ok_alert.json()["data"]["is_active"] is True

    fav_p_out = client.post(
        f"/api/v1/favorites/products/{p_out.id}",
        headers=_auth_header(musteri_2),
    )
    assert fav_p_out.status_code == 201

    # Esnaf tükenen ürünün stoğunu 0 -> 4 yapar -> iki müşteriye de 'product_restocked' bildirimi gider
    restock_res = client.patch(
        f"/api/v1/stores/me/products/{p_out.id}/stock",
        json={"stock_quantity": 4},
        headers=_auth_header(esnaf),
    )
    assert restock_res.status_code == 200

    n1 = client.get("/api/v1/notifications", headers=_auth_header(musteri_1))
    n2 = client.get("/api/v1/notifications", headers=_auth_header(musteri_2))
    assert any(item["notification_type"] == "product_restocked" for item in n1.json()["items"])
    assert any(item["notification_type"] == "product_restocked" for item in n2.json()["items"])

    alert_row = db_session.scalar(
        select(StockAlert).where(
            StockAlert.user_id == musteri_1.id,
            StockAlert.product_id == p_out.id,
        )
    )
    assert alert_row is not None
    assert alert_row.is_active is False

    # Fiyat düşüşü testi: musteri_1 p_in ürününü favoriler (fiyat 200.00 TL)
    client.post(f"/api/v1/favorites/products/{p_in.id}", headers=_auth_header(musteri_1))

    # %3 düşüş (200 -> 194): bildirim oluşmamalı
    small_drop = client.patch(
        f"/api/v1/stores/me/products/{p_in.id}",
        json={"price": "194.00"},
        headers=_auth_header(esnaf),
    )
    assert small_drop.status_code == 200
    price_notifs_before = db_session.scalars(
        select(Notification).where(
            Notification.user_id == musteri_1.id,
            Notification.notification_type == "price_drop",
        )
    ).all()
    assert len(price_notifs_before) == 0

    # %10+ düşüş (194 -> 170): 'price_drop' bildirimi oluşmalı
    big_drop = client.patch(
        f"/api/v1/stores/me/products/{p_in.id}",
        json={"price": "170.00"},
        headers=_auth_header(esnaf),
    )
    assert big_drop.status_code == 200
    price_notifs_after = db_session.scalars(
        select(Notification).where(
            Notification.user_id == musteri_1.id,
            Notification.notification_type == "price_drop",
        )
    ).all()
    assert len(price_notifs_after) == 1
    assert "170.00 TL" in price_notifs_after[0].message
