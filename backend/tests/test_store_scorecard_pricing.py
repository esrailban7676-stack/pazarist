"""Oturum 1 — Dükkân konusu/etiketleri, Dükkân Karnesi, stok durumu ve fiyat güncelliği testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.cache import search_cache, storefront_cache
from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, Product, ProductPriceHistory
from app.models.commerce import Order, OrderItem
from app.models.store import Store
from app.models.user import User
from app.services.scorecard_service import format_member_for_label


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def _seed_categories_and_users(db: Session) -> dict[str, object]:
    pw_hash = hash_password("TestSifre!123")
    esnaf_1 = User(
        email="esnaf1_o1@pazarist.test",
        password_hash=pw_hash,
        full_name="Kemal Esnaf",
        role="esnaf",
        is_active=True,
    )
    esnaf_2 = User(
        email="esnaf2_o1@pazarist.test",
        password_hash=pw_hash,
        full_name="Ayşe Esnaf",
        role="esnaf",
        is_active=True,
    )
    musteri = User(
        email="musteri_o1@pazarist.test",
        password_hash=pw_hash,
        full_name="Zeynep Komşu",
        role="musteri",
        is_active=True,
    )
    db.add_all([esnaf_1, esnaf_2, musteri])
    db.flush()

    cat_active = Category(
        name="Kırtasiye ve Kitap",
        slug="kirtasiye-ve-kitap-o1",
        is_active=True,
    )
    cat_inactive = Category(
        name="Pasif Kategori",
        slug="pasif-kategori-o1",
        is_active=False,
    )
    db.add_all([cat_active, cat_inactive])
    db.commit()
    return {
        "esnaf_1": esnaf_1,
        "esnaf_2": esnaf_2,
        "musteri": musteri,
        "cat_active": cat_active,
        "cat_inactive": cat_inactive,
    }


def _store_payload(cat_id: int, **overrides) -> dict:
    data = {
        "name": "Moda Kırtasiye",
        "primary_category_id": cat_id,
        "sale_highlights": ["Dolma Kalem", "dolma kalem", "  Özel Defter  "],
        "tagline": "30 yıllık kırtasiye",
        "city": "İstanbul",
        "district": "Kadıköy",
        "neighborhood": "Moda",
        "address": "Moda Cad. No: 42",
    }
    data.update(overrides)
    return data


def test_store_category_and_sale_highlights_validation(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_categories_and_users(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    cat_active: Category = fx["cat_active"]  # type: ignore[assignment]
    cat_inactive: Category = fx["cat_inactive"]  # type: ignore[assignment]

    # Geçersiz / var olmayan kategori -> 422
    res_missing_cat = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(999999),
    )
    assert res_missing_cat.status_code == 422

    # Pasif kategori -> 422
    res_inactive_cat = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(cat_inactive.id),
    )
    assert res_inactive_cat.status_code == 422

    # 9 etiket -> 422
    res_9_tags = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(
            cat_active.id,
            sale_highlights=[f"Etiket {i}" for i in range(1, 10)],
        ),
    )
    assert res_9_tags.status_code == 422

    # 1 karakterlik etiket -> 422
    res_short_tag = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(cat_active.id, sale_highlights=["A"]),
    )
    assert res_short_tag.status_code == 422

    # <script> içeren etiket -> 422
    res_xss_tag = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(cat_active.id, sale_highlights=["<script>alert(1)</script>"]),
    )
    assert res_xss_tag.status_code == 422

    # Geçerli mağaza: tekrar eden etiketler büyük/küçük harf gözetmeden tekilleştirilir
    res_ok = client.post(
        "/api/v1/stores",
        headers=_auth_header(esnaf_1),
        json=_store_payload(cat_active.id),
    )
    assert res_ok.status_code == 201
    data = res_ok.json()["data"]
    assert data["primary_category_id"] == cat_active.id
    assert data["sale_highlights"] == ["Dolma Kalem", "Özel Defter"]


def test_price_history_freshness_fake_discount_and_stock_status(
    client: TestClient, db_session: Session
) -> None:
    fx = _seed_categories_and_users(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    cat_active: Category = fx["cat_active"]  # type: ignore[assignment]

    store = Store(
        owner_id=esnaf_1.id,
        primary_category_id=cat_active.id,
        sale_highlights=["Defter", "Kalem"],
        name="Moda Test Dükkân",
        slug="moda-test-dukkan-o1",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. 10",
        verification_status="onaylandi",
        is_published=True,
    )
    db_session.add(store)
    db_session.commit()

    # Ürün oluştur (stok=2, eşik=3 -> az_kaldi)
    res_prod = client.post(
        "/api/v1/stores/me/products",
        headers=_auth_header(esnaf_1),
        json={
            "category_id": cat_active.id,
            "name": "Bakır Kalemlik",
            "price": "500.00",
            "stock_quantity": 2,
            "low_stock_threshold": 3,
            "visibility_status": "vitrin",
        },
    )
    assert res_prod.status_code == 201
    prod_data = res_prod.json()["data"]
    pid = prod_data["id"]
    assert prod_data["stock_status"] == "az_kaldi"
    assert prod_data["price_freshness"] == "guncel"

    # Aynı fiyatla güncelleme -> product_price_history satırı yazılmaz
    res_same = client.patch(
        f"/api/v1/stores/me/products/{pid}",
        headers=_auth_header(esnaf_1),
        json={"price": "500.00", "stock_quantity": 0},
    )
    assert res_same.status_code == 200
    assert res_same.json()["data"]["stock_status"] == "tukendi"
    count_0 = db_session.scalar(
        select(func.count(ProductPriceHistory.id)).where(ProductPriceHistory.product_id == pid)
    )
    assert count_0 == 0

    # Gerçek fiyat değişimi -> geçmiş satırı yazılır
    res_diff = client.patch(
        f"/api/v1/stores/me/products/{pid}",
        headers=_auth_header(esnaf_1),
        json={"price": "600.00", "stock_quantity": 10},
    )
    assert res_diff.status_code == 200
    assert res_diff.json()["data"]["stock_status"] == "stokta"
    count_1 = db_session.scalar(
        select(func.count(ProductPriceHistory.id)).where(ProductPriceHistory.product_id == pid)
    )
    assert count_1 == 1

    # Sahte indirim koruması: 2 gün önce 600'e çıkarılıp bugün 550'ye düşürülen fiyat
    # (en az 7 gün geçerli kalmış önceki fiyat yoksa "down" indirim olarak gösterilmez)
    db_row = db_session.scalars(select(Product).where(Product.id == pid)).first()
    assert db_row is not None
    now = utc_now()
    db_row.created_at = now - timedelta(days=3)
    pph_row = db_session.scalars(
        select(ProductPriceHistory).where(ProductPriceHistory.product_id == pid)
    ).first()
    assert pph_row is not None
    pph_row.changed_at = now - timedelta(days=2)
    db_session.commit()

    res_fake = client.patch(
        f"/api/v1/stores/me/products/{pid}",
        headers=_auth_header(esnaf_1),
        json={"price": "550.00"},
    )
    assert res_fake.status_code == 200
    assert res_fake.json()["data"]["price_trend"]["direction"] == "flat"
    assert res_fake.json()["data"]["price_trend"]["percent"] == 0.0

    # Fiyat güncelliği eşikleri: 20 gün -> kontrol_edilmeli, 50 gün -> eski
    db_row.price_updated_at = now - timedelta(days=20)
    db_session.commit()
    res_check = client.get(f"/api/v1/products/{pid}")
    assert res_check.status_code == 200
    assert res_check.json()["data"]["price_freshness"] == "kontrol_edilmeli"

    db_row.price_updated_at = now - timedelta(days=50)
    db_session.commit()
    res_old = client.get(f"/api/v1/products/{pid}")
    assert res_old.status_code == 200
    assert res_old.json()["data"]["price_freshness"] == "eski"

    # stale-prices ve confirm-price uç noktaları
    res_stale = client.get(
        "/api/v1/stores/me/products/stale-prices",
        headers=_auth_header(esnaf_1),
    )
    assert res_stale.status_code == 200
    assert len(res_stale.json()["items"]) == 1

    res_confirm = client.post(
        f"/api/v1/stores/me/products/{pid}/confirm-price",
        headers=_auth_header(esnaf_1),
    )
    assert res_confirm.status_code == 200
    assert res_confirm.json()["data"]["price_freshness"] == "guncel"

    # Herkese açık price-history?days=30 (maks 90)
    res_hist = client.get(f"/api/v1/products/{pid}/price-history?days=30")
    assert res_hist.status_code == 200
    assert res_hist.json()["data"]["days"] == 30
    res_hist_invalid = client.get(f"/api/v1/products/{pid}/price-history?days=120")
    assert res_hist_invalid.status_code == 422


def test_store_scorecard_and_discover_sort_preferred(
    client: TestClient, db_session: Session
) -> None:
    storefront_cache.clear()
    search_cache.clear()
    fx = _seed_categories_and_users(db_session)
    esnaf_1: User = fx["esnaf_1"]  # type: ignore[assignment]
    esnaf_2: User = fx["esnaf_2"]  # type: ignore[assignment]
    musteri: User = fx["musteri"]  # type: ignore[assignment]
    cat_active: Category = fx["cat_active"]  # type: ignore[assignment]
    now = utc_now()

    # Üyelik süresi etiketleri
    assert "haftadır" in format_member_for_label(now - timedelta(days=21), now=now)
    assert "aydır" in format_member_for_label(now - timedelta(days=150), now=now)
    assert "1 yıl" in format_member_for_label(now - timedelta(days=640), now=now)

    # Store 1: eski, yüksek puanlı, çok siparişli
    s1 = Store(
        owner_id=esnaf_1.id,
        primary_category_id=cat_active.id,
        sale_highlights=["Kalem", "Defter"],
        name="Gözde Kırtasiye",
        slug="gozde-kirtasiye-o1",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. 1",
        verification_status="onaylandi",
        is_published=True,
        average_rating=Decimal("4.90"),
        review_count=40,
        view_count=2000,
        created_at=now - timedelta(days=400),
    )
    # Store 2: yeni (14 günlük -> "Yeni Esnaf"), az siparişli
    s2 = Store(
        owner_id=esnaf_2.id,
        primary_category_id=cat_active.id,
        sale_highlights=["Boya"],
        name="Yeni Atölye",
        slug="yeni-atolye-o1",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. 2",
        verification_status="onaylandi",
        is_published=True,
        average_rating=Decimal("4.20"),
        review_count=2,
        view_count=50,
        created_at=now - timedelta(days=14),
    )
    db_session.add_all([s1, s2])
    db_session.flush()

    p1 = Product(
        store_id=s1.id,
        category_id=cat_active.id,
        name="Defter",
        slug="defter-o1",
        price=Decimal("320.00"),
        price_updated_at=now,
        stock_quantity=10,
        visibility_status="vitrin",
    )
    db_session.add(p1)
    db_session.flush()
    for i in range(3):
        ord_row = Order(
            order_number=f"PZR-O1-{i}",
            user_id=musteri.id,
            store_id=s1.id,
            delivery_method="magazadan_teslim",
            total_amount=Decimal("320.00"),
            status="tamamlandi",
        )
        db_session.add(ord_row)
        db_session.flush()
        db_session.add(
            OrderItem(
                order_id=ord_row.id,
                product_id=p1.id,
                product_name_snapshot=p1.name,
                visibility_snapshot="vitrin",
                unit_price_snapshot=Decimal("320.00"),
                quantity=1,
                line_total=Decimal("320.00"),
            )
        )
    db_session.commit()

    # GET /api/v1/stores/{slug} scorecard
    res_s1 = client.get(f"/api/v1/stores/{s1.slug}")
    assert res_s1.status_code == 200
    sc1 = res_s1.json()["data"]["scorecard"]
    assert sc1 is not None
    assert 0 <= sc1["preference_score"] <= 100
    assert sc1["completed_order_count"] == 3
    assert sc1["repeat_customer_ratio"] == 1.0
    assert sc1["primary_category"]["id"] == cat_active.id

    res_s2 = client.get(f"/api/v1/stores/{s2.slug}")
    assert res_s2.status_code == 200
    sc2 = res_s2.json()["data"]["scorecard"]
    assert sc2["preference_label"] == "Yeni Esnaf"

    # sort=preferred -> s1 önde
    res_pref = client.get(
        f"/api/v1/discover/stores?category_id={cat_active.id}&sort=preferred"
    )
    assert res_pref.status_code == 200
    items = res_pref.json()["items"]
    assert len(items) == 2
    assert items[0]["slug"] == s1.slug
    assert items[0]["scorecard"]["preference_score"] >= items[1]["scorecard"]["preference_score"]
