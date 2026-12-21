"""Faz 3 — Yerel Esnaf Profili, Mağaza Doğrulama, Dijital Vitrin ve TTL Önbellek Testleri."""

from __future__ import annotations

from decimal import Decimal
import time

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import TTLCache, storefront_cache
from app.core.config import PROJECT_ROOT
from app.core.security import hash_password
from app.db.base import Base
from app.models.catalog import Category, Product
from app.models.engagement import Notification
from app.models.store import Store, StoreVerification
from app.models.user import User
from app.utils.slug import slugify_tr


def _create_user_and_login(
    client: TestClient,
    db_session: Session,
    *,
    email: str,
    full_name: str,
    role: str,
    password: str = "GucluParola123!",
) -> tuple[User, str]:
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone="0532 111 22 33",
        role=role,
        is_active=True,
        token_version=1,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["data"]["access_token"]
    return user, token


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _seed_default_store_category(db_session: Session) -> None:
    if db_session.scalar(select(Category.id).where(Category.id == 1)) is None:
        db_session.add(
            Category(
                id=1,
                name="Kırtasiye ve Kitap",
                slug="kirtasiye-ve-kitap-test",
                is_active=True,
            )
        )
        db_session.commit()


def _sample_store_payload(**overrides) -> dict:
    payload = {
        "name": "Örnek Kırtasiye",
        "primary_category_id": 1,
        "tagline": "Mahallenizin 30 yıllık kitap ve kırtasiye durağı",
        "description": "Okul defterleri, kalem çeşitleri ve arka raftaki özel seri ürünler.",
        "phone": "0216 333 44 55",
        "city": "İstanbul",
        "district": "Kadıköy",
        "neighborhood": "Caferağa",
        "address": "Moda Caddesi No: 42/A Kadıköy",
        "working_hours": "Hafta içi 09:00-19:30, Cumartesi 10:00-18:00",
        "delivery_options": ["gel_al", "yerel_teslimat"],
    }
    payload.update(overrides)
    return payload


def test_turkish_slugify_and_collision_resolution(
    client: TestClient, db_session: Session
) -> None:
    """Türkçe karakter uyumlu slug üretimi ve aynı isimli mağazalarda çakışma çözümü çalışmalıdır."""
    assert slugify_tr("Örnek Kırtasiye") == "ornek-kirtasiye"
    assert slugify_tr("Şekerci İhsan & Oğulları - Çarşı") == "sekerci-ihsan-ogullari-carsi"
    assert slugify_tr("IĞDIR ÜÇGEN HIRDAVAT") == "igdir-ucgen-hirdavat"

    _, token1 = _create_user_and_login(
        client, db_session, email="esnaf1@pazarist.com", full_name="Esnaf Bir", role="esnaf"
    )
    _, token2 = _create_user_and_login(
        client, db_session, email="esnaf2@pazarist.com", full_name="Esnaf İki", role="esnaf"
    )
    _, token3 = _create_user_and_login(
        client, db_session, email="esnaf3@pazarist.com", full_name="Esnaf Üç", role="esnaf"
    )

    res1 = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Örnek Kırtasiye"),
        headers=_auth_headers(token1),
    )
    assert res1.status_code == 201
    assert res1.json()["data"]["slug"] == "ornek-kirtasiye"
    assert res1.json()["data"]["storefront_path"] == "/magaza/ornek-kirtasiye"

    res2 = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Örnek Kırtasiye"),
        headers=_auth_headers(token2),
    )
    assert res2.status_code == 201
    assert res2.json()["data"]["slug"] == "ornek-kirtasiye-2"

    res3 = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Örnek Kırtasiye"),
        headers=_auth_headers(token3),
    )
    assert res3.status_code == 201
    assert res3.json()["data"]["slug"] == "ornek-kirtasiye-3"


def test_store_creation_rbac_duplicate_conflict_and_xss_sanitization(
    client: TestClient, db_session: Session
) -> None:
    """Yalnızca esnaf mağaza açabilmeli, mükerrer mağaza 409 dönmeli ve XSS etiketleri temizlenmelidir."""
    _, musteri_token = _create_user_and_login(
        client, db_session, email="musteri@pazarist.com", full_name="Müşteri", role="musteri"
    )
    _, admin_token = _create_user_and_login(
        client, db_session, email="admin@pazarist.com", full_name="Admin", role="admin"
    )
    _, esnaf_token = _create_user_and_login(
        client, db_session, email="esnaf@pazarist.com", full_name="Esnaf", role="esnaf"
    )

    # Müşteri ve Admin mağaza oluşturamaz
    assert (
        client.post(
            "/api/v1/stores",
            json=_sample_store_payload(),
            headers=_auth_headers(musteri_token),
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/stores",
            json=_sample_store_payload(),
            headers=_auth_headers(admin_token),
        ).status_code
        == 403
    )

    # extra="forbid" testi
    extra_res = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(beklenmeyen_alan="yasak"),
        headers=_auth_headers(esnaf_token),
    )
    assert extra_res.status_code == 422
    assert extra_res.json()["error_code"] == "VALIDATION_ERROR"

    # XSS temizleme testi
    xss_payload = _sample_store_payload(
        name="<script>alert(1)</script>Çınar Züccaciye<b>!</b>",
        tagline="<img src=x onerror=alert(1)>Güvenilir mahalle dükkanı",
        description="<script>evil()</script>Porselen ve cam ürünlerde <b>kalite</b>.",
    )
    create_res = client.post(
        "/api/v1/stores",
        json=xss_payload,
        headers=_auth_headers(esnaf_token),
    )
    assert create_res.status_code == 201
    store_data = create_res.json()["data"]
    assert "<script>" not in store_data["name"]
    assert "<b>" not in store_data["name"]
    assert "Çınar Züccaciye" in store_data["name"]
    assert "<img" not in (store_data["tagline"] or "")
    assert "onerror" not in (store_data["tagline"] or "")
    assert "<script>" not in (store_data["description"] or "")
    assert store_data["offers_pickup"] is True
    assert store_data["offers_local_delivery"] is True
    assert store_data["delivery_options"] == ["gel_al", "yerel_teslimat"]
    assert store_data["verification_status"] == "beklemede"
    assert store_data["is_verified"] is False
    assert store_data["is_published"] is False
    assert len(store_data["verification_history"]) == 1

    # Aynı esnaf ikinci mağaza açmaya çalışırsa 409 Conflict ve yönlendirici Türkçe mesaj döner
    dup_res = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="İkinci Dükkan"),
        headers=_auth_headers(esnaf_token),
    )
    assert dup_res.status_code == 409
    assert "zaten kayıtlı" in dup_res.json()["message"].lower()


def test_store_me_management_and_idor_403_protection(
    client: TestClient, db_session: Session
) -> None:
    """Esnaf yalnızca kendi mağazasını yönetebilmeli; başka esnafın mağazasına yazma 403 dönmelidir."""
    _, esnaf_a_token = _create_user_and_login(
        client, db_session, email="esnaf_a@pazarist.com", full_name="Esnaf A", role="esnaf"
    )
    _, esnaf_b_token = _create_user_and_login(
        client, db_session, email="esnaf_b@pazarist.com", full_name="Esnaf B", role="esnaf"
    )

    # Mağaza yokken GET /stores/me yönlendirici Türkçe 404 döner
    empty_me = client.get("/api/v1/stores/me", headers=_auth_headers(esnaf_a_token))
    assert empty_me.status_code == 404
    assert "mağazanız bulunmuyor" in empty_me.json()["message"].lower()

    create_a = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Moda Tuhafiye"),
        headers=_auth_headers(esnaf_a_token),
    )
    assert create_a.status_code == 201
    store_a_id = create_a.json()["data"]["id"]

    # Esnaf A kendi mağazasını okuyup güncelleyebilir
    get_me = client.get("/api/v1/stores/me", headers=_auth_headers(esnaf_a_token))
    assert get_me.status_code == 200
    assert get_me.json()["data"]["id"] == store_a_id

    patch_me = client.patch(
        "/api/v1/stores/me",
        json={
            "tagline": "El işi ve dikiş malzemelerinde uzman",
            "delivery_options": ["gel_al"],
        },
        headers=_auth_headers(esnaf_a_token),
    )
    assert patch_me.status_code == 200
    assert patch_me.json()["data"]["tagline"] == "El işi ve dikiş malzemelerinde uzman"
    assert patch_me.json()["data"]["offers_pickup"] is True
    assert patch_me.json()["data"]["offers_local_delivery"] is False
    assert patch_me.json()["data"]["delivery_options"] == ["gel_al"]

    # Onaysız mağaza yayına alınamaz
    pub_unverified = client.patch(
        "/api/v1/stores/me/visibility",
        json={"is_published": True},
        headers=_auth_headers(esnaf_a_token),
    )
    assert pub_unverified.status_code == 400
    assert "doğrulama" in pub_unverified.json()["message"].lower()

    # IDOR engelleme: Esnaf B, Esnaf A'nın mağazasını ID üzerinden güncelleyemez veya kapatamaz (403)
    idor_patch = client.patch(
        f"/api/v1/stores/{store_a_id}",
        json={"tagline": "Yetkisiz değişiklik"},
        headers=_auth_headers(esnaf_b_token),
    )
    assert idor_patch.status_code == 403
    assert "yetkiniz bulunmuyor" in idor_patch.json()["message"].lower()

    idor_vis = client.patch(
        f"/api/v1/stores/{store_a_id}/visibility",
        json={"is_published": False},
        headers=_auth_headers(esnaf_b_token),
    )
    assert idor_vis.status_code == 403
    assert "yetkiniz bulunmuyor" in idor_vis.json()["message"].lower()


def test_admin_store_verification_reject_resubmit_and_approve_flow(
    client: TestClient, db_session: Session
) -> None:
    """Admin onay bekleyenleri listelemeli, red/onay işlemlerini gerçekleştirmeli ve rozeti aktif etmelidir."""
    esnaf_user, esnaf_token = _create_user_and_login(
        client, db_session, email="esnaf_v@pazarist.com", full_name="Zeynep Usta", role="esnaf"
    )
    _, admin_token = _create_user_and_login(
        client, db_session, email="admin_v@pazarist.com", full_name="Sistem Admin", role="admin"
    )

    create_res = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Zeynep Aktar"),
        headers=_auth_headers(esnaf_token),
    )
    assert create_res.status_code == 201
    store_id = create_res.json()["data"]["id"]
    slug = create_res.json()["data"]["slug"]

    # Esnaf admin uç noktalarına erişemez (403)
    assert (
        client.get("/api/v1/admin/stores/pending", headers=_auth_headers(esnaf_token)).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/admin/stores/{store_id}/verify",
            json={"status": "onaylandi"},
            headers=_auth_headers(esnaf_token),
        ).status_code
        == 403
    )

    # Admin onay bekleyenleri zorunlu sayfalama ile listeler
    pending_res = client.get(
        "/api/v1/admin/stores/pending?page=1&limit=20",
        headers=_auth_headers(admin_token),
    )
    assert pending_res.status_code == 200
    pending_body = pending_res.json()
    assert pending_body["pagination"]["total_items"] == 1
    assert pending_body["items"][0]["id"] == store_id
    assert pending_body["items"][0]["owner_email"] == "esnaf_v@pazarist.com"
    assert pending_body["items"][0]["owner_full_name"] == "Zeynep Usta"

    # Limit > 50 reddedilir
    assert (
        client.get(
            "/api/v1/admin/stores/pending?page=1&limit=51",
            headers=_auth_headers(admin_token),
        ).status_code
        == 422
    )

    # Red sebebi olmadan reddetme 422 dönmeli
    bad_reject = client.patch(
        f"/api/v1/admin/stores/{store_id}/verify",
        json={"status": "reddedildi", "rejection_reason": "eksik"},
        headers=_auth_headers(admin_token),
    )
    assert bad_reject.status_code == 422

    # Geçerli Türkçe açıklamayla reddetme
    reject_res = client.patch(
        f"/api/v1/admin/stores/{store_id}/verify",
        json={
            "status": "reddedildi",
            "rejection_reason": "Açık adres bilgisinde kapı numarası eksik görünüyor, lütfen güncelleyin.",
            "admin_note": "Adres kontrolü",
        },
        headers=_auth_headers(admin_token),
    )
    assert reject_res.status_code == 200
    rejected_data = reject_res.json()["data"]
    assert rejected_data["verification_status"] == "reddedildi"
    assert rejected_data["is_verified"] is False
    assert rejected_data["is_published"] is False
    assert "kapı numarası" in rejected_data["rejection_reason"]

    # Esnaf adresini güncelleyince mağaza otomatik olarak yeniden 'beklemede' kuyruğuna döner
    resubmit_res = client.patch(
        "/api/v1/stores/me",
        json={"address": "Bahariye Caddesi No: 18/B Kadıköy"},
        headers=_auth_headers(esnaf_token),
    )
    assert resubmit_res.status_code == 200
    assert resubmit_res.json()["data"]["verification_status"] == "beklemede"
    assert resubmit_res.json()["data"]["rejection_reason"] is None
    assert "yeniden yönetici doğrulamasına" in resubmit_res.json()["message"].lower()

    # Admin mağazayı onaylar -> 'Doğrulanmış Esnaf' rozeti aktif olur ve vitrin yayına açılır
    approve_res = client.patch(
        f"/api/v1/admin/stores/{store_id}/verify",
        json={"status": "onaylandi", "admin_note": "Yerinde adres teyit edildi."},
        headers=_auth_headers(admin_token),
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()["data"]
    assert approved["verification_status"] == "onaylandi"
    assert approved["is_verified"] is True
    assert approved["verification_badge"]["label"] == "Doğrulanmış Esnaf"
    assert approved["verification_badge"]["badge_code"] == "verified_local_merchant"
    assert approved["is_published"] is True
    assert len(approved["verification_history"]) == 4

    # Bildirimler ve doğrulama geçmişi DB'de kayıtlı
    notif_count = len(
        db_session.scalars(
            select(Notification.id).where(Notification.user_id == esnaf_user.id)
        ).all()
    )
    assert notif_count == 2

    # Yayındaki vitrin artık herkese açık okunabilir
    pub_res = client.get(f"/api/v1/stores/{slug}")
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["verification_badge"]["label"] == "Doğrulanmış Esnaf"

    # Esnaf vitrini geçici olarak kapalı moda çekebilir -> herkese açık 404 döner
    close_res = client.patch(
        "/api/v1/stores/me/visibility",
        json={"is_published": False},
        headers=_auth_headers(esnaf_token),
    )
    assert close_res.status_code == 200
    assert close_res.json()["data"]["is_published"] is False

    closed_pub = client.get(f"/api/v1/stores/{slug}")
    assert closed_pub.status_code == 404
    assert "yayında değil" in closed_pub.json()["message"].lower()

    # Esnaf tekrar yayına alabilir
    reopen_res = client.patch(
        "/api/v1/stores/me/visibility",
        json={"is_published": True},
        headers=_auth_headers(esnaf_token),
    )
    assert reopen_res.status_code == 200
    assert reopen_res.json()["data"]["is_published"] is True
    assert client.get(f"/api/v1/stores/{slug}").status_code == 200


def test_public_storefront_counts_analytics_and_ttl_cache_invalidation(
    client: TestClient, db_session: Session
) -> None:
    """Herkese açık vitrin ürün sayaçlarını, analitik özetini, TTL önbelleğini ve cache invalidation'ı doğrular."""
    _, esnaf_token = _create_user_and_login(
        client, db_session, email="esnaf_c@pazarist.com", full_name="Kemal Usta", role="esnaf"
    )
    _, admin_token = _create_user_and_login(
        client, db_session, email="admin_c@pazarist.com", full_name="Admin C", role="admin"
    )

    create_res = client.post(
        "/api/v1/stores",
        json=_sample_store_payload(name="Kemal Hırdavat", tagline="İlk slogan"),
        headers=_auth_headers(esnaf_token),
    )
    assert create_res.status_code == 201
    store_id = create_res.json()["data"]["id"]
    slug = create_res.json()["data"]["slug"]

    # Admin onayı
    assert (
        client.patch(
            f"/api/v1/admin/stores/{store_id}/verify",
            json={"status": "onaylandi"},
            headers=_auth_headers(admin_token),
        ).status_code
        == 200
    )

    # Örnek kategori ve vitrin/arka_raf/taslak/silinmiş ürünler ekle
    category = Category(name="Hırdavat", slug="hirdavat", display_order=1, is_active=True)
    db_session.add(category)
    db_session.flush()

    db_session.add_all(
        [
            Product(
                store_id=store_id,
                category_id=category.id,
                name="Tornavida Seti",
                slug="tornavida-seti",
                price=Decimal("240.00"),
                stock_quantity=10,
                visibility_status="vitrin",
            ),
            Product(
                store_id=store_id,
                category_id=category.id,
                name="Pense",
                slug="pense",
                price=Decimal("180.00"),
                stock_quantity=6,
                visibility_status="vitrin",
            ),
            Product(
                store_id=store_id,
                category_id=category.id,
                name="Yedek Matkap Ucu (Arka Raf)",
                slug="yedek-matkap-ucu",
                price=Decimal("95.00"),
                stock_quantity=4,
                visibility_status="arka_raf",
            ),
            Product(
                store_id=store_id,
                category_id=category.id,
                name="Taslak Ürün",
                slug="taslak-urun",
                price=Decimal("50.00"),
                stock_quantity=1,
                visibility_status="taslak",
            ),
            Product(
                store_id=store_id,
                category_id=category.id,
                name="Silinmiş Ürün",
                slug="silinmis-urun",
                price=Decimal("10.00"),
                stock_quantity=0,
                visibility_status="vitrin",
                is_deleted=True,
            ),
        ]
    )
    db_session.commit()
    storefront_cache.clear()

    # 1. okuma -> cache miss, ardından cache'e yazılır
    first_get = client.get(f"/api/v1/stores/{slug}")
    assert first_get.status_code == 200
    first_data = first_get.json()["data"]
    assert first_data["tagline"] == "İlk slogan"
    assert first_data["location"]["short_label"] == "Caferağa, Kadıköy / İstanbul"
    assert first_data["product_counts"] == {
        "showcase_count": 2,
        "back_shelf_count": 1,
        "total_active_count": 3,
    }
    stats_after_first = storefront_cache.stats()
    assert stats_after_first["misses"] == 1
    assert stats_after_first["hits"] == 0

    # 2. okuma -> cache hit (hızlı okuma) ve görüntülenme sayacı yine artar
    second_get = client.get(f"/api/v1/stores/{slug}")
    assert second_get.status_code == 200
    assert second_get.json()["data"]["tagline"] == "İlk slogan"
    stats_after_second = storefront_cache.stats()
    assert stats_after_second["hits"] == 1

    # Herkese açık mağaza listesi sayfalama ve filtre testi (ayrıca cache'lenir)
    list_res = client.get("/api/v1/stores?page=1&limit=20&city=İstanbul")
    assert list_res.status_code == 200
    list_body = list_res.json()
    assert list_body["pagination"]["total_items"] == 1
    assert list_body["items"][0]["slug"] == slug
    assert list_body["items"][0]["product_counts"]["total_active_count"] == 3

    # Mağaza güncellendiğinde cache otomatik temizlenmeli (cache invalidation)
    patch_res = client.patch(
        "/api/v1/stores/me",
        json={"tagline": "Güncel taze slogan"},
        headers=_auth_headers(esnaf_token),
    )
    assert patch_res.status_code == 200
    assert storefront_cache.stats()["invalidations"] >= 1

    # Güncelleme sonrası okuma kesinlikle yeni veriyi getirmeli (bayat cache dönmemeli)
    after_patch_get = client.get(f"/api/v1/stores/{slug}")
    assert after_patch_get.status_code == 200
    assert after_patch_get.json()["data"]["tagline"] == "Güncel taze slogan"

    # Analitik özeti kontrolü (3 kez vitrin görüntülendi, 3 aktif ürünün 1'i arka raf = %33.33)
    analytics_res = client.get(
        "/api/v1/stores/me/analytics",
        headers=_auth_headers(esnaf_token),
    )
    assert analytics_res.status_code == 200
    analytics = analytics_res.json()["data"]
    assert analytics["store_id"] == store_id
    assert analytics["view_count"] == 3
    assert analytics["showcase_product_count"] == 2
    assert analytics["back_shelf_product_count"] == 1
    assert analytics["draft_product_count"] == 1
    assert analytics["total_active_product_count"] == 3
    assert analytics["back_shelf_ratio_percent"] == 33.33
    assert analytics["verification_status"] == "onaylandi"
    assert analytics["is_verified"] is True

    # Olmayan slug -> anlaşılır Türkçe 404
    missing_res = client.get("/api/v1/stores/olmayan-magaza-slug")
    assert missing_res.status_code == 404
    assert "bulunamadı" in missing_res.json()["message"].lower()


def test_ttl_cache_expiry_and_store_verification_indexes() -> None:
    """TTL önbellek süresi dolduğunda anahtarı düşürmeli ve DB indeksleri tanımlı olmalıdır."""
    cache = TTLCache(default_ttl_seconds=0.05, maxsize=4)
    cache.set("k1", {"name": "Deneme"})
    assert cache.get("k1") == {"name": "Deneme"}
    time.sleep(0.08)
    assert cache.get("k1") is None

    # DB indeks doğrulaması
    store_indexes = {idx.name for idx in Base.metadata.tables["stores"].indexes if idx.name}
    assert "ix_stores_slug" in store_indexes
    assert "ix_stores_owner_id" in store_indexes
    assert "ix_stores_location" in store_indexes
    assert "ix_stores_verification_published" in store_indexes

    verif_indexes = {
        idx.name for idx in Base.metadata.tables["store_verifications"].indexes if idx.name
    }
    assert "ix_store_verifications_store_created" in verif_indexes
    assert "ix_store_verifications_status" in verif_indexes
    assert "ix_store_verifications_reviewed_by" in verif_indexes


def test_frontend_store_api_client_exists_and_avoids_xss_sinks() -> None:
    """Ön yüz mağaza API istemci modülü mevcut olmalı ve XSS riskli DOM çağrısı içermemelidir."""
    stores_js = PROJECT_ROOT / "frontend" / "js" / "api" / "stores.js"
    assert stores_js.exists()
    content = stores_js.read_text(encoding="utf-8")
    assert "getStoreBySlug" in content
    assert "createStore" in content
    assert "updateMyStoreVisibility" in content
    assert "getMyStoreAnalytics" in content
    assert "innerHTML" not in content
    assert "document.write" not in content
