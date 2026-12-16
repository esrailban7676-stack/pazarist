"""Faz 6 — Akıllı Ürün Süzgeci, 72 Saat Bekleme Listesi ve Tasarruf Analitiği testleri."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import utc_now
from app.models.catalog import Category, Product
from app.models.location import Location
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.services.smart_filter_service import calculate_conscious_score, classify_score


def _seed_marketplace_fixture(db: Session) -> dict[str, object]:
    """İki müşteri, bir esnaf, bir aktif mağaza ve iki ürün oluşturur."""
    musteri_1 = User(
        email="musteri1@pazarist.test",
        password_hash=hash_password("MusteriSifre!123"),
        full_name="Ayşe Yılmaz",
        role="musteri",
        is_active=True,
    )
    musteri_2 = User(
        email="musteri2@pazarist.test",
        password_hash=hash_password("MusteriSifre!123"),
        full_name="Mehmet Kaya",
        role="musteri",
        is_active=True,
    )
    esnaf = User(
        email="esnaf1@pazarist.test",
        password_hash=hash_password("EsnafSifre!123"),
        full_name="Hasan Usta",
        role="esnaf",
        is_active=True,
    )
    db.add_all([musteri_1, musteri_2, esnaf])
    db.flush()

    category = Category(name="Ev & Yaşam", slug="ev-yasam", is_active=True)
    db.add(category)
    db.flush()

    store = Store(
        owner_id=esnaf.id,
        name="Moda El İşi Atölyesi",
        slug="moda-el-isi-atolyesi",
        city="İstanbul",
        district="Kadıköy",
        neighborhood="Moda",
        address="Moda Cad. No: 12",
        verification_status="onayli",
        is_published=True,
    )
    db.add(store)
    db.flush()

    product_1 = Product(
        store_id=store.id,
        category_id=category.id,
        name="El Yapımı Seramik Demlik",
        slug="el-yapimi-seramik-demlik",
        price=Decimal("450.00"),
        stock_quantity=8,
        visibility_status="vitrin",
        is_deleted=False,
    )
    product_2 = Product(
        store_id=store.id,
        category_id=category.id,
        name="Ahşap Sunum Tahtası",
        slug="ahsap-sunum-tahtasi",
        price=Decimal("250.00"),
        stock_quantity=0,
        visibility_status="vitrin",
        is_deleted=False,
    )
    db.add_all([product_1, product_2])
    db.commit()

    return {
        "musteri_1": musteri_1,
        "musteri_2": musteri_2,
        "esnaf": esnaf,
        "product_1": product_1,
        "product_2": product_2,
        "token_1": create_access_token(
            user_id=musteri_1.id, role="musteri", token_version=musteri_1.token_version
        )[0],
        "token_2": create_access_token(
            user_id=musteri_2.id, role="musteri", token_version=musteri_2.token_version
        )[0],
        "esnaf_token": create_access_token(
            user_id=esnaf.id, role="esnaf", token_version=esnaf.token_version
        )[0],
    }


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_score_boundary_values_0_44_45_74_75_100(
    client: TestClient, db_session: Session
) -> None:
    """Skor sınır değerleri (0, 44, 45, 74, 75, 100) doğru aralık, rozet ve gerekçeleri üretmelidir."""
    # Doğrudan sınıflandırma sınır testleri
    assert classify_score(0).code == "yuksek_risk"
    assert classify_score(0).badge_token == "danger"
    assert classify_score(44).code == "yuksek_risk"
    assert classify_score(44).badge_token == "danger"
    assert classify_score(45).code == "dusunmeye_deger"
    assert classify_score(45).badge_token == "warning"
    assert classify_score(74).code == "dusunmeye_deger"
    assert classify_score(74).badge_token == "warning"
    assert classify_score(75).code == "bilincli_ihtiyac"
    assert classify_score(75).badge_token == "success"
    assert classify_score(100).code == "bilincli_ihtiyac"
    assert classify_score(100).badge_token == "success"

    data = _seed_marketplace_fixture(db_session)
    product_1: Product = data["product_1"]  # type: ignore[assignment]
    headers = _auth_header(str(data["token_1"]))

    boundary_cases = [
        # (payload_overrides, expected_score, expected_code, expected_badge, expected_waitlist)
        (
            {
                "need_level": 1,
                "budget_fit": 1,
                "usage_frequency": 1,
                "already_own_similar": True,
                "planned_purchase": False,
                "user_note": "<script>alert(1)</script>Anlık heves",
            },
            0,
            "yuksek_risk",
            "danger",
            True,
        ),
        (
            {
                "need_level": 2,
                "budget_fit": 3,
                "usage_frequency": 4,
                "already_own_similar": False,
                "planned_purchase": False,
            },
            44,
            "yuksek_risk",
            "danger",
            True,
        ),
        (
            {
                "need_level": 3,
                "budget_fit": 3,
                "usage_frequency": 4,
                "already_own_similar": True,
                "planned_purchase": False,
            },
            45,
            "dusunmeye_deger",
            "warning",
            True,
        ),
        (
            {
                "need_level": 4,
                "budget_fit": 3,
                "usage_frequency": 4,
                "already_own_similar": False,
                "planned_purchase": True,
            },
            74,
            "dusunmeye_deger",
            "warning",
            True,
        ),
        (
            {
                "need_level": 4,
                "budget_fit": 4,
                "usage_frequency": 3,
                "already_own_similar": False,
                "planned_purchase": True,
            },
            75,
            "bilincli_ihtiyac",
            "success",
            False,
        ),
        (
            {
                "need_level": 5,
                "budget_fit": 5,
                "usage_frequency": 5,
                "already_own_similar": False,
                "planned_purchase": True,
            },
            100,
            "bilincli_ihtiyac",
            "success",
            False,
        ),
    ]

    for overrides, expected_score, expected_code, expected_badge, expected_suggest in boundary_cases:
        payload = {"product_id": product_1.id, **overrides}
        res = client.post("/api/v1/smart-filter/evaluate", json=payload, headers=headers)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["success"] is True
        result = body["data"]
        assert result["score"] == expected_score
        assert result["recommendation_code"] == expected_code
        assert result["badge_token"] == expected_badge
        assert result["suggest_waitlist"] is expected_suggest
        assert len(result["reasons"]) == 5
        assert result["savings_suggestion"]
        if "user_note" in overrides:
            assert "<script>" not in (result["user_note"] or "")
            assert result["user_note"] == "Anlık heves"

    # Sayfalı geçmiş kontrolü
    hist = client.get("/api/v1/smart-filter/history?page=1&limit=4", headers=headers)
    assert hist.status_code == 200
    hist_body = hist.json()
    assert len(hist_body["items"]) == 4
    assert hist_body["pagination"]["total_items"] == 6
    assert hist_body["pagination"]["has_next"] is True


def test_smart_filter_validation_and_rbac_security(
    client: TestClient, db_session: Session
) -> None:
    """Pydantic extra='forbid', 1–5 aralık doğrulaması ve RBAC (musteri zorunluluğu) çalışmalıdır."""
    data = _seed_marketplace_fixture(db_session)
    product_1: Product = data["product_1"]  # type: ignore[assignment]

    # Kimliksiz istek -> 401
    unauth = client.post(
        "/api/v1/smart-filter/evaluate",
        json={
            "product_id": product_1.id,
            "need_level": 3,
            "budget_fit": 3,
            "usage_frequency": 3,
            "already_own_similar": False,
            "planned_purchase": True,
        },
    )
    assert unauth.status_code == 401

    # Esnaf rolü müşteri uç noktasına erişemez -> 403
    esnaf_res = client.post(
        "/api/v1/smart-filter/evaluate",
        json={
            "product_id": product_1.id,
            "need_level": 3,
            "budget_fit": 3,
            "usage_frequency": 3,
            "already_own_similar": False,
            "planned_purchase": True,
        },
        headers=_auth_header(str(data["esnaf_token"])),
    )
    assert esnaf_res.status_code == 403

    # Geçersiz aralık ve extra alan -> 422
    invalid_res = client.post(
        "/api/v1/smart-filter/evaluate",
        json={
            "product_id": product_1.id,
            "need_level": 6,
            "budget_fit": 0,
            "usage_frequency": 3,
            "already_own_similar": False,
            "planned_purchase": True,
            "extra_field": "yasak",
        },
        headers=_auth_header(str(data["token_1"])),
    )
    assert invalid_res.status_code == 422


def test_waitlist_72h_lock_early_purchase_warning_and_abandoned_savings(
    client: TestClient, db_session: Session
) -> None:
    """72 saat kilidi, erken satın alma uyarısı, vazgeçme tasarrufu ve summary analitiği çalışmalıdır."""
    data = _seed_marketplace_fixture(db_session)
    product_1: Product = data["product_1"]  # type: ignore[assignment]
    product_2: Product = data["product_2"]  # type: ignore[assignment]
    headers = _auth_header(str(data["token_1"]))

    # Boş bekleme listesi yönlendirici empty state mesajı döner
    empty_res = client.get("/api/v1/waitlist", headers=headers)
    assert empty_res.status_code == 200
    assert empty_res.json()["items"] == []
    assert "boş" in empty_res.json()["message"].lower()

    # Önce ürün 1'i değerlendir (düşük skor) ve bekleme listesine ekle
    eval_res = client.post(
        "/api/v1/smart-filter/evaluate",
        json={
            "product_id": product_1.id,
            "need_level": 2,
            "budget_fit": 2,
            "usage_frequency": 2,
            "already_own_similar": True,
            "planned_purchase": False,
        },
        headers=headers,
    )
    assert eval_res.status_code == 201
    score_id = eval_res.json()["data"]["score_id"]

    add_res = client.post(
        "/api/v1/waitlist",
        json={"product_id": product_1.id, "score_id": score_id},
        headers=headers,
    )
    assert add_res.status_code == 201
    item_1 = add_res.json()["data"]
    assert item_1["status"] == "beklemede"
    assert item_1["is_unlocked"] is False
    # 72 saat kilidi (~259200 saniye)
    assert 259100 <= item_1["remaining_seconds"] <= 259200

    # Aynı ürün için mükerrer aktif kayıt -> 409 Conflict
    dup_res = client.post(
        "/api/v1/waitlist",
        json={"product_id": product_1.id},
        headers=headers,
    )
    assert dup_res.status_code == 409

    # 72 saat dolmadan override_confirmed=False ile satın alma -> 409 uyarısı
    early_buy = client.patch(
        f"/api/v1/waitlist/{item_1['id']}/decision",
        json={"decision": "satin_alindi", "override_confirmed": False},
        headers=headers,
    )
    assert early_buy.status_code == 409
    assert "72 saatlik" in early_buy.json()["message"]

    # Vazgeçme kararı -> 450.00 TL tasarruf olarak yansır
    abandon_res = client.patch(
        f"/api/v1/waitlist/{item_1['id']}/decision",
        json={"decision": "vazgecildi"},
        headers=headers,
    )
    assert abandon_res.status_code == 200
    abandon_data = abandon_res.json()["data"]
    assert abandon_data["item"]["status"] == "vazgecildi"
    assert abandon_data["saved_amount_tl"] == 450.0

    # İkinci ürünü ekle ve süresini 73 saat geriye çekerek sure_doldu -> satin_alindi akışını test et
    add_res_2 = client.post(
        "/api/v1/waitlist",
        json={"product_id": product_2.id},
        headers=headers,
    )
    assert add_res_2.status_code == 201
    item_2_id = add_res_2.json()["data"]["id"]

    db_item_2 = db_session.get(WaitlistItem, item_2_id)
    assert db_item_2 is not None
    db_item_2.unlock_at = utc_now() - timedelta(hours=1)
    db_session.commit()

    list_res = client.get("/api/v1/waitlist?status=sure_doldu", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()["items"]) == 1
    assert list_res.json()["items"][0]["status"] == "sure_doldu"
    assert list_res.json()["items"][0]["in_stock"] is False

    # Süre dolduktan sonra override_confirmed=False ile satın alma başarılı olur
    unlocked_buy = client.patch(
        f"/api/v1/waitlist/{item_2_id}/decision",
        json={"decision": "satin_alindi", "override_confirmed": False},
        headers=headers,
    )
    assert unlocked_buy.status_code == 200
    assert unlocked_buy.json()["data"]["item"]["status"] == "satin_alindi"

    # Bilinçli Tüketim Özeti kontrolü
    summary_res = client.get("/api/v1/smart-filter/summary", headers=headers)
    assert summary_res.status_code == 200
    summary = summary_res.json()["data"]
    assert summary["total_evaluated_count"] == 1
    assert summary["abandoned_count"] == 1
    assert summary["purchased_count"] == 1
    assert summary["active_waitlist_count"] == 0
    assert summary["protected_budget_tl"] == 450.0
    assert "450.00 TL" in summary["supportive_message"]


def test_idor_protection_blocks_other_users_waitlist_and_scores(
    client: TestClient, db_session: Session
) -> None:
    """Başka kullanıcının bekleme listesi ve değerlendirme kaydına erişim 403 ile engellenmelidir."""
    data = _seed_marketplace_fixture(db_session)
    product_1: Product = data["product_1"]  # type: ignore[assignment]
    headers_1 = _auth_header(str(data["token_1"]))
    headers_2 = _auth_header(str(data["token_2"]))

    eval_1 = client.post(
        "/api/v1/smart-filter/evaluate",
        json={
            "product_id": product_1.id,
            "need_level": 2,
            "budget_fit": 2,
            "usage_frequency": 2,
            "already_own_similar": False,
            "planned_purchase": False,
        },
        headers=headers_1,
    )
    score_1_id = eval_1.json()["data"]["score_id"]

    add_1 = client.post(
        "/api/v1/waitlist",
        json={"product_id": product_1.id, "score_id": score_1_id},
        headers=headers_1,
    )
    waitlist_1_id = add_1.json()["data"]["id"]

    # Kullanıcı 2, Kullanıcı 1'in score_id'sini kullanamaz -> 403
    idor_score = client.post(
        "/api/v1/waitlist",
        json={"product_id": product_1.id, "score_id": score_1_id},
        headers=headers_2,
    )
    assert idor_score.status_code == 403

    # Kullanıcı 2, Kullanıcı 1'in bekleme listesi kaydına karar veremez -> 403
    idor_decision = client.patch(
        f"/api/v1/waitlist/{waitlist_1_id}/decision",
        json={"decision": "vazgecildi"},
        headers=headers_2,
    )
    assert idor_decision.status_code == 403

    # Kullanıcı 2, Kullanıcı 1'in bekleme listesi kaydını silemez -> 403
    idor_delete = client.delete(f"/api/v1/waitlist/{waitlist_1_id}", headers=headers_2)
    assert idor_delete.status_code == 403

    # Kullanıcı 1 kendi kaydını silebilir -> 200
    owner_delete = client.delete(f"/api/v1/waitlist/{waitlist_1_id}", headers=headers_1)
    assert owner_delete.status_code == 200


def test_smart_filter_indexes_and_no_select_star(db_session: Session) -> None:
    """smart_filter_scores ve waitlist_items indeksleri aktif olmalı ve SELECT * kullanılmamalıdır."""
    inspector = inspect(db_session.bind)
    sf_indexes = {idx["name"] for idx in inspector.get_indexes("smart_filter_scores")}
    wl_indexes = {idx["name"] for idx in inspector.get_indexes("waitlist_items")}

    assert "ix_smart_filter_user_created" in sf_indexes
    assert "ix_waitlist_user_unlock" in wl_indexes
    assert "ix_waitlist_user_status" in wl_indexes

    service_path = Path(__file__).resolve().parents[1] / "app" / "services" / "smart_filter_service.py"
    source = service_path.read_text(encoding="utf-8")
    assert "SELECT *" not in source.upper()

    # Deterministik hesaplama tutarlılığı
    s1, *_ = calculate_conscious_score(
        need_level=3,
        budget_fit=4,
        usage_frequency=3,
        already_own_similar=False,
        planned_purchase=True,
        product_price=Decimal("100.00"),
    )
    s2, *_ = calculate_conscious_score(
        need_level=3,
        budget_fit=4,
        usage_frequency=3,
        already_own_similar=False,
        planned_purchase=True,
        product_price=Decimal("100.00"),
    )
    assert s1 == s2
