"""Faz 4 — Ürün Kataloğu, Kategori Yönetimi, Stok Takibi ve Güvenli Görsel Yükleme Testleri."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from pathlib import Path
import re

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.cache import category_cache
from app.core.config import PROJECT_ROOT, get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.models.catalog import Category, Product
from app.models.store import Store
from app.models.user import User

UUID_HEX_VARIANT_RE = re.compile(
    r"^/uploads/products/\d+/[0-9a-f]{32}_(thumb|card|detail)\.webp$"
)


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


def _create_store_direct(
    db_session: Session,
    *,
    owner_id: int,
    name: str,
    slug: str,
    verified: bool = True,
    published: bool = True,
) -> Store:
    store = Store(
        owner_id=owner_id,
        name=name,
        slug=slug,
        tagline="Mahalle esnafı güvencesiyle",
        description="Kaliteli yerel ürünler",
        phone="0216 444 55 66",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Caferağa",
        address="Moda Caddesi No: 10",
        working_hours="09:00-19:00",
        offers_pickup=True,
        offers_local_delivery=True,
        verification_status="onaylandi" if verified else "beklemede",
        is_published=published,
    )
    db_session.add(store)
    db_session.commit()
    db_session.refresh(store)
    return store


def _create_category_direct(
    db_session: Session,
    *,
    name: str = "Kırtasiye ve Kitap",
    slug: str = "kirtasiye-ve-kitap",
    parent_id: int | None = None,
    display_order: int = 1,
    is_active: bool = True,
) -> Category:
    category = Category(
        parent_id=parent_id,
        name=name,
        slug=slug,
        description="Test kategorisi",
        display_order=display_order,
        is_active=is_active,
    )
    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)
    return category


def _make_image_bytes(
    *,
    fmt: str = "JPEG",
    size: tuple[int, int] = (1600, 1000),
    color: tuple[int, ...] = (46, 125, 91),
    mode: str = "RGB",
    with_exif: bool = False,
) -> bytes:
    img = Image.new(mode, size, color)
    buf = BytesIO()
    save_kwargs: dict = {"format": fmt}
    if with_exif and fmt == "JPEG":
        exif = Image.Exif()
        exif[0x010F] = "GizliKameraMarka"  # Make
        exif[0x0110] = "GizliTelefonModelX"  # Model
        exif[0x0131] = "TestGPSWriter"  # Software
        save_kwargs["exif"] = exif.tobytes()
    img.save(buf, **save_kwargs)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. Kategori Yönetimi ve TTL Önbellek Testleri
# ---------------------------------------------------------------------------


def test_categories_hierarchy_ttl_cache_and_admin_crud(
    client: TestClient, db_session: Session
) -> None:
    """Admin kategori CRUD + public ağaç/düz liste + TTL önbellek ve invalidation çalışmalıdır."""
    _, admin_token = _create_user_and_login(
        client, db_session, email="admin@pazarist.com", full_name="Admin Kullanıcı", role="admin"
    )
    _, esnaf_token = _create_user_and_login(
        client, db_session, email="esnaf@pazarist.com", full_name="Esnaf Kullanıcı", role="esnaf"
    )

    # Esnaf kategori ekleyemez (403)
    forbidden_res = client.post(
        "/api/v1/admin/categories",
        json={"name": "Yetkisiz Kategori"},
        headers=_auth_headers(esnaf_token),
    )
    assert forbidden_res.status_code == 403

    # Admin kök kategori ve alt kategori ekler
    root_res = client.post(
        "/api/v1/admin/categories",
        json={
            "name": "Kırtasiye & Kitap",
            "description": "<b>Defter</b> ve kalemler",
            "display_order": 1,
        },
        headers=_auth_headers(admin_token),
    )
    assert root_res.status_code == 201
    root_cat = root_res.json()["data"]
    assert root_cat["slug"] == "kirtasiye-kitap"
    assert "<b>" not in (root_cat["description"] or "")

    child_res = client.post(
        "/api/v1/admin/categories",
        json={
            "name": "Dolma Kalemler",
            "parent_id": root_cat["id"],
            "display_order": 2,
        },
        headers=_auth_headers(admin_token),
    )
    assert child_res.status_code == 201
    child_cat = child_res.json()["data"]
    assert child_cat["parent_id"] == root_cat["id"]

    # Hiyerarşik ağaç (ilk çağrı miss, ikinci çağrı TTL cache hit)
    tree_res_1 = client.get("/api/v1/categories?view=tree")
    assert tree_res_1.status_code == 200
    tree_data = tree_res_1.json()["data"]
    assert len(tree_data) == 1
    assert tree_data[0]["id"] == root_cat["id"]
    assert len(tree_data[0]["children"]) == 1
    assert tree_data[0]["children"][0]["id"] == child_cat["id"]

    hits_before = category_cache.stats()["hits"]
    tree_res_2 = client.get("/api/v1/categories?view=tree")
    assert tree_res_2.status_code == 200
    assert category_cache.stats()["hits"] == hits_before + 1

    # Düz liste
    flat_res = client.get("/api/v1/categories?view=flat")
    assert flat_res.status_code == 200
    assert len(flat_res.json()["data"]) == 2

    # Döngüsel üst kategori engeli (kök kategori kendi alt kategorisini parent yapamaz)
    cycle_res = client.patch(
        f"/api/v1/admin/categories/{root_cat['id']}",
        json={"parent_id": child_cat["id"]},
        headers=_auth_headers(admin_token),
    )
    assert cycle_res.status_code == 400
    assert "döngüsel" in cycle_res.json()["message"].lower()

    # Admin güncellemesi önbelleği geçersiz kılar
    patch_res = client.patch(
        f"/api/v1/admin/categories/{child_cat['id']}",
        json={"name": "Özel Dolma Kalemler", "regenerate_slug": True},
        headers=_auth_headers(admin_token),
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["slug"] == "ozel-dolma-kalemler"

    tree_after_patch = client.get("/api/v1/categories?view=tree").json()["data"]
    assert tree_after_patch[0]["children"][0]["name"] == "Özel Dolma Kalemler"

    # Admin pasife alma (DELETE) önbelleği temizler ve public listeden kaldırır
    del_res = client.delete(
        f"/api/v1/admin/categories/{child_cat['id']}",
        headers=_auth_headers(admin_token),
    )
    assert del_res.status_code == 200
    assert del_res.json()["data"]["is_active"] is False

    flat_after_del = client.get("/api/v1/categories?view=flat").json()["data"]
    assert [item["id"] for item in flat_after_del] == [root_cat["id"]]

    # Admin sayfalı listesinde pasif kategori de görülebilir
    admin_list_res = client.get(
        "/api/v1/admin/categories?page=1&limit=20&include_inactive=true",
        headers=_auth_headers(admin_token),
    )
    assert admin_list_res.status_code == 200
    assert admin_list_res.json()["pagination"]["total_items"] == 2


# ---------------------------------------------------------------------------
# 2. Ürün CRUD, "Arka Raftan Vitrine" Görünürlük ve Doğrulama Testleri
# ---------------------------------------------------------------------------


def test_product_crud_visibility_transitions_and_public_filtering(
    client: TestClient, db_session: Session
) -> None:
    """Ürün CRUD, tek tıkla görünürlük geçişi, XSS temizliği ve public vitrin listesi çalışmalıdır."""
    esnaf_user, esnaf_token = _create_user_and_login(
        client, db_session, email="esnaf.katalog@pazarist.com", full_name="Esnaf Katalog", role="esnaf"
    )
    _, musteri_token = _create_user_and_login(
        client, db_session, email="musteri.katalog@pazarist.com", full_name="Müşteri Katalog", role="musteri"
    )
    store = _create_store_direct(
        db_session, owner_id=esnaf_user.id, name="Moda Kırtasiye", slug="moda-kirtasiye"
    )
    cat = _create_category_direct(db_session)

    # Müşteri ürün ekleyemez (403)
    musteri_res = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "Defter", "price": "50.00"},
        headers=_auth_headers(musteri_token),
    )
    assert musteri_res.status_code == 403

    # Negatif fiyat, negatif stok ve extra alan reddi (422 Türkçe mesaj)
    bad_price = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "Defter", "price": "-10.00"},
        headers=_auth_headers(esnaf_token),
    )
    assert bad_price.status_code == 422

    bad_stock = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "Defter", "price": "25.00", "stock_quantity": -3},
        headers=_auth_headers(esnaf_token),
    )
    assert bad_stock.status_code == 422

    extra_field = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "Defter", "price": "25.00", "hack_field": 1},
        headers=_auth_headers(esnaf_token),
    )
    assert extra_field.status_code == 422

    # Arka raf ürünü oluşturma + XSS temizliği + shelf_note
    create_res = client.post(
        "/api/v1/stores/me/products",
        json={
            "category_id": cat.id,
            "name": "<script>alert(1)</script>El Yapımı Deri Defter",
            "description": "Kaliteli <b>ivory</b> kağıt, 192 sayfa.",
            "price": "249.90",
            "stock_quantity": 8,
            "low_stock_threshold": 3,
            "visibility_status": "arka_raf",
            "shelf_note": "Son sezon serisi, rafta tek renk kaldı!",
        },
        headers=_auth_headers(esnaf_token),
    )
    assert create_res.status_code == 201
    prod = create_res.json()["data"]
    assert prod["name"] == "El Yapımı Deri Defter"
    assert "<script>" not in prod["name"]
    assert "<b>" not in (prod["description"] or "")
    assert prod["visibility_status"] == "arka_raf"
    assert prod["visibility_badge"]["label"] == "Arka Raftan Sergile"
    assert prod["shelf_note"] == "Son sezon serisi, rafta tek renk kaldı!"
    assert prod["is_out_of_stock"] is False
    assert prod["stock_status_label"] == "Stokta Var"

    # İkinci ürün: taslak (public'te asla görünmemeli)
    draft_res = client.post(
        "/api/v1/stores/me/products",
        json={
            "category_id": cat.id,
            "name": "Taslak Kalem Kutusu",
            "price": "120.00",
            "stock_quantity": 5,
            "visibility_status": "taslak",
        },
        headers=_auth_headers(esnaf_token),
    )
    assert draft_res.status_code == 201
    draft_id = draft_res.json()["data"]["id"]

    # Herkese açık mağaza ürünleri: arka_raf filtresi yalnızca arka raf ürününü döndürür
    public_back = client.get(
        f"/api/v1/stores/{store.slug}/products?visibility_status=arka_raf&page=1&limit=20"
    )
    assert public_back.status_code == 200
    assert public_back.json()["pagination"]["total_items"] == 1
    assert public_back.json()["items"][0]["id"] == prod["id"]

    # Taslak ürün public detayda 404 döner
    assert client.get(f"/api/v1/products/{draft_id}").status_code == 404

    # Tek tıkla görünürlük geçişi: arka_raf -> vitrin -> taslak -> vitrin
    vis_to_vitrin = client.patch(
        f"/api/v1/stores/me/products/{prod['id']}/visibility",
        json={"visibility_status": "vitrin"},
        headers=_auth_headers(esnaf_token),
    )
    assert vis_to_vitrin.status_code == 200
    assert vis_to_vitrin.json()["data"]["visibility_status"] == "vitrin"
    assert vis_to_vitrin.json()["data"]["visibility_badge"]["label"] == "Ana Vitrin"

    # Herkese açık detay çağrısı view_count artırır
    detail_res = client.get(f"/api/v1/products/{prod['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["view_count"] == 1

    # Ürün güncelleme (PATCH)
    upd_res = client.patch(
        f"/api/v1/stores/me/products/{prod['id']}",
        json={"price": "275.50", "name": "El Yapımı Deri Defter XL", "regenerate_slug": True},
        headers=_auth_headers(esnaf_token),
    )
    assert upd_res.status_code == 200
    assert Decimal(str(upd_res.json()["data"]["price"])) == Decimal("275.50")
    assert upd_res.json()["data"]["slug"] == "el-yapimi-deri-defter-xl"

    # Soft-delete (DELETE)
    del_res = client.delete(
        f"/api/v1/stores/me/products/{prod['id']}",
        headers=_auth_headers(esnaf_token),
    )
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/products/{prod['id']}").status_code == 404

    my_list = client.get("/api/v1/stores/me/products", headers=_auth_headers(esnaf_token))
    assert my_list.status_code == 200
    assert [item["id"] for item in my_list.json()["items"]] == [draft_id]


# ---------------------------------------------------------------------------
# 3. IDOR / Sahiplik Koruması Testi (Başkasının Ürününü Düzenleme -> 403)
# ---------------------------------------------------------------------------


def test_idor_protection_blocks_editing_other_merchant_product(
    client: TestClient, db_session: Session
) -> None:
    """Bir esnaf başka bir esnafın ürününü düzenleyemez, stoğunu değiştiremez veya silemez (403)."""
    esnaf_a, token_a = _create_user_and_login(
        client, db_session, email="esnaf.a@pazarist.com", full_name="Esnaf A", role="esnaf"
    )
    esnaf_b, token_b = _create_user_and_login(
        client, db_session, email="esnaf.b@pazarist.com", full_name="Esnaf B", role="esnaf"
    )
    _create_store_direct(db_session, owner_id=esnaf_a.id, name="A Mağazası", slug="a-magazasi")
    _create_store_direct(db_session, owner_id=esnaf_b.id, name="B Mağazası", slug="b-magazasi")
    cat = _create_category_direct(db_session)

    created = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "A Ürünü", "price": "100.00", "stock_quantity": 5},
        headers=_auth_headers(token_a),
    )
    assert created.status_code == 201
    product_id = created.json()["data"]["id"]

    # Esnaf B tüm yazma/okuma işlemlerinde 403 almalı
    assert (
        client.get(
            f"/api/v1/stores/me/products/{product_id}", headers=_auth_headers(token_b)
        ).status_code
        == 403
    )
    patch_res = client.patch(
        f"/api/v1/stores/me/products/{product_id}",
        json={"price": "1.00"},
        headers=_auth_headers(token_b),
    )
    assert patch_res.status_code == 403
    assert "yetkiniz" in patch_res.json()["message"].lower()

    assert (
        client.patch(
            f"/api/v1/stores/me/products/{product_id}/visibility",
            json={"visibility_status": "pasif"},
            headers=_auth_headers(token_b),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/stores/me/products/{product_id}/stock",
            json={"delta": -2},
            headers=_auth_headers(token_b),
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/stores/me/products/{product_id}/images",
            files={"file": ("urun.jpg", _make_image_bytes(), "image/jpeg")},
            headers=_auth_headers(token_b),
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/stores/me/products/{product_id}", headers=_auth_headers(token_b)
        ).status_code
        == 403
    )


# ---------------------------------------------------------------------------
# 4. Gerçek Zamanlı Stok Takibi, Negatif Stok Reddi ve Kritik Stok Testleri
# ---------------------------------------------------------------------------


def test_stock_tracking_prevents_negative_stock_and_flags_out_of_stock(
    client: TestClient, db_session: Session
) -> None:
    """Negatif stok reddedilmeli, 0 stokta 'Tükendi' bayrağı yansımalı ve low-stock doğru listelemelidir."""
    esnaf, token = _create_user_and_login(
        client, db_session, email="esnaf.stok@pazarist.com", full_name="Esnaf Stok", role="esnaf"
    )
    _create_store_direct(db_session, owner_id=esnaf.id, name="Stokçu Dükkan", slug="stokcu-dukkan")
    cat = _create_category_direct(db_session)

    p1 = client.post(
        "/api/v1/stores/me/products",
        json={
            "category_id": cat.id,
            "name": "Seramik Kupa",
            "price": "180.00",
            "stock_quantity": 5,
            "low_stock_threshold": 3,
        },
        headers=_auth_headers(token),
    ).json()["data"]

    p2 = client.post(
        "/api/v1/stores/me/products",
        json={
            "category_id": cat.id,
            "name": "Ahşap Tepsi",
            "price": "320.00",
            "stock_quantity": 12,
            "low_stock_threshold": 3,
        },
        headers=_auth_headers(token),
    ).json()["data"]

    # Delta ile negatif stok denemesi (5 - 8 = -3) -> 400 Bad Request
    neg_delta = client.patch(
        f"/api/v1/stores/me/products/{p1['id']}/stock",
        json={"delta": -8},
        headers=_auth_headers(token),
    )
    assert neg_delta.status_code == 400
    assert "negatif" in neg_delta.json()["message"].lower()

    # Doğrudan negatif stok ataması -> 422
    neg_direct = client.patch(
        f"/api/v1/stores/me/products/{p1['id']}/stock",
        json={"stock_quantity": -1},
        headers=_auth_headers(token),
    )
    assert neg_direct.status_code == 422

    # stock_quantity ve delta aynı anda gönderilemez -> 422
    both_res = client.patch(
        f"/api/v1/stores/me/products/{p1['id']}/stock",
        json={"stock_quantity": 4, "delta": -1},
        headers=_auth_headers(token),
    )
    assert both_res.status_code == 422

    # Delta ile kritik stok seviyesine düşür (5 - 3 = 2 <= 3)
    low_res = client.patch(
        f"/api/v1/stores/me/products/{p1['id']}/stock",
        json={"delta": -3},
        headers=_auth_headers(token),
    )
    assert low_res.status_code == 200
    low_data = low_res.json()["data"]
    assert low_data["stock_quantity"] == 2
    assert low_data["is_low_stock"] is True
    assert low_data["is_out_of_stock"] is False
    assert low_data["stock_status_label"] == "Kritik Stok"

    # Delta ile 0'a düşür -> otomatik "Tükendi" bayrağı
    zero_res = client.patch(
        f"/api/v1/stores/me/products/{p1['id']}/stock",
        json={"delta": -2},
        headers=_auth_headers(token),
    )
    assert zero_res.status_code == 200
    zero_data = zero_res.json()["data"]
    assert zero_data["stock_quantity"] == 0
    assert zero_data["is_out_of_stock"] is True
    assert zero_data["stock_status_code"] == "out_of_stock"
    assert zero_data["stock_status_label"] == "Tükendi"

    # p2'yi doğrudan atama ile kritik stoka (3) çek
    p2_low = client.patch(
        f"/api/v1/stores/me/products/{p2['id']}/stock",
        json={"stock_quantity": 3},
        headers=_auth_headers(token),
    )
    assert p2_low.status_code == 200

    # Kritik stok uç noktası önce tükenen (p1, stok=0) sonra kritik stoklu (p2, stok=3) dönmeli
    low_list = client.get(
        "/api/v1/stores/me/products/low-stock?page=1&limit=20",
        headers=_auth_headers(token),
    )
    assert low_list.status_code == 200
    items = low_list.json()["items"]
    assert [item["id"] for item in items] == [p1["id"], p2["id"]]
    assert items[0]["stock_status_label"] == "Tükendi"
    assert items[1]["stock_status_label"] == "Kritik Stok"


# ---------------------------------------------------------------------------
# 5. Güvenli Görsel Yükleme, EXIF Temizliği, WebP Optimizasyonu ve Güvenlik Reddi
# ---------------------------------------------------------------------------


def test_secure_image_upload_webp_exif_strip_limits_and_malicious_blocks(
    client: TestClient, db_session: Session
) -> None:
    """Magic bytes, <=5 MB, zararlı uzantı reddi, EXIF temizleme, 3 WebP boyutu ve 5 görsel sınırı."""
    esnaf, token = _create_user_and_login(
        client, db_session, email="esnaf.medya@pazarist.com", full_name="Esnaf Medya", role="esnaf"
    )
    _create_store_direct(db_session, owner_id=esnaf.id, name="Foto Atölye", slug="foto-atolye")
    cat = _create_category_direct(db_session)

    product_id = client.post(
        "/api/v1/stores/me/products",
        json={"category_id": cat.id, "name": "El Dokuma Kilim", "price": "950.00", "stock_quantity": 4},
        headers=_auth_headers(token),
    ).json()["data"]["id"]

    # 1) Sahte dosya (uzantısı .jpg ama içeriği PHP/metin) -> 400
    fake_jpg = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("sahte.jpg", b"<?php echo 'hack'; ?>", "image/jpeg")},
        headers=_auth_headers(token),
    )
    assert fake_jpg.status_code == 400
    assert "imza" in fake_jpg.json()["message"].lower()

    # 2) Çift zararlı uzantı (shell.php.jpg, geçerli JPEG baytları olsa bile!) -> 400
    double_ext = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("shell.php.jpg", _make_image_bytes(size=(200, 200)), "image/jpeg")},
        headers=_auth_headers(token),
    )
    assert double_ext.status_code == 400
    assert ".php" in double_ext.json()["message"].lower()

    # 3) Desteklenmeyen format (.svg) -> 400
    svg_res = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "image/svg+xml")},
        headers=_auth_headers(token),
    )
    assert svg_res.status_code == 400

    # 4) 5 MB boyut aşımı -> 413
    oversized_bytes = b"\xff\xd8\xff" + (b"\x00" * (5 * 1024 * 1024 + 1024))
    oversized_res = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("buyuk.jpg", oversized_bytes, "image/jpeg")},
        headers=_auth_headers(token),
    )
    assert oversized_res.status_code == 413
    assert "5 mb" in oversized_res.json()["message"].lower()

    # 5) EXIF içeren gerçek JPEG yükleme -> 201, UUIDv4 WebP 3 boyut, EXIF temiz
    jpeg_with_exif = _make_image_bytes(fmt="JPEG", size=(1600, 1000), with_exif=True)
    assert b"GizliKameraMarka" in jpeg_with_exif

    up1 = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("orijinal_ad.jpg", jpeg_with_exif, "image/jpeg")},
        data={"alt_text": "El dokuma kilim ön görünüm"},
        headers=_auth_headers(token),
    )
    assert up1.status_code == 201
    img1 = up1.json()["data"]
    assert img1["is_cover"] is True  # ilk görsel otomatik kapak
    assert img1["alt_text"] == "El dokuma kilim ön görünüm"
    assert UUID_HEX_VARIANT_RE.match(img1["thumb_url"])
    assert UUID_HEX_VARIANT_RE.match(img1["card_url"])
    assert UUID_HEX_VARIANT_RE.match(img1["detail_url"])

    # Disk dosyalarını boyut, WebP formatı ve EXIF temizliği açısından doğrula
    upload_root = get_settings().upload_path
    for key, max_dim in (("thumb_url", 320), ("card_url", 640), ("detail_url", 1200)):
        rel = img1[key][len("/uploads/") :]
        file_path = upload_root / rel
        assert file_path.is_file()
        raw_webp = file_path.read_bytes()
        assert b"GizliKameraMarka" not in raw_webp
        assert b"GizliTelefonModelX" not in raw_webp
        with Image.open(file_path) as saved_img:
            assert saved_img.format == "WEBP"
            assert max(saved_img.size) <= max_dim
            assert len(saved_img.getexif()) == 0

    # StaticFiles üzerinden WebP servisi çalışıyor olmalı
    served = client.get(img1["card_url"])
    assert served.status_code == 200
    assert served.content[:4] == b"RIFF" and served.content[8:12] == b"WEBP"

    # 6) PNG (RGBA) + WebP ile toplam 5 görsele tamamla, 2. görseli yeni kapak seç
    png_bytes = _make_image_bytes(fmt="PNG", size=(800, 800), mode="RGBA", color=(10, 20, 30, 180))
    up2 = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("detay.png", png_bytes, "image/png")},
        data={"is_cover": "true"},
        headers=_auth_headers(token),
    )
    assert up2.status_code == 201
    img2 = up2.json()["data"]
    assert img2["is_cover"] is True

    webp_bytes = _make_image_bytes(fmt="WEBP", size=(700, 500))
    for i in range(3, 6):
        res = client.post(
            f"/api/v1/stores/me/products/{product_id}/images",
            files={"file": (f"gorsel_{i}.webp", webp_bytes, "image/webp")},
            headers=_auth_headers(token),
        )
        assert res.status_code == 201

    # 6. görsel sınırı aşar -> 400
    sixth = client.post(
        f"/api/v1/stores/me/products/{product_id}/images",
        files={"file": ("altinci.webp", webp_bytes, "image/webp")},
        headers=_auth_headers(token),
    )
    assert sixth.status_code == 400
    assert "5" in sixth.json()["message"]

    # Kapak görselini sil -> fiziksel dosyalar silinir ve sıradaki görsel otomatik kapak olur
    img2_thumb_path = upload_root / img2["thumb_url"][len("/uploads/") :]
    assert img2_thumb_path.is_file()

    del_img = client.delete(
        f"/api/v1/stores/me/products/{product_id}/images/{img2['id']}",
        headers=_auth_headers(token),
    )
    assert del_img.status_code == 200
    assert not img2_thumb_path.exists()

    detail = client.get(
        f"/api/v1/stores/me/products/{product_id}", headers=_auth_headers(token)
    ).json()["data"]
    assert len(detail["images"]) == 4
    assert detail["cover_image"] is not None
    assert detail["cover_image"]["is_cover"] is True


# ---------------------------------------------------------------------------
# 6. Performans Doğrulaması: İndeksler, SELECT * Yasağı ve N+1 Önleme
# ---------------------------------------------------------------------------


def test_catalog_indexes_no_select_star_and_no_n_plus_one(
    client: TestClient, db_session: Session
) -> None:
    """Bileşik indeksler aktif olmalı; public ürün listesinde SELECT * ve N+1 bulunmamalıdır."""
    product_table = Base.metadata.tables["products"]
    index_names = {idx.name for idx in product_table.indexes}
    assert "ix_products_store_visibility" in index_names
    assert "ix_products_category_id" in index_names

    esnaf, token = _create_user_and_login(
        client, db_session, email="esnaf.perf@pazarist.com", full_name="Esnaf Perf", role="esnaf"
    )
    store = _create_store_direct(
        db_session, owner_id=esnaf.id, name="Hızlı Kırtasiye", slug="hizli-kirtasiye"
    )
    cat = _create_category_direct(db_session)

    # 8 ürün ekle (her birine 1 görsel)
    tiny_webp = _make_image_bytes(fmt="WEBP", size=(120, 120))
    for i in range(8):
        p_res = client.post(
            "/api/v1/stores/me/products",
            json={
                "category_id": cat.id,
                "name": f"Performans Ürünü {i + 1}",
                "price": f"{50 + i}.00",
                "stock_quantity": 10,
                "visibility_status": "vitrin",
            },
            headers=_auth_headers(token),
        )
        assert p_res.status_code == 201
        pid = p_res.json()["data"]["id"]
        img_res = client.post(
            f"/api/v1/stores/me/products/{pid}/images",
            files={"file": (f"p_{i}.webp", tiny_webp, "image/webp")},
            headers=_auth_headers(token),
        )
        assert img_res.status_code == 201

    executed_sql: list[str] = []

    def _track_sql(_conn, _cursor, statement: str, *_args) -> None:
        executed_sql.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", _track_sql)
    try:
        res = client.get(f"/api/v1/stores/{store.slug}/products?page=1&limit=20")
    finally:
        event.remove(engine, "before_cursor_execute", _track_sql)

    assert res.status_code == 200
    body = res.json()
    assert len(body["items"]) == 8
    assert all(item["cover_image"] is not None for item in body["items"])

    # N+1 olmamalı: store + count + products + selectinload(category, store, images) <= 6 sorgu
    assert len(executed_sql) <= 6, f"Beklenenden fazla SQL sorgusu (N+1 riski): {len(executed_sql)}"
    for sql in executed_sql:
        assert "SELECT *" not in sql.upper(), f"SELECT * yasak: {sql}"


def test_frontend_catalog_api_client_exists_and_avoids_xss_sinks() -> None:
    """Front-end katalog/görsel istemcisi mevcut olmalı, lazy WebP desteklemeli ve XSS sink içermemelidir."""
    catalog_js = PROJECT_ROOT / "frontend" / "js" / "api" / "catalog.js"
    assert catalog_js.is_file()
    content = catalog_js.read_text(encoding="utf-8")
    assert "buildResponsiveImageProps" in content
    assert 'loading: "lazy"' in content
    assert "innerHTML" not in content
    assert "document.write" not in content
    assert "eval(" not in content
