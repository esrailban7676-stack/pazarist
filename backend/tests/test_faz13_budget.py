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


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_budget_fixture(db: Session) -> dict[str, object]:
    password_hash = hash_password("TestSifre!123")
    musteri_1 = User(
        email="musteri1_f13@pazarist.test",
        password_hash=password_hash,
        full_name="Zeynep Demir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f13@pazarist.test",
        password_hash=password_hash,
        full_name="Mehmet Ak",
        role="musteri",
        is_active=True,
    )
    esnaf = User(
        email="esnaf_f13@pazarist.test",
        password_hash=password_hash,
        full_name="Ahmet Usta",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri_1, musteri_2, esnaf])
    db.flush()

    cat_gida = Category(name="Yerel Gıda", slug="yerel-gida-f13", is_active=True)
    cat_zanaat = Category(name="El Sanatları", slug="el-sanatlari-f13", is_active=True)
    db.add_all([cat_gida, cat_zanaat])
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Kadıköy Kooperatif Dükkanı",
        slug="kadikoy-kooperatif-f13",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Bahariye Cad. No: 12",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    db.add(store)
    db.flush()

    p_zeytinyagi = Product(
        store_id=store.id,
        category_id=cat_gida.id,
        name="Soğuk Sıkım Zeytinyağı 1L",
        slug="soguk-sikim-zeytinyagi-f13",
        description="Ayvalık erken hasat.",
        price=Decimal("400.00"),
        stock_quantity=20,
        visibility_status="vitrin",
        is_deleted=False,
    )
    p_seramik = Product(
        store_id=store.id,
        category_id=cat_zanaat.id,
        name="El Yapımı Seramik Sürahi",
        slug="el-yapimi-seramik-surahi-f13",
        description="Özel fırınlanmış.",
        price=Decimal("450.00"),
        stock_quantity=10,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db.add_all([p_zeytinyagi, p_seramik])
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf": esnaf,
        "cat_gida": cat_gida,
        "cat_zanaat": cat_zanaat,
        "store": store,
        "p_zeytinyagi": p_zeytinyagi,
        "p_seramik": p_seramik,
    }


def test_budget_upsert_validation_and_role_security(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_budget_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = fx["musteri_2"]  # type: ignore[assignment]
    esnaf: User = fx["esnaf"]  # type: ignore[assignment]

    # Rol koruması: esnaf bütçe uç noktasına erişemez
    r_forbidden = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(esnaf),
        json={"monthly_limit": 2000, "warning_threshold_pct": 80},
    )
    assert r_forbidden.status_code == 403

    # Geçersiz limit, eşik, ay formatı ve ekstra alan reddi
    for bad_payload in [
        {"monthly_limit": 0, "warning_threshold_pct": 80},
        {"monthly_limit": -100, "warning_threshold_pct": 80},
        {"monthly_limit": 1500, "warning_threshold_pct": 40},
        {"monthly_limit": 1500, "warning_threshold_pct": 105},
        {"monthly_limit": 1500, "year_month": "2026/12"},
        {"monthly_limit": 1500, "extra_field": "hack"},
    ]:
        r_bad = client.put(
            "/api/v1/budget/me",
            headers=_auth_header(musteri_1),
            json=bad_payload,
        )
        assert r_bad.status_code == 422

    # Oluşturma ve idempotent güncelleme
    current_ym = utc_now().strftime("%Y-%m")
    r_create = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={
            "year_month": current_ym,
            "monthly_limit": 1200,
            "warning_threshold_pct": 75,
        },
    )
    assert r_create.status_code == 200
    body = r_create.json()
    assert body["success"] is True
    assert body["data"]["has_budget"] is True
    assert Decimal(str(body["data"]["monthly_limit"])) == Decimal("1200.00")
    assert body["data"]["warning_threshold_pct"] == 75

    r_update = client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={
            "year_month": current_ym,
            "monthly_limit": 1500,
            "warning_threshold_pct": 80,
        },
    )
    assert r_update.status_code == 200
    assert Decimal(str(r_update.json()["data"]["monthly_limit"])) == Decimal("1500.00")

    # Kullanıcı izolasyonu: musteri_2 kendi bütçesini görmemeli (henüz tanımlı değil)
    r_other = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_2))
    assert r_other.status_code == 200
    assert r_other.json()["data"]["has_budget"] is False


def test_budget_status_thresholds_and_category_breakdown(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_budget_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    p_zeytinyagi: Product = fx["p_zeytinyagi"]  # type: ignore[assignment]
    p_seramik: Product = fx["p_seramik"]  # type: ignore[assignment]

    now = utc_now()
    # Geçerli ayda 1 onaylı (400 TL), 1 tamamlandı (450 TL) ve 1 iptal (999 TL - hariç tutulmalı)
    o1 = Order(
        order_number="PZ-F13-001",
        user_id=musteri_1.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("400.00"),
        status="onaylandi",
        created_at=now,
    )
    o2 = Order(
        order_number="PZ-F13-002",
        user_id=musteri_1.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("450.00"),
        status="tamamlandi",
        created_at=now,
    )
    o_iptal = Order(
        order_number="PZ-F13-003",
        user_id=musteri_1.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("999.00"),
        status="iptal",
        created_at=now,
    )
    db_session.add_all([o1, o2, o_iptal])
    db_session.flush()

    db_session.add_all(
        [
            OrderItem(
                order_id=o1.id,
                product_id=p_zeytinyagi.id,
                product_name_snapshot=p_zeytinyagi.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("400.00"),
                quantity=1,
                line_total=Decimal("400.00"),
            ),
            OrderItem(
                order_id=o2.id,
                product_id=p_seramik.id,
                product_name_snapshot=p_seramik.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("450.00"),
                quantity=1,
                line_total=Decimal("450.00"),
            ),
            OrderItem(
                order_id=o_iptal.id,
                product_id=p_seramik.id,
                product_name_snapshot=p_seramik.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("999.00"),
                quantity=1,
                line_total=Decimal("999.00"),
            ),
        ]
    )
    db_session.commit()

    # Limit = 1000 TL, eşik = %80 -> 850 TL harcama = %85 -> warning
    client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 1000, "warning_threshold_pct": 80},
    )
    r_warn = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_1))
    assert r_warn.status_code == 200
    d_warn = r_warn.json()["data"]
    assert Decimal(str(d_warn["total_spent"])) == Decimal("850.00")
    assert Decimal(str(d_warn["remaining_budget"])) == Decimal("150.00")
    assert d_warn["usage_pct"] == 85.0
    assert d_warn["is_warning"] is True
    assert d_warn["is_exceeded"] is False
    assert d_warn["status_level"] == "warning"
    assert len(d_warn["category_breakdown"]) == 2
    assert d_warn["category_breakdown"][0]["category_name"] == "El Sanatları"

    # Limit = 800 TL -> 850 TL harcama -> danger
    client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 800, "warning_threshold_pct": 80},
    )
    r_danger = client.get("/api/v1/budget/me/status", headers=_auth_header(musteri_1))
    assert r_danger.status_code == 200
    d_danger = r_danger.json()["data"]
    assert d_danger["is_exceeded"] is True
    assert d_danger["status_level"] == "danger"
    assert Decimal(str(d_danger["remaining_budget"])) == Decimal("-50.00")


def test_cart_budget_warning_and_smart_filter_context(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_budget_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    p_zeytinyagi: Product = fx["p_zeytinyagi"]  # type: ignore[assignment]
    p_seramik: Product = fx["p_seramik"]  # type: ignore[assignment]

    # Bu ay 700 TL harcanmış, limit 1000 TL -> kalan bütçe 300 TL
    db_session.add(
        Order(
            order_number="PZ-F13-CART-1",
            user_id=musteri_1.id,
            store_id=store.id,
            delivery_method="magazadan_teslim",
            total_amount=Decimal("700.00"),
            status="onaylandi",
            created_at=utc_now(),
        )
    )
    db_session.commit()

    client.put(
        "/api/v1/budget/me",
        headers=_auth_header(musteri_1),
        json={"monthly_limit": 1000, "warning_threshold_pct": 80},
    )

    # Sepete 400 TL'lik ürün ekle -> kalan 300 TL'yi 100.00 TL aşıyor
    r_add = client.post(
        "/api/v1/cart/items",
        headers=_auth_header(musteri_1),
        json={"product_id": p_zeytinyagi.id, "quantity": 1},
    )
    assert r_add.status_code == 201
    r_cart = client.get("/api/v1/cart", headers=_auth_header(musteri_1))
    assert r_cart.status_code == 200
    cart_data = r_cart.json()["data"]
    assert cart_data["budget_warning"] is not None
    assert cart_data["budget_warning"]["active"] is True
    assert Decimal(str(cart_data["budget_warning"]["exceeded_amount"])) == Decimal("100.00")
    assert "72 Saat Bekleme Listesi" in cart_data["budget_warning"]["message"]

    # Akıllı Ürün Süzgeci: 450 TL'lik ürün kalan 300 TL'lik bütçe oranını göstermeli
    r_eval = client.post(
        "/api/v1/smart-filter/evaluate",
        headers=_auth_header(musteri_1),
        json={
            "product_id": p_seramik.id,
            "need_level": 3,
            "budget_fit": 2,
            "usage_frequency": 3,
            "already_own_similar": False,
            "planned_purchase": False,
        },
    )
    assert r_eval.status_code == 201
    eval_data = r_eval.json()["data"]
    assert eval_data["budget_context"] is not None
    assert eval_data["budget_context"]["remaining_budget"] == 300.0
    assert eval_data["budget_context"]["remaining_budget_ratio_pct"] == 30.0
    assert eval_data["budget_context"]["fits_remaining_budget"] is False
    assert any("Aktif aylık bütçenizin %30.0'i" in reason for reason in eval_data["reasons"])


def test_savings_report_six_months(
    client: TestClient,
    db_session: Session,
) -> None:
    fx = _seed_budget_fixture(db_session)
    musteri_1: User = fx["musteri_1"]  # type: ignore[assignment]
    store: Store = fx["store"]  # type: ignore[assignment]
    p_zeytinyagi: Product = fx["p_zeytinyagi"]  # type: ignore[assignment]
    p_seramik: Product = fx["p_seramik"]  # type: ignore[assignment]

    now = utc_now()
    last_month = now - timedelta(days=32)

    db_session.add_all(
        [
            Order(
                order_number="PZ-F13-SAV-1",
                user_id=musteri_1.id,
                store_id=store.id,
                delivery_method="magazadan_teslim",
                total_amount=Decimal("600.00"),
                status="tamamlandi",
                created_at=now,
            ),
            Order(
                order_number="PZ-F13-SAV-2",
                user_id=musteri_1.id,
                store_id=store.id,
                delivery_method="magazadan_teslim",
                total_amount=Decimal("200.00"),
                status="iptal",
                created_at=now,
            ),
            WaitlistItem(
                user_id=musteri_1.id,
                product_id=p_seramik.id,
                initial_price=Decimal("450.00"),
                status="vazgecildi",
                unlock_at=now - timedelta(hours=1),
                decided_at=now,
                created_at=now - timedelta(hours=73),
            ),
            WaitlistItem(
                user_id=musteri_1.id,
                product_id=p_zeytinyagi.id,
                initial_price=Decimal("350.00"),
                status="vazgecildi",
                unlock_at=last_month - timedelta(hours=1),
                decided_at=last_month,
                created_at=last_month - timedelta(hours=73),
            ),
        ]
    )
    db_session.commit()

    r_rep = client.get(
        "/api/v1/budget/me/savings-report?months=6",
        headers=_auth_header(musteri_1),
    )
    assert r_rep.status_code == 200
    rep = r_rep.json()["data"]
    assert rep["months"] == 6
    assert len(rep["monthly_series"]) == 6
    assert Decimal(str(rep["total_spent"])) == Decimal("600.00")
    assert Decimal(str(rep["total_saved"])) == Decimal("800.00")
    assert rep["abandoned_count"] == 2
    assert rep["net_protection_rate_pct"] > 50.0


def test_schema_indexes_for_budget_and_orders(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    budget_indexes = {idx["name"] for idx in inspector.get_indexes("user_budgets")}
    budget_uniques = {uq["name"] for uq in inspector.get_unique_constraints("user_budgets")}
    order_indexes = {idx["name"] for idx in inspector.get_indexes("orders")}

    assert "ix_user_budgets_user_month" in budget_indexes
    assert "uq_user_budgets_user_month" in budget_uniques
    assert "ix_orders_user_created_status" in order_indexes
