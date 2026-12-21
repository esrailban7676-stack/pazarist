"""Faz 10 — Uçtan Uca (E2E) Fonksiyonel Yaşam Döngüsü Testleri (pytest 8.3.4 + httpx 0.28.1)."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.location import Location
from app.models.user import User


def _create_png_bytes() -> bytes:
    """Test için geçerli küçük bir PNG görseli üretir."""
    buffer = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(34, 139, 87))
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def _seed_admin_and_location(db: Session) -> dict[str, object]:
    """E2E testleri için admin kullanıcı ve örnek konum referansı oluşturur."""
    admin = User(
        email="admin_e2e@pazarist.com",
        password_hash=hash_password("AdminE2E!123"),
        full_name="E2E Sistem Yöneticisi",
        role="admin",
        is_active=True,
    )
    loc = Location(
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        is_active=True,
    )
    db.add_all([admin, loc])
    db.commit()
    return {"admin": admin, "location": loc}


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_e2e_merchant_full_lifecycle(client: TestClient, db_session: Session) -> None:
    """Tam Esnaf Yaşam Döngüsü:
    Kayıt → Mağaza oluşturma → Admin onay → Ürün & görsel ekleme →
    Ana Vitrin / Arka Raftan Sergile → Sipariş onaylama/tamamlama → Soru yanıtlama → Analitik özet.
    """
    _seed_admin_and_location(db_session)
    admin_headers = _login(client, "admin_e2e@pazarist.com", "AdminE2E!123")

    # 1. Admin kategori oluşturur
    cat_res = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": "Seramik & Çini", "description": "El yapımı yerel seramikler"},
    )
    assert cat_res.status_code == 201, cat_res.text
    category_id = cat_res.json()["data"]["id"]

    # 2. Esnaf kaydı ve girişi
    reg_merchant = client.post(
        "/api/v1/auth/register",
        json={
            "email": "esnaf_e2e@pazarist.com",
            "password": "EsnafE2E!123",
            "full_name": "Kerem Çömlekçi",
            "role": "esnaf",
        },
    )
    assert reg_merchant.status_code == 201, reg_merchant.text
    merchant_headers = _login(client, "esnaf_e2e@pazarist.com", "EsnafE2E!123")

    # 3. Esnaf mağaza oluşturur (önce aktif kategori oluştur)
    pre_cat_res = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": "Seramik & Çömlek", "description": "El yapımı seramik ürünleri"},
    )
    assert pre_cat_res.status_code == 201, pre_cat_res.text
    pre_cat_id = pre_cat_res.json()["data"]["id"]

    store_res = client.post(
        "/api/v1/stores",
        headers=merchant_headers,
        json={
            "name": "Moda Çömlek Evi",
            "primary_category_id": pre_cat_id,
            "description": "Geleneksel el yapımı seramik ve çini atölyesi.",
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Moda",
            "address": "Moda Caddesi No: 42",
            "phone": "02163334455",
        },
    )
    assert store_res.status_code == 201, store_res.text
    store_id = store_res.json()["data"]["id"]
    store_slug = store_res.json()["data"]["slug"]
    assert store_res.json()["data"]["verification_status"] == "beklemede"

    # 4. Admin mağazayı doğrular
    verify_res = client.patch(
        f"/api/v1/admin/stores/{store_id}/verify",
        headers=admin_headers,
        json={"status": "onaylandi"},
    )
    assert verify_res.status_code == 200, verify_res.text
    assert verify_res.json()["data"]["verification_status"] == "onaylandi"

    # 5. Esnaf arka_raf durumunda ürün ekler ve görsel yükler
    prod_res = client.post(
        "/api/v1/stores/me/products",
        headers=merchant_headers,
        json={
            "category_id": category_id,
            "name": "El Yapımı Turkuaz Kase",
            "description": "Özel sırlı, gıda uyumlu seramik kase.",
            "price": 320.0,
            "stock_quantity": 5,
            "visibility_status": "arka_raf",
            "low_stock_threshold": 2,
        },
    )
    assert prod_res.status_code == 201, prod_res.text
    product_id = prod_res.json()["data"]["id"]
    assert prod_res.json()["data"]["visibility_status"] == "arka_raf"

    img_res = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        headers=merchant_headers,
        files={"file": ("kase.png", _create_png_bytes(), "image/png")},
    )
    assert img_res.status_code == 201, img_res.text
    assert img_res.json()["data"]["is_cover"] is True

    # 6. Arka Raftan Sergile → Ana Vitrin geçişi
    vis_res = client.patch(
        f"/api/v1/stores/me/products/{product_id}/visibility",
        headers=merchant_headers,
        json={"visibility_status": "vitrin"},
    )
    assert vis_res.status_code == 200, vis_res.text
    assert vis_res.json()["data"]["visibility_status"] == "vitrin"

    # Vitrin sayfasında artık görünür olmalı
    store_prods = client.get(f"/api/v1/stores/{store_slug}/products?visibility=vitrin")
    assert store_prods.status_code == 200
    assert any(p["id"] == product_id for p in store_prods.json()["items"])

    # 7. Müşteri kaydı, sepete ekleme ve sipariş oluşturma
    reg_cust = client.post(
        "/api/v1/auth/register",
        json={
            "email": "musteri_e2e_1@pazarist.com",
            "password": "MusteriE2E!123",
            "full_name": "Selin Aksoy",
            "role": "musteri",
        },
    )
    assert reg_cust.status_code == 201, reg_cust.text
    cust_headers = _login(client, "musteri_e2e_1@pazarist.com", "MusteriE2E!123")

    cart_res = client.post(
        "/api/v1/cart/items",
        headers=cust_headers,
        json={"product_id": product_id, "quantity": 2},
    )
    assert cart_res.status_code == 201, cart_res.text

    order_res = client.post(
        "/api/v1/orders",
        headers=cust_headers,
        json={"delivery_method": "magazadan_teslim", "customer_note": "Paketleme özenli olsun lütfen."},
    )
    assert order_res.status_code == 201, order_res.text
    order_id = order_res.json()["data"]["id"]

    # 8. Esnaf siparişi listeler ve adım adım tamamlar
    merchant_orders = client.get("/api/v1/stores/me/orders", headers=merchant_headers)
    assert merchant_orders.status_code == 200
    assert any(o["id"] == order_id for o in merchant_orders.json()["items"])

    for next_status in ("onaylandi", "hazirlaniyor", "teslime_hazir", "tamamlandi"):
        step_res = client.patch(
            f"/api/v1/stores/me/orders/{order_id}/status",
            headers=merchant_headers,
            json={"status": next_status},
        )
        assert step_res.status_code == 200, step_res.text
        assert step_res.json()["data"]["status"] == next_status

    # 9. Müşteri soru sorar, esnaf yanıtlar
    q_res = client.post(
        f"/api/v1/products/{product_id}/questions",
        headers=cust_headers,
        json={"question_text": "Bu kase bulaşık makinesinde yıkanabilir mi?"},
    )
    assert q_res.status_code == 201, q_res.text
    question_id = q_res.json()["data"]["id"]

    ans_res = client.patch(
        f"/api/v1/stores/me/questions/{question_id}/answer",
        headers=merchant_headers,
        json={"answer_text": "Evet, düşük ısıda bulaşık makinesinde güvenle yıkanabilir.", "is_public": True},
    )
    assert ans_res.status_code == 200, ans_res.text
    assert ans_res.json()["data"]["status"] == "yanitlandi"

    # 10. Esnaf analitik özeti kontrolü
    analytics_res = client.get("/api/v1/stores/me/analytics", headers=merchant_headers)
    assert analytics_res.status_code == 200, analytics_res.text
    analytics = analytics_res.json()["data"]
    assert analytics["total_active_product_count"] >= 1
    assert analytics["showcase_product_count"] >= 1


def test_e2e_conscious_consumer_full_lifecycle(client: TestClient, db_session: Session) -> None:
    """Tam Bilinçli Tüketici Yaşam Döngüsü:
    Müşteri kaydı → İl/ilçe/mahalle keşfi → Çok kriterli ürün arama →
    Akıllı Ürün Süzgeci değerlendirmesi → 72 Saat Bekleme Listesi kaydı →
    Sepet & Gel-Al siparişi → Sipariş sonrası doğrulanmış yorum → Bildirim okuma.
    """
    _seed_admin_and_location(db_session)
    admin_headers = _login(client, "admin_e2e@pazarist.com", "AdminE2E!123")

    cat_res = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": "Tekstil & Dokuma", "description": "Doğal pamuklu ve keten ürünler"},
    )
    assert cat_res.status_code == 201
    category_id = cat_res.json()["data"]["id"]

    # Esnaf mağaza ve ürün hazırlar
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "esnaf_e2e_2@pazarist.com",
            "password": "EsnafE2E!123",
            "full_name": "Zehra Dokumacı",
            "role": "esnaf",
        },
    )
    merchant_headers = _login(client, "esnaf_e2e_2@pazarist.com", "EsnafE2E!123")
    pre_cat_2 = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": "Doğal Dokuma", "description": "El dokuması tekstil"},
    )
    assert pre_cat_2.status_code == 201, pre_cat_2.text
    store_res = client.post(
        "/api/v1/stores",
        headers=merchant_headers,
        json={
            "name": "Moda Doğal Dokuma",
            "primary_category_id": pre_cat_2.json()["data"]["id"],
            "description": "El dokuması doğal keten ve pamuklu peştamal atölyesi.",
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Moda",
            "address": "Bahariye Cad. No: 18",
            "phone": "02164445566",
        },
    )
    assert store_res.status_code == 201
    store_id = store_res.json()["data"]["id"]
    store_slug = store_res.json()["data"]["slug"]

    verify_res_2 = client.patch(
        f"/api/v1/admin/stores/{store_id}/verify",
        headers=admin_headers,
        json={"status": "onaylandi"},
    )
    assert verify_res_2.status_code == 200, verify_res_2.text

    prod_res = client.post(
        "/api/v1/stores/me/products",
        headers=merchant_headers,
        json={
            "category_id": category_id,
            "name": "Organik Keten Peştamal",
            "description": "Yüzde yüz organik pamuk ve keten karışımı.",
            "price": 280.0,
            "stock_quantity": 10,
            "visibility_status": "vitrin",
        },
    )
    assert prod_res.status_code == 201
    product_id = prod_res.json()["data"]["id"]

    # 1. Müşteri kaydı ve girişi
    reg_cust = client.post(
        "/api/v1/auth/register",
        json={
            "email": "tuketici_e2e@pazarist.com",
            "password": "TuketiciE2E!123",
            "full_name": "Deniz Aydın",
            "role": "musteri",
        },
    )
    assert reg_cust.status_code == 201
    cust_headers = _login(client, "tuketici_e2e@pazarist.com", "TuketiciE2E!123")

    # 2. İl/ilçe/mahalle keşfi
    cities_res = client.get("/api/v1/locations/cities")
    assert cities_res.status_code == 200
    assert any(c["city"] == "İstanbul" for c in cities_res.json()["data"])

    discover_res = client.get("/api/v1/discover/stores?city=İstanbul&district=Kadıköy&neighborhood=Moda")
    assert discover_res.status_code == 200
    assert any(s["slug"] == store_slug for s in discover_res.json()["items"])

    # 3. Çok kriterli ürün arama
    search_res = client.get(
        f"/api/v1/search/products?q=Keten&city=İstanbul&category_id={category_id}&min_price=100&max_price=500"
    )
    assert search_res.status_code == 200
    assert any(p["id"] == product_id for p in search_res.json()["items"])

    # 4. Akıllı Ürün Süzgeci değerlendirmesi (düşük ihtiyaç → bekleme listesi önerisi)
    eval_res = client.post(
        "/api/v1/smart-filter/evaluate",
        headers=cust_headers,
        json={
            "product_id": product_id,
            "need_level": 2,
            "budget_fit": 2,
            "usage_frequency": 2,
            "already_own_similar": True,
            "planned_purchase": False,
            "user_note": "Evde benzeri var, biraz düşüneyim.",
        },
    )
    assert eval_res.status_code == 201, eval_res.text
    eval_data = eval_res.json()["data"]
    assert eval_data["suggest_waitlist"] is True
    score_id = eval_data["score_id"]

    # 5. 72 Saat Bekleme Listesi kaydı
    wl_res = client.post(
        "/api/v1/waitlist",
        headers=cust_headers,
        json={"product_id": product_id, "score_id": score_id},
    )
    assert wl_res.status_code == 201, wl_res.text
    assert wl_res.json()["data"]["status"] == "beklemede"

    # 6. Sepet & Gel-Al siparişi (bekleme listesi uyarısı da dönmeli)
    cart_res = client.post(
        "/api/v1/cart/items",
        headers=cust_headers,
        json={"product_id": product_id, "quantity": 1},
    )
    assert cart_res.status_code == 201, cart_res.text
    assert len(cart_res.json()["data"]["cooling_off_notices"]) == 1

    order_res = client.post(
        "/api/v1/orders",
        headers=cust_headers,
        json={"delivery_method": "magazadan_teslim"},
    )
    assert order_res.status_code == 201, order_res.text
    order_id = order_res.json()["data"]["id"]

    # Esnaf siparişi tamamlar
    for next_status in ("onaylandi", "hazirlaniyor", "teslime_hazir", "tamamlandi"):
        st_res = client.patch(
            f"/api/v1/stores/me/orders/{order_id}/status",
            headers=merchant_headers,
            json={"status": next_status},
        )
        assert st_res.status_code == 200

    # 7. Sipariş sonrası doğrulanmış yorum
    rev_res = client.post(
        f"/api/v1/orders/{order_id}/review",
        headers=cust_headers,
        json={
            "rating": 5,
            "comment": "Kumaş kalitesi harika, mağazadan teslim almak çok kolaydı.",
        },
    )
    assert rev_res.status_code == 201, rev_res.text
    assert rev_res.json()["data"]["order_id"] == order_id
    assert rev_res.json()["data"]["rating"] == 5
    assert rev_res.json()["data"]["is_visible"] is True

    # 8. Bildirim listeleme ve okundu işaretleme
    notif_res = client.get("/api/v1/notifications", headers=cust_headers)
    assert notif_res.status_code == 200, notif_res.text
    notifs = notif_res.json()["items"]
    assert len(notifs) >= 1
    first_notif_id = notifs[0]["id"]

    read_res = client.patch(f"/api/v1/notifications/{first_notif_id}/read", headers=cust_headers)
    assert read_res.status_code == 200, read_res.text
    assert read_res.json()["data"]["is_read"] is True
