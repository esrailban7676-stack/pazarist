"""Faz 20 — Ustanın Hikâyesi Zanaat Kartları ve Bilinçli Komşu Profili testleri."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.cache import featured_stories_cache_key, store_stories_cache_key, story_cache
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


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (64, 64), color=(180, 90, 40))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _seed_faz20_fixture(db: Session) -> dict[str, object]:
    pw_hash = hash_password("TestSifre!123")
    esnaf_1 = User(
        email="esnaf1_f20@pazarist.test",
        password_hash=pw_hash,
        full_name="Ahmet Bakırcı",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_f20@pazarist.test",
        password_hash=pw_hash,
        full_name="Mehmet Çömlekçi",
        role="esnaf",
        is_active=True,
    )
    musteri = User(
        email="musteri_f20@pazarist.test",
        password_hash=pw_hash,
        full_name="Zeynep Komşu",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf_1, esnaf_2, musteri])
    db.flush()

    store_1 = Store(
        owner_id=esnaf_1.id,
        name="Ahmet Usta Bakır Atölyesi",
        slug="ahmet-usta-bakir-atolyesi",
        city="İstanbul",
        district="Fatih",
        neighborhood="Süleymaniye",
        address="Bakırcılar Çarşısı No:12",
        verification_status="onaylandi",
        is_published=True,
        offers_pickup=True,
        offers_local_delivery=True,
    )
    store_2 = Store(
        owner_id=esnaf_2.id,
        name="Mehmet Usta Çömlek Evi",
        slug="mehmet-usta-comlek-evi",
        city="İstanbul",
        district="Üsküdar",
        neighborhood="Kuzguncuk",
        address="İcadiye Cad. No:5",
        verification_status="onaylandi",
        is_published=True,
        offers_pickup=True,
        offers_local_delivery=False,
    )
    db.add_all([store_1, store_2])
    db.flush()

    cat = Category(name="El Sanatları", slug="el-sanatlari-f20", is_active=True)
    db.add(cat)
    db.flush()

    prod_1 = Product(
        store_id=store_1.id,
        category_id=cat.id,
        name="El Dövmesi Bakır Cezve",
        slug="el-dovmesi-bakir-cezve-f20",
        description="Geleneksel yöntemlerle elde dövülmüş bakır cezve.",
        price=Decimal("450.00"),
        stock_quantity=4,
        visibility_status="arka_raf",
    )
    prod_2 = Product(
        store_id=store_2.id,
        category_id=cat.id,
        name="El Yapımı Toprak Güveç",
        slug="el-yapimi-toprak-guvec-f20",
        description="Doğal kilden fırınlanmış toprak güveç.",
        price=Decimal("320.00"),
        stock_quantity=3,
        visibility_status="vitrin",
    )
    db.add_all([prod_1, prod_2])
    db.commit()

    return {
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "musteri": musteri,
        "store_1": store_1,
        "store_2": store_2,
        "prod_1": prod_1,
        "prod_2": prod_2,
    }


def test_faz20_tables_and_indexes_exist(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert "craft_stories" in tables
    assert "neighbor_badges" in tables

    story_indexes = {idx["name"] for idx in inspector.get_indexes("craft_stories")}
    assert "ix_craft_stories_store_pub_created" in story_indexes
    assert "ix_craft_stories_pub_created" in story_indexes
    assert "ix_craft_stories_product_id" in story_indexes

    badge_indexes = {idx["name"] for idx in inspector.get_indexes("neighbor_badges")}
    assert "ix_neighbor_badges_user_id" in badge_indexes


def test_craft_stories_crud_idor_image_and_cache(
    client: TestClient, db_session: Session
) -> None:
    story_cache.clear()
    fx = _seed_faz20_fixture(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = fx["esnaf_2"]  # type: ignore[assignment]
    musteri: User = fx["musteri"]  # type: ignore[assignment]
    store_1: Store = fx["store_1"]  # type: ignore[assignment]
    prod_1: Product = fx["prod_1"]  # type: ignore[assignment]
    prod_2: Product = fx["prod_2"]  # type: ignore[assignment]

    # Müşteri hikâye oluşturamaz (RBAC 403)
    res_forbidden = client.post(
        "/api/v1/stores/me/stories",
        headers=_auth_header(musteri),
        json={
            "title": "Yetkisiz Hikâye",
            "story_text": "Bu hikâye müşteri rolü tarafından oluşturulamamalıdır.",
        },
    )
    assert res_forbidden.status_code == 403

    # Başka mağazanın ürününe hikâye bağlanamaz (IDOR 403)
    res_idor_prod = client.post(
        "/api/v1/stores/me/stories",
        headers=_auth_header(esnaf_1),
        json={
            "title": "Başka Ürün Bağlama Denemesi",
            "story_text": "Başka mağazanın ürününe bağlama girişimi reddedilmelidir.",
            "product_id": prod_2.id,
        },
    )
    assert res_idor_prod.status_code == 403

    # Esnaf kendi ürünüyle zanaat hikâyesi oluşturur
    res_create = client.post(
        "/api/v1/stores/me/stories",
        headers=_auth_header(esnaf_1),
        json={
            "title": "35 Yıllık Çekiç İzinin Öyküsü",
            "story_text": "Her bir bakır cezve 1.200 çekiç darbesiyle elde şekillendirilir ve kalaylanır.",
            "care_tip": "Elde ılık suyla yıkayın, sert tel sünger kullanmayın.",
            "years_of_craft": 35,
            "product_id": prod_1.id,
            "is_published": True,
        },
    )
    assert res_create.status_code == 201
    story_data = res_create.json()["data"]
    story_id = story_data["id"]
    assert story_data["product_name"] == prod_1.name
    assert story_data["years_of_craft"] == 35

    # Sahte uzantılı dosya yükleme reddedilir (400)
    res_bad_img = client.post(
        f"/api/v1/stores/me/stories/{story_id}/image",
        headers=_auth_header(esnaf_1),
        files={"file": ("evil.php.jpg", b"<?php echo 'hack'; ?>", "image/jpeg")},
    )
    assert res_bad_img.status_code == 400

    # Geçerli PNG yükleme -> EXIF temizlenmiş WebP olarak kaydedilir
    res_good_img = client.post(
        f"/api/v1/stores/me/stories/{story_id}/image",
        headers=_auth_header(esnaf_1),
        files={"file": ("cezve.png", _make_png_bytes(), "image/png")},
    )
    assert res_good_img.status_code == 200
    image_url = res_good_img.json()["data"]["image_url"]
    assert image_url.startswith(f"/uploads/stories/{store_1.id}/")
    assert image_url.endswith("_story.webp")

    # Herkese açık mağaza hikâyeleri ve öne çıkan hikâyeler TTL önbellekli çalışır
    res_pub_store = client.get(f"/api/v1/stores/{store_1.slug}/stories?page=1&limit=10")
    assert res_pub_store.status_code == 200
    assert len(res_pub_store.json()["items"]) == 1
    assert story_cache.get(store_stories_cache_key(slug=store_1.slug, page=1, limit=10)) is not None

    res_featured = client.get("/api/v1/stories/featured?page=1&limit=10")
    assert res_featured.status_code == 200
    assert len(res_featured.json()["items"]) == 1
    assert story_cache.get(featured_stories_cache_key(page=1, limit=10)) is not None

    # Başka esnaf hikâyeyi güncelleyemez veya silemez (IDOR 403)
    res_idor_patch = client.patch(
        f"/api/v1/stores/me/stories/{story_id}",
        headers=_auth_header(esnaf_2),
        json={"title": "Yetkisiz Güncelleme"},
    )
    assert res_idor_patch.status_code == 403

    res_idor_del = client.delete(
        f"/api/v1/stores/me/stories/{story_id}",
        headers=_auth_header(esnaf_2),
    )
    assert res_idor_del.status_code == 403

    # Esnaf hikâyeyi taslağa çeker -> cache temizlenir ve herkese açık listeden düşer
    res_patch = client.patch(
        f"/api/v1/stores/me/stories/{story_id}",
        headers=_auth_header(esnaf_1),
        json={"is_published": False},
    )
    assert res_patch.status_code == 200
    assert story_cache.get(store_stories_cache_key(slug=store_1.slug, page=1, limit=10)) is None

    res_pub_after_unpub = client.get(f"/api/v1/stores/{store_1.slug}/stories?page=1&limit=10")
    assert res_pub_after_unpub.status_code == 200
    assert len(res_pub_after_unpub.json()["items"]) == 0

    # Esnaf kendi listesinde taslağı görür
    res_me_list = client.get("/api/v1/stores/me/stories?page=1&limit=10", headers=_auth_header(esnaf_1))
    assert res_me_list.status_code == 200
    assert len(res_me_list.json()["items"]) == 1

    # Esnaf hikâyeyi siler
    res_del = client.delete(f"/api/v1/stores/me/stories/{story_id}", headers=_auth_header(esnaf_1))
    assert res_del.status_code == 200


def test_conscious_neighbor_profile_badges_and_stats(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_faz20_fixture(db_session)
    musteri: User = fx["musteri"]  # type: ignore[assignment]
    store_1: Store = fx["store_1"]  # type: ignore[assignment]
    prod_1: Product = fx["prod_1"]  # type: ignore[assignment]

    # Oturumsuz erişim 401
    res_unauth = client.get("/api/v1/profile/me/neighbor-summary")
    assert res_unauth.status_code == 401

    # Başlangıçta rozet kazanılmamış
    res_initial = client.get("/api/v1/profile/me/neighbor-summary", headers=_auth_header(musteri))
    assert res_initial.status_code == 200
    data0 = res_initial.json()["data"]
    assert data0["earned_badges_count"] == 0
    assert data0["total_badges_count"] == 4

    # 1) 72 Saat Bekleme Listesi'nden vazgeçme -> Bilinçli Karar Verici
    db_session.add(
        WaitlistItem(
            user_id=musteri.id,
            product_id=prod_1.id,
            initial_price=Decimal("450.00"),
            status="vazgecildi",
            unlock_at=utc_now(),
            decided_at=utc_now(),
        )
    )
    # 2) Gel-Al yerel sipariş + Tamir/Bakım ürünü -> Mahalle Dostu & Onarım Savunucusu
    order = Order(
        order_number="PZR-F20-0001",
        user_id=musteri.id,
        store_id=store_1.id,
        delivery_method="magazadan_teslim",
        total_amount=Decimal("200.00"),
        status="tamamlandi",
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            order_id=order.id,
            product_id=prod_1.id,
            product_name_snapshot="Bakır Cezve Kalay Tamir ve Bakım",
            visibility_snapshot="vitrin",
            unit_price_snapshot=Decimal("200.00"),
            quantity=1,
            line_total=Decimal("200.00"),
        )
    )
    db_session.commit()

    res_updated = client.get("/api/v1/profile/me/neighbor-summary", headers=_auth_header(musteri))
    assert res_updated.status_code == 200
    data1 = res_updated.json()["data"]
    assert data1["earned_badges_count"] == 3
    assert Decimal(str(data1["stats"]["estimated_saved_amount"])) == Decimal("450.00")
    assert data1["stats"]["pickup_orders_count"] == 1
    assert data1["stats"]["repair_preference_count"] == 1

    badges_by_code = {b["badge_code"]: b for b in data1["badges"]}
    assert badges_by_code["bilincli_karar_verici"]["is_earned"] is True
    assert badges_by_code["mahalle_dostu"]["is_earned"] is True
    assert badges_by_code["onarim_savunucusu"]["is_earned"] is True
    assert badges_by_code["dayanisma_komsusu"]["is_earned"] is False


def test_faz20_security_no_select_star_no_innerhtml_and_explain(db_session: Session) -> None:
    root = Path(__file__).resolve().parents[2]
    checked_backend = [
        root / "backend/app/services/story_service.py",
        root / "backend/app/services/neighbor_profile_service.py",
        root / "backend/app/routers/stories.py",
        root / "backend/app/routers/profile.py",
    ]
    for path in checked_backend:
        content = path.read_text(encoding="utf-8")
        assert "SELECT *" not in content.upper()

    checked_frontend = [
        root / "frontend/js/pages/komsuProfilim.js",
        root / "frontend/js/pages/magaza.js",
        root / "frontend/js/pages/esnafPanel.js",
        root / "frontend/js/api/stories.js",
        root / "frontend/js/api/profile.js",
    ]
    for path in checked_frontend:
        content = path.read_text(encoding="utf-8")
        assert "innerHTML" not in content

    # EXPLAIN QUERY PLAN doğrulaması (craft_stories indeks kullanımı)
    plan_rows = db_session.execute(
        text(
            "EXPLAIN QUERY PLAN SELECT id, title FROM craft_stories "
            "WHERE store_id = 1 AND is_published = 1 ORDER BY created_at DESC"
        )
    ).all()
    plan_text = " ".join(str(r) for r in plan_rows)
    assert "ix_craft_stories_store_pub_created" in plan_text
