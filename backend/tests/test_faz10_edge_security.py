"""Faz 10 — Uç Durum (Edge-Case) ve Güvenlik Sınır Testleri."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.db.base import Base, utc_now
from app.db.session import get_db
from app.main import create_app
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


def _seed_edge_fixture(db: Session) -> dict[str, object]:
    pw_hash = hash_password("EdgeTest!123")
    admin = User(
        email="admin_edge@pazarist.com",
        password_hash=pw_hash,
        full_name="Edge Admin",
        role="admin",
        is_active=True,
    )
    esnaf_1 = User(
        email="esnaf1_edge@pazarist.com",
        password_hash=pw_hash,
        full_name="Esnaf Bir",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_edge@pazarist.com",
        password_hash=pw_hash,
        full_name="Esnaf İki",
        role="esnaf",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_edge@pazarist.com",
        password_hash=pw_hash,
        full_name="Müşteri Bir",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_edge@pazarist.com",
        password_hash=pw_hash,
        full_name="Müşteri İki",
        role="musteri",
        is_active=True,
    )
    db.add_all([admin, esnaf_1, esnaf_2, musteri_1, musteri_2])
    db.flush()

    category = Category(name="Cam & Seramik", slug="cam-seramik-edge", is_active=True)
    db.add(category)
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Birinci Atölye",
        slug="birinci-atolye-edge",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 1",
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="İkinci Atölye",
        slug="ikinci-atolye-edge",
        city="İstanbul",
        district="Beşiktaş",
        neighborhood="Abbasağa",
        address="Abbasağa Sok. No: 2",
        verification_status="onaylandi",
        is_published=True,
    )
    db.add_all([store_1, store_2])
    db.flush()

    product_last_one = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="Son 1 Adet Vazo",
        slug="son-1-adet-vazo",
        price=Decimal("350.00"),
        stock_quantity=1,
        visibility_status="vitrin",
        is_deleted=False,
    )
    product_extra = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="El Yapımı Mumluk",
        slug="el-yapimi-mumluk-edge",
        price=Decimal("180.00"),
        stock_quantity=10,
        visibility_status="vitrin",
        is_deleted=False,
    )
    product_store_2 = Product(
        store_id=store_2.id,
        category_id=category.id,
        name="İkinci Mağaza Ürünü",
        slug="ikinci-magaza-urunu-edge",
        price=Decimal("220.00"),
        stock_quantity=5,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db.add_all([product_last_one, product_extra, product_store_2])
    db.commit()

    return {
        "admin": admin,
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "category": category,
        "store_1": store_1,
        "store_2": store_2,
        "product_last_one": product_last_one,
        "product_extra": product_extra,
        "product_store_2": product_store_2,
    }


def test_concurrent_stock_conflict_never_goes_negative(tmp_path: Path) -> None:
    """Son 1 adet kalan ürüne eşzamanlı iki sipariş geldiğinde yalnızca biri başarılı olmalı,
    diğeri temiz Türkçe yetersiz stok hatası almalı ve stok asla negatif olmamalıdır."""
    db_file = tmp_path / "concurrent_stock.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionLocal() as seed_db:
        data = _seed_edge_fixture(seed_db)
        m1_headers = _auth_header(data["musteri_1"])
        m2_headers = _auth_header(data["musteri_2"])
        product_id = data["product_last_one"].id

    app = create_app()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        # Her iki müşteri de sepetine son 1 ürünü ekler
        with TestClient(app) as c1, TestClient(app) as c2:
            r1 = c1.post("/api/v1/cart/items", headers=m1_headers, json={"product_id": product_id, "quantity": 1})
            r2 = c2.post("/api/v1/cart/items", headers=m2_headers, json={"product_id": product_id, "quantity": 1})
            assert r1.status_code == 201
            assert r2.status_code == 201

            def place_order(test_client: TestClient, headers: dict[str, str]):
                return test_client.post(
                    "/api/v1/orders",
                    headers=headers,
                    json={"delivery_method": "magazadan_teslim"},
                )

            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(place_order, c1, m1_headers)
                f2 = pool.submit(place_order, c2, m2_headers)
                res_1 = f1.result()
                res_2 = f2.result()

        statuses = sorted([res_1.status_code, res_2.status_code])
        assert statuses == [201, 409] or statuses == [201, 400], (res_1.text, res_2.text)

        failed_res = res_1 if res_1.status_code != 201 else res_2
        assert "stok" in failed_res.json()["message"].lower()

        with SessionLocal() as check_db:
            prod = check_db.get(Product, product_id)
            assert prod is not None
            assert prod.stock_quantity == 0
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_waitlist_72h_time_boundary_and_savings_total(client: TestClient, db_session: Session) -> None:
    """72 saat dolmadan erken satın alma girişiminde uyarı/engel tetiklenmeli;
    süre dolduktan sonra normal karar akışı açılmalı ve vazgeçilen ürünler tasarruf toplamına işlenmelidir."""
    data = _seed_edge_fixture(db_session)
    m_headers = _auth_header(data["musteri_1"])
    prod_1 = data["product_last_one"]
    prod_2 = data["product_extra"]

    # Ürün 1'i bekleme listesine ekle
    wl1 = client.post("/api/v1/waitlist", headers=m_headers, json={"product_id": prod_1.id})
    assert wl1.status_code == 201, wl1.text
    wl1_id = wl1.json()["data"]["id"]

    # 72 saat dolmadan override_confirmed=False ile satın alma kararı engellenmeli
    early_res = client.patch(
        f"/api/v1/waitlist/{wl1_id}/decision",
        headers=m_headers,
        json={"decision": "satin_alindi", "override_confirmed": False},
    )
    assert early_res.status_code in (400, 409), early_res.text
    assert "72 saat" in early_res.json()["message"].lower()

    # Süre dolduğunda (unlock_at geçmişe çekildiğinde) override_confirmed=False ile normal karar açılmalı
    item_1 = db_session.get(WaitlistItem, wl1_id)
    assert item_1 is not None
    item_1.unlock_at = utc_now() - timedelta(minutes=5)
    db_session.commit()

    unlocked_res = client.patch(
        f"/api/v1/waitlist/{wl1_id}/decision",
        headers=m_headers,
        json={"decision": "satin_alindi", "override_confirmed": False},
    )
    assert unlocked_res.status_code == 200, unlocked_res.text
    assert unlocked_res.json()["data"]["item"]["status"] == "satin_alindi"

    # Ürün 2'yi bekleme listesine ekle ve vazgeç → tasarruf toplamına eklenmeli
    wl2 = client.post("/api/v1/waitlist", headers=m_headers, json={"product_id": prod_2.id})
    assert wl2.status_code == 201
    wl2_id = wl2.json()["data"]["id"]

    abandoned_res = client.patch(
        f"/api/v1/waitlist/{wl2_id}/decision",
        headers=m_headers,
        json={"decision": "vazgecildi", "override_confirmed": False},
    )
    assert abandoned_res.status_code == 200, abandoned_res.text
    assert abandoned_res.json()["data"]["saved_amount_tl"] == 180.0

    summary_res = client.get("/api/v1/smart-filter/summary", headers=m_headers)
    assert summary_res.status_code == 200
    assert summary_res.json()["data"]["abandoned_count"] == 1
    assert summary_res.json()["data"]["protected_budget_tl"] == 180.0


def test_security_sqli_xss_rbac_idor_jwt_and_env(client: TestClient, db_session: Session) -> None:
    """SQL Injection, XSS temizleme/kaçışlama, RBAC/IDOR 403, JWT 401 ve .env git dışlama doğrulaması."""
    data = _seed_edge_fixture(db_session)
    esnaf_1_headers = _auth_header(data["esnaf_1"])
    esnaf_2_headers = _auth_header(data["esnaf_2"])
    musteri_headers = _auth_header(data["musteri_1"])
    category_id = data["category"].id
    store_2_prod_id = data["product_store_2"].id

    # 1. SQL Injection payload'ları etkisiz kalmalı (500/yetkisiz erişim yok)
    sqli_search = client.get("/api/v1/search/products?q=' OR 1=1 --")
    assert sqli_search.status_code == 200
    assert isinstance(sqli_search.json()["items"], list)

    sqli_discover = client.get("/api/v1/discover/stores?city=' UNION SELECT * FROM users --")
    assert sqli_discover.status_code == 200
    assert sqli_discover.json()["items"] == []

    sqli_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pazarist.com", "password": "' OR '1'='1"},
    )
    assert sqli_login.status_code == 401

    # 2. XSS payload'ları ürün açıklaması ve sorularda temizlenmeli
    xss_prod = client.post(
        "/api/v1/stores/me/products",
        headers=esnaf_1_headers,
        json={
            "category_id": category_id,
            "name": "Güvenli Seramik Tabak",
            "description": "<script>alert(1)</script>El yapımı doğal tabak.",
            "price": 150.0,
            "stock_quantity": 4,
            "visibility_status": "vitrin",
        },
    )
    assert xss_prod.status_code == 201, xss_prod.text
    cleaned_desc = xss_prod.json()["data"]["description"]
    assert "<script>" not in cleaned_desc.lower()

    xss_question = client.post(
        f"/api/v1/products/{data['product_extra'].id}/questions",
        headers=musteri_headers,
        json={"question_text": "<script>alert('xss')</script>Bu ürünün boyutları nedir?"},
    )
    assert xss_question.status_code == 201, xss_question.text
    assert "<script>" not in xss_question.json()["data"]["question_text"].lower()

    # 3. Yetkisiz rol erişimleri (RBAC -> 403) ve başka esnafın kaynağına erişim (IDOR -> 403/404)
    assert client.get("/api/v1/admin/users", headers=musteri_headers).status_code == 403
    assert client.get("/api/v1/stores/me", headers=musteri_headers).status_code == 403
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{store_2_prod_id}/visibility",
            headers=esnaf_1_headers,
            json={"visibility_status": "arka_raf"},
        ).status_code
        in (403, 404)
    )
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{data['product_extra'].id}/visibility",
            headers=esnaf_2_headers,
            json={"visibility_status": "arka_raf"},
        ).status_code
        in (403, 404)
    )

    # 4. Geçersiz ve çıkış yapılmış JWT token'lar için 401 Unauthorized
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer gecersiz.token.degeri"}).status_code == 401

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "musteri1_edge@pazarist.com", "password": "EdgeTest!123"},
    )
    assert login_res.status_code == 200
    tok = login_res.json()["data"]["access_token"]
    logout_res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {tok}"})
    assert logout_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401

    # 5. .env dosyalarının git indeksinde izlenmediğini doğrula
    repo_root = Path(__file__).resolve().parents[2]
    tracked = subprocess.check_output(
        ["git", "ls-files", ".env", ".env.*"],
        cwd=repo_root,
        text=True,
    ).splitlines()
    assert all(
        path in {".env.example", ".env.production.example"} for path in tracked
    ), f"İzlenen gizli env dosyası bulundu: {tracked}"
