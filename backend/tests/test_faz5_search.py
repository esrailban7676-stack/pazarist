"""Faz 5 — Konum Bazlı Esnaf Keşfi ve Çok Kriterli Ürün Arama/Filtreleme Testleri."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session

from app.core.cache import location_cache, search_cache
from app.core.config import PROJECT_ROOT, get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.explain_search import run_explain_analysis
from app.db.seed import seed_database
from app.models.catalog import Category, Product
from app.models.location import Location
from app.models.store import Store
from app.models.user import User
from app.schemas.search import ProductSearchQuery, StoreDiscoverQuery
from app.services.search_service import (
    build_discover_stores_statement,
    build_product_search_statement,
)


def _create_user_and_login(
    client: TestClient,
    db_session: Session,
    *,
    email: str,
    full_name: str,
    role: str = "esnaf",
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

    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return user, res.json()["data"]["access_token"]


def _create_store(
    db_session: Session,
    *,
    owner_id: int,
    name: str,
    slug: str,
    city: str,
    district: str,
    neighborhood: str,
    tagline: str | None = None,
    offers_pickup: bool = True,
    offers_local_delivery: bool = False,
    verified: bool = True,
    published: bool = True,
    average_rating: Decimal = Decimal("4.50"),
    review_count: int = 10,
    logo_url: str | None = "/uploads/logos/store.webp",
) -> Store:
    store = Store(
        owner_id=owner_id,
        name=name,
        slug=slug,
        tagline=tagline,
        description="Detaylı gizli açıklama alanı",
        phone="0216 555 00 00",
        city=city,
        district=district,
        neighborhood=neighborhood,
        address="Örnek Mahalle Cad. No: 42",
        working_hours="09:00-19:00",
        offers_pickup=offers_pickup,
        offers_local_delivery=offers_local_delivery,
        verification_status="onaylandi" if verified else "beklemede",
        is_published=published,
        logo_url=logo_url,
        cover_url="/uploads/covers/cover.webp",
        average_rating=average_rating,
        review_count=review_count,
    )
    db_session.add(store)
    db_session.commit()
    db_session.refresh(store)
    return store


def _create_category(
    db_session: Session,
    *,
    name: str,
    slug: str,
    parent_id: int | None = None,
    display_order: int = 1,
    is_active: bool = True,
) -> Category:
    cat = Category(
        parent_id=parent_id,
        name=name,
        slug=slug,
        description=f"{name} açıklaması",
        display_order=display_order,
        is_active=is_active,
    )
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)
    return cat


def _create_product(
    db_session: Session,
    *,
    store_id: int,
    category_id: int,
    name: str,
    slug: str,
    price: Decimal,
    stock_quantity: int = 10,
    visibility_status: str = "vitrin",
    description: str | None = None,
    shelf_note: str | None = None,
    is_deleted: bool = False,
    created_at: datetime | None = None,
) -> Product:
    product = Product(
        store_id=store_id,
        category_id=category_id,
        name=name,
        slug=slug,
        description=description,
        price=price,
        stock_quantity=stock_quantity,
        low_stock_threshold=3,
        visibility_status=visibility_status,
        shelf_note=shelf_note,
        is_deleted=is_deleted,
    )
    if created_at is not None:
        product.created_at = created_at
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product


def _seed_marketplace_fixture(client: TestClient, db_session: Session) -> dict[str, object]:
    """Birden fazla il/ilçe/mahalle, mağaza, kategori ve ürün içeren zengin test veri seti kurar."""
    seed_database(db_session)

    # Pasif bir konum ekleyerek API tarafından filtrelendiğini doğrula
    db_session.add(
        Location(
            city="Kapalı İl",
            district="Deneme",
            neighborhood="Deneme",
            is_active=False,
        )
    )
    db_session.commit()

    u1, token1 = _create_user_and_login(
        client, db_session, email="esnaf1@pazarist.com", full_name="Ahmet Kırtasiye"
    )
    u2, token2 = _create_user_and_login(
        client, db_session, email="esnaf2@pazarist.com", full_name="Ayşe Züccaciye"
    )
    u3, _ = _create_user_and_login(
        client, db_session, email="esnaf3@pazarist.com", full_name="Mehmet Aktar"
    )
    u4, _ = _create_user_and_login(
        client, db_session, email="esnaf4@pazarist.com", full_name="Fatma Doğrulanmamış"
    )
    u5, _ = _create_user_and_login(
        client, db_session, email="esnaf5@pazarist.com", full_name="Ali Kapalı"
    )

    s_kadikoy_caferaga = _create_store(
        db_session,
        owner_id=u1.id,
        name="Moda Kırtasiye Atölyesi",
        slug="moda-kirtasiye-atolyesi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        tagline="El yapımı defterler ve yerel tasarım kalemler",
        offers_pickup=True,
        offers_local_delivery=True,
        verified=True,
        published=True,
        average_rating=Decimal("4.90"),
        review_count=48,
    )
    s_kadikoy_moda = _create_store(
        db_session,
        owner_id=u2.id,
        name="Mavi Porselen Züccaciye",
        slug="mavi-porselen-zuccaciye",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        tagline="Geleneksel seramik ve mutfak gereçleri",
        offers_pickup=True,
        offers_local_delivery=False,
        verified=True,
        published=True,
        average_rating=Decimal("4.20"),
        review_count=15,
    )
    s_ankara_kizilay = _create_store(
        db_session,
        owner_id=u3.id,
        name="Anadolu Aktar ve Baharat",
        slug="anadolu-aktar-ve-baharat",
        city="Ankara",
        district="Çankaya",
        neighborhood="Kızılay",
        tagline="Doğal bitki çayları ve taze baharatlar",
        offers_pickup=False,
        offers_local_delivery=True,
        verified=True,
        published=True,
        average_rating=Decimal("4.70"),
        review_count=30,
    )
    s_unverified_published = _create_store(
        db_session,
        owner_id=u4.id,
        name="Onay Bekleyen Butik",
        slug="onay-bekleyen-butik",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        tagline="Henüz onaylanmadı",
        offers_pickup=True,
        offers_local_delivery=True,
        verified=False,
        published=True,
        average_rating=Decimal("3.00"),
        review_count=1,
    )
    s_unpublished = _create_store(
        db_session,
        owner_id=u5.id,
        name="Kapalı Vitrin Dükkan",
        slug="kapali-vitrin-dukkan",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        tagline="Geçici kapalı",
        offers_pickup=True,
        offers_local_delivery=True,
        verified=True,
        published=False,
        average_rating=Decimal("5.00"),
        review_count=5,
    )

    # Kategoriler (üst + alt kategori dahil)
    cat_kirtasiye = db_session.query(Category).filter_by(slug="kirtasiye-ve-kitap").one()
    cat_defter = _create_category(
        db_session,
        name="Defter ve Ajanda",
        slug="defter-ve-ajanda",
        parent_id=cat_kirtasiye.id,
        display_order=1,
    )
    cat_zuccaciye = db_session.query(Category).filter_by(slug="zuccaciye-ve-ev-esyasi").one()
    cat_aktar = db_session.query(Category).filter_by(slug="aktar-ve-dogal-urunler").one()

    now = datetime.now(timezone.utc)

    p1 = _create_product(
        db_session,
        store_id=s_kadikoy_caferaga.id,
        category_id=cat_defter.id,
        name="El Dikişi Deri Defter",
        slug="el-dikisi-deri-defter",
        price=Decimal("180.00"),
        stock_quantity=12,
        visibility_status="vitrin",
        description="Kalın ivory kağıtlı el yapımı günlük defter",
        created_at=now - timedelta(days=3),
    )
    p2 = _create_product(
        db_session,
        store_id=s_kadikoy_caferaga.id,
        category_id=cat_kirtasiye.id,
        name="Arka Raf Seri Sonu Dolma Kalem",
        slug="arka-raf-seri-sonu-dolma-kalem",
        price=Decimal("95.00"),
        stock_quantity=2,
        visibility_status="arka_raf",
        description="Koleksiyon fazlası metal gövdeli kalem",
        shelf_note="Arka rafta %30 avantajlı son 2 adet",
        created_at=now - timedelta(days=1),
    )
    p3 = _create_product(
        db_session,
        store_id=s_kadikoy_caferaga.id,
        category_id=cat_kirtasiye.id,
        name="Tükenen Suluboya Seti",
        slug="tukenen-suluboya-seti",
        price=Decimal("240.00"),
        stock_quantity=0,
        visibility_status="vitrin",
        description="24 renkli sanatçı suluboya paleti",
        created_at=now - timedelta(hours=12),
    )
    # Taslak ve silinmiş ürünler arama sonuçlarında asla görünmemeli
    _create_product(
        db_session,
        store_id=s_kadikoy_caferaga.id,
        category_id=cat_kirtasiye.id,
        name="Gizli Taslak Defter",
        slug="gizli-taslak-defter",
        price=Decimal("50.00"),
        stock_quantity=5,
        visibility_status="taslak",
    )
    _create_product(
        db_session,
        store_id=s_kadikoy_caferaga.id,
        category_id=cat_kirtasiye.id,
        name="Silinmiş Kalem",
        slug="silinmis-kalem",
        price=Decimal("60.00"),
        stock_quantity=5,
        visibility_status="vitrin",
        is_deleted=True,
    )

    p4 = _create_product(
        db_session,
        store_id=s_kadikoy_moda.id,
        category_id=cat_zuccaciye.id,
        name="El Boyaması Seramik Kupa",
        slug="el-boyamasi-seramik-kupa",
        price=Decimal("320.00"),
        stock_quantity=8,
        visibility_status="vitrin",
        description="Moda atölyesinden özgün kahve kupası",
        created_at=now - timedelta(days=2),
    )
    p5 = _create_product(
        db_session,
        store_id=s_ankara_kizilay.id,
        category_id=cat_aktar.id,
        name="Organik Ihlamur Çayı 100g",
        slug="organik-ihlamur-cayi",
        price=Decimal("140.00"),
        stock_quantity=20,
        visibility_status="arka_raf",
        description="Yeni hasat doğal ıhlamur yaprağı",
        shelf_note="Kış öncesi mahalle fırsatı",
        created_at=now - timedelta(hours=2),
    )
    p6_unverified = _create_product(
        db_session,
        store_id=s_unverified_published.id,
        category_id=cat_kirtasiye.id,
        name="Onaysız Mağaza Defteri",
        slug="onaysiz-magaza-defteri",
        price=Decimal("75.00"),
        stock_quantity=5,
        visibility_status="vitrin",
        created_at=now - timedelta(hours=1),
    )
    _create_product(
        db_session,
        store_id=s_unpublished.id,
        category_id=cat_kirtasiye.id,
        name="Kapalı Mağaza Defteri",
        slug="kapali-magaza-defteri",
        price=Decimal("40.00"),
        stock_quantity=5,
        visibility_status="vitrin",
    )

    return {
        "tokens": {"esnaf1": token1, "esnaf2": token2},
        "stores": {
            "caferaga": s_kadikoy_caferaga,
            "moda": s_kadikoy_moda,
            "kizilay": s_ankara_kizilay,
            "unverified": s_unverified_published,
            "unpublished": s_unpublished,
        },
        "categories": {
            "kirtasiye": cat_kirtasiye,
            "defter": cat_defter,
            "zuccaciye": cat_zuccaciye,
            "aktar": cat_aktar,
        },
        "products": {
            "p1": p1,
            "p2": p2,
            "p3": p3,
            "p4": p4,
            "p5": p5,
            "p6_unverified": p6_unverified,
        },
    }


# ---------------------------------------------------------------------------
# 1. Konum Referansları ve TTL Önbellek Testleri
# ---------------------------------------------------------------------------


def test_locations_cities_districts_neighborhoods_and_ttl_cache(
    client: TestClient,
    db_session: Session,
) -> None:
    """İl/İlçe/Mahalle uç noktaları pasif konumları gizlemeli ve TTL önbellekle çalışmalıdır."""
    _seed_marketplace_fixture(client, db_session)

    # 1) Şehirler
    res_cities = client.get("/api/v1/locations/cities")
    assert res_cities.status_code == 200
    body = res_cities.json()
    assert body["success"] is True
    city_map = {item["city"]: item for item in body["data"]}
    assert "İstanbul" in city_map
    assert "Ankara" in city_map
    assert "Kapalı İl" not in city_map  # is_active=False
    assert len(city_map) == 81
    assert city_map["İstanbul"]["active_store_count"] == 2
    assert city_map["Ankara"]["active_store_count"] == 1

    # İkinci çağrı location_cache isabeti (hit) üretmeli
    stats_before = location_cache.stats()
    res_cities_cached = client.get("/api/v1/locations/cities")
    assert res_cities_cached.status_code == 200
    assert location_cache.stats()["hits"] == stats_before["hits"] + 1

    # 2) İlçeler
    res_districts = client.get("/api/v1/locations/districts", params={"city": "İstanbul"})
    assert res_districts.status_code == 200
    dist_map = {item["district"]: item for item in res_districts.json()["data"]}
    assert "Kadıköy" in dist_map
    assert dist_map["Kadıköy"]["active_store_count"] == 2
    assert dist_map["Kadıköy"]["neighborhood_count"] >= 3

    # 3) Mahalleler
    res_neigh = client.get(
        "/api/v1/locations/neighborhoods",
        params={"city": "İstanbul", "district": "Kadıköy"},
    )
    assert res_neigh.status_code == 200
    neigh_map = {item["neighborhood"]: item for item in res_neigh.json()["data"]}
    assert "Caferağa" in neigh_map
    assert "Moda" in neigh_map
    assert neigh_map["Caferağa"]["active_store_count"] == 1
    assert neigh_map["Moda"]["active_store_count"] == 1

    # Zorunlu parametre eksikse Türkçe 422 hatası
    res_missing = client.get("/api/v1/locations/districts")
    assert res_missing.status_code == 422
    assert res_missing.json()["success"] is False


# ---------------------------------------------------------------------------
# 2. Konum Bazlı Esnaf Keşfi ve SELECT * Yasağı Testleri
# ---------------------------------------------------------------------------


def test_discover_stores_filters_columns_pagination_and_cache_invalidation(
    client: TestClient,
    db_session: Session,
) -> None:
    """GET /api/v1/discover/stores konum, teslimat, arama, minimal sütun ve önbellek kurallarına uymalıdır."""
    fixture = _seed_marketplace_fixture(client, db_session)
    token1 = fixture["tokens"]["esnaf1"]

    executed_sql: list[str] = []

    def _capture_sql(_conn, _cursor, statement, _params, _context, _executemany):
        executed_sql.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", _capture_sql)
    try:
        res = client.get(
            "/api/v1/discover/stores",
            params={
                "city": "İstanbul",
                "district": "Kadıköy",
                "neighborhood": "Caferağa",
                "delivery_type": "yerel_teslimat",
                "q": "Kırtasiye",
            },
        )
    finally:
        event.remove(engine, "before_cursor_execute", _capture_sql)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["total_count"] == 1
    assert body["total_pages"] == 1
    assert body["empty_suggestion"] is None
    assert len(body["items"]) == 1

    store_item = body["items"][0]
    assert store_item["name"] == "Moda Kırtasiye Atölyesi"
    assert store_item["slug"] == "moda-kirtasiye-atolyesi"
    assert store_item["is_verified"] is True
    assert store_item["verification_badge"]["label"] == "Doğrulanmış Esnaf"
    assert store_item["active_product_count"] == 3  # 2 vitrin + 1 arka_raf (taslak ve silinmiş hariç)
    assert store_item["showcase_product_count"] == 2
    assert store_item["back_shelf_product_count"] == 1
    assert store_item["logo_url"] == "/uploads/logos/store.webp"
    assert Decimal(str(store_item["average_rating"])) == Decimal("4.90")
    assert "description" not in store_item
    assert "address" not in store_item
    assert "phone" not in store_item

    # SELECT * ve gereksiz ağır sütunların SQL'de bulunmadığını doğrula
    store_selects = [sql for sql in executed_sql if "FROM stores" in sql and "count(" not in sql.lower()]
    assert len(store_selects) == 1
    assert "stores.*" not in store_selects[0]
    assert "stores.description" not in store_selects[0]
    assert "stores.address" not in store_selects[0]
    assert "stores.phone" not in store_selects[0]

    # Aktif filtre etiketleri (chips) mobil çekmeceyle uyumlu olmalı
    chip_keys = {chip["key"] for chip in body["active_filter_chips"]}
    assert {"city", "district", "neighborhood", "delivery_type", "q"}.issubset(chip_keys)

    # Önbellek isabeti (cache hit) kontrolü
    hits_before = search_cache.stats()["hits"]
    res_cached = client.get(
        "/api/v1/discover/stores",
        params={
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "delivery_type": "yerel_teslimat",
            "q": "Kırtasiye",
        },
    )
    assert res_cached.status_code == 200
    assert search_cache.stats()["hits"] == hits_before + 1

    # Mağaza güncellemesi yapıldığında search_cache otomatik temizlenmeli
    patch_res = client.patch(
        "/api/v1/stores/me",
        headers={"Authorization": f"Bearer {token1}"},
        json={"tagline": "Yenilenmiş yerel kırtasiye atölyesi"},
    )
    assert patch_res.status_code == 200

    res_after_update = client.get(
        "/api/v1/discover/stores",
        params={
            "city": "İstanbul",
            "district": "Kadıköy",
            "neighborhood": "Caferağa",
            "q": "Yenilenmiş",
        },
    )
    assert res_after_update.status_code == 200
    assert res_after_update.json()["total_count"] == 1

    # verified_only=false olduğunda yayındaki doğrulanmamış mağaza da gelir, kapalı mağaza asla gelmez
    res_all_pub = client.get(
        "/api/v1/discover/stores",
        params={"city": "İstanbul", "district": "Kadıköy", "verified_only": False},
    )
    assert res_all_pub.status_code == 200
    slugs = {item["slug"] for item in res_all_pub.json()["items"]}
    assert "onay-bekleyen-butik" in slugs
    assert "kapali-vitrin-dukkan" not in slugs

    # Boş sonuçta yönlendirici Türkçe empty_suggestion dönmeli
    res_empty = client.get(
        "/api/v1/discover/stores",
        params={"city": "Bursa", "district": "Nilüfer", "neighborhood": "Görükle"},
    )
    assert res_empty.status_code == 200
    empty_body = res_empty.json()
    assert empty_body["total_count"] == 0
    assert empty_body["items"] == []
    assert empty_body["empty_suggestion"] is not None
    assert "mahalle" in empty_body["empty_suggestion"].lower()


# ---------------------------------------------------------------------------
# 3. Çok Kriterli Ürün Arama, Sıralama Beyaz Listesi, Güvenlik ve Sayfalama Testleri
# ---------------------------------------------------------------------------


def test_search_products_multi_criteria_filters_and_sorting(
    client: TestClient,
    db_session: Session,
) -> None:
    """Çoklu filtre kombinasyonları, alt kategori kapsaması ve beyaz liste sıralamaları eksiksiz çalışmalıdır."""
    fixture = _seed_marketplace_fixture(client, db_session)
    cat_kirtasiye = fixture["categories"]["kirtasiye"]

    # 1) Üst kategori + il/ilçe + fiyat aralığı + stokta olanlar + artan fiyat sıralaması
    res = client.get(
        "/api/v1/search/products",
        params={
            "city": "İstanbul",
            "district": "Kadıköy",
            "category_id": cat_kirtasiye.id,
            "min_price": "80.00",
            "max_price": "200.00",
            "visibility": "all",
            "in_stock_only": True,
            "sort": "price_asc",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["total_count"] == 2
    assert body["total_pages"] == 1
    # Artan fiyat sırası: 95 TL (Arka Raf Dolma Kalem) -> 180 TL (El Dikişi Deri Defter - alt kategori!)
    names = [item["name"] for item in body["items"]]
    assert names == ["Arka Raf Seri Sonu Dolma Kalem", "El Dikişi Deri Defter"]
    assert body["applied_filters"]["category_name"] == "Kırtasiye ve Kitap"
    assert body["empty_suggestion"] is None

    # 2) Azalan fiyat sıralaması (`price_desc`)
    res_desc = client.get(
        "/api/v1/search/products",
        params={"city": "İstanbul", "sort": "price_desc"},
    )
    assert res_desc.status_code == 200
    prices_desc = [Decimal(str(item["price"])) for item in res_desc.json()["items"]]
    assert prices_desc == sorted(prices_desc, reverse=True)
    assert prices_desc[0] == Decimal("320.00")

    # 3) Mağaza puanına göre sıralama (`rating_desc`): Caferağa (4.90) -> Kızılay (4.70) -> Moda (4.20)
    res_rating = client.get("/api/v1/search/products", params={"sort": "rating_desc"})
    assert res_rating.status_code == 200
    rating_items = res_rating.json()["items"]
    assert len(rating_items) == 5  # Yalnızca doğrulanmış ve yayındaki mağazaların aktif ürünleri
    assert rating_items[0]["store"]["slug"] == "moda-kirtasiye-atolyesi"
    assert rating_items[-1]["store"]["slug"] == "mavi-porselen-zuccaciye"

    # 4) Yalnızca Arka Raftan Sergile (`visibility=arka_raf`) + yerel teslimat (`delivery_type=yerel_teslimat`)
    res_back_shelf = client.get(
        "/api/v1/search/products",
        params={"visibility": "arka_raf", "delivery_type": "yerel_teslimat"},
    )
    assert res_back_shelf.status_code == 200
    back_items = res_back_shelf.json()["items"]
    assert len(back_items) == 2
    assert all(item["visibility_status"] == "arka_raf" for item in back_items)

    # 5) Anahtar kelime (`q`) ürün adı + arka raf notu + açıklama eşleşmesi
    res_q = client.get("/api/v1/search/products", params={"q": "mahalle fırsatı"})
    assert res_q.status_code == 200
    assert res_q.json()["total_count"] == 1
    assert res_q.json()["items"][0]["slug"] == "organik-ihlamur-cayi"

    # 6) Taslak, silinmiş, kapalı mağaza ve doğrulanmamış mağaza ürünleri varsayılan aramada görünmez
    # Aynı anda N+1 olmadığını ve SELECT * kullanılmadığını SQLAlchemy olay dinleyicisiyle doğrula
    executed_sql: list[str] = []

    def _capture_sql(_conn, _cursor, statement, _params, _context, _executemany):
        executed_sql.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", _capture_sql)
    try:
        res_default = client.get("/api/v1/search/products")
    finally:
        event.remove(engine, "before_cursor_execute", _capture_sql)

    assert res_default.status_code == 200
    assert len(executed_sql) <= 5  # count + products + selectinload(categories, stores, images) -> N+1 yok
    assert all("SELECT *" not in sql.upper() for sql in executed_sql)
    slugs = {item["slug"] for item in res_default.json()["items"]}
    assert "gizli-taslak-defter" not in slugs
    assert "silinmis-kalem" not in slugs
    assert "kapali-magaza-defteri" not in slugs
    assert "onaysiz-magaza-defteri" not in slugs

    # verified_store_only=false ise yayındaki onaysız mağaza ürünü görünür
    res_unverified = client.get(
        "/api/v1/search/products",
        params={"verified_store_only": False},
    )
    assert "onaysiz-magaza-defteri" in {item["slug"] for item in res_unverified.json()["items"]}


def test_search_products_validation_security_sql_injection_and_pagination(
    client: TestClient,
    db_session: Session,
) -> None:
    """Fiyat aralığı hatası, sort beyaz listesi, SQLi/XSS denemeleri ve sayfalama sınırları doğrulanmalıdır."""
    fixture = _seed_marketplace_fixture(client, db_session)
    token1 = fixture["tokens"]["esnaf1"]
    cat_kirtasiye = fixture["categories"]["kirtasiye"]

    # 1) min_price > max_price anlaşılır Türkçe hata ile reddedilmeli
    res_bad_price = client.get(
        "/api/v1/search/products",
        params={"min_price": "500.00", "max_price": "100.00"},
    )
    assert res_bad_price.status_code == 422
    bad_body = res_bad_price.json()
    assert bad_body["success"] is False
    combined = " ".join(item["message"] for item in bad_body["details"]).lower()
    assert "minimum fiyat" in combined
    assert "maksimum" in combined

    # 2) Sıralama beyaz listesi ihlali (SQL injection denemesi) 422 ile reddedilmeli
    for bad_sort in (
        "price; DROP TABLE products--",
        "created_at DESC, (SELECT 1)",
        "popular",
    ):
        res_bad_sort = client.get("/api/v1/search/products", params={"sort": bad_sort})
        assert res_bad_sort.status_code == 422
        assert res_bad_sort.json()["success"] is False

    # 3) extra="forbid" — tanımsız sorgu parametresi 422 ile reddedilmeli
    res_extra = client.get(
        "/api/v1/search/products",
        params={"unknown_injection_param": "1=1"},
    )
    assert res_extra.status_code == 422

    # 4) q > 100 karakter reddedilmeli
    res_long_q = client.get("/api/v1/search/products", params={"q": "a" * 101})
    assert res_long_q.status_code == 422

    # 5) SQL Injection ve LIKE joker karakter denemeleri güvenli ve parametreli işlenmeli
    for sqli_payload in (
        "' OR '1'='1",
        "%; DROP TABLE products; --",
        "\" UNION SELECT * FROM users --",
        "_",
    ):
        res_sqli = client.get("/api/v1/search/products", params={"q": sqli_payload})
        assert res_sqli.status_code == 200
        sqli_body = res_sqli.json()
        assert sqli_body["total_count"] == 0
        assert sqli_body["items"] == []
        assert sqli_body["empty_suggestion"] is not None

    # '%' joker karakteri kaçışlandığı için tüm 5 ürünü değil, yalnızca notunda '%30' geçen 1 ürünü döndürmeli
    res_percent = client.get("/api/v1/search/products", params={"q": "%"})
    assert res_percent.status_code == 200
    assert res_percent.json()["total_count"] == 1
    assert res_percent.json()["items"][0]["slug"] == "arka-raf-seri-sonu-dolma-kalem"

    # 6) XSS denemesi sanitize edilmeli (HTML/script etiketi yanıta sızmamalı)
    res_xss = client.get(
        "/api/v1/search/products",
        params={"q": "<script>alert(1)</script>Defter"},
    )
    assert res_xss.status_code == 200
    xss_body = res_xss.json()
    assert "<script>" not in str(xss_body["applied_filters"]["q"])
    assert xss_body["applied_filters"]["q"] == "Defter"
    assert xss_body["total_count"] == 1

    # 7) Sayfalama sınır testleri
    res_p1 = client.get("/api/v1/search/products", params={"page": 1, "limit": 2, "sort": "price_asc"})
    assert res_p1.status_code == 200
    p1_body = res_p1.json()
    assert p1_body["total_count"] == 5
    assert p1_body["total_pages"] == 3
    assert len(p1_body["items"]) == 2
    assert p1_body["pagination"]["has_next"] is True
    assert p1_body["pagination"]["has_prev"] is False

    res_p3 = client.get("/api/v1/search/products", params={"page": 3, "limit": 2, "sort": "price_asc"})
    assert res_p3.status_code == 200
    p3_body = res_p3.json()
    assert len(p3_body["items"]) == 1
    assert p3_body["pagination"]["has_next"] is False
    assert p3_body["pagination"]["has_prev"] is True

    assert client.get("/api/v1/search/products", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/search/products", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/search/products", params={"limit": 51}).status_code == 422

    # 8) Ürün oluşturma sonrası arama önbelleği (search_cache) otomatik geçersiz kılınmalı
    warm = client.get("/api/v1/search/products", params={"q": "TazeKalemOzel"})
    assert warm.status_code == 200
    assert warm.json()["total_count"] == 0

    create_res = client.post(
        "/api/v1/stores/me/products",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "category_id": cat_kirtasiye.id,
            "name": "TazeKalemOzel 0.7mm",
            "price": "115.00",
            "stock_quantity": 7,
            "visibility_status": "vitrin",
        },
    )
    assert create_res.status_code == 201

    after_create = client.get("/api/v1/search/products", params={"q": "TazeKalemOzel"})
    assert after_create.status_code == 200
    assert after_create.json()["total_count"] == 1


# ---------------------------------------------------------------------------
# 4. Bileşik İndeksler, Alembic 0004 ve EXPLAIN Analizi Testleri
# ---------------------------------------------------------------------------


def test_composite_indexes_migration_and_explain_plan(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Bileşik konum/ürün indeksleri mevcut olmalı, Alembic 0004 upgrade/downgrade çalışmalı ve EXPLAIN indeksleri kullanmalıdır."""
    fixture = _seed_marketplace_fixture(client, db_session)
    cat_defter = fixture["categories"]["defter"]

    # 1) SQLAlchemy metadata indeks kontrolü
    store_indexes = {idx.name: [c.name for c in idx.columns] for idx in Base.metadata.tables["stores"].indexes}
    product_indexes = {idx.name: [c.name for c in idx.columns] for idx in Base.metadata.tables["products"].indexes}
    assert store_indexes.get("ix_stores_location_published") == [
        "city",
        "district",
        "neighborhood",
        "is_published",
    ]
    assert product_indexes.get("ix_products_cat_vis_price_stock") == [
        "category_id",
        "visibility_status",
        "price",
        "stock_quantity",
    ]

    # 2) EXPLAIN QUERY PLAN ile iki bileşik indeksin aktif kullanıldığını doğrula
    explain_report = run_explain_analysis(db_session, category_id=cat_defter.id)
    discover_plan = " ".join(str(row) for row in explain_report["discover_stores"])
    catalog_plan = " ".join(str(row) for row in explain_report["search_products_catalog"])
    combined_plan = " ".join(str(row) for row in explain_report["search_products_combined"])
    assert "ix_stores_location_published" in discover_plan
    assert "ix_products_cat_vis_price_stock" in catalog_plan
    assert (
        "ix_stores_location_published" in combined_plan
        or "ix_products_cat_vis_price_stock" in combined_plan
    )

    # 3) MySQL/MariaDB diyalektinde derlenen SQL'de SELECT * olmadığını ve parametreli bind kullanıldığını doğrula
    discover_compiled = str(
        build_discover_stores_statement(
            StoreDiscoverQuery(city="İstanbul", district="Kadıköy", neighborhood="Caferağa")
        ).compile(dialect=mysql.dialect())
    )
    product_compiled = str(
        build_product_search_statement(
            db_session,
            query=ProductSearchQuery(
                category_id=1,
                visibility="vitrin",
                min_price=Decimal("50.00"),
                max_price=Decimal("500.00"),
                in_stock_only=True,
                sort="price_asc",
            ),
        ).compile(dialect=mysql.dialect())
    )
    assert "SELECT *" not in discover_compiled.upper()
    assert "SELECT *" not in product_compiled.upper()
    assert "ORDER BY products.price ASC" in product_compiled

    # 4) Alembic 0004 upgrade/downgrade döngüsü
    migration_db = tmp_path / "alembic_faz5.db"
    db_url = f"sqlite:///{migration_db.as_posix()}"
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.attributes["configure_logger"] = False

    monkeypatch.setenv("DATABASE_URL", db_url)
    get_settings.cache_clear()
    try:
        command.upgrade(alembic_cfg, "head")
        eng = create_engine(db_url)
        try:
            insp = inspect(eng)
            st_idx_names = {idx["name"] for idx in insp.get_indexes("stores")}
            pr_idx_names = {idx["name"] for idx in insp.get_indexes("products")}
            assert "ix_stores_location_published" in st_idx_names
            assert "ix_products_cat_vis_price_stock" in pr_idx_names
        finally:
            eng.dispose()

        command.downgrade(alembic_cfg, "0003_add_store_verifications")
        eng2 = create_engine(db_url)
        try:
            insp2 = inspect(eng2)
            st_idx_after = {idx["name"] for idx in insp2.get_indexes("stores")}
            pr_idx_after = {idx["name"] for idx in insp2.get_indexes("products")}
            assert "ix_stores_location_published" not in st_idx_after
            assert "ix_products_cat_vis_price_stock" not in pr_idx_after
        finally:
            eng2.dispose()
    finally:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        get_settings.cache_clear()


def test_frontend_debounce_and_search_modules_exist_and_avoid_xss_sinks() -> None:
    """Ön yüz debounce ve arama modülleri >= 300 ms debounce + AbortController içermeli ve XSS sink kullanmamalıdır."""
    debounce_path = PROJECT_ROOT / "frontend" / "js" / "utils" / "debounce.js"
    search_path = PROJECT_ROOT / "frontend" / "js" / "api" / "search.js"
    config_path = PROJECT_ROOT / "frontend" / "js" / "config.js"

    assert debounce_path.exists()
    assert search_path.exists()

    debounce_src = debounce_path.read_text(encoding="utf-8")
    search_src = search_path.read_text(encoding="utf-8")
    config_src = config_path.read_text(encoding="utf-8")

    assert "MIN_SEARCH_DEBOUNCE_MS = 300" in debounce_src
    assert "AbortController" in debounce_src
    assert "createDebouncedAbortable" in search_src
    assert "LOCATION_ENDPOINTS" in config_src
    assert "DISCOVER_ENDPOINTS" in config_src
    assert "SEARCH_ENDPOINTS" in config_src

    for src in (debounce_src, search_src):
        assert "innerHTML" not in src
        assert "outerHTML" not in src
        assert "document.write" not in src
        assert "eval(" not in src
