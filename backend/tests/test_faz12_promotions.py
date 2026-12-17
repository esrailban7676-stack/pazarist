"""Faz 12 — Şeffaf Fiyat Geçmişi, Sahte İndirim Koruması, Sadakat Kuponları ve Arka Raf Fırsat Paketleri testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, PriceHistory, Product
from app.models.promotions import Coupon
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_promotions_fixture(db: Session) -> dict[str, object]:
    pw = hash_password("TestSifre!123")
    musteri_1 = User(
        email="musteri1_f12@pazarist.test",
        password_hash=pw,
        full_name="Ayşe Yılmaz",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f12@pazarist.test",
        password_hash=pw,
        full_name="Burak Kaya",
        role="musteri",
        is_active=True,
    )
    esnaf_1 = User(
        email="esnaf1_f12@pazarist.test",
        password_hash=pw,
        full_name="Hasan Usta",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f12@pazarist.test",
        password_hash=pw,
        full_name="Selma Hanım",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri_1, musteri_2, esnaf_1, esnaf_2])
    db.flush()

    category = Category(name="Züccaciye", slug="zuccaciye-f12", is_active=True)
    db.add(category)
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Moda Çini Atölyesi",
        slug="moda-cini-atolyesi-f12",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 22",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Üsküdar Doğal Market",
        slug="uskudar-dogal-market-f12",
        city="İstanbul",
        district="Üsküdar",
        neighborhood="Kuzguncuk",
        address="İcadiye Cad. No: 8",
        offers_pickup=True,
        offers_local_delivery=False,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add_all([store_1, store_2])
    db.flush()

    p_other = Product(
        store_id=store_2.id,
        category_id=category.id,
        name="Zeytinyağlı Sabun",
        slug="zeytinyagli-sabun-f12",
        price=Decimal("75.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    db.add(p_other)
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "category": category,
        "store_1": store_1,
        "store_2": store_2,
        "p_other": p_other,
    }


def test_faz12_schema_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    ph_indexes = {idx["name"] for idx in inspector.get_indexes("price_history")}
    coupon_indexes = {idx["name"] for idx in inspector.get_indexes("coupons")}
    bundle_indexes = {idx["name"] for idx in inspector.get_indexes("bundles")}

    assert "ix_price_history_product_changed_at" in ph_indexes
    assert "ix_coupons_store_code" in coupon_indexes
    assert "ix_bundles_store_active" in bundle_indexes


def test_price_history_hook_and_fake_discount_protection(
    client: TestClient, db_session: Session
) -> None:
    data = _seed_promotions_fixture(db_session)
    esnaf_1: User = data["esnaf_1"]  # type: ignore[assignment]
    category: Category = data["category"]  # type: ignore[assignment]

    # 1. Ürün oluştur (başlangıç fiyatı 100.00 TL) -> otomatik price_history kaydı
    create_res = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": category.id,
            "name": "El Yapımı Çini Kase",
            "price": 100.00,
            "stock_quantity": 10,
            "visibility_status": "vitrin",
        },
    )
    assert create_res.status_code == 201, create_res.text
    product_id = create_res.json()["data"]["id"]

    # 2. Yapay zam (100 -> 150) ve ardından sahte indirim (150 -> 120)
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{product_id}",
            headers=_auth_header(esnaf_1),
            json={"price": 150.00},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{product_id}",
            headers=_auth_header(esnaf_1),
            json={"price": 120.00},
        ).status_code
        == 200
    )

    hist_res = client.get(f"/api/v1/products/{product_id}/price-history")
    assert hist_res.status_code == 200, hist_res.text
    hist_data = hist_res.json()["data"]
    assert Decimal(str(hist_data["current_price"])) == Decimal("120.00")
    assert Decimal(str(hist_data["lowest_30d_price"])) == Decimal("100.00")
    assert Decimal(str(hist_data["highest_30d_price"])) == Decimal("150.00")
    # 120 TL >= son 30 gün en düşük (100 TL) olduğu için SAHTE İNDİRİM ENGELLENİR
    assert hist_data["is_discounted"] is False
    assert hist_data["discount_badge"] is None
    assert len(hist_data["history"]) == 3

    # 3. Gerçek indirim (120 -> 80 TL, son 30 gün en düşük 100 TL'nin altında)
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{product_id}",
            headers=_auth_header(esnaf_1),
            json={"price": 80.00},
        ).status_code
        == 200
    )
    real_res = client.get(f"/api/v1/products/{product_id}/price-history")
    assert real_res.status_code == 200
    real_data = real_res.json()["data"]
    assert real_data["is_discounted"] is True
    assert real_data["discount_badge"] == "İndirimde"
    assert real_data["discount_percentage"] == 20.0
    assert Decimal(str(real_data["lowest_30d_price"])) == Decimal("80.00")
    assert Decimal(str(real_data["previous_lowest_30d_price"])) == Decimal("100.00")


def test_coupon_lifecycle_validation_and_atomic_usage_limit(
    client: TestClient, db_session: Session
) -> None:
    data = _seed_promotions_fixture(db_session)
    esnaf_1: User = data["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = data["esnaf_2"]  # type: ignore[assignment]
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = data["musteri_2"]  # type: ignore[assignment]
    category: Category = data["category"]  # type: ignore[assignment]
    store_1: Store = data["store_1"]  # type: ignore[assignment]

    # Mağaza 1'e ürün ekle (200 TL)
    p_res = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": category.id,
            "name": "Seramik Sürahi",
            "price": 200.00,
            "stock_quantity": 5,
            "visibility_status": "vitrin",
        },
    )
    assert p_res.status_code == 201
    p_id = p_res.json()["data"]["id"]

    now = utc_now()
    # extra="forbid" testi
    bad_schema = client.post(
        "/api/v1/stores/me/coupons",
        headers=_auth_header(esnaf_1),
        json={
            "code": "YASAK",
            "discount_type": "yuzde",
            "discount_value": 10,
            "min_cart_amount": 0,
            "usage_limit": 5,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "ends_at": (now + timedelta(days=5)).isoformat(),
            "unexpected_field": True,
        },
    )
    assert bad_schema.status_code == 422

    # Geçerli kupon oluştur (toplam kullanım limiti = 1, %25 indirim, min 150 TL)
    cp_res = client.post(
        "/api/v1/stores/me/coupons",
        headers=_auth_header(esnaf_1),
        json={
            "code": "MAHALLE25",
            "discount_type": "yuzde",
            "discount_value": 25,
            "min_cart_amount": 150,
            "usage_limit": 1,
            "per_user_limit": 1,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "ends_at": (now + timedelta(days=10)).isoformat(),
        },
    )
    assert cp_res.status_code == 201, cp_res.text
    coupon_id = cp_res.json()["data"]["id"]

    # Esnaf kupon listesi (sayfalı)
    list_res = client.get("/api/v1/stores/me/coupons?page=1&limit=10", headers=_auth_header(esnaf_1))
    assert list_res.status_code == 200
    assert len(list_res.json()["items"]) == 1

    # IDOR: başka esnaf pasifleştiremez (403)
    idor_res = client.patch(
        f"/api/v1/stores/me/coupons/{coupon_id}/deactivate",
        headers=_auth_header(esnaf_2),
    )
    assert idor_res.status_code == 403

    # Müşteri 1 sepete ürün ekler (200 TL) ve kuponu uygular
    assert (
        client.post(
            "/api/v1/cart/items",
            headers=_auth_header(musteri_1),
            json={"product_id": p_id, "quantity": 1},
        ).status_code
        == 201
    )
    apply_res = client.post(
        "/api/v1/cart/apply-coupon",
        headers=_auth_header(musteri_1),
        json={"code": "mahalle25", "store_id": store_1.id},
    )
    assert apply_res.status_code == 200, apply_res.text
    apply_data = apply_res.json()["data"]
    assert Decimal(str(apply_data["discount_amount"])) == Decimal("50.00")
    assert Decimal(str(apply_data["final_total"])) == Decimal("150.00")

    # Müşteri 1 siparişi kuponla tamamlar (atomik)
    order_res = client.post(
        "/api/v1/orders",
        headers=_auth_header(musteri_1),
        json={
            "store_id": store_1.id,
            "delivery_method": "magazadan_teslim",
            "coupon_code": "MAHALLE25",
        },
    )
    assert order_res.status_code == 201, order_res.text
    order_data = order_res.json()["data"]
    assert order_data["coupon_code"] == "MAHALLE25"
    assert Decimal(str(order_data["discount_amount"])) == Decimal("50.00")
    assert Decimal(str(order_data["total_amount"])) == Decimal("150.00")

    # Müşteri 2 aynı kuponu kullanmaya çalışır -> toplam kullanım limiti (1) dolduğu için 409 Conflict!
    assert (
        client.post(
            "/api/v1/cart/items",
            headers=_auth_header(musteri_2),
            json={"product_id": p_id, "quantity": 1},
        ).status_code
        == 201
    )
    limit_order = client.post(
        "/api/v1/orders",
        headers=_auth_header(musteri_2),
        json={
            "store_id": store_1.id,
            "delivery_method": "magazadan_teslim",
            "coupon_code": "MAHALLE25",
        },
    )
    assert limit_order.status_code == 409

    # DB'de used_count 1 olarak kalmalı
    coupon_db = db_session.get(Coupon, coupon_id)
    assert coupon_db is not None
    assert coupon_db.used_count == 1


def test_back_shelf_bundle_creation_stock_and_idor(
    client: TestClient, db_session: Session
) -> None:
    data = _seed_promotions_fixture(db_session)
    esnaf_1: User = data["esnaf_1"]  # type: ignore[assignment]
    category: Category = data["category"]  # type: ignore[assignment]
    store_1: Store = data["store_1"]  # type: ignore[assignment]
    p_other: Product = data["p_other"]  # type: ignore[assignment]

    p1 = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": category.id,
            "name": "Arka Raf Fincan",
            "price": 120.00,
            "stock_quantity": 3,
            "visibility_status": "arka_raf",
        },
    ).json()["data"]
    p2 = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": category.id,
            "name": "Arka Raf Tabak",
            "price": 80.00,
            "stock_quantity": 2,
            "visibility_status": "arka_raf",
        },
    ).json()["data"]

    # 1. IDOR: başka mağazanın ürününü pakete ekleme engeli (403)
    idor_bundle = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Karışık Paket",
            "bundle_price": 150.00,
            "items": [
                {"product_id": p1["id"], "quantity": 1},
                {"product_id": p_other.id, "quantity": 1},
            ],
        },
    )
    assert idor_bundle.status_code == 403

    # 2. Paket fiyatı tekil toplamdan (200 TL) düşük olmalı (422)
    bad_price = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Pahalı Paket",
            "bundle_price": 210.00,
            "items": [
                {"product_id": p1["id"], "quantity": 1},
                {"product_id": p2["id"], "quantity": 1},
            ],
        },
    )
    assert bad_price.status_code == 422

    # 3. Yetersiz stok kontrolü (p2 stoğu 2, 3 adet isteniyor -> 409)
    low_stock = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Stok Aşan Paket",
            "bundle_price": 150.00,
            "items": [
                {"product_id": p1["id"], "quantity": 1},
                {"product_id": p2["id"], "quantity": 3},
            ],
        },
    )
    assert low_stock.status_code == 409

    # 4. Geçerli Arka Raf Fırsat Paketi oluşturma (200 TL yerine 160 TL -> %20 tasarruf)
    ok_bundle = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Arka Raf Kahve Seti",
            "description": "Fincan + tabak bir arada avantajlı!",
            "bundle_price": 160.00,
            "items": [
                {"product_id": p1["id"], "quantity": 1},
                {"product_id": p2["id"], "quantity": 1},
            ],
        },
    )
    assert ok_bundle.status_code == 201, ok_bundle.text
    bundle_data = ok_bundle.json()["data"]
    assert Decimal(str(bundle_data["regular_total_price"])) == Decimal("200.00")
    assert Decimal(str(bundle_data["savings_amount"])) == Decimal("40.00")
    assert bundle_data["savings_percentage"] == 20.0
    assert bundle_data["is_in_stock"] is True

    # 5. Herkese açık mağaza fırsat paketleri listesi (sayfalı & önbellekli)
    pub_res = client.get(f"/api/v1/stores/{store_1.slug}/bundles?page=1&limit=10")
    assert pub_res.status_code == 200
    assert len(pub_res.json()["items"]) == 1

    # 6. Paketteki bir ürünün stoğu 0'a düşerse cache invalidation sonrası is_in_stock == False olur
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{p2['id']}/stock",
            headers=_auth_header(esnaf_1),
            json={"stock_quantity": 0},
        ).status_code
        == 200
    )
    pub_after = client.get(f"/api/v1/stores/{store_1.slug}/bundles?page=1&limit=10")
    assert pub_after.status_code == 200
    assert pub_after.json()["items"][0]["is_in_stock"] is False
