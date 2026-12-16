"""Faz 7 — Sepet Yönetimi, Atomik Sipariş Oluşturma, Gel-Al / Yerel Teslimat ve Yaşam Döngüsü testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.commerce import Order
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_commerce_fixture(db: Session) -> dict[str, object]:
    """İki müşteri, iki esnaf, iki doğrulanmış mağaza, bir pasif mağaza ve ürünler oluşturur."""
    password_hash = hash_password("TestSifre!123")
    musteri_1 = User(
        email="musteri1_f7@pazarist.test",
        password_hash=password_hash,
        full_name="Zeynep Demir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f7@pazarist.test",
        password_hash=password_hash,
        full_name="Ali Yıldız",
        role="musteri",
        is_active=True,
    )
    esnaf_1 = User(
        email="esnaf1_f7@pazarist.test",
        password_hash=password_hash,
        full_name="Mehmet Usta",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f7@pazarist.test",
        password_hash=password_hash,
        full_name="Fatma Hanım",
        role="esnaf",
        is_active=True,
    )
    esnaf_pasif = User(
        email="esnaf_pasif_f7@pazarist.test",
        password_hash=password_hash,
        full_name="Pasif Esnaf",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri_1, musteri_2, esnaf_1, esnaf_2, esnaf_pasif])
    db.flush()

    category = Category(name="El Sanatları", slug="el-sanatlari-f7", is_active=True)
    db.add(category)
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Kadıköy Seramik Atölyesi",
        slug="kadikoy-seramik-atolyesi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 15",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Beşiktaş Doğal Sabun",
        slug="besiktas-dogal-sabun",
        city="İstanbul",
        district="Beşiktaş",
        neighborhood="Sinanpaşa",
        address="Çarşı Sok. No: 8",
        offers_pickup=True,
        offers_local_delivery=False,
        verification_status="onaylandi",
        is_published=True,
    )
    store_passive = Store(
        owner_id=esnaf_pasif.id,
        name="Kapalı Mağaza",
        slug="kapali-magaza-f7",
        city="İstanbul",
        district="Üsküdar",
        neighborhood="Kuzguncuk",
        address="İcadiye Cad. No: 3",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=False,
    )
    db.add_all([store_1, store_2, store_passive])
    db.flush()

    prod_vitrin = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="El Yapımı Seramik Kupa",
        slug="el-yapimi-seramik-kupa",
        price=Decimal("250.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    prod_arka_raf = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="Özel Sipariş Çini Tabak",
        slug="ozel-siparis-cini-tabak",
        price=Decimal("400.00"),
        stock_quantity=4,
        visibility_status="arka_raf",
    )
    prod_taslak = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="Taslak Vazo",
        slug="taslak-vazo",
        price=Decimal("300.00"),
        stock_quantity=5,
        visibility_status="taslak",
    )
    prod_store2 = Product(
        store_id=store_2.id,
        category_id=category.id,
        name="Zeytinyağlı Defne Sabunu",
        slug="zeytinyagli-defne-sabunu",
        price=Decimal("120.00"),
        stock_quantity=8,
        visibility_status="vitrin",
    )
    prod_passive_store = Product(
        store_id=store_passive.id,
        category_id=category.id,
        name="Kapalı Mağaza Ürünü",
        slug="kapali-magaza-urunu",
        price=Decimal("90.00"),
        stock_quantity=5,
        visibility_status="vitrin",
    )
    db.add_all([prod_vitrin, prod_arka_raf, prod_taslak, prod_store2, prod_passive_store])
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "store_1": store_1,
        "store_2": store_2,
        "prod_vitrin": prod_vitrin,
        "prod_arka_raf": prod_arka_raf,
        "prod_taslak": prod_taslak,
        "prod_store2": prod_store2,
        "prod_passive_store": prod_passive_store,
    }


def test_cart_crud_validation_and_cooling_off_notice(
    client: TestClient, db_session: Session
) -> None:
    """Sepet ekleme, güncelleme, silme, stok/yayın kontrolleri ve 72 saat bekleme uyarısı."""
    fx = _seed_commerce_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    prod_vitrin: Product = fx["prod_vitrin"]  # type: ignore[assignment]
    prod_taslak: Product = fx["prod_taslak"]  # type: ignore[assignment]
    prod_passive_store: Product = fx["prod_passive_store"]  # type: ignore[assignment]
    prod_store2: Product = fx["prod_store2"]  # type: ignore[assignment]

    # 72 Saat Bekleme Listesi'ne süresi dolmamış ürün ekle
    db_session.add(
        WaitlistItem(
            user_id=musteri_1.id,
            product_id=prod_vitrin.id,
            initial_price=prod_vitrin.price,
            status="beklemede",
            unlock_at=utc_now() + timedelta(hours=48),
        )
    )
    db_session.commit()

    # Boş sepet kontrolü
    empty_res = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    assert empty_res.status_code == 200
    assert empty_res.json()["data"]["total_items"] == 0

    # Taslak ürün eklenemez
    draft_res = client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_taslak.id, "quantity": 1},
        headers=_auth_header(musteri_1),
    )
    assert draft_res.status_code == 422
    assert "yayında olmadığı" in draft_res.json()["message"]

    # Pasif mağaza ürünü eklenemez
    passive_res = client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_passive_store.id, "quantity": 1},
        headers=_auth_header(musteri_1),
    )
    assert passive_res.status_code == 422
    assert "aktif olmadığı" in passive_res.json()["message"]

    # Stok aşan miktar eklenemez
    over_stock_res = client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_vitrin.id, "quantity": 11},
        headers=_auth_header(musteri_1),
    )
    assert over_stock_res.status_code == 409
    assert "stok" in over_stock_res.json()["message"].lower()

    # Bekleme listesindeki ürünü sepete ekle -> cooling_off_notice bayrağı gelmeli
    add_res = client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_vitrin.id, "quantity": 2},
        headers=_auth_header(musteri_1),
    )
    assert add_res.status_code == 201
    cart_data = add_res.json()["data"]
    assert cart_data["total_items"] == 2
    assert Decimal(cart_data["grand_total"]) == Decimal("500.00")
    assert cart_data["has_cooling_off_notice"] is True
    assert cart_data["cooling_off_notice"]["product_id"] == prod_vitrin.id

    # İkinci mağazadan ürün ekle -> mağaza bazlı gruplama doğrulanır
    add_res_2 = client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_store2.id, "quantity": 1},
        headers=_auth_header(musteri_1),
    )
    assert add_res_2.status_code == 201
    assert add_res_2.json()["data"]["store_count"] == 2
    assert len(add_res_2.json()["data"]["stores"]) == 2

    item_id = add_res_2.json()["data"]["stores"][0]["items"][0]["id"]

    # Çapraz kullanıcı (IDOR) güncelleme ve silme 403 dönmeli
    idor_patch = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers=_auth_header(musteri_2),
    )
    assert idor_patch.status_code == 403

    idor_del = client.delete(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(musteri_2),
    )
    assert idor_del.status_code == 403

    # Kendi sepet kalemini güncelle ve sil
    patch_res = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers=_auth_header(musteri_1),
    )
    assert patch_res.status_code == 200

    del_res = client.delete(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(musteri_1),
    )
    assert del_res.status_code == 200


def test_atomic_checkout_insufficient_stock_rollback(
    client: TestClient, db_session: Session
) -> None:
    """Sepetteki kalemlerden birinin stoku yetersizse tüm işlem rollback edilir."""
    fx = _seed_commerce_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    prod_vitrin: Product = fx["prod_vitrin"]  # type: ignore[assignment]
    prod_arka_raf: Product = fx["prod_arka_raf"]  # type: ignore[assignment]

    client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_vitrin.id, "quantity": 2},
        headers=_auth_header(musteri_1),
    )
    client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_arka_raf.id, "quantity": 3},
        headers=_auth_header(musteri_1),
    )

    # Başka bir satış nedeniyle arka raf ürününün stoku 1'e düşmüş olsun
    prod_arka_raf.stock_quantity = 1
    db_session.commit()

    order_res = client.post(
        "/api/v1/orders",
        json={
            "delivery_method": "magazadan_teslim",
            "pickup_time_slot": "14:00 - 16:00",
        },
        headers=_auth_header(musteri_1),
    )
    assert order_res.status_code == 409
    assert "stok yetersiz" in order_res.json()["message"].lower()

    # Rollback doğrulaması: ilk ürünün stoku da azalmamış olmalı, sipariş oluşmamış olmalı
    db_session.expire_all()
    refreshed_vitrin = db_session.get(Product, prod_vitrin.id)
    assert refreshed_vitrin is not None
    assert refreshed_vitrin.stock_quantity == 10
    assert db_session.query(Order).count() == 0

    # Sepet temizlenmemiş olmalı
    cart_res = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    assert cart_res.json()["data"]["total_items"] == 5


def test_pickup_order_waitlist_update_and_customer_cancel_stock_restore(
    client: TestClient, db_session: Session
) -> None:
    """Gel-Al siparişi, pickup_code üretimi, waitlist 'satin_alindi' güncellemesi ve iptalde stok iadesi."""
    fx = _seed_commerce_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    prod_vitrin: Product = fx["prod_vitrin"]  # type: ignore[assignment]

    waitlist = WaitlistItem(
        user_id=musteri_1.id,
        product_id=prod_vitrin.id,
        initial_price=prod_vitrin.price,
        status="beklemede",
        unlock_at=utc_now() + timedelta(hours=24),
    )
    db_session.add(waitlist)
    db_session.commit()

    client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_vitrin.id, "quantity": 3},
        headers=_auth_header(musteri_1),
    )

    # Ekstra bilinmeyen alan ('unit_price') reddedilmeli (extra='forbid' - fiyat manipülasyonu engeli)
    forbid_res = client.post(
        "/api/v1/orders",
        json={
            "delivery_method": "magazadan_teslim",
            "unit_price": 1.0,
        },
        headers=_auth_header(musteri_1),
    )
    assert forbid_res.status_code == 422

    # Geçerli Gel-Al siparişi
    order_res = client.post(
        "/api/v1/orders",
        json={
            "delivery_method": "magazadan_teslim",
            "pickup_time_slot": "15:00 - 17:00",
            "customer_note": "Hediye paketi rica ederim.",
        },
        headers=_auth_header(musteri_1),
    )
    assert order_res.status_code == 201
    order_data = order_res.json()["data"]
    assert order_data["pickup_code"].startswith("PZR-")
    assert order_data["pickup_card"]["pickup_code"] == order_data["pickup_code"]
    assert Decimal(order_data["total_amount"]) == Decimal("750.00")
    assert order_data["status"] == "beklemede"
    assert order_data["timeline"][0]["is_current"] is True

    # Stok düşümü ve sepet temizliği
    db_session.expire_all()
    assert db_session.get(Product, prod_vitrin.id).stock_quantity == 7  # type: ignore[union-attr]
    assert db_session.get(WaitlistItem, waitlist.id).status == "satin_alindi"  # type: ignore[union-attr]

    cart_after = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    assert cart_after.json()["data"]["total_items"] == 0

    order_id = order_data["id"]

    # Çapraz müşteri detaya ve iptale erişemez (403)
    assert client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(musteri_2)).status_code == 403
    assert client.patch(f"/api/v1/orders/{order_id}/cancel", headers=_auth_header(musteri_2)).status_code == 403

    # Müşteri kendi 'beklemede' siparişini iptal eder -> stok 10'a geri döner
    cancel_res = client.patch(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(musteri_1),
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["data"]["status"] == "iptal"

    db_session.expire_all()
    assert db_session.get(Product, prod_vitrin.id).stock_quantity == 10  # type: ignore[union-attr]


def test_merchant_lifecycle_local_delivery_and_analytics(
    client: TestClient, db_session: Session
) -> None:
    """Yerel teslimat adresi zorunluluğu, esnaf durum geçiş matrisi, IDOR ve mağaza analitiği."""
    fx = _seed_commerce_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = fx["esnaf_2"]  # type: ignore[assignment]
    prod_vitrin: Product = fx["prod_vitrin"]  # type: ignore[assignment]
    prod_arka_raf: Product = fx["prod_arka_raf"]  # type: ignore[assignment]

    client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_vitrin.id, "quantity": 1},
        headers=_auth_header(musteri_1),
    )
    client.post(
        "/api/v1/cart/items",
        json={"product_id": prod_arka_raf.id, "quantity": 1},
        headers=_auth_header(musteri_1),
    )

    # Adres olmadan yerel teslimat reddedilmeli
    missing_addr = client.post(
        "/api/v1/orders",
        json={"delivery_method": "yerel_teslimat"},
        headers=_auth_header(musteri_1),
    )
    assert missing_addr.status_code == 422

    # Geçerli yerel teslimat siparişi
    order_res = client.post(
        "/api/v1/orders",
        json={
            "delivery_method": "yerel_teslimat",
            "delivery_address": "Caferağa Mah. Bahariye Cad. No: 45 D: 3 Kadıköy/İstanbul",
        },
        headers=_auth_header(musteri_1),
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["data"]["id"]
    assert order_res.json()["data"]["pickup_code"] is None

    # Başka esnaf bu siparişi yönetemez (403)
    cross_merchant = client.patch(
        f"/api/v1/stores/me/orders/{order_id}/status",
        json={"status": "onaylandi"},
        headers=_auth_header(esnaf_2),
    )
    assert cross_merchant.status_code == 403

    # Geçersiz durum atlaması reddedilmeli (beklemede -> tamamlandi)
    invalid_jump = client.patch(
        f"/api/v1/stores/me/orders/{order_id}/status",
        json={"status": "tamamlandi"},
        headers=_auth_header(esnaf_1),
    )
    assert invalid_jump.status_code == 409

    # Geçerli yaşam döngüsü: beklemede -> onaylandi -> hazirlaniyor -> teslime_hazir -> tamamlandi
    for next_status in ("onaylandi", "hazirlaniyor", "teslime_hazir", "tamamlandi"):
        step_res = client.patch(
            f"/api/v1/stores/me/orders/{order_id}/status",
            json={"status": next_status},
            headers=_auth_header(esnaf_1),
        )
        assert step_res.status_code == 200
        assert step_res.json()["data"]["status"] == next_status

    # Onaylanan/tamamlanan siparişi müşteri iptal edemez (409)
    late_cancel = client.patch(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(musteri_1),
    )
    assert late_cancel.status_code == 409

    # Esnaf sipariş listesi (sayfalı ve durum filtreli)
    merchant_orders = client.get(
        "/api/v1/stores/me/orders?status=tamamlandi&page=1&limit=10",
        headers=_auth_header(esnaf_1),
    )
    assert merchant_orders.status_code == 200
    assert len(merchant_orders.json()["items"]) == 1

    # Müşteri sipariş listesi (sayfalı)
    customer_orders = client.get(
        "/api/v1/orders/me?page=1&limit=10",
        headers=_auth_header(musteri_1),
    )
    assert customer_orders.status_code == 200
    assert len(customer_orders.json()["items"]) == 1

    # Mağaza analitiği gerçek sipariş özetiyle zenginleşmiş olmalı
    analytics_res = client.get(
        "/api/v1/stores/me/analytics",
        headers=_auth_header(esnaf_1),
    )
    assert analytics_res.status_code == 200
    analytics = analytics_res.json()["data"]
    assert analytics["total_orders"] == 1
    assert analytics["completed_orders"] == 1
    assert analytics["local_delivery_order_count"] == 1
    assert analytics["pickup_order_count"] == 0
    assert Decimal(analytics["completed_revenue"]) == Decimal("650.00")
    assert analytics["back_shelf_order_item_count"] == 1
    assert analytics["back_shelf_order_share_percent"] == 50.0
    assert Decimal(analytics["back_shelf_completed_revenue"]) == Decimal("400.00")


def test_orders_table_composite_indexes_present(db_session: Session) -> None:
    """orders(user_id, status, created_at) ve orders(store_id, status, created_at) indeksleri aktif."""
    inspector = inspect(db_session.bind)
    index_cols = {tuple(idx["column_names"]) for idx in inspector.get_indexes("orders")}
    assert ("user_id", "status", "created_at") in index_cols
    assert ("store_id", "status", "created_at") in index_cols
