"""Faz 13 — Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Dürtüsel Alışveriş Tasarruf Raporu testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.services.budget_service import current_year_month


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_budget_fixture(db: Session) -> dict[str, object]:
    pw_hash = hash_password("TestSifre!123")
    musteri_1 = User(
        email="musteri1_f13@pazarist.test",
        password_hash=pw_hash,
        full_name="Ayşe Yılmaz",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f13@pazarist.test",
        password_hash=pw_hash,
        full_name="Can Kaya",
        role="musteri",
        is_active=True,
    )
    esnaf = User(
        email="esnaf_f13@pazarist.test",
        password_hash=pw_hash,
        full_name="Hasan Usta",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri_1, musteri_2, esnaf])
    db.flush()

    cat_gida = Category(name="Yerel Gıda", slug="yerel-gida-f13", is_active=True)
    cat_el = Category(name="El Sanatları", slug="el-sanatlari-f13", is_active=True)
    db.add_all([cat_gida, cat_el])
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Moda Doğal Pazar",
        slug="moda-dogal-pazar-f13",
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

    prod_gida = Product(
        store_id=store.id,
        category_id=cat_gida.id,
        name="Zeytinyağı 1L",
        slug="zeytinyagi-1l-f13",
        description="Soğuk sıkım naturel sızma zeytinyağı",
        price=Decimal("450.00"),
        stock_quantity=20,
        visibility_status="vitrin",
        is_deleted=False,
    )
    prod_el = Product(
        store_id=store.id,
        category_id=cat_el.id,
        name="El Yapımı Seramik Vazo",
        slug="el-yapimi-seramik-vazo-f13",
        description="Doğal kil el yapımı vazo",
        price=Decimal("700.00"),
        stock_quantity=10,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db.add_all([prod_gida, prod_el])
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf": esnaf,
        "store": store,
        "prod_gida": prod_gida,
        "prod_el": prod_el,
    }


def test_budget_table_and_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    tables = inspector.get_table_names()
    assert "user_budgets" in tables

    uniques = [u["name"] for u in inspector.get_unique_constraints("user_budgets")]
    assert "uq_user_budgets_user_month" in uniques

    indexes = [ix["name"] for ix in inspector.get_indexes("user_budgets")]
    assert "ix_user_budgets_user_month" in indexes


def test_budget_upsert_validation_and_rbac(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_budget_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    esnaf: User = data["esnaf"]  # type: ignore[assignment]

    # Anonim ve esnaf erişemez
    assert client.get("/api/v1/budget/me/status").status_code == 401
    assert (
        client.put(
            "/api/v1/budget/me",
            headers=_auth_header(esnaf),
            json={"monthly_limit": 2000, "warning_threshold_pct": 80},
        ).status_code
        == 403
    )

    # Negatif limit ve hatalı ay formatı reddedilir
    bad_limit = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": -100, "warning_threshold_pct": 80},
    )
    assert bad_limit.status_code == 422

    bad_month = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"year_month": "2026-13", "monthly_limit": 1000},
    )
    assert bad_month.status_code == 422

    bad_threshold = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 1000, "warning_threshold_pct": 40},
    )
    assert bad_threshold.status_code == 422

    # Geçerli bütçe oluşturma ve güncelleme (idempotent upsert)
    res_create = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 1500.00, "warning_threshold_pct": 80},
    )
    assert res_create.status_code == 200
    body = res_create.json()["data"]
    assert Decimal(str(body["monthly_limit"])) == Decimal("1500.00")
    assert body["warning_threshold_pct"] == 80
    assert body["year_month"] == current_year_month()

    res_update = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 2000.00, "warning_threshold_pct": 75},
    )
    assert res_update.status_code == 200
    assert Decimal(str(res_update.json()["data"]["monthly_limit"])) == Decimal("2000.00")
    assert res_update.json()["data"]["warning_threshold_pct"] == 75


def test_budget_status_threshold_category_breakdown_and_isolation(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_budget_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = data["musteri_2"]  # type: ignore[assignment]
    store: Store = data["store"]  # type: ignore[assignment]
    prod_gida: Product = data["prod_gida"]  # type: ignore[assignment]
    prod_el: Product = data["prod_el"]  # type: ignore[assignment]

    # Bütçe yokken unset döner
    unset_res = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_1))
    assert unset_res.status_code == 200
    assert unset_res.json()["data"]["has_budget"] is False
    assert unset_res.json()["data"]["status_token"] == "unset"

    # Müşteri 1 için 1000 TL bütçe, %80 eşik
    client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 1000, "warning_threshold_pct": 80},
    )

    # 1 aktif sipariş (450 + 400 = 850 TL) ve 1 iptal sipariş (dahil edilmemeli)
    order_ok = Order(
        order_number="ORD-F13-001",
        user_id=musteri_1.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("850.00"),
        status="tamamlandi",
    )
    order_cancel = Order(
        order_number="ORD-F13-002",
        user_id=musteri_1.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("500.00"),
        status="iptal",
    )
    db_session.add_all([order_ok, order_cancel])
    db_session.flush()

    db_session.add_all(
        [
            OrderItem(
                order_id=order_ok.id,
                product_id=prod_gida.id,
                product_name_snapshot=prod_gida.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("450.00"),
                quantity=1,
                line_total=Decimal("450.00"),
            ),
            OrderItem(
                order_id=order_ok.id,
                product_id=prod_el.id,
                product_name_snapshot=prod_el.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("400.00"),
                quantity=1,
                line_total=Decimal("400.00"),
            ),
        ]
    )
    db_session.commit()

    status_res = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_1))
    assert status_res.status_code == 200
    st = status_res.json()["data"]
    assert st["has_budget"] is True
    assert Decimal(str(st["total_spent"])) == Decimal("850.00")
    assert Decimal(str(st["remaining_budget"])) == Decimal("150.00")
    assert st["usage_pct"] == 85.0
    assert st["is_warning_reached"] is True
    assert st["is_over_budget"] is False
    assert st["status_token"] == "warning"
    assert len(st["category_breakdown"]) == 2
    assert st["category_breakdown"][0]["category_name"] == "Yerel Gıda"

    # Müşteri 2 izole: harcaması 0 ve bütçesi unset
    m2_res = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_2))
    assert m2_res.status_code == 200
    assert m2_res.json()["data"]["has_budget"] is False
    assert Decimal(str(m2_res.json()["data"]["total_spent"])) == Decimal("0.00")


def test_cart_and_smart_filter_budget_integration(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_budget_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    prod_el: Product = data["prod_el"]  # type: ignore[assignment]

    # Müşteri 1'e 500 TL bütçe tanımla
    client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 500, "warning_threshold_pct": 80},
    )

    # 700 TL'lik ürünü sepete ekle -> bütçeyi 200 TL aşmalı
    add_res = client.post(
        "/api/v1/cart/items",
        headers=_auth_header(musteri_1),
        json={"product_id": prod_el.id, "quantity": 1},
    )
    assert add_res.status_code == 201

    cart_res = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    assert cart_res.status_code == 200
    cart_data = cart_res.json()["data"]
    assert cart_data["budget_warning"] is not None
    bw = cart_data["budget_warning"]
    assert bw["exceeds_budget"] is True
    assert Decimal(str(bw["exceeded_amount"])) == Decimal("200.00")
    assert "72 Saat Bekleme Listesi" in bw["message"]

    # Akıllı Ürün Süzgeci değerlendirmesinde budget_context görünmeli
    sf_res = client.post(
        "/api/v1/smart-filter/evaluate",
        headers=_auth_header(musteri_1),
        json={
            "product_id": prod_el.id,
            "need_level": 3,
            "budget_fit": 2,
            "usage_frequency": 3,
            "already_own_similar": False,
            "planned_purchase": False,
        },
    )
    assert sf_res.status_code == 201
    sf_data = sf_res.json()["data"]
    assert sf_data["budget_context"] is not None
    assert sf_data["budget_context"]["has_budget"] is True
    assert sf_data["budget_context"]["fits_remaining_budget"] is False
    assert sf_data["budget_context"]["remaining_ratio_pct"] == 100.0


def test_savings_report_6_months(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_budget_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    store: Store = data["store"]  # type: ignore[assignment]
    prod_gida: Product = data["prod_gida"]  # type: ignore[assignment]
    prod_el: Product = data["prod_el"]  # type: ignore[assignment]

    now = utc_now()
    # Bu ay 450 TL sipariş
    db_session.add(
        Order(
            order_number="ORD-F13-SAV-1",
            user_id=musteri_1.id,
            store_id=store.id,
            delivery_method="magazadan_teslim",
            total_amount=Decimal("450.00"),
            status="tamamlandi",
            created_at=now,
        )
    )
    # 72 saat bekleme listesinde 1 vazgeçilen (700 TL) ve 1 hala bekleyen (450 TL - sayılmamalı)
    db_session.add_all(
        [
            WaitlistItem(
                user_id=musteri_1.id,
                product_id=prod_el.id,
                initial_price=Decimal("700.00"),
                status="vazgecildi",
                unlock_at=now + timedelta(hours=10),
                decided_at=now,
                created_at=now - timedelta(days=2),
            ),
            WaitlistItem(
                user_id=musteri_1.id,
                product_id=prod_gida.id,
                initial_price=Decimal("450.00"),
                status="beklemede",
                unlock_at=now + timedelta(hours=40),
                created_at=now,
            ),
        ]
    )
    db_session.commit()

    rep_res = client.get(
        "/api/v1/budget/me/savings-report?months=6",
        headers=_auth_header(musteri_1),
    )
    assert rep_res.status_code == 200
    rep = rep_res.json()["data"]
    assert rep["months"] == 6
    assert len(rep["monthly_series"]) == 6
    assert Decimal(str(rep["total_spent"])) == Decimal("450.00")
    assert Decimal(str(rep["total_prevented_savings"])) == Decimal("700.00")
    assert rep["total_abandoned_count"] == 1
    assert rep["savings_ratio_pct"] > 0
