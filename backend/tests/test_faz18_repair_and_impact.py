"""Faz 18 — Yerel Tamir Rehberi, Akıllı Süzgeç Tamir Önerisi ve Sürdürülebilirlik Etki Kartı testleri."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id, role=user.role, token_version=user.token_version
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_users_and_stores(db: Session) -> dict[str, object]:
    merchant1 = User(
        full_name="Ahmet Usta",
        email="ahmet.usta@pazarist.test",
        password_hash=hash_password("GucluSifre123!"),
        role="esnaf",
        is_active=True,
    )
    merchant2 = User(
        full_name="Mehmet Usta",
        email="mehmet.usta@pazarist.test",
        password_hash=hash_password("GucluSifre123!"),
        role="esnaf",
        is_active=True,
    )
    customer = User(
        full_name="Ayşe Yılmaz",
        email="ayse.musteri@pazarist.test",
        password_hash=hash_password("GucluSifre123!"),
        role="musteri",
        is_active=True,
    )
    db.add_all([merchant1, merchant2, customer])
    db.flush()

    cat_shoe = Category(name="Ayakkabı & Deri", slug="ayakkabi-deri", is_active=True)
    cat_tech = Category(name="Küçük Ev Aleti", slug="kucuk-ev-aleti", is_active=True)
    db.add_all([cat_shoe, cat_tech])
    db.flush()

    store1 = Store(
        owner_id=merchant1.id,
        name="Moda Kundura & Tamir",
        slug="moda-kundura-tamir",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Moda Cad. No:12",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store2 = Store(
        owner_id=merchant2.id,
        name="Beşiktaş Elektrik",
        slug="besiktas-elektrik",
        city="İstanbul",
        district="Beşiktaş",
        neighborhood="Sinanpaşa",
        address="Çarşı Sok. No:5",
        offers_pickup=True,
        offers_local_delivery=False,
        verification_status="beklemede",
        is_published=True,
    )
    db.add_all([store1, store2])
    db.flush()

    product_shoe = Product(
        store_id=store1.id,
        category_id=cat_shoe.id,
        name="El Yapımı Deri Bot",
        slug="el-yapimi-deri-bot",
        price=Decimal("2400.00"),
        stock_quantity=5,
        visibility_status="arka_raf",
        is_deleted=False,
    )
    db.add(product_shoe)
    db.commit()

    return {
        "merchant1": merchant1,
        "merchant2": merchant2,
        "customer": customer,
        "cat_shoe": cat_shoe,
        "cat_tech": cat_tech,
        "store1": store1,
        "store2": store2,
        "product_shoe": product_shoe,
    }


def test_repair_service_crud_and_ownership_idor(client: TestClient, db_session: Session) -> None:
    data = _seed_users_and_stores(db_session)
    m1 = data["merchant1"]
    m2 = data["merchant2"]
    customer = data["customer"]
    cat_shoe = data["cat_shoe"]

    # Müşteri tamir hizmeti ekleyemez
    res_forbidden = client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(customer),
        json={
            "title": "Deri Taban Tamiri",
            "category_id": cat_shoe.id,
            "estimated_min_price": 150,
            "estimated_max_price": 300,
            "turnaround_days": 2,
        },
    )
    assert res_forbidden.status_code == 403

    # Esnaf 1 tamir hizmeti oluşturur
    res_create = client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(m1),
        json={
            "title": "Deri Bot Taban & Topuk Yenileme",
            "category_id": cat_shoe.id,
            "estimated_min_price": 180,
            "estimated_max_price": 350,
            "turnaround_days": 2,
            "description": "Vibram taban değişimi ve deri bakımı yapılır.",
        },
    )
    assert res_create.status_code == 201
    svc_id = res_create.json()["data"]["id"]
    assert res_create.json()["data"]["store_verified"] is True

    # Esnaf 2 başka esnafın hizmetini güncelleyemez veya silemez (IDOR koruması)
    res_idor_patch = client.patch(
        f"/api/v1/stores/me/repair-services/{svc_id}",
        headers=_auth_header(m2),
        json={"turnaround_days": 5},
    )
    assert res_idor_patch.status_code == 403

    res_idor_del = client.delete(
        f"/api/v1/stores/me/repair-services/{svc_id}",
        headers=_auth_header(m2),
    )
    assert res_idor_del.status_code == 403

    # Esnaf 1 günceller ve herkese açık rehberde ilçe/kategori filtresiyle görünür
    res_patch = client.patch(
        f"/api/v1/stores/me/repair-services/{svc_id}",
        headers=_auth_header(m1),
        json={"estimated_max_price": 400},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["data"]["estimated_max_price"] == 400.0

    res_public = client.get(
        "/api/v1/repair-services",
        params={"city": "İstanbul", "district": "Kadıköy", "category_id": cat_shoe.id},
    )
    assert res_public.status_code == 200
    assert res_public.json()["pagination"]["total_items"] == 1
    assert res_public.json()["items"][0]["title"] == "Deri Bot Taban & Topuk Yenileme"

    # Esnaf 1 siler
    res_del = client.delete(
        f"/api/v1/stores/me/repair-services/{svc_id}",
        headers=_auth_header(m1),
    )
    assert res_del.status_code == 200


def test_repair_appointment_flow_and_notifications(client: TestClient, db_session: Session) -> None:
    data = _seed_users_and_stores(db_session)
    m1 = data["merchant1"]
    m2 = data["merchant2"]
    customer = data["customer"]
    cat_shoe = data["cat_shoe"]

    res_create = client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(m1),
        json={
            "title": "Klasik Ayakkabı Bakım ve Dikiş",
            "category_id": cat_shoe.id,
            "estimated_min_price": 120,
            "estimated_max_price": 250,
            "turnaround_days": 1,
        },
    )
    svc_id = res_create.json()["data"]["id"]

    # Geçmiş tarihli randevu reddedilir
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    res_past = client.post(
        f"/api/v1/repair-services/{svc_id}/appointments",
        headers=_auth_header(customer),
        json={"item_description": "Sol tek dikiş açılması", "preferred_date": yesterday},
    )
    assert res_past.status_code == 422

    # Geçerli randevu talebi oluşturulur
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    res_appt = client.post(
        f"/api/v1/repair-services/{svc_id}/appointments",
        headers=_auth_header(customer),
        json={
            "item_description": "Kahverengi deri botun sağ topuğu gevşedi, bakım istiyorum.",
            "preferred_date": tomorrow,
        },
    )
    assert res_appt.status_code == 201
    appt_id = res_appt.json()["data"]["id"]
    assert res_appt.json()["data"]["status"] == "talep_edildi"

    # Başka esnaf randevu durumunu değiştiremez
    res_idor = client.patch(
        f"/api/v1/stores/me/repair-appointments/{appt_id}/status",
        headers=_auth_header(m2),
        json={"status": "onaylandi"},
    )
    assert res_idor.status_code == 403

    # Esnaf 1 onaylar ve ardından tamamlar
    res_approve = client.patch(
        f"/api/v1/stores/me/repair-appointments/{appt_id}/status",
        headers=_auth_header(m1),
        json={"status": "onaylandi", "merchant_note": "Saat 14:00 sonrası getirebilirsiniz."},
    )
    assert res_approve.status_code == 200
    assert res_approve.json()["data"]["status"] == "onaylandi"

    res_complete = client.patch(
        f"/api/v1/stores/me/repair-appointments/{appt_id}/status",
        headers=_auth_header(m1),
        json={"status": "tamamlandi"},
    )
    assert res_complete.status_code == 200
    assert res_complete.json()["data"]["status"] == "tamamlandi"

    # Müşteriye bildirim gittiğini doğrula
    res_notifs = client.get("/api/v1/notifications", headers=_auth_header(customer))
    assert res_notifs.status_code == 200
    assert any(n["notification_type"] == "repair_appointment_updated" for n in res_notifs.json()["items"])


def test_smart_filter_suggests_verified_local_repair_alternatives(
    client: TestClient, db_session: Session
) -> None:
    data = _seed_users_and_stores(db_session)
    m1 = data["merchant1"]
    m2 = data["merchant2"]
    customer = data["customer"]
    cat_shoe = data["cat_shoe"]
    product_shoe = data["product_shoe"]

    # Doğrulanmış mağaza (store1, Kadıköy) tamir hizmeti ekler
    client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(m1),
        json={
            "title": "Deri Bot Yenileme & Su Yalıtımı",
            "category_id": cat_shoe.id,
            "estimated_min_price": 200,
            "estimated_max_price": 400,
            "turnaround_days": 2,
        },
    )
    # Doğrulanmamış mağaza (store2, beklemede) tamir hizmeti ekler — önerilmemeli
    client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(m2),
        json={
            "title": "Onaysız Ayakkabı Tamiri",
            "category_id": cat_shoe.id,
            "estimated_min_price": 100,
            "estimated_max_price": 200,
            "turnaround_days": 3,
        },
    )

    res_eval = client.post(
        "/api/v1/smart-filter/evaluate",
        headers=_auth_header(customer),
        json={
            "product_id": product_shoe.id,
            "need_level": 2,
            "budget_fit": 3,
            "usage_frequency": 3,
            "already_own_similar": True,
            "planned_purchase": False,
        },
    )
    assert res_eval.status_code == 201
    payload = res_eval.json()["data"]
    assert len(payload["repair_alternatives"]) == 1
    assert payload["repair_alternatives"][0]["store_name"] == "Moda Kundura & Tamir"
    assert payload["repair_hint_message"] is not None


def test_customer_and_merchant_sustainability_impact_cards(
    client: TestClient, db_session: Session
) -> None:
    data = _seed_users_and_stores(db_session)
    m1 = data["merchant1"]
    customer = data["customer"]
    store1 = data["store1"]
    cat_shoe = data["cat_shoe"]
    product_shoe = data["product_shoe"]

    # 1. Tamir hizmeti ve tamamlanmış randevu
    res_svc = client.post(
        "/api/v1/stores/me/repair-services",
        headers=_auth_header(m1),
        json={
            "title": "Ayakkabı Taban Onarımı",
            "category_id": cat_shoe.id,
            "estimated_min_price": 150,
            "estimated_max_price": 250,
            "turnaround_days": 2,
        },
    )
    svc_id = res_svc.json()["data"]["id"]

    res_appt = client.post(
        f"/api/v1/repair-services/{svc_id}/appointments",
        headers=_auth_header(customer),
        json={
            "item_description": "Taban açılması tamiri",
            "preferred_date": date.today().isoformat(),
        },
    )
    appt_id = res_appt.json()["data"]["id"]
    client.patch(
        f"/api/v1/stores/me/repair-appointments/{appt_id}/status",
        headers=_auth_header(m1),
        json={"status": "tamamlandi"},
    )

    # 2. Gel-Al siparişi ve arka_raf ürün kalemi
    order = Order(
        order_number="PZ-2026-FAZ18-001",
        user_id=customer.id,
        store_id=store1.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("2400.00"),
        status="tamamlandi",
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            order_id=order.id,
            product_id=product_shoe.id,
            product_name_snapshot=product_shoe.name,
            visibility_snapshot="arka_raf",
            unit_price_snapshot=Decimal("2400.00"),
            quantity=1,
            line_total=Decimal("2400.00"),
        )
    )

    # 3. 72 Saat Bekleme Listesi'nden vazgeçilen ürün
    from app.db.base import utc_now

    db_session.add(
        WaitlistItem(
            user_id=customer.id,
            product_id=product_shoe.id,
            initial_price=Decimal("2400.00"),
            status="vazgecildi",
            unlock_at=utc_now(),
        )
    )
    db_session.commit()

    # Müşteri Etki Kartı doğrulaması
    res_cust_impact = client.get("/api/v1/impact/me", headers=_auth_header(customer))
    assert res_cust_impact.status_code == 200
    cust_data = res_cust_impact.json()["data"]
    assert cust_data["pickup_orders_count"] == 1
    assert cust_data["repaired_items_count"] == 1
    assert cust_data["prevented_cargo_co2_kg"] == 5.25  # 1.85 + 3.40
    assert cust_data["local_spend_tl"] == 2400.0
    assert cust_data["waitlist_prevented_count"] == 1
    assert cust_data["waitlist_saved_tl"] == 2400.0

    # Esnaf Etki Kartı doğrulaması
    res_merch_impact = client.get("/api/v1/stores/me/impact", headers=_auth_header(m1))
    assert res_merch_impact.status_code == 200
    merch_data = res_merch_impact.json()["data"]
    assert merch_data["rescued_back_shelf_units"] == 1
    assert merch_data["completed_repairs_count"] == 1
    assert merch_data["pickup_orders_count"] == 1
    assert merch_data["pickup_ratio_percent"] == 100.0
    assert merch_data["prevented_cargo_co2_kg"] == 5.25
    assert merch_data["local_revenue_tl"] == 2400.0
