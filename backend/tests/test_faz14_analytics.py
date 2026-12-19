"""Faz 14 — Esnaf Gelişmiş İş Zekâsı (BI) Analitiği, Stok Devir Hızı ve Güvenli CSV Raporlama testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.analytics import ProductViewEvent, QrScanEvent
from app.models.catalog import Category, Product
from app.models.commerce import Cart, CartItem, Order, OrderItem
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_analytics_fixture(db: Session) -> dict[str, object]:
    password_hash = hash_password("TestSifre!123")
    musteri = User(
        email="musteri_f14@pazarist.test",
        password_hash=password_hash,
        full_name="Ayşe Yılmaz",
        role="musteri",
        is_active=True,
    )
    esnaf_1 = User(
        email="esnaf1_f14@pazarist.test",
        password_hash=password_hash,
        full_name="Ahmet Demir",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f14@pazarist.test",
        password_hash=password_hash,
        full_name="Veli Kaya",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri, esnaf_1, esnaf_2])
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Ahmet Usta Bakırcılık",
        slug="ahmet-usta-bakircilik",
        city="İstanbul",
        district="Fatih",
        neighborhood="Balat",
        address="Vodina Cad. No: 12",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Veli Çini Atölyesi",
        slug="veli-cini-atolyesi",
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

    category = Category(name="El Sanatları", slug="el-sanatlari-f14", is_active=True)
    db.add(category)
    db.flush()

    p_vitrin = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="El Dövmesi Bakır Cezve",
        slug="el-dovmesi-bakir-cezve",
        price=Decimal("250.00"),
        stock_quantity=10,
        low_stock_threshold=3,
        visibility_status="vitrin",
        view_count=4,
    )
    p_arka_raf = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="Antika Bakır Sahan",
        slug="antika-bakir-sahan",
        price=Decimal("400.00"),
        stock_quantity=2,
        low_stock_threshold=3,
        visibility_status="arka_raf",
        shelf_note="+SUM(1,2) Arka raf özel",
        view_count=5,
    )
    p_low_conv = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="Dekoratif Bakır Tepsi",
        slug="dekoratif-bakir-tepsi",
        price=Decimal("900.00"),
        stock_quantity=15,
        low_stock_threshold=2,
        visibility_status="vitrin",
        view_count=8,
    )
    p_other_store = Product(
        store_id=store_2.id,
        category_id=category.id,
        name="İznik Çini Kase",
        slug="iznik-cini-kase",
        price=Decimal("320.00"),
        stock_quantity=6,
        low_stock_threshold=2,
        visibility_status="vitrin",
        view_count=2,
    )
    db.add_all([p_vitrin, p_arka_raf, p_low_conv, p_other_store])
    db.flush()

    now = utc_now()
    # Görüntülenme olayları
    for _ in range(4):
        db.add(
            ProductViewEvent(
                store_id=store_1.id,
                product_id=p_arka_raf.id,
                visibility_snapshot="arka_raf",
                source="web",
                created_at=now - timedelta(days=1),
            )
        )
    for _ in range(6):
        db.add(
            ProductViewEvent(
                store_id=store_1.id,
                product_id=p_low_conv.id,
                visibility_snapshot="vitrin",
                source="web",
                created_at=now - timedelta(days=2),
            )
        )

    # QR tarama olayları
    db.add_all(
        [
            QrScanEvent(store_id=store_1.id, scan_source="store_poster", created_at=now - timedelta(days=1)),
            QrScanEvent(store_id=store_1.id, product_id=p_arka_raf.id, scan_source="product_label", created_at=now),
        ]
    )

    # Aktif sepette arka raf ürünü (1 adet)
    cart = Cart(user_id=musteri.id)
    db.add(cart)
    db.flush()
    db.add(CartItem(cart_id=cart.id, product_id=p_arka_raf.id, quantity=1))

    # Sipariş 1: Tamamlandı, Gel-Al, vitrin + arka_raf
    order_1 = Order(
        order_number="PZR-F14-001",
        user_id=musteri.id,
        store_id=store_1.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("650.00"),
        status="tamamlandi",
        customer_note="=CMD|' /C calc'!A0",
        created_at=now - timedelta(days=1),
    )
    # Sipariş 2: Tamamlandı, Yerel teslimat, vitrin
    order_2 = Order(
        order_number="PZR-F14-002",
        user_id=musteri.id,
        store_id=store_1.id,
        delivery_method="yerel_teslimat",
        delivery_address="Balat Mah. No:5",
        total_amount=Decimal("500.00"),
        status="tamamlandi",
        customer_note="@SUM(A1:A2) lütfen zili çalın",
        created_at=now,
    )
    # Sipariş 3: İptal (ciro ve satışa dahil edilmemeli)
    order_3 = Order(
        order_number="PZR-F14-003",
        user_id=musteri.id,
        store_id=store_1.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("250.00"),
        status="iptal",
        created_at=now,
    )
    db.add_all([order_1, order_2, order_3])
    db.flush()

    db.add_all(
        [
            OrderItem(
                order_id=order_1.id,
                product_id=p_vitrin.id,
                product_name_snapshot=p_vitrin.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("250.00"),
                quantity=1,
                line_total=Decimal("250.00"),
            ),
            OrderItem(
                order_id=order_1.id,
                product_id=p_arka_raf.id,
                product_name_snapshot=p_arka_raf.name,
                visibility_snapshot="arka_raf",
                unit_price_snapshot=Decimal("400.00"),
                quantity=1,
                line_total=Decimal("400.00"),
            ),
            OrderItem(
                order_id=order_2.id,
                product_id=p_vitrin.id,
                product_name_snapshot=p_vitrin.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("250.00"),
                quantity=2,
                line_total=Decimal("500.00"),
            ),
            OrderItem(
                order_id=order_3.id,
                product_id=p_vitrin.id,
                product_name_snapshot=p_vitrin.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("250.00"),
                quantity=1,
                line_total=Decimal("250.00"),
            ),
        ]
    )
    db.commit()

    return {
        "musteri": musteri,
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "store_1": store_1,
        "store_2": store_2,
        "p_vitrin": p_vitrin,
        "p_arka_raf": p_arka_raf,
        "p_low_conv": p_low_conv,
    }


def test_analytics_overview_and_date_validation(client: TestClient, db_session: Session) -> None:
    fx = _seed_analytics_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    headers = _auth_header(esnaf_1)

    # Geçersiz tarih aralığı: start_date > end_date -> 422
    bad_range = client.get(
        "/api/v1/stores/me/analytics/overview?start_date=2026-12-20&end_date=2026-12-10",
        headers=headers,
    )
    assert bad_range.status_code == 422

    # Geçersiz tarih aralığı: > 365 gün -> 422
    too_long = client.get(
        "/api/v1/stores/me/analytics/overview?start_date=2025-01-01&end_date=2026-12-20",
        headers=headers,
    )
    assert too_long.status_code == 422

    # Geçerli aralık
    res = client.get("/api/v1/stores/me/analytics/overview", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    # 650.00 + 500.00 = 1150.00 (iptal edilen 250 hariç)
    assert Decimal(str(data["total_revenue"])) == Decimal("1150.00")
    assert data["order_count"] == 2
    assert data["completed_order_count"] == 2
    assert data["cancelled_order_count"] == 1
    assert Decimal(str(data["average_basket_amount"])) == Decimal("575.00")
    assert data["pickup_order_count"] == 1
    assert data["local_delivery_order_count"] == 1
    assert data["pickup_ratio_percent"] == 50.0
    assert data["local_delivery_ratio_percent"] == 50.0
    assert data["qr_scan_count"] == 2
    assert len(data["daily_trend"]) == 30


def test_back_shelf_impact_and_view_event_tracking(client: TestClient, db_session: Session) -> None:
    fx = _seed_analytics_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    p_arka_raf: Product = fx["p_arka_raf"]  # type: ignore[assignment]
    headers = _auth_header(esnaf_1)

    # Ürün detay isteği arka_raf görüntülenme olayı da kaydetmeli (4 -> 5)
    detail_res = client.get(f"/api/v1/products/{p_arka_raf.id}")
    assert detail_res.status_code == 200

    res = client.get("/api/v1/stores/me/analytics/back-shelf-impact", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    assert data["back_shelf_product_count"] == 1
    assert data["total_views"] == 5
    # 1 aktif sepet + 1 sipariş = 2
    assert data["cart_add_count"] == 2
    assert data["units_sold"] == 1
    assert data["order_count"] == 1
    assert Decimal(str(data["back_shelf_revenue"])) == Decimal("400.00")
    assert Decimal(str(data["total_store_revenue"])) == Decimal("1150.00")
    assert data["conversion_rate_percent"] == 20.0


def test_product_insights_pagination_and_filters(client: TestClient, db_session: Session) -> None:
    fx = _seed_analytics_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    headers = _auth_header(esnaf_1)

    res_all = client.get(
        "/api/v1/stores/me/analytics/product-insights?page=1&limit=2",
        headers=headers,
    )
    assert res_all.status_code == 200
    body_all = res_all.json()
    assert len(body_all["items"]) == 2
    assert body_all["pagination"]["total_items"] == 3
    assert body_all["pagination"]["total_pages"] == 2

    res_low_conv = client.get(
        "/api/v1/stores/me/analytics/product-insights?insight_type=low_conversion",
        headers=headers,
    )
    assert res_low_conv.status_code == 200
    low_conv_items = res_low_conv.json()["items"]
    assert len(low_conv_items) == 1
    assert low_conv_items[0]["name"] == "Dekoratif Bakır Tepsi"
    assert "fiyat_gozden_gecir" in low_conv_items[0]["insight_tags"]

    res_stock = client.get(
        "/api/v1/stores/me/analytics/product-insights?insight_type=low_stock_runway",
        headers=headers,
    )
    assert res_stock.status_code == 200
    stock_items = res_stock.json()["items"]
    assert any(item["name"] == "Antika Bakır Sahan" for item in stock_items)


def test_csv_reports_utf8_bom_formula_injection_and_rbac(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_analytics_fixture(db_session)
    musteri: User = fx["musteri"]  # type: ignore[assignment]
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = fx["esnaf_2"]  # type: ignore[assignment]

    # Müşteri rolü erişemez (403)
    assert client.get("/api/v1/stores/me/analytics/overview", headers=_auth_header(musteri)).status_code == 403
    assert client.get("/api/v1/stores/me/reports/orders.csv", headers=_auth_header(musteri)).status_code == 403
    assert client.get("/api/v1/stores/me/reports/inventory.csv", headers=_auth_header(musteri)).status_code == 403

    # Sipariş CSV: UTF-8 BOM + Formula Injection koruması
    orders_csv_res = client.get(
        "/api/v1/stores/me/reports/orders.csv",
        headers=_auth_header(esnaf_1),
    )
    assert orders_csv_res.status_code == 200
    assert orders_csv_res.text.startswith("\ufeff")
    assert "'=CMD|' /C calc'!A0" in orders_csv_res.text
    assert "'@SUM(A1:A2) lütfen zili çalın" in orders_csv_res.text
    assert "PZR-F14-001" in orders_csv_res.text

    # Envanter CSV: UTF-8 BOM + Formula Injection koruması
    inv_csv_res = client.get(
        "/api/v1/stores/me/reports/inventory.csv",
        headers=_auth_header(esnaf_1),
    )
    assert inv_csv_res.status_code == 200
    assert inv_csv_res.text.startswith("\ufeff")
    assert "'+SUM(1,2) Arka raf özel" in inv_csv_res.text

    # Başka esnafın verisine sızıntı olmamalı (esnaf_2 yalnızca kendi ürününü görür)
    esnaf2_inv = client.get(
        "/api/v1/stores/me/reports/inventory.csv",
        headers=_auth_header(esnaf_2),
    )
    assert esnaf2_inv.status_code == 200
    assert "İznik Çini Kase" in esnaf2_inv.text
    assert "Antika Bakır Sahan" not in esnaf2_inv.text

    esnaf2_orders = client.get(
        "/api/v1/stores/me/reports/orders.csv",
        headers=_auth_header(esnaf_2),
    )
    assert esnaf2_orders.status_code == 200
    assert "PZR-F14-001" not in esnaf2_orders.text
