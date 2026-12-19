"""Faz 11 — QR Kodlu Fiziksel-Dijital Mağaza Köprüsü, Favoriler ve Stok/Fiyat Uyarı testleri."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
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
    password_hash = hash_password("TestSifre!123")
    esnaf = User(
        email="esnaf_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Ahmet Esnaf",
        role="esnaf",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Zeynep Müşteri",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f11@pazarist.test",
        password_hash=password_hash,
        full_name="Mehmet Müşteri",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf, musteri_1, musteri_2])
    db.flush()

    cat = Category(name="Seramik & El İşi", slug="seramik-el-isi-f11", is_active=True)
    db.add(cat)
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Kadıköy Çini Atölyesi",
        slug="kadikoy-cini-atolyesi-f11",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Bahariye Cad. No: 18",
        offers_pickup=True,
        offers_local_delivery=False,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add(store)
    db.flush()

    product_in_stock = Product(
        store_id=store.id,
        category_id=cat.id,
        name="El Yapımı Çini Kase",
        slug="el-yapimi-cini-kase-f11",
        price=Decimal("200.00"),
        stock_quantity=10,
        low_stock_threshold=2,
        visibility_status="vitrin",
    )
    product_out_of_stock = Product(
        store_id=store.id,
        category_id=cat.id,
        name="Arka Raf Özel Vazo",
        slug="arka-raf-ozel-vazo-f11",
        price=Decimal("100.00"),
        stock_quantity=0,
        low_stock_threshold=1,
        visibility_status="arka_raf",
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


def test_qr_poster_generation_png_and_svg_and_analytics(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_faz11_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]

    # Müşteri QR poster üretemez (403)
    forbidden_res = client.get(
        "/api/v1/stores/me/qr-poster",
        headers=_auth_header(musteri_1),
    )
    assert forbidden_res.status_code == 403

    # PNG Vitrin Afişi
    png_res = client.get(
        "/api/v1/stores/me/qr-poster?target=vitrin&format=png",
        headers=_auth_header(esnaf),
    )
    assert png_res.status_code == 200
    assert png_res.headers["content-type"].startswith("image/png")
    assert png_res.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert "vitrin-qr.png" in png_res.headers.get("content-disposition", "")

    # SVG Arka Raf Afişi
    svg_res = client.get(
        "/api/v1/stores/me/qr-poster?target=arka_raf&format=svg",
        headers=_auth_header(esnaf),
    )
    assert svg_res.status_code == 200
    assert svg_res.headers["content-type"].startswith("image/svg+xml")
    svg_text = svg_res.content.decode("utf-8")
    assert "<svg" in svg_text
    assert "Arka Raftaki" in svg_text
    assert "?tab=arka_raf&amp;src=qr_arka_raf" in svg_text

    # Geçersiz src parametresi Pydantic doğrulamasına takılır (422)
    bad_src = client.get(f"/api/v1/stores/{store.slug}?src=evil_source")
    assert bad_src.status_code == 422

    # QR ziyaretleri kaydedilir ve esnaf analitik özetine yansır
    visit_1 = client.get(f"/api/v1/stores/{store.slug}?src=qr_vitrin")
    assert visit_1.status_code == 200
    visit_2 = client.get(f"/api/v1/stores/{store.slug}?src=qr_arka_raf")
    assert visit_2.status_code == 200

    analytics_res = client.get(
        "/api/v1/stores/me/analytics",
        headers=_auth_header(esnaf),
    )
    assert analytics_res.status_code == 200
    an_data = analytics_res.json()["data"]
    assert an_data["qr_total_scans"] == 2
    assert an_data["qr_vitrin_scans"] == 1
    assert an_data["qr_arka_raf_scans"] == 1


def test_favorites_stores_and_products_pagination_and_idor(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_faz11_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    product: Product = fx["product_in_stock"]  # type: ignore[assignment]

    # Favori mağaza ekle (idempotent)
    add_s1 = client.post(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_s1.status_code == 200
    assert add_s1.json()["data"]["is_favorite"] is True

    add_s1_again = client.post(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_s1_again.status_code == 200

    # Favori ürün ekle
    add_p1 = client.post(
        f"/api/v1/favorites/products/{product.id}",
        headers=_auth_header(musteri_1),
    )
    assert add_p1.status_code == 200
    assert add_p1.json()["data"]["is_favorite"] is True

    # Sayfalı listeleme (Müşteri 1 görür, Müşteri 2 göremez)
    list_s1 = client.get(
        "/api/v1/favorites/stores?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert list_s1.status_code == 200
    assert list_s1.json()["pagination"]["total_items"] == 1
    assert list_s1.json()["items"][0]["store_id"] == store.id

    list_p1 = client.get(
        "/api/v1/favorites/products?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert list_p1.status_code == 200
    assert list_p1.json()["pagination"]["total_items"] == 1
    assert list_p1.json()["items"][0]["product_id"] == product.id

    # IDOR izolasyonu: Müşteri 2'nin DELETE isteği Müşteri 1'in favorisini silmez
    del_by_m2 = client.delete(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_2),
    )
    assert del_by_m2.status_code == 200
    list_s1_after = client.get(
        "/api/v1/favorites/stores?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert list_s1_after.json()["pagination"]["total_items"] == 1

    # Müşteri 1 kendi favorisini siler
    del_s1 = client.delete(
        f"/api/v1/favorites/stores/{store.id}",
        headers=_auth_header(musteri_1),
    )
    assert del_s1.status_code == 200
    assert del_s1.json()["data"]["is_favorite"] is False

    del_p1 = client.delete(
        f"/api/v1/favorites/products/{product.id}",
        headers=_auth_header(musteri_1),
    )
    assert del_p1.status_code == 200
    assert del_p1.json()["data"]["is_favorite"] is False


def test_stock_alert_and_restock_plus_price_drop_notifications(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_faz11_fixture(db_session)
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    p_in: Product = fx["product_in_stock"]  # type: ignore[assignment]
    p_out: Product = fx["product_out_of_stock"]  # type: ignore[assignment]

    # Stokta olan ürün için stock-alert reddedilir (400)
    bad_alert = client.post(
        f"/api/v1/products/{p_in.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert bad_alert.status_code == 400

    # Tükenen ürün için Müşteri 1 stok uyarısı oluşturur
    ok_alert = client.post(
        f"/api/v1/products/{p_out.id}/stock-alert",
        headers=_auth_header(musteri_1),
    )
    assert ok_alert.status_code == 201
    assert ok_alert.json()["data"]["is_active"] is True

    # Müşteri 2 aynı ürünü favorilere ekler
    fav_res = client.post(
        f"/api/v1/favorites/products/{p_out.id}",
        headers=_auth_header(musteri_2),
    )
    assert fav_res.status_code == 200

    # Esnaf stoğu 0 -> 5 yapar -> her iki müşteriye de restock_alert bildirimi gider
    restock_res = client.patch(
        f"/api/v1/stores/me/products/{p_out.id}/stock",
        json={"stock_quantity": 5},
        headers=_auth_header(esnaf),
    )
    assert restock_res.status_code == 200

    db_session.expire_all()
    restock_notifs = list(
        db_session.scalars(
            select(Notification).where(Notification.notification_type == "restock_alert")
        ).all()
    )
    assert {n.user_id for n in restock_notifs} == {musteri_1.id, musteri_2.id}

    alert_row = db_session.scalars(
        select(StockAlert).where(
            StockAlert.user_id == musteri_1.id,
            StockAlert.product_id == p_out.id,
        )
    ).first()
    assert alert_row is not None
    assert alert_row.is_active is False

    # %3 fiyat düşüşü (100 -> 97) bildirim tetiklemez
    small_drop = client.patch(
        f"/api/v1/stores/me/products/{p_out.id}",
        json={"price": "97.00"},
        headers=_auth_header(esnaf),
    )
    assert small_drop.status_code == 200
    price_notifs_before = list(
        db_session.scalars(
            select(Notification).where(Notification.notification_type == "price_drop_alert")
        ).all()
    )
    assert len(price_notifs_before) == 0

    # En az %5 fiyat düşüşü (97 -> 80) Müşteri 2'ye price_drop_alert tetikler
    big_drop = client.patch(
        f"/api/v1/stores/me/products/{p_out.id}",
        json={"price": "80.00"},
        headers=_auth_header(esnaf),
    )
    assert big_drop.status_code == 200
    price_notifs_after = list(
        db_session.scalars(
            select(Notification).where(Notification.notification_type == "price_drop_alert")
        ).all()
    )
    assert len(price_notifs_after) == 1
    assert price_notifs_after[0].user_id == musteri_2.id
    assert "%18" in price_notifs_after[0].message or "80.00 TL" in price_notifs_after[0].message
