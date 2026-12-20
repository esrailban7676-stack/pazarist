"""Faz 19 — Askıda Mahalle Sosyal Dayanışma ve Yerel Topluluk Koleksiyonları Testleri."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.cache import collection_cache
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.catalog import Category, Product
from app.models.community import SuspendedItem
from app.models.store import Store
from app.models.user import User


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
    return user, login_res.json()["data"]["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_store_and_product(
    db_session: Session,
    *,
    owner: User,
    store_name: str = "Moda Kırtasiye",
    slug: str = "moda-kirtasiye",
    city: str = "İstanbul",
    district: str = "Kadıköy",
    neighborhood: str = "Caferağa",
    product_name: str = "İlkokul Kırtasiye Seti",
    stock_quantity: int = 10,
    is_suspendable: bool = True,
) -> tuple[Store, Product]:
    store = Store(
        owner_id=owner.id,
        name=store_name,
        slug=slug,
        city=city,
        district=district,
        neighborhood=neighborhood,
        address="Moda Cad. No:12",
        verification_status="onaylandi",
        is_published=True,
        offers_pickup=True,
        offers_local_delivery=True,
    )
    db_session.add(store)
    db_session.flush()

    cat = db_session.scalar(select(Category).where(Category.slug == "kirtasiye"))
    if cat is None:
        cat = Category(name="Kırtasiye", slug="kirtasiye", is_active=True)
        db_session.add(cat)
        db_session.flush()

    product = Product(
        store_id=store.id,
        category_id=cat.id,
        name=product_name,
        slug=f"{slug}-urun",
        description="Temel kırtasiye seti",
        price=Decimal("150.00"),
        stock_quantity=stock_quantity,
        low_stock_threshold=2,
        visibility_status="vitrin",
        is_suspendable=is_suspendable,
        is_deleted=False,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(store)
    db_session.refresh(product)
    return store, product


def test_suspend_product_atomic_stock_and_non_suspendable_rejection(
    client: TestClient, db_session: Session
) -> None:
    merchant, merchant_token = _create_user_and_login(
        client, db_session, email="esnaf1@example.com", full_name="Esnaf Ahmet", role="esnaf"
    )
    _donor, donor_token = _create_user_and_login(
        client, db_session, email="bagisci1@example.com", full_name="Ayşe Yılmaz", role="musteri"
    )

    _store, suspendable_prod = _seed_store_and_product(
        db_session, owner=merchant, stock_quantity=5, is_suspendable=True
    )

    # Askıya uygun olmayan ürün reddedilmeli
    cat = db_session.scalar(select(Category).where(Category.slug == "kirtasiye"))
    assert cat is not None
    non_susp = Product(
        store_id=suspendable_prod.store_id,
        category_id=cat.id,
        name="Özel Sipariş Tablo",
        slug="ozel-siparis-tablo",
        price=Decimal("500.00"),
        stock_quantity=3,
        visibility_status="vitrin",
        is_suspendable=False,
        is_deleted=False,
    )
    db_session.add(non_susp)
    db_session.commit()
    db_session.refresh(non_susp)

    bad_res = client.post(
        "/api/v1/askida",
        json={"product_id": non_susp.id, "quantity": 1, "is_anonymous": True},
        headers=_auth_headers(donor_token),
    )
    assert bad_res.status_code == 400

    # Askıya uygun ürünü anonim bırakma -> stok atomik düşmeli
    ok_res = client.post(
        "/api/v1/askida",
        json={"product_id": suspendable_prod.id, "quantity": 2, "is_anonymous": True},
        headers=_auth_headers(donor_token),
    )
    assert ok_res.status_code == 201
    data = ok_res.json()["data"]
    assert data["quantity_total"] == 2
    assert data["quantity_remaining"] == 2
    assert data["donor_display"] == "Gönüllü Komşu (Anonim)"
    assert "donor_user_id" not in data

    db_session.refresh(suspendable_prod)
    assert suspendable_prod.stock_quantity == 3

    # Stoktan fazla askıya bırakma -> 409
    over_res = client.post(
        "/api/v1/askida",
        json={"product_id": suspendable_prod.id, "quantity": 4, "is_anonymous": False},
        headers=_auth_headers(merchant_token),
    )
    assert over_res.status_code == 409


def test_askida_list_filter_claim_redeem_and_single_use(
    client: TestClient, db_session: Session
) -> None:
    merchant1, m1_token = _create_user_and_login(
        client, db_session, email="esnaf_a@example.com", full_name="Esnaf Ali", role="esnaf"
    )
    merchant2, m2_token = _create_user_and_login(
        client, db_session, email="esnaf_b@example.com", full_name="Esnaf Veli", role="esnaf"
    )
    _donor, donor_token = _create_user_and_login(
        client, db_session, email="bagisci_a@example.com", full_name="Zeynep Kaya", role="musteri"
    )
    _claimer, claimer_token = _create_user_and_login(
        client, db_session, email="komsu_a@example.com", full_name="Mehmet Demir", role="musteri"
    )

    _s1, p1 = _seed_store_and_product(
        db_session,
        owner=merchant1,
        store_name="Caferağa Kırtasiye",
        slug="caferaga-kirtasiye",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        stock_quantity=10,
        is_suspendable=True,
    )
    _s2, _p2 = _seed_store_and_product(
        db_session,
        owner=merchant2,
        store_name="Beşiktaş Fırını",
        slug="besiktas-firini",
        city="İstanbul",
        district="Beşiktaş",
        neighborhood="Sinanpaşa",
        product_name="Askıda Ekmek",
        stock_quantity=10,
        is_suspendable=True,
    )

    susp_res = client.post(
        "/api/v1/askida",
        json={"product_id": p1.id, "quantity": 1, "is_anonymous": False},
        headers=_auth_headers(donor_token),
    )
    assert susp_res.status_code == 201
    item_id = susp_res.json()["data"]["id"]

    # Konum filtreli listeleme
    list_res = client.get("/api/v1/askida?city=İstanbul&district=Kadıköy&neighborhood=Caferağa")
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["summary"]["total_active_pools"] == 1
    assert body["summary"]["total_available_units"] == 1
    assert body["items"][0]["donor_display"] == "Zeynep K."

    # Talep et -> tek kullanımlık kod üret
    claim_res = client.post(
        f"/api/v1/askida/{item_id}/claim",
        headers=_auth_headers(claimer_token),
    )
    assert claim_res.status_code == 201
    claim_code = claim_res.json()["data"]["claim_code"]
    assert claim_code.startswith("ASK-")

    # Kontenjan tükendiği için ikinci talep 409 dönmeli
    second_claim = client.post(
        f"/api/v1/askida/{item_id}/claim",
        headers=_auth_headers(donor_token),
    )
    assert second_claim.status_code == 409

    # Başka mağaza sahibi kodu kullanamaz (IDOR koruması -> 403)
    wrong_merchant_res = client.post(
        "/api/v1/stores/me/askida/redeem",
        json={"claim_code": claim_code},
        headers=_auth_headers(m2_token),
    )
    assert wrong_merchant_res.status_code == 403

    # Doğru esnaf kodu doğrular -> 200 ve alıcı kimliği gizli
    redeem_res = client.post(
        "/api/v1/stores/me/askida/redeem",
        json={"claim_code": claim_code.lower()},
        headers=_auth_headers(m1_token),
    )
    assert redeem_res.status_code == 200
    redeem_data = redeem_res.json()["data"]
    assert redeem_data["status"] == "redeemed"
    assert "claimed_by_user_id" not in redeem_data

    # Tek kullanımlık kod tekrar kullanılamaz -> 409
    reuse_res = client.post(
        "/api/v1/stores/me/askida/redeem",
        json={"claim_code": claim_code},
        headers=_auth_headers(m1_token),
    )
    assert reuse_res.status_code == 409


def test_askida_weekly_claim_limit(client: TestClient, db_session: Session) -> None:
    merchant, _m_token = _create_user_and_login(
        client, db_session, email="esnaf_lim@example.com", full_name="Esnaf Limit", role="esnaf"
    )
    _donor, donor_token = _create_user_and_login(
        client, db_session, email="donor_lim@example.com", full_name="Bağışçı", role="musteri"
    )
    _claimer, claimer_token = _create_user_and_login(
        client, db_session, email="claimer_lim@example.com", full_name="Komşu", role="musteri"
    )

    _store, prod = _seed_store_and_product(
        db_session, owner=merchant, stock_quantity=10, is_suspendable=True
    )
    susp_res = client.post(
        "/api/v1/askida",
        json={"product_id": prod.id, "quantity": 5, "is_anonymous": True},
        headers=_auth_headers(donor_token),
    )
    assert susp_res.status_code == 201
    item_id = susp_res.json()["data"]["id"]

    # İlk 3 talep başarılı
    for _ in range(3):
        res = client.post(f"/api/v1/askida/{item_id}/claim", headers=_auth_headers(claimer_token))
        assert res.status_code == 201

    # 4. talep haftalık limit nedeniyle 429 dönmeli
    limit_res = client.post(f"/api/v1/askida/{item_id}/claim", headers=_auth_headers(claimer_token))
    assert limit_res.status_code == 429


def test_concurrent_askida_claim_lock(tmp_path: Path) -> None:
    """Eşzamanlı 2 talepte yalnızca 1 kişinin kalan son ürünü alabilmesi (atomik kilit)."""
    db_file = tmp_path / "concurrent_askida.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    app = create_app()

    def override_get_db():
        s = session_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        with session_factory() as s:
            merchant, _ = _create_user_and_login(
                c, s, email="conc_esnaf@example.com", full_name="Eşzaman Esnaf", role="esnaf"
            )
            _, donor_token = _create_user_and_login(
                c, s, email="conc_donor@example.com", full_name="Bağışçı", role="musteri"
            )
            _, u1_token = _create_user_and_login(
                c, s, email="conc_u1@example.com", full_name="Komşu 1", role="musteri"
            )
            _, u2_token = _create_user_and_login(
                c, s, email="conc_u2@example.com", full_name="Komşu 2", role="musteri"
            )
            _, prod = _seed_store_and_product(s, owner=merchant, stock_quantity=5, is_suspendable=True)

        susp = c.post(
            "/api/v1/askida",
            json={"product_id": prod.id, "quantity": 1, "is_anonymous": True},
            headers=_auth_headers(donor_token),
        )
        assert susp.status_code == 201
        item_id = susp.json()["data"]["id"]

        def do_claim(tok: str) -> int:
            with TestClient(app) as local_client:
                r = local_client.post(f"/api/v1/askida/{item_id}/claim", headers=_auth_headers(tok))
                return r.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(do_claim, [u1_token, u2_token]))

        assert sorted(statuses) == [201, 409]
        with session_factory() as s:
            item = s.scalar(select(SuspendedItem).where(SuspendedItem.id == item_id))
            assert item is not None
            assert item.quantity_remaining == 0
            assert item.status == "completed"

    app.dependency_overrides.clear()
    engine.dispose()


def test_community_collections_and_ttl_cache(client: TestClient, db_session: Session) -> None:
    _admin, admin_token = _create_user_and_login(
        client, db_session, email="admin_col@example.com", full_name="Admin", role="admin"
    )
    merchant, _m_token = _create_user_and_login(
        client, db_session, email="esnaf_col@example.com", full_name="Esnaf", role="esnaf"
    )
    _cust, cust_token = _create_user_and_login(
        client, db_session, email="cust_col@example.com", full_name="Müşteri", role="musteri"
    )

    _store, prod = _seed_store_and_product(
        db_session, owner=merchant, stock_quantity=5, is_suspendable=True
    )

    # Admin dışı kullanıcı koleksiyon oluşturamaz -> 403
    forbidden = client.post(
        "/api/v1/admin/collections",
        json={"title": "Yetkisiz Deneme"},
        headers=_auth_headers(cust_token),
    )
    assert forbidden.status_code == 403

    # Admin koleksiyon oluşturur
    col_res = client.post(
        "/api/v1/admin/collections",
        json={
            "title": "Okula Dönüş Yerel Kırtasiyeler",
            "description": "Mahalle kırtasiyelerinden özenli seçki",
            "city": "İstanbul",
            "district": "Kadıköy",
            "is_published": True,
        },
        headers=_auth_headers(admin_token),
    )
    assert col_res.status_code == 201
    col_data = col_res.json()["data"]
    col_id = col_data["id"]
    col_slug = col_data["slug"]

    # Admin ürün ekler
    add_res = client.post(
        f"/api/v1/admin/collections/{col_id}/items",
        json={"product_id": prod.id, "editor_note": "Dayanıklı defter ve kalem seti", "display_order": 1},
        headers=_auth_headers(admin_token),
    )
    assert add_res.status_code == 201

    # Aynı ürünü tekrar ekleme -> 409
    dup_res = client.post(
        f"/api/v1/admin/collections/{col_id}/items",
        json={"product_id": prod.id, "display_order": 2},
        headers=_auth_headers(admin_token),
    )
    assert dup_res.status_code == 409

    # Cache doğrulaması: ilk çağrı miss, ikinci çağrı hit
    collection_cache.clear()
    r1 = client.get("/api/v1/collections?city=İstanbul")
    assert r1.status_code == 200
    assert len(r1.json()["items"]) == 1
    assert collection_cache.stats()["misses"] == 1
    assert collection_cache.stats()["hits"] == 0

    r2 = client.get("/api/v1/collections?city=İstanbul")
    assert r2.status_code == 200
    assert collection_cache.stats()["hits"] == 1

    # Detay endpointi ve cache
    d1 = client.get(f"/api/v1/collections/{col_slug}")
    assert d1.status_code == 200
    assert d1.json()["data"]["items"][0]["editor_note"] == "Dayanıklı defter ve kalem seti"

    d2 = client.get(f"/api/v1/collections/{col_slug}")
    assert d2.status_code == 200
    assert collection_cache.stats()["hits"] == 2

    # Admin cache temizleme ucu
    clear_res = client.post(
        "/api/v1/admin/collections/cache/clear",
        headers=_auth_headers(admin_token),
    )
    assert clear_res.status_code == 200
    assert clear_res.json()["data"]["cleared_entries"] >= 2
