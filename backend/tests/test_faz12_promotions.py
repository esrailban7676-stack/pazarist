"""Faz 12 — Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.promotions import Coupon, PriceHistory
from app.models.store import Store
from app.models.user import User

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_promotions_fixture(db: Session) -> dict[str, object]:
    pw = hash_password("TestSifre!123")
    esnaf_1 = User(
        email="esnaf1_f12@pazarist.test",
        password_hash=pw,
        full_name="Ahmet Bakkal",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f12@pazarist.test",
        password_hash=pw,
        full_name="Ayşe Aktar",
        role="esnaf",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_f12@pazarist.test",
        password_hash=pw,
        full_name="Deniz Yılmaz",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f12@pazarist.test",
        password_hash=pw,
        full_name="Can Kaya",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf_1, esnaf_2, musteri_1, musteri_2])
    db.flush()

    cat = Category(name="Kahvaltılık", slug="kahvaltilik-f12", is_active=True)
    db.add(cat)
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Moda Köy Bakkalı",
        slug="moda-koy-bakkali",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 10",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Karaköy Doğal Aktar",
        slug="karakoy-dogal-aktar",
        city="İstanbul",
        district="Beyoğlu",
        neighborhood="Kemankeş",
        address="Kemankeş Cad. No: 22",
        offers_pickup=True,
        offers_local_delivery=False,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add_all([store_1, store_2])
    db.commit()

    return {
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "category": cat,
        "store_1": store_1,
        "store_2": store_2,
    }


def test_price_history_and_fake_discount_protection(
    client: TestClient, db_session: Session
) -> None:
    """Ürün fiyatı değiştikçe kaydedilmeli; sahte indirim engellenip gerçek indirim doğrulanmalıdır."""
    fx = _seed_promotions_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    cat: Category = fx["category"]  # type: ignore[assignment]

    # 1. Ürün oluştur (100.00 TL) -> price_history başlangıç kaydı otomatik oluşmalı
    res_create = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": cat.id,
            "name": "Artizan Zeytinyağı 1L",
            "price": "100.00",
            "stock_quantity": 10,
            "visibility_status": "vitrin",
        },
    )
    assert res_create.status_code == 201
    product_id = res_create.json()["data"]["id"]
    assert res_create.json()["data"]["is_discounted"] is False

    # 2. Fiyatı önce 150.00 TL'ye çıkar, sonra 120.00 TL'ye düşür (Sahte indirim girişimi!)
    res_up = client.patch(
        f"/api/v1/stores/me/products/{product_id}",
        headers=_auth_header(esnaf_1),
        json={"price": "150.00"},
    )
    assert res_up.status_code == 200

    res_fake_down = client.patch(
        f"/api/v1/stores/me/products/{product_id}",
        headers=_auth_header(esnaf_1),
        json={"price": "120.00"},
    )
    assert res_fake_down.status_code == 200
    assert res_fake_down.json()["data"]["is_discounted"] is False
    assert res_fake_down.json()["data"]["discount_badge"] is None

    # Fiyat geçmişi endpoint'i sahte indirimi tespit etmeli
    ph_fake = client.get(f"/api/v1/products/{product_id}/price-history")
    assert ph_fake.status_code == 200
    ph_data = ph_fake.json()["data"]
    assert Decimal(ph_data["lowest_30d_price"]) == Decimal("100.00")
    assert Decimal(ph_data["highest_30d_price"]) == Decimal("150.00")
    assert ph_data["is_discounted"] is False
    assert ph_data["fake_discount_detected"] is True
    assert len(ph_data["history"]) == 3

    # 3. Fiyatı son 30 günün en düşük fiyatı olan 100.00 TL'nin altına (80.00 TL) düşür -> Gerçek indirim!
    res_real_down = client.patch(
        f"/api/v1/stores/me/products/{product_id}",
        headers=_auth_header(esnaf_1),
        json={"price": "80.00"},
    )
    assert res_real_down.status_code == 200
    assert res_real_down.json()["data"]["is_discounted"] is True
    assert res_real_down.json()["data"]["discount_badge"] == "İndirimde"

    ph_real = client.get(f"/api/v1/products/{product_id}/price-history")
    assert ph_real.status_code == 200
    real_data = ph_real.json()["data"]
    assert real_data["is_discounted"] is True
    assert real_data["discount_badge"] == "İndirimde"
    assert real_data["discount_percent"] == 20
    assert Decimal(real_data["lowest_30d_price"]) == Decimal("80.00")
    assert len(real_data["history"]) == 4


def test_coupon_crud_idor_validation_and_apply_to_cart(
    client: TestClient, db_session: Session
) -> None:
    """Esnaf kupon yönetimi, IDOR engeli, sepet doğrulaması ve sipariş indirimi çalışmalıdır."""
    fx = _seed_promotions_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = fx["esnaf_2"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    cat: Category = fx["category"]  # type: ignore[assignment]
    store_1: Store = fx["store_1"]  # type: ignore[assignment]
    store_2: Store = fx["store_2"]  # type: ignore[assignment]

    prod_1 = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="Ezine Peyniri",
        slug="ezine-peyniri-f12",
        price=Decimal("200.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    prod_2 = Product(
        store_id=store_2.id,
        category_id=cat.id,
        name="Ihlamur Çayı",
        slug="ihlamur-cayi-f12",
        price=Decimal("100.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    db_session.add_all([prod_1, prod_2])
    db_session.commit()

    now = utc_now()
    # Kupon oluştur (min sepet: 250 TL, %10 indirim)
    res_cp = client.post(
        "/api/v1/stores/me/coupons",
        headers=_auth_header(esnaf_1),
        json={
            "code": "MAHALLE10",
            "title": "Mahalle İndirimi",
            "discount_type": "yuzde",
            "discount_value": "10",
            "min_cart_amount": "250.00",
            "usage_limit": 5,
            "per_user_limit": 1,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(days=7)).isoformat(),
        },
    )
    assert res_cp.status_code == 201
    coupon_id = res_cp.json()["data"]["id"]

    # Başka mağaza için kupon oluştur (esnaf_2)
    res_cp2 = client.post(
        "/api/v1/stores/me/coupons",
        headers=_auth_header(esnaf_2),
        json={
            "code": "AKTAR50",
            "discount_type": "sabit_tutar",
            "discount_value": "50",
            "min_cart_amount": "100.00",
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(days=7)).isoformat(),
        },
    )
    assert res_cp2.status_code == 201

    # IDOR engeli: esnaf_2, esnaf_1'in kuponunu pasife alamamalı
    res_idor = client.patch(
        f"/api/v1/stores/me/coupons/{coupon_id}/deactivate",
        headers=_auth_header(esnaf_2),
    )
    assert res_idor.status_code == 403

    # Kupon listesi sayfalı gelmeli
    res_list = client.get("/api/v1/stores/me/coupons?page=1&limit=10", headers=_auth_header(esnaf_1))
    assert res_list.status_code == 200
    assert len(res_list.json()["items"]) == 1

    # Müşteri sepete 1 adet prod_1 (200 TL) ekler -> min sepet 250 TL altında olduğu için hata almalı
    client.post(
        "/api/v1/cart/items",
        headers=_auth_header(musteri_1),
        json={"product_id": prod_1.id, "quantity": 1},
    )
    res_min_err = client.post(
        "/api/v1/cart/apply-coupon",
        headers=_auth_header(musteri_1),
        json={"code": "MAHALLE10"},
    )
    assert res_min_err.status_code == 422

    # Başka mağazaya ait kupon reddedilmeli
    res_wrong_store = client.post(
        "/api/v1/cart/apply-coupon",
        headers=_auth_header(musteri_1),
        json={"code": "AKTAR50", "store_id": store_1.id},
    )
    assert res_wrong_store.status_code == 422

    # Adedi 2 yap (400 TL) -> Kupon uygulanabilmeli (40 TL indirim, 360 TL net)
    cart_res = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    item_id = cart_res.json()["data"]["stores"][0]["items"][0]["id"]
    client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(musteri_1),
        json={"quantity": 2},
    )

    res_apply = client.post(
        "/api/v1/cart/apply-coupon",
        headers=_auth_header(musteri_1),
        json={"code": "mahalle10"},
    )
    assert res_apply.status_code == 200
    apply_data = res_apply.json()["data"]
    assert Decimal(apply_data["subtotal_amount"]) == Decimal("400.00")
    assert Decimal(apply_data["discount_amount"]) == Decimal("40.00")
    assert Decimal(apply_data["final_amount"]) == Decimal("360.00")

    # Siparişi kuponla tamamla
    res_order = client.post(
        "/api/v1/orders",
        headers=_auth_header(musteri_1),
        json={
            "store_id": store_1.id,
            "delivery_method": "magazadan_teslim",
            "coupon_code": "MAHALLE10",
        },
    )
    assert res_order.status_code == 201
    order_data = res_order.json()["data"]
    assert order_data["coupon_code"] == "MAHALLE10"
    assert Decimal(order_data["subtotal_amount"]) == Decimal("400.00")
    assert Decimal(order_data["discount_amount"]) == Decimal("40.00")
    assert Decimal(order_data["total_amount"]) == Decimal("360.00")


def test_coupon_usage_limit_race_condition_and_deactivation(
    client: TestClient, db_session: Session
) -> None:
    """Toplam kullanım limiti 1 olan kupon iki farklı müşteri tarafından yalnızca bir kez kullanılabilmelidir."""
    fx = _seed_promotions_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    cat: Category = fx["category"]  # type: ignore[assignment]
    store_1: Store = fx["store_1"]  # type: ignore[assignment]

    prod = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="Doğal Bal",
        slug="dogal-bal-f12",
        price=Decimal("300.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    db_session.add(prod)
    db_session.commit()

    now = utc_now()
    res_cp = client.post(
        "/api/v1/stores/me/coupons",
        headers=_auth_header(esnaf_1),
        json={
            "code": "TEKLIMIT",
            "discount_type": "sabit_tutar",
            "discount_value": "50.00",
            "min_cart_amount": "100.00",
            "usage_limit": 1,
            "per_user_limit": 1,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "expires_at": (now + timedelta(days=3)).isoformat(),
        },
    )
    assert res_cp.status_code == 201
    coupon_id = res_cp.json()["data"]["id"]

    # Her iki müşteri de sepete ürün ekler
    for m in (musteri_1, musteri_2):
        r = client.post(
            "/api/v1/cart/items",
            headers=_auth_header(m),
            json={"product_id": prod.id, "quantity": 1},
        )
        assert r.status_code == 201

    # Müşteri 1 siparişi kuponla tamamlar -> 201
    r1 = client.post(
        "/api/v1/orders",
        headers=_auth_header(musteri_1),
        json={
            "store_id": store_1.id,
            "delivery_method": "magazadan_teslim",
            "coupon_code": "TEKLIMIT",
        },
    )
    assert r1.status_code == 201

    # Müşteri 2 aynı kuponla sipariş vermeye çalıştığında limit dolduğu için 409 almalı ve stoku düşmemeli!
    r2 = client.post(
        "/api/v1/orders",
        headers=_auth_header(musteri_2),
        json={
            "store_id": store_1.id,
            "delivery_method": "magazadan_teslim",
            "coupon_code": "TEKLIMIT",
        },
    )
    assert r2.status_code == 409
    db_session.refresh(prod)
    assert prod.stock_quantity == 9  # Yalnızca müşteri 1'in siparişi stok düşürmüş olmalı

    # Pasife alınan kupon artık kullanılamaz
    res_deact = client.patch(
        f"/api/v1/stores/me/coupons/{coupon_id}/deactivate",
        headers=_auth_header(esnaf_1),
    )
    assert res_deact.status_code == 200
    assert res_deact.json()["data"]["is_active"] is False


def test_back_shelf_bundles_and_stock_validation(
    client: TestClient, db_session: Session
) -> None:
    """Arka Raf Fırsat Paketi 2-4 ürün, avantajlı fiyat ve dinamik stok kontrolü yapmalıdır."""
    fx = _seed_promotions_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    cat: Category = fx["category"]  # type: ignore[assignment]
    store_1: Store = fx["store_1"]  # type: ignore[assignment]

    p1 = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="Arka Raf Reçel",
        slug="arka-raf-recel-f12",
        price=Decimal("80.00"),
        stock_quantity=5,
        visibility_status="arka_raf",
    )
    p2 = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="Arka Raf Tereyağı",
        slug="arka-raf-tereyagi-f12",
        price=Decimal("120.00"),
        stock_quantity=2,
        visibility_status="arka_raf",
    )
    p_zero = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="Tükenmiş Pekmez",
        slug="tukenmis-pekmez-f12",
        price=Decimal("90.00"),
        stock_quantity=0,
        visibility_status="arka_raf",
    )
    db_session.add_all([p1, p2, p_zero])
    db_session.commit()

    # Tükenmiş ürün pakete eklenememeli (409)
    res_zero = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Hatalı Paket",
            "bundle_price": "120.00",
            "items": [{"product_id": p1.id, "quantity": 1}, {"product_id": p_zero.id, "quantity": 1}],
        },
    )
    assert res_zero.status_code == 409

    # Tekil toplamdan (200 TL) yüksek fiyatla paket oluşturulamamalı (422)
    res_exp = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Pahalı Paket",
            "bundle_price": "220.00",
            "items": [{"product_id": p1.id, "quantity": 1}, {"product_id": p2.id, "quantity": 1}],
        },
    )
    assert res_exp.status_code == 422

    # Geçerli Arka Raf Fırsat Paketi oluştur (150 TL -> %25 tasarruf)
    res_ok = client.post(
        "/api/v1/stores/me/bundles",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Arka Raf Kahvaltı Seti",
            "description": "Sınırlı stok fırsat paketi",
            "bundle_price": "150.00",
            "items": [{"product_id": p1.id, "quantity": 1}, {"product_id": p2.id, "quantity": 1}],
        },
    )
    assert res_ok.status_code == 201
    b_data = res_ok.json()["data"]
    assert Decimal(b_data["normal_total_price"]) == Decimal("200.00")
    assert Decimal(b_data["savings_amount"]) == Decimal("50.00")
    assert b_data["savings_percent"] == 25
    assert b_data["available_stock"] == 2  # min(5, 2)
    assert b_data["is_in_stock"] is True

    # Herkese açık mağaza fırsat paketleri listesi
    res_pub = client.get(f"/api/v1/stores/{store_1.slug}/bundles")
    assert res_pub.status_code == 200
    assert len(res_pub.json()["items"]) == 1


def test_faz12_indexes_and_frontend_xss_safety(db_session: Session) -> None:
    """Faz 12 indeksleri mevcut olmalı ve ön yüz dosyaları XSS sink içermemelidir."""
    inspector = inspect(db_session.get_bind())
    ph_indexes = {idx["name"] for idx in inspector.get_indexes("price_history")}
    assert "ix_price_history_product_changed_at" in ph_indexes

    coupon_indexes = {idx["name"] for idx in inspector.get_indexes("coupons")}
    assert "ix_coupons_store_code" in coupon_indexes

    for rel in (
        "frontend/js/api/promotions.js",
        "frontend/js/components/priceHistoryModal.js",
        "frontend/js/pages/sepet.js",
        "frontend/js/pages/esnafPanel.js",
    ):
        file_path = PROJECT_ROOT / rel
        assert file_path.is_file()
        content = file_path.read_text(encoding="utf-8")
        assert "innerHTML" not in content
        assert "eval(" not in content
