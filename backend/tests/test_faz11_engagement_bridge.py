"""Faz 11 — QR Kodlu Mağaza Köprüsü, Favoriler ve Stok/Fiyat Düşüşü Bildirim Testleri."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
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


def _seed_faz11_fixture(db: Session) -> dict[str, object]:
    pw = hash_password("TestSifre!123")
    esnaf = User(
        email="esnaf_f11@pazarist.test",
        password_hash=pw,
        full_name="Ahmet Usta",
        role="esnaf",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_f11@pazarist.test",
        password_hash=pw,
        full_name="Zeynep Demir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f11@pazarist.test",
        password_hash=pw,
        full_name="Emre Kaya",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf, musteri_1, musteri_2])
    db.flush()

    cat = Category(name="El Sanatları", slug="el-sanatlari-f11", is_active=True)
    db.add(cat)
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Kadıköy Seramik Evi",
        slug="kadikoy-seramik-evi",
        tagline="El yapımı çömlek ve seramik",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 42",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add(store)
    db.flush()

    prod_in_stock = Product(
        store_id=store.id,
        category_id=cat.id,
        name="El Yapımı Seramik Kupa",
        slug="el-yapimi-seramik-kupa",
        price=Decimal("200.00"),
        stock_quantity=10,
        low_stock_threshold=2,
        visibility_status="vitrin",
        is_deleted=False,
    )
    prod_out_of_stock = Product(
        store_id=store.id,
        category_id=cat.id,
        name="Özel Sırlı Demlik",
        slug="ozel-sirli-demlik",
        price=Decimal("450.00"),
        stock_quantity=0,
        low_stock_threshold=1,
        visibility_status="arka_raf",
        is_deleted=False,
    )
    db.add_all([prod_in_stock, prod_out_of_stock])
    db.commit()

    return {
        "esnaf": esnaf,
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "store": store,
        "prod_in_stock": prod_in_stock,
        "prod_out_of_stock": prod_out_of_stock,
    }


def test_qr_poster_png_svg_and_scan_tracking(client: TestClient, db_session: Session) -> None:
    fx = _seed_faz11_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]

    # Müşteri QR poster üretemez
    forbidden = client.get(
        "/api/v1/stores/me/qr-poster",
        headers=_auth_header(musteri_1),
    )
    assert forbidden.status_code == 403

    # Esnaf PNG Ana Vitrin QR afişi indirir
    res_png = client.get(
        "/api/v1/stores/me/qr-poster?target=vitrin&format=png",
        headers=_auth_header(esnaf),
    )
    assert res_png.status_code == 200
    assert res_png.headers["content-type"].startswith("image/png")
    assert res_png.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Esnaf SVG Arka Raf QR afişi indirir
    res_svg = client.get(
        "/api/v1/stores/me/qr-poster?target=arka_raf&format=svg",
        headers=_auth_header(esnaf),
    )
    assert res_svg.status_code == 200
    assert res_svg.headers["content-type"].startswith("image/svg+xml")
    svg_text = res_svg.content.decode("utf-8")
    assert "<svg" in svg_text
    assert "Arka Raftaki" in svg_text
    assert f"/magaza/{store.slug}?tab=arka_raf" in svg_text

    # QR ziyaretleri kaydedilir (cache miss + cache hit dahil)
    v1 = client.get(f"/api/v1/stores/{store.slug}?src=qr_vitrin")
    assert v1.status_code == 200
    v2 = client.get(f"/api/v1/stores/{store.slug}?src=qr_vitrin")
    assert v2.status_code == 200
    v3 = client.get(f"/api/v1/stores/{store.slug}?src=qr_arka_raf")
    assert v3.status_code == 200

    # Esnaf analitik özetinde QR taramaları görünür
    an_res = client.get("/api/v1/stores/me/analytics", headers=_auth_header(esnaf))
    assert an_res.status_code == 200
    an_data = an_res.json()["data"]
    assert an_data["qr_vitrin_scan_count"] == 2
    assert an_data["qr_arka_raf_scan_count"] == 1
    assert an_data["total_qr_scan_count"] == 3


def test_favorites_stores_and_products_pagination_and_idor(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_faz11_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    prod: Product = fx["prod_in_stock"]  # type: ignore[assignment]

    # Bileşik indeksler ve tablolar doğrulaması
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {"favorite_stores", "favorite_products", "stock_alerts", "qr_scan_events"} <= tables

    # Mağaza favorileme (müşteri 1)
    add_store = client.post(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_store.status_code == 201
    assert add_store.json()["data"]["is_favorited"] is True

    # Sayfalı listeleme
    list_stores = client.get(
        "/api/v1/favorites/stores?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert list_stores.status_code == 200
    body = list_stores.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["store_id"] == store.id
    assert body["pagination"]["total_items"] == 1

    # IDOR kontrolü: Müşteri 2 kendi listesinde göremez ve Müşteri 1'in favorisini silemez
    m2_list = client.get("/api/v1/favorites/stores", headers=_auth_header(musteri_2))
    assert m2_list.status_code == 200
    assert len(m2_list.json()["items"]) == 0

    m2_del = client.delete(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_2),
    )
    assert m2_del.status_code == 404

    # Ürün favorileme ve silme
    add_prod = client.post(
        f"/api/v1/favorites/products/{prod.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_prod.status_code == 201

    list_prods = client.get(
        "/api/v1/favorites/products?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert list_prods.status_code == 200
    assert list_prods.json()["items"][0]["product_id"] == prod.id

    del_prod = client.delete(
        f"/api/v1/favorites/products/{prod.id}",
        headers=_auth_header(musteri_1),
    )
    assert del_prod.status_code == 200
    assert del_prod.json()["data"]["is_favorited"] is False


def test_stock_alert_restock_and_price_drop_notifications(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_faz11_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    prod_in_stock: Product = fx["prod_in_stock"]  # type: ignore[assignment]
    prod_out: Product = fx["prod_out_of_stock"]  # type: ignore[assignment]

    # Stokta olan üründe stok uyarısı reddedilir
    bad_alert = client.post(
        f"/api/v1/products/{prod_in_stock.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert bad_alert.status_code == 400

    # Tükenen üründe müşteri 1 stok uyarısı oluşturur, müşteri 2 favoriler
    ok_alert = client.post(
        f"/api/v1/products/{prod_out.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert ok_alert.status_code == 201
    assert ok_alert.json()["data"]["is_active"] is True

    fav_out = client.post(
        f"/api/v1/favorites/products/{prod_out.id}",
        headers=_auth_header(musteri_2),
    )
    assert fav_out.status_code == 201

    # Esnaf stoğu 0 -> 5 yapar: hem müşteri 1 hem müşteri 2 tekrar stokta bildirimi alır
    restock_res = client.patch(
        f"/api/v1/stores/me/products/{prod_out.id}/stock",
        json={"stock_quantity": 5},
        headers=_auth_header(esnaf),
    )
    assert restock_res.status_code == 200

    m1_notifs = db_session.scalars(
        select(Notification).where(
            Notification.user_id == musteri_1.id,
            Notification.notification_type == "product_restocked",
        )
    ).all()
    m2_notifs = db_session.scalars(
        select(Notification).where(
            Notification.user_id == musteri_2.id,
            Notification.notification_type == "product_restocked",
        )
    ).all()
    assert len(m1_notifs) == 1
    assert len(m2_notifs) == 1

    alert_row = db_session.scalars(
        select(StockAlert).where(
            StockAlert.user_id == musteri_1.id,
            StockAlert.product_id == prod_out.id,
        )
    ).first()
    assert alert_row is not None
    assert alert_row.is_active is False

    # Fiyat düşüşü: Müşteri 1 stoktaki ürünü favoriler (200 TL)
    client.post(
        f"/api/v1/favorites/products/{prod_in_stock.id}",
        headers=_auth_header(musteri_1),
    )

    # %3 düşüş (200 -> 194): bildirim tetiklenmez
    small_drop = client.patch(
        f"/api/v1/stores/me/products/{prod_in_stock.id}",
        json={"price": "194.00"},
        headers=_auth_header(esnaf),
    )
    assert small_drop.status_code == 200
    assert (
        db_session.scalars(
            select(Notification).where(
                Notification.user_id == musteri_1.id,
                Notification.notification_type == "price_dropped",
            )
        ).first()
        is None
    )

    # %10 düşüş (194 -> 170): bildirim tetiklenir
    big_drop = client.patch(
        f"/api/v1/stores/me/products/{prod_in_stock.id}",
        json={"price": "170.00"},
        headers=_auth_header(esnaf),
    )
    assert big_drop.status_code == 200
    price_notif = db_session.scalars(
        select(Notification).where(
            Notification.user_id == musteri_1.id,
            Notification.notification_type == "price_dropped",
        )
    ).first()
    assert price_notif is not None
    assert "fiyat düşüşü" in price_notif.title.lower()
