"""Faz 15 testleri: Denetim kayıtları, rate limiting, içerik moderasyonu ve KVKK gizlilik araçları."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.middleware import endpoint_rate_limiter
from app.core.security import hash_password
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.engagement import Review
from app.models.security import AuditLog
from app.models.store import Store
from app.models.user import User


def _create_user(
    db: Session,
    *,
    email: str,
    password: str = "GucluSifre123",
    full_name: str = "Test Kullanıcı",
    role: str = "musteri",
) -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone="05551112233",
        role=role,
        is_active=True,
        token_version=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client: TestClient, email: str, password: str = "GucluSifre123") -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()["data"]["access_token"]


def _seed_store_and_product(db: Session, owner: User) -> tuple[Store, Category, Product]:
    category = Category(name="Gıda", slug="gida-test", is_active=True)
    db.add(category)
    db.flush()

    store = Store(
        owner_id=owner.id,
        name="Mahalle Fırını",
        slug="mahalle-firini",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 12",
        verification_status="beklemede",
        is_published=False,
    )
    db.add(store)
    db.flush()

    product = Product(
        store_id=store.id,
        category_id=category.id,
        name="Ekşi Mayalı Ekmek",
        slug="eksi-mayali-ekmek",
        price=Decimal("45.00"),
        stock_quantity=10,
        visibility_status="vitrin",
    )
    db.add(product)
    db.commit()
    db.refresh(store)
    db.refresh(category)
    db.refresh(product)
    return store, category, product


def test_audit_logs_recorded_and_filtered_by_admin(client: TestClient, db_session: Session) -> None:
    admin = _create_user(db_session, email="admin@pazarist.com", role="admin", full_name="Yönetici")
    merchant = _create_user(db_session, email="esnaf@pazarist.com", role="esnaf", full_name="Esnaf Ali")
    customer = _create_user(db_session, email="musteri@pazarist.com", role="musteri", full_name="Müşteri Ayşe")
    store, _cat, _prod = _seed_store_and_product(db_session, merchant)

    # 1) Başarısız giriş denemesi audit log üretir
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": customer.email, "password": "YanlisSifre99"},
    )
    assert bad_login.status_code == 401

    admin_token = _login(client, admin.email)
    customer_token = _login(client, customer.email)

    # 2) Parola değişimi audit log üretir
    pw_res = client.patch(
        "/api/v1/auth/password",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"current_password": "GucluSifre123", "new_password": "YeniSifre456"},
    )
    assert pw_res.status_code == 200

    # 3) Admin mağaza onayı audit log üretir
    verify_res = client.patch(
        f"/api/v1/admin/stores/{store.id}/verify",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "onaylandi"},
    )
    assert verify_res.status_code == 200

    # 4) Admin kullanıcı durumu değişikliği audit log üretir
    status_res = client.patch(
        f"/api/v1/admin/users/{merchant.id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert status_res.status_code == 200

    # Yetkisiz erişim engeli
    forbidden = client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {_login(client, customer.email, 'YeniSifre456')}"},
    )
    assert forbidden.status_code == 403

    # Admin denetim kayıtlarını listeler ve filtreler
    today_str = datetime.now(timezone.utc).date().isoformat()
    all_logs = client.get(
        f"/api/v1/admin/audit-logs?date_from={today_str}&date_to={today_str}&limit=20",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert all_logs.status_code == 200
    body = all_logs.json()
    actions = {item["action"] for item in body["items"]}
    assert {
        "auth.login_failed",
        "auth.password_changed",
        "admin.store_verified",
        "admin.user_status_changed",
    }.issubset(actions)

    filtered = client.get(
        "/api/v1/admin/audit-logs?action=auth.login_failed",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1
    assert filtered.json()["items"][0]["actor_user_id"] == customer.id


def test_rate_limit_returns_429_turkish_response(client: TestClient) -> None:
    endpoint_rate_limiter.set_override("search_discover", max_requests=2, window_seconds=60)

    r1 = client.get("/api/v1/search/products?q=ekmek")
    r2 = client.get("/api/v1/search/products?q=peynir")
    r3 = client.get("/api/v1/search/products?q=zeytin")

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers
    data = r3.json()
    assert data["success"] is False
    assert data["error_code"] == "RATE_LIMIT_EXCEEDED"
    assert "Çok fazla istek" in data["message"]


def test_content_report_and_admin_moderation_lifecycle(client: TestClient, db_session: Session) -> None:
    admin = _create_user(db_session, email="admin2@pazarist.com", role="admin")
    merchant = _create_user(db_session, email="esnaf2@pazarist.com", role="esnaf")
    customer = _create_user(db_session, email="musteri2@pazarist.com", role="musteri")
    store, _cat, product = _seed_store_and_product(db_session, merchant)
    store.verification_status = "onaylandi"
    store.is_published = True
    db_session.commit()

    customer_token = _login(client, customer.email)
    admin_token = _login(client, admin.email)

    # Şikâyet oluştur
    create_res = client.post(
        "/api/v1/reports",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={
            "target_type": "product",
            "target_id": product.id,
            "reason_code": "yaniltici_urun",
            "description": "Ürün görseli ile açıklaması uyuşmuyor.",
        },
    )
    assert create_res.status_code == 201, create_res.text
    report_id = create_res.json()["data"]["id"]

    # Aynı kullanıcıdan aynı hedefe mükerrer bekleyen şikâyet engellenir
    dup_res = client.post(
        "/api/v1/reports",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={
            "target_type": "product",
            "target_id": product.id,
            "reason_code": "sahte_indirim",
        },
    )
    assert dup_res.status_code == 409

    # Admin kuyruğu listeler
    list_res = client.get(
        "/api/v1/admin/reports?status=beklemede",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert list_res.status_code == 200
    assert any(item["id"] == report_id for item in list_res.json()["items"])

    # Admin şikâyeti onaylayıp ürünü pasife alır
    resolve_res = client.patch(
        f"/api/v1/admin/reports/{report_id}/resolve",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"action": "pasife_al", "resolution_note": "Ürün bilgisi doğrulandı, pasife alındı."},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["data"]["status"] == "onaylandi"

    db_session.refresh(product)
    assert product.visibility_status == "pasif"

    # Zaten çözümlenmiş şikâyet tekrar çözümlenemez
    re_resolve = client.patch(
        f"/api/v1/admin/reports/{report_id}/resolve",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"action": "reddet"},
    )
    assert re_resolve.status_code == 409


def test_kvkk_export_and_account_anonymization_flow(client: TestClient, db_session: Session) -> None:
    merchant = _create_user(db_session, email="esnaf3@pazarist.com", role="esnaf")
    customer = _create_user(
        db_session,
        email="kvkk_musteri@pazarist.com",
        role="musteri",
        full_name="Mehmet Yılmaz",
    )
    store, _cat, product = _seed_store_and_product(db_session, merchant)

    # Geçmiş sipariş ve yorum oluştur (anonimleştirme sonrası mali bütünlük kontrolü için)
    order = Order(
        order_number="PZR-KVKK-0001",
        user_id=customer.id,
        store_id=store.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("90.00"),
        status="tamamlandi",
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name_snapshot=product.name,
            visibility_snapshot="vitrin",
            unit_price_snapshot=Decimal("45.00"),
            quantity=2,
            line_total=Decimal("90.00"),
        )
    )
    db_session.add(
        Review(
            order_id=order.id,
            store_id=store.id,
            user_id=customer.id,
            rating=5,
            comment="Çok taze ve lezzetliydi.",
            is_visible=True,
        )
    )
    db_session.commit()

    token = _login(client, customer.email)

    # 1) KVKK Veri Dışa Aktarma
    export_res = client.get(
        "/api/v1/privacy/me/export",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert export_res.status_code == 200, export_res.text
    export_data = export_res.json()["data"]
    assert export_data["profile"]["email"] == customer.email
    assert "password_hash" not in export_data["profile"]
    assert len(export_data["orders"]) == 1
    assert export_data["orders"][0]["order_number"] == "PZR-KVKK-0001"
    assert len(export_data["reviews"]) == 1

    # 2) Yanlış parola ile hesap silme reddedilir
    wrong_del = client.post(
        "/api/v1/privacy/me/delete-account",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "HataliParola1"},
    )
    assert wrong_del.status_code == 400

    # 3) Doğru parola ile hesap anonimleştirme
    del_res = client.post(
        "/api/v1/privacy/me/delete-account",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "GucluSifre123"},
    )
    assert del_res.status_code == 200, del_res.text
    assert del_res.json()["data"]["anonymized"] is True
    assert del_res.json()["data"]["tokens_revoked"] is True

    # Eski token artık geçersizdir
    me_after = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_after.status_code in (401, 403)

    # Eski e-posta/parola ile giriş reddedilir
    login_after = client.post(
        "/api/v1/auth/login",
        json={"email": "kvkk_musteri@pazarist.com", "password": "GucluSifre123"},
    )
    assert login_after.status_code == 401

    # Kullanıcı anonimleşti ama geçmiş sipariş mali bütünlüğü korundu
    db_session.expire_all()
    anon_user = db_session.scalar(select(User).where(User.id == customer.id))
    assert anon_user is not None
    assert anon_user.full_name == "Anonim Kullanıcı"
    assert anon_user.phone is None
    assert anon_user.is_active is False
    assert anon_user.email.endswith("@anonymized.pazarist.com")

    preserved_order = db_session.scalar(select(Order).where(Order.id == order.id))
    assert preserved_order is not None
    assert preserved_order.total_amount == Decimal("90.00")

    audit_actions = set(
        db_session.scalars(
            select(AuditLog.action).where(AuditLog.actor_user_id == customer.id)
        ).all()
    )
    assert {"privacy.data_exported", "privacy.account_deleted"}.issubset(audit_actions)
