"""Faz 8 — Esnaf-Müşteri Soru/Cevap, Doğrulanmış Değerlendirme/Yorumlar ve Bildirim Merkezi testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.cache import store_slug_cache_key, storefront_cache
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


def _seed_engagement_fixture(db: Session) -> dict[str, object]:
    password_hash = hash_password("TestSifre!123")
    admin = User(
        email="admin_f8@pazarist.test",
        password_hash=password_hash,
        full_name="Sistem Yöneticisi",
        role="admin",
        is_active=True,
    )
    musteri_1 = User(
        email="musteri1_f8@pazarist.test",
        password_hash=password_hash,
        full_name="Ayşe Kaya",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2_f8@pazarist.test",
        password_hash=password_hash,
        full_name="Can Yılmaz",
        role="musteri",
        is_active=True,
    )
    esnaf_1 = User(
        email="esnaf1_f8@pazarist.test",
        password_hash=password_hash,
        full_name="Hasan Usta",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f8@pazarist.test",
        password_hash=password_hash,
        full_name="Elif Hanım",
        role="esnaf",
        is_active=True,
    )
    db.add_all([admin, musteri_1, musteri_2, esnaf_1, esnaf_2])
    db.flush()

    category = Category(name="Ev & Dekorasyon", slug="ev-dekorasyon-f8", is_active=True)
    db.add(category)
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Moda Bakır Atölyesi",
        slug="moda-bakir-atolyesi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 42",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi",
        is_published=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Kuzguncuk Doğal Mum",
        slug="kuzguncuk-dogal-mum",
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

    product_1 = Product(
        store_id=store_1.id,
        category_id=category.id,
        name="El Dövmesi Bakır Cezve",
        slug="el-dovmesi-bakir-cezve-f8",
        price=Decimal("450.00"),
        stock_quantity=10,
        low_stock_threshold=3,
        visibility_status="arka_raf",
        is_deleted=False,
    )
    product_2 = Product(
        store_id=store_2.id,
        category_id=category.id,
        name="Balmumu Kavanoz Mum",
        slug="balmumu-kavanoz-mum-f8",
        price=Decimal("180.00"),
        stock_quantity=8,
        low_stock_threshold=2,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db.add_all([product_1, product_2])
    db.flush()

    order_completed = Order(
        order_number="PZR-20261216-100001",
        user_id=musteri_1.id,
        store_id=store_1.id,
        delivery_method="magazadan_teslim",
        pickup_code="PZR-4821",
        total_amount=Decimal("450.00"),
        status="tamamlandi",
    )
    order_pending = Order(
        order_number="PZR-20261216-100002",
        user_id=musteri_1.id,
        store_id=store_1.id,
        delivery_method="magazadan_teslim",
        pickup_code="PZR-4822",
        total_amount=Decimal("450.00"),
        status="beklemede",
    )
    order_completed_2 = Order(
        order_number="PZR-20261216-100003",
        user_id=musteri_2.id,
        store_id=store_1.id,
        delivery_method="yerel_teslimat",
        delivery_address="Moda Mah. Bahariye Sok. No: 3",
        total_amount=Decimal("450.00"),
        status="tamamlandi",
    )
    db.add_all([order_completed, order_pending, order_completed_2])
    db.flush()

    for ord_obj in (order_completed, order_pending, order_completed_2):
        db.add(
            OrderItem(
                order_id=ord_obj.id,
                product_id=product_1.id,
                product_name_snapshot=product_1.name,
                visibility_snapshot=product_1.visibility_status,
                unit_price_snapshot=product_1.price,
                quantity=1,
                line_total=product_1.price,
            )
        )

    db.commit()
    return {
        "admin": admin,
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "store_1": store_1,
        "store_2": store_2,
        "product_1": product_1,
        "product_2": product_2,
        "order_completed": order_completed,
        "order_pending": order_pending,
        "order_completed_2": order_completed_2,
    }


def test_faz8_engagement_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.bind)

    q_indexes = {idx["name"] for idx in inspector.get_indexes("questions")}
    assert "ix_questions_store_status" in q_indexes
    assert "ix_questions_product_public" in q_indexes

    r_indexes = {idx["name"] for idx in inspector.get_indexes("reviews")}
    assert "ix_reviews_store_created" in r_indexes

    n_indexes = {idx["name"] for idx in inspector.get_indexes("notifications")}
    assert "ix_notifications_user_read_created" in n_indexes


def test_faz8_qa_flow_xss_and_ownership(client: TestClient, db_session: Session) -> None:
    data = _seed_engagement_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    esnaf_1: User = data["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = data["esnaf_2"]  # type: ignore[assignment]
    product_1: Product = data["product_1"]  # type: ignore[assignment]

    # Müşteri XSS içerikli soru gönderir -> script etiketi temizlenir, esnafa bildirim gider
    create_resp = client.post(
        f"/api/v1/products/{product_1.id}/questions",
        headers=_auth_header(musteri_1),
        json={
            "question_text": "<script>alert('xss')</script>Bu cezvenin iç kalayı el işçiliği ile mi yapıldı?",
        },
    )
    assert create_resp.status_code == 201
    q_data = create_resp.json()["data"]
    assert "<script" not in q_data["question_text"]
    assert "alert('xss')" not in q_data["question_text"]
    assert q_data["status"] == "yanit_bekleyen"
    assert q_data["is_public"] is False
    question_id = q_data["id"]

    # Yanıtlanmamış soru herkese açık ürün sorularında görünmez
    public_before = client.get(f"/api/v1/products/{product_1.id}/questions")
    assert public_before.status_code == 200
    assert public_before.json()["items"] == []

    # Esnaf bekleyen soruları filtreler
    merchant_list = client.get(
        "/api/v1/stores/me/questions?status=yanit_bekleyen",
        headers=_auth_header(esnaf_1),
    )
    assert merchant_list.status_code == 200
    assert len(merchant_list.json()["items"]) == 1

    # Başka esnaf bu soruyu yanıtlayamaz (IDOR / 403)
    other_answer = client.patch(
        f"/api/v1/stores/me/questions/{question_id}/answer",
        headers=_auth_header(esnaf_2),
        json={"answer_text": "Yetkisiz yanıt denemesi.", "is_public": True},
    )
    assert other_answer.status_code == 403

    # Mağaza sahibi esnaf soruyu herkese açık olarak yanıtlar
    answer_resp = client.patch(
        f"/api/v1/stores/me/questions/{question_id}/answer",
        headers=_auth_header(esnaf_1),
        json={
            "answer_text": "<img src=x onerror=alert(1)>Evet, tamamen el işçiliği ile kalaylanmıştır.",
            "is_public": True,
        },
    )
    assert answer_resp.status_code == 200
    answered = answer_resp.json()["data"]
    assert answered["status"] == "yanitlandi"
    assert answered["is_public"] is True
    assert "<img" not in answered["answer_text"]
    assert "onerror" not in answered["answer_text"]

    # Herkese açık ürün sorularında artık görünür
    public_after = client.get(f"/api/v1/products/{product_1.id}/questions")
    assert public_after.status_code == 200
    assert len(public_after.json()["items"]) == 1

    # Müşteri kendi sorularını /api/v1/questions/me üzerinden takip eder
    my_questions = client.get("/api/v1/questions/me", headers=_auth_header(musteri_1))
    assert my_questions.status_code == 200
    assert len(my_questions.json()["items"]) == 1
    assert my_questions.json()["items"][0]["status"] == "yanitlandi"

    # Müşteriye question_answered bildirimi gitmiş olmalı
    cust_notifs = client.get("/api/v1/notifications", headers=_auth_header(musteri_1))
    assert cust_notifs.status_code == 200
    assert any(
        n["notification_type"] == "question_answered" for n in cust_notifs.json()["items"]
    )


def test_faz8_verified_reviews_rating_cache_and_moderation(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_engagement_fixture(db_session)
    admin: User = data["admin"]  # type: ignore[assignment]
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = data["musteri_2"]  # type: ignore[assignment]
    store_1: Store = data["store_1"]  # type: ignore[assignment]
    order_completed: Order = data["order_completed"]  # type: ignore[assignment]
    order_pending: Order = data["order_pending"]  # type: ignore[assignment]
    order_completed_2: Order = data["order_completed_2"]  # type: ignore[assignment]

    # Tamamlanmamış siparişe yorum engellenir
    pending_resp = client.post(
        f"/api/v1/orders/{order_pending.id}/review",
        headers=_auth_header(musteri_1),
        json={"rating": 5, "comment": "Henüz teslim almadım ama güzel görünüyor."},
    )
    assert pending_resp.status_code == 409
    assert "Tamamlandı" in pending_resp.json()["message"]

    # Başka müşterinin siparişine yorum engellenir (IDOR)
    idor_resp = client.post(
        f"/api/v1/orders/{order_completed.id}/review",
        headers=_auth_header(musteri_2),
        json={"rating": 4, "comment": "Başkasının siparişine yorum denemesi."},
    )
    assert idor_resp.status_code == 403

    # Vitrin önbelleğini önceden ısıt
    cache_key = store_slug_cache_key(store_1.slug)
    storefront_cache.set(cache_key, {"slug": store_1.slug})
    assert storefront_cache.get(cache_key) is not None

    # İlk tamamlanmış siparişe 5 yıldız yorum (XSS payload temizlenmeli)
    rev1_resp = client.post(
        f"/api/v1/orders/{order_completed.id}/review",
        headers=_auth_header(musteri_1),
        json={
            "rating": 5,
            "comment": "<b>Harika</b> işçilik, tam zamanında teslim aldım.",
        },
    )
    assert rev1_resp.status_code == 201
    rev1 = rev1_resp.json()["data"]
    assert "<b>" not in rev1["comment"]
    # Önbellek temizlenmiş olmalı
    assert storefront_cache.get(cache_key) is None

    # Aynı siparişe mükerrer yorum engellenir
    dup_resp = client.post(
        f"/api/v1/orders/{order_completed.id}/review",
        headers=_auth_header(musteri_1),
        json={"rating": 4, "comment": "İkinci kez yorum yapmayı deniyorum."},
    )
    assert dup_resp.status_code == 409

    # İkinci tamamlanmış siparişe 3 yıldız yorum -> ortalama 4.00 olmalı
    rev2_resp = client.post(
        f"/api/v1/orders/{order_completed_2.id}/review",
        headers=_auth_header(musteri_2),
        json={"rating": 3, "comment": "Ürün güzel ama paketleme daha özenli olabilirdi."},
    )
    assert rev2_resp.status_code == 201
    rev2_id = rev2_resp.json()["data"]["id"]

    # Mağaza yorumları özet + yıldız dağılımı + puan filtresi
    list_all = client.get(f"/api/v1/stores/{store_1.slug}/reviews")
    assert list_all.status_code == 200
    body = list_all.json()
    assert body["summary"]["average_rating"] == 4.0
    assert body["summary"]["review_count"] == 2
    assert len(body["items"]) == 2
    dist_map = {d["stars"]: d["count"] for d in body["summary"]["distribution"]}
    assert dist_map[5] == 1
    assert dist_map[3] == 1
    assert dist_map[4] == 0

    list_5_star = client.get(f"/api/v1/stores/{store_1.slug}/reviews?rating=5")
    assert list_5_star.status_code == 200
    assert len(list_5_star.json()["items"]) == 1

    # Admin moderasyonla 3 yıldızlı yorumu kaldırır -> ortalama tekrar 5.00 olmalı
    storefront_cache.set(cache_key, {"slug": store_1.slug})
    del_resp = client.delete(
        f"/api/v1/admin/reviews/{rev2_id}",
        headers=_auth_header(admin),
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["data"]["average_rating"] == 5.0
    assert del_resp.json()["data"]["review_count"] == 1
    assert storefront_cache.get(cache_key) is None


def test_faz8_notifications_hooks_read_and_idor(
    client: TestClient,
    db_session: Session,
) -> None:
    data = _seed_engagement_fixture(db_session)
    musteri_1: User = data["musteri_1"]  # type: ignore[assignment]
    musteri_2: User = data["musteri_2"]  # type: ignore[assignment]
    esnaf_1: User = data["esnaf_1"]  # type: ignore[assignment]
    product_1: Product = data["product_1"]  # type: ignore[assignment]

    # 1. Esnaf stoğu kritik eşiğe (3) düşürdüğünde low_stock bildirimi üretilir
    stock_resp = client.patch(
        f"/api/v1/stores/me/products/{product_1.id}/stock",
        headers=_auth_header(esnaf_1),
        json={"stock_quantity": 2},
    )
    assert stock_resp.status_code == 200

    esnaf_notifs = client.get("/api/v1/notifications", headers=_auth_header(esnaf_1))
    assert esnaf_notifs.status_code == 200
    items = esnaf_notifs.json()["items"]
    assert any(n["notification_type"] == "low_stock" for n in items)
    low_stock_item = next(n for n in items if n["notification_type"] == "low_stock")
    assert low_stock_item["category"] == "stock"
    assert low_stock_item["icon"] == "alert-triangle"
    assert low_stock_item["relative_time"] == "Az önce"

    # 2. Süresi dolmuş 72 saat bekleme listesi kaydı için otomatik hatırlatma bildirimi
    expired_waitlist = WaitlistItem(
        user_id=musteri_1.id,
        product_id=product_1.id,
        initial_price=product_1.price,
        status="beklemede",
        unlock_at=utc_now() - timedelta(minutes=5),
    )
    db_session.add(expired_waitlist)
    db_session.commit()

    unread_count_resp = client.get(
        "/api/v1/notifications/unread-count",
        headers=_auth_header(musteri_1),
    )
    assert unread_count_resp.status_code == 200
    assert unread_count_resp.json()["data"]["unread_count"] >= 1

    cust_notifs = client.get(
        "/api/v1/notifications?unread_only=true",
        headers=_auth_header(musteri_1),
    )
    assert cust_notifs.status_code == 200
    cust_items = cust_notifs.json()["items"]
    assert any(n["notification_type"] == "waitlist_unlocked" for n in cust_items)
    first_notif_id = cust_items[0]["id"]

    # 3. Başka kullanıcı bildirimi okundu işaretleyemez (IDOR -> 403)
    idor_read = client.patch(
        f"/api/v1/notifications/{first_notif_id}/read",
        headers=_auth_header(musteri_2),
    )
    assert idor_read.status_code == 403

    # 4. Sahibi tekil bildirimi ve ardından tümünü okundu işaretler
    read_one = client.patch(
        f"/api/v1/notifications/{first_notif_id}/read",
        headers=_auth_header(musteri_1),
    )
    assert read_one.status_code == 200
    assert read_one.json()["data"]["is_read"] is True

    read_all = client.patch(
        "/api/v1/notifications/read-all",
        headers=_auth_header(musteri_1),
    )
    assert read_all.status_code == 200

    unread_after = client.get(
        "/api/v1/notifications/unread-count",
        headers=_auth_header(musteri_1),
    )
    assert unread_after.status_code == 200
    assert unread_after.json()["data"]["unread_count"] == 0
