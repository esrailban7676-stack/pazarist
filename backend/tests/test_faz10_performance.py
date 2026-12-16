"""Faz 10 — Veritabanı İndeks/EXPLAIN, Önbellek (Caching) ve Sayfalama Performans Testleri."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.cache import category_cache, search_cache, store_slug_cache_key, storefront_cache
from app.core.security import create_access_token, hash_password
from app.models.catalog import Category, Product
from app.models.store import Store
from app.models.user import User


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
    )[0]
    return {"Authorization": f"Bearer {token}"}


def test_critical_queries_use_indexes_via_explain(db_session: Session) -> None:
    """Kritik arama, keşif, vitrin ve sipariş sorgularında indeks kullanımını EXPLAIN QUERY PLAN ile doğrular."""
    explain_queries = [
        (
            "Mağaza keşif (city, district, verification_status)",
            "EXPLAIN QUERY PLAN SELECT id, name FROM stores "
            "WHERE verification_status = 'onaylandi' AND is_published = 1 AND city = 'İstanbul' AND district = 'Kadıköy'",
        ),
        (
            "Vitrin ürün listesi (store_id, visibility_status)",
            "EXPLAIN QUERY PLAN SELECT id, name, price FROM products "
            "WHERE store_id = 1 AND visibility_status = 'vitrin' AND is_deleted = 0",
        ),
        (
            "Kategori bazlı ürün arama (category_id)",
            "EXPLAIN QUERY PLAN SELECT id, name FROM products "
            "WHERE category_id = 1 AND is_deleted = 0",
        ),
        (
            "Müşteri siparişleri (user_id, status)",
            "EXPLAIN QUERY PLAN SELECT id, order_number FROM orders "
            "WHERE user_id = 1 AND status = 'beklemede'",
        ),
    ]

    for label, sql in explain_queries:
        rows = db_session.execute(text(sql)).fetchall()
        plan_text = " ".join(str(r) for r in rows).upper()
        assert "INDEX" in plan_text, f"{label} sorgusu indeks kullanmıyor: {plan_text}"


def test_cache_hit_and_write_invalidation_and_pagination_limit(
    client: TestClient,
    db_session: Session,
) -> None:
    """Önbellek isabet/temizleme davranışını ve maksimum sayfalama limitini (50) doğrular."""
    pw_hash = hash_password("PerfTest!123")
    esnaf = User(
        email="esnaf_perf@pazarist.com",
        password_hash=pw_hash,
        full_name="Perf Esnaf",
        role="esnaf",
        is_active=True,
    )
    admin = User(
        email="admin_perf@pazarist.com",
        password_hash=pw_hash,
        full_name="Perf Admin",
        role="admin",
        is_active=True,
    )
    db_session.add_all([esnaf, admin])
    db_session.flush()

    cat = Category(name="Doğal Sabun", slug="dogal-sabun-perf", is_active=True)
    db_session.add(cat)
    db_session.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Perf Sabun Evi",
        slug="perf-sabun-evi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. 9",
        verification_status="onaylandi",
        is_published=True,
    )
    db_session.add(store)
    db_session.flush()

    product = Product(
        store_id=store.id,
        category_id=cat.id,
        name="Zeytinyağlı Defne Sabunu",
        slug="zeytinyagli-defne-sabunu-perf",
        price=Decimal("95.00"),
        stock_quantity=12,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db_session.add(product)
    db_session.commit()

    # 1. Storefront cache hit + write invalidation
    r1 = client.get(f"/api/v1/stores/{store.slug}")
    assert r1.status_code == 200
    assert storefront_cache.get(store_slug_cache_key(store.slug)) is not None

    patch_res = client.patch(
        "/api/v1/stores/me",
        headers=_auth_header(esnaf),
        json={"description": "Güncellenmiş doğal sabun atölyesi açıklaması."},
    )
    assert patch_res.status_code == 200
    assert storefront_cache.get(store_slug_cache_key(store.slug)) is None

    # 2. Category cache hit + admin write invalidation
    c1 = client.get("/api/v1/categories?view=tree")
    assert c1.status_code == 200
    assert len(category_cache._store) >= 1

    new_cat = client.post(
        "/api/v1/admin/categories",
        headers=_auth_header(admin),
        json={"name": "Bitkisel Yağlar"},
    )
    assert new_cat.status_code == 201
    assert len(category_cache._store) == 0

    # 3. Search cache hit
    s1 = client.get("/api/v1/search/products?q=Defne")
    assert s1.status_code == 200
    assert len(search_cache._store) >= 1

    # 4. Zorunlu sayfalama maks. limit=50 doğrulaması
    over_limit = client.get("/api/v1/search/products?page=1&limit=51")
    assert over_limit.status_code == 422
