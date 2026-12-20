"""Akıllı Ürün Süzgeci, 72 Saat Bekleme Listesi ve Bilinçli Tüketim Analitiği servisleri."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, load_only

from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.catalog import Product
from app.models.repair import RepairService
from app.models.smart_filter import SmartFilterScore, WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta
from app.schemas.smart_filter import (
    BadgeToken,
    RecommendationCode,
    RepairAlternativeHint,
    SmartFilterEvaluateRequest,
    SmartFilterEvaluateResponse,
    SmartFilterHistoryItem,
    SmartFilterSummaryResponse,
    WaitlistCreateRequest,
    WaitlistDecisionRequest,
    WaitlistDecisionResponse,
    WaitlistItemResponse,
    WaitlistStatus,
)
from app.services.budget_service import get_smart_filter_budget_context

COOLING_OFF_HOURS = 72
ACTIVE_WAITLIST_STATUSES: tuple[str, ...] = ("beklemede", "sure_doldu")


@dataclass(frozen=True, slots=True)
class ScoreClassification:
    """Skor aralığına karşılık gelen karar etiketi ve UI rozet token'ı."""

    code: RecommendationCode
    label: str
    badge_token: BadgeToken


def classify_score(score: int) -> ScoreClassification:
    """0–100 aralığındaki Bilinçli Satın Alma Skorunu kategori ve UI token'ına eşler."""
    if score >= 75:
        return ScoreClassification(
            code="bilincli_ihtiyac",
            label="Bilinçli İhtiyaç — Güvenle Alınabilir",
            badge_token="success",
        )
    if score >= 45:
        return ScoreClassification(
            code="dusunmeye_deger",
            label="Düşünmeye Değer — 72 Saat Bekleme Önerilir",
            badge_token="warning",
        )
    return ScoreClassification(
        code="yuksek_risk",
        label="Yüksek Dürtüsel Harcama Riski — Bekleme Listesine Al",
        badge_token="danger",
    )


def _ensure_utc(dt: datetime) -> datetime:
    """SQLite gibi tz-naive dönen veritabanlarında UTC farkındalığını korur."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_remaining_turkish(remaining_seconds: int) -> str:
    """Kalan süreyi sade ve destekleyici Türkçe metne çevirir."""
    if remaining_seconds <= 0:
        return "72 saatlik bekleme süresi doldu; artık kararınızı verebilirsiniz."
    hours = remaining_seconds // 3600
    minutes = (remaining_seconds % 3600) // 60
    if hours > 0:
        return f"Karar için {hours} saat {minutes} dakika kaldı."
    if minutes > 0:
        return f"Karar için {minutes} dakika kaldı."
    return "Karar için 1 dakikadan az süre kaldı."


def calculate_conscious_score(
    *,
    need_level: int,
    budget_fit: int,
    usage_frequency: int,
    already_own_similar: bool,
    planned_purchase: bool,
    product_price: Decimal,
) -> tuple[int, ScoreClassification, list[str], str, float]:
    """Deterministik ve açıklanabilir Bilinçli Satın Alma Skoru (0–100) hesaplar."""
    need_pts = ((need_level - 1) / 4.0) * 35.0
    budget_pts = ((budget_fit - 1) / 4.0) * 25.0
    usage_pts = ((usage_frequency - 1) / 4.0) * 20.0
    planned_pts = 12.0 if planned_purchase else 0.0
    similarity_pts = 0.0 if already_own_similar else 8.0

    raw_score = need_pts + budget_pts + usage_pts + planned_pts + similarity_pts
    score = max(0, min(100, round(raw_score)))
    classification = classify_score(score)

    reasons: list[str] = []
    if need_level >= 4:
        reasons.append(
            f"İhtiyaç düzeyiniz yüksek ({need_level}/5): günlük yaşamınızda gerçek bir karşılığı bulunuyor."
        )
    elif need_level == 3:
        reasons.append(
            f"İhtiyaç düzeyiniz orta seviyede ({need_level}/5): aciliyetini kısa bir süre tartmak faydalı olabilir."
        )
    else:
        reasons.append(
            f"İhtiyaç düzeyiniz düşük ({need_level}/5): bu ürün şu an temel bir gereksinim olmayabilir."
        )

    if budget_fit >= 4:
        reasons.append(
            f"Bütçe uyumunuz güçlü ({budget_fit}/5): harcama planınızı zorlamadan karşılanabilir."
        )
    elif budget_fit == 3:
        reasons.append(
            f"Bütçe uyumunuz dengeli ({budget_fit}/5): diğer önceliklerle birlikte değerlendirilebilir."
        )
    else:
        reasons.append(
            f"Bütçe uyumunuz düşük ({budget_fit}/5): bu tutar mevcut bütçe dengenizi zorlayabilir."
        )

    if usage_frequency >= 4:
        reasons.append(
            f"Kullanım sıklığınız yüksek ({usage_frequency}/5): üründen uzun vadeli fayda sağlama olasılığınız yüksek."
        )
    elif usage_frequency <= 2:
        reasons.append(
            f"Kullanım sıklığınız düşük ({usage_frequency}/5): nadiren kullanılacak ürünler zamanla atıl kalabilir."
        )
    else:
        reasons.append(
            f"Kullanım sıklığınız orta düzeyde ({usage_frequency}/5): düzenli kullanım senaryosunu netleştirmeniz önerilir."
        )

    if planned_purchase:
        reasons.append(
            "Bu alışveriş önceden planlanmıştı; anlık vitrin etkisinden ziyade bilinçli bir karar görünüyor."
        )
    else:
        reasons.append(
            "Bu ürün alışveriş planınızda yoktu; anlık istek etkisini ölçmek için kısa bir mola yararlıdır."
        )

    if already_own_similar:
        reasons.append(
            "Halihazırda benzer bir ürüne sahipsiniz; mevcut ürününüzün ihtiyacınızı karşılayıp karşılamadığını kontrol edebilirsiniz."
        )
    else:
        reasons.append(
            "Benzer bir ürüne sahip değilsiniz; mükerrer harcama riski düşük görünüyor."
        )

    price_float = float(product_price)
    if score >= 75:
        estimated_savings = 0.0
        savings_suggestion = (
            "Değerlendirmeniz planlı ve dengeli görünüyor; yerel esnaftan güvenle temin edebilirsiniz."
        )
    elif score >= 45:
        estimated_savings = round(price_float, 2)
        savings_suggestion = (
            f"Ürünü 72 Saat Bekleme Listesi'ne alarak {price_float:.2f} TL tutarındaki harcama için "
            "kendinize sakin bir düşünme alanı tanıyabilirsiniz."
        )
    else:
        estimated_savings = round(price_float, 2)
        savings_suggestion = (
            f"Bu ürünü erteleyerek veya vazgeçerek {price_float:.2f} TL bütçenizi koruyabilirsiniz; "
            "72 saat sonra fikriniz değişmezse yeniden değerlendirebilirsiniz."
        )

    return score, classification, reasons, savings_suggestion, estimated_savings


def _get_accessible_product(db: Session, product_id: int) -> tuple[Product, str, str, str]:
    """Silinmemiş ürünü, mağaza adını ve konum bilgisini yalnızca gerekli sütunlarla getirir."""
    stmt = (
        select(
            Product.id,
            Product.name,
            Product.slug,
            Product.price,
            Product.stock_quantity,
            Product.visibility_status,
            Product.is_deleted,
            Product.store_id,
            Product.category_id,
            Store.name.label("store_name"),
            Store.city.label("store_city"),
            Store.district.label("store_district"),
            Store.is_published.label("store_is_published"),
        )
        .join(Store, Store.id == Product.store_id)
        .where(Product.id == product_id, Product.is_deleted.is_(False))
    )
    row = db.execute(stmt).first()
    if row is None or not row.store_is_published or row.visibility_status in ("taslak", "pasif"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Değerlendirmek istediğiniz ürün bulunamadı veya şu anda erişime açık değil.",
        )

    product = Product(
        id=row.id,
        name=row.name,
        slug=row.slug,
        price=row.price,
        stock_quantity=row.stock_quantity,
        visibility_status=row.visibility_status,
        is_deleted=row.is_deleted,
        store_id=row.store_id,
        category_id=row.category_id,
    )
    return product, row.store_name, row.store_city, row.store_district


def _find_repair_alternatives(
    db: Session,
    *,
    category_id: int,
    store_city: str,
    store_district: str,
    already_own_similar: bool,
) -> list[RepairAlternativeHint]:
    """Aynı ilçe/kategorideki en fazla 3 doğrulanmış yerel tamir ustasını döndürür."""
    base_stmt = (
        select(
            RepairService.id,
            RepairService.store_id,
            RepairService.title,
            RepairService.estimated_min_price,
            RepairService.estimated_max_price,
            RepairService.turnaround_days,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Store.district.label("store_district"),
            Store.neighborhood.label("store_neighborhood"),
        )
        .join(Store, Store.id == RepairService.store_id)
        .where(
            RepairService.is_active.is_(True),
            RepairService.category_id == category_id,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
            Store.city.ilike(store_city.strip()),
        )
    )

    district_rows = db.execute(
        base_stmt.where(Store.district.ilike(store_district.strip()))
        .order_by(RepairService.id.asc())
        .limit(3)
    ).all()

    rows = district_rows
    if not rows and already_own_similar:
        rows = db.execute(base_stmt.order_by(RepairService.id.asc()).limit(3)).all()

    return [
        RepairAlternativeHint(
            service_id=r.id,
            store_id=r.store_id,
            store_name=r.store_name,
            store_slug=r.store_slug,
            store_district=r.store_district,
            store_neighborhood=r.store_neighborhood,
            title=r.title,
            estimated_min_price=float(r.estimated_min_price),
            estimated_max_price=float(r.estimated_max_price),
            turnaround_days=r.turnaround_days,
            booking_endpoint=f"/api/v1/repair-services/{r.id}/appointments",
        )
        for r in rows
    ]


def evaluate_product(
    db: Session,
    *,
    current_user: User,
    payload: SmartFilterEvaluateRequest,
) -> SmartFilterEvaluateResponse:
    """Ürünü Akıllı Ürün Süzgeci ile puanlar, veritabanına kaydeder ve öneri döner."""
    product, store_name, store_city, store_district = _get_accessible_product(
        db, payload.product_id
    )

    score, classification, reasons, savings_suggestion, estimated_savings = (
        calculate_conscious_score(
            need_level=payload.need_level,
            budget_fit=payload.budget_fit,
            usage_frequency=payload.usage_frequency,
            already_own_similar=payload.already_own_similar,
            planned_purchase=payload.planned_purchase,
            product_price=product.price,
        )
    )
    budget_context = get_smart_filter_budget_context(
        db,
        user_id=current_user.id,
        product_price=product.price,
    )
    if budget_context.has_budget:
        reasons.append(f"Aktif aylık bütçe göstergesi: {budget_context.advisory_message}")

    repair_alternatives = _find_repair_alternatives(
        db,
        category_id=product.category_id,
        store_city=store_city,
        store_district=store_district,
        already_own_similar=payload.already_own_similar,
    )
    repair_hint_message: str | None = None
    if repair_alternatives:
        repair_hint_message = (
            "Yenisini almadan önce mahallenizdeki doğrulanmış ustalara tamir veya bakım "
            "yaptırarak bütçenizi ve doğayı koruyabilirsiniz."
        )

    record = SmartFilterScore(
        user_id=current_user.id,
        product_id=product.id,
        need_level=payload.need_level,
        budget_fit=payload.budget_fit,
        usage_frequency=payload.usage_frequency,
        already_own_similar=payload.already_own_similar,
        planned_purchase=payload.planned_purchase,
        score=score,
        recommendation_level=classification.code,
        reasons_json=json.dumps(reasons, ensure_ascii=False),
        user_note=payload.user_note,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    suggest_waitlist = score < 75
    if suggest_waitlist:
        waitlist_action_hint = (
            "Tek tıkla 72 Saat Bekleme Listesi'ne ekleyerek kararınızı 3 gün sonraya erteleyebilirsiniz."
        )
        waitlist_endpoint = "/api/v1/waitlist"
    else:
        waitlist_action_hint = (
            "Bilinçli ihtiyaç eşiğini geçti; isterseniz yine de takip amaçlı bekleme listesine ekleyebilirsiniz."
        )
        waitlist_endpoint = None

    return SmartFilterEvaluateResponse(
        score_id=record.id,
        product_id=product.id,
        product_name=product.name,
        product_price=float(product.price),
        store_name=store_name,
        score=score,
        recommendation_code=classification.code,
        recommendation_label=classification.label,
        badge_token=classification.badge_token,
        reasons=reasons,
        savings_suggestion=savings_suggestion,
        estimated_savings_tl=estimated_savings,
        suggest_waitlist=suggest_waitlist,
        waitlist_action_hint=waitlist_action_hint,
        waitlist_endpoint=waitlist_endpoint,
        budget_context=budget_context,
        repair_alternatives=repair_alternatives,
        repair_hint_message=repair_hint_message,
        user_note=record.user_note,
        created_at=_ensure_utc(record.created_at),
    )


def list_evaluation_history(
    db: Session,
    *,
    current_user: User,
    page: int,
    limit: int,
) -> tuple[list[SmartFilterHistoryItem], PaginationMeta]:
    """Kullanıcının geçmiş Akıllı Ürün Süzgeci değerlendirmelerini sayfalı olarak döndürür."""
    base_filter = SmartFilterScore.user_id == current_user.id

    total_items = (
        db.scalar(select(func.count(SmartFilterScore.id)).where(base_filter)) or 0
    )
    offset = (page - 1) * limit

    stmt = (
        select(
            SmartFilterScore.id,
            SmartFilterScore.product_id,
            SmartFilterScore.need_level,
            SmartFilterScore.budget_fit,
            SmartFilterScore.usage_frequency,
            SmartFilterScore.already_own_similar,
            SmartFilterScore.planned_purchase,
            SmartFilterScore.score,
            SmartFilterScore.reasons_json,
            SmartFilterScore.user_note,
            SmartFilterScore.created_at,
            Product.name.label("product_name"),
            Product.price.label("product_price"),
            Store.name.label("store_name"),
        )
        .join(Product, Product.id == SmartFilterScore.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(base_filter)
        .order_by(SmartFilterScore.created_at.desc(), SmartFilterScore.id.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(stmt).all()

    items: list[SmartFilterHistoryItem] = []
    for row in rows:
        classification = classify_score(row.score)
        try:
            reasons = json.loads(row.reasons_json)
            if not isinstance(reasons, list):
                reasons = []
        except json.JSONDecodeError:
            reasons = []

        items.append(
            SmartFilterHistoryItem(
                score_id=row.id,
                product_id=row.product_id,
                product_name=row.product_name,
                product_price=float(row.product_price),
                store_name=row.store_name,
                need_level=row.need_level,
                budget_fit=row.budget_fit,
                usage_frequency=row.usage_frequency,
                already_own_similar=row.already_own_similar,
                planned_purchase=row.planned_purchase,
                score=row.score,
                recommendation_code=classification.code,
                recommendation_label=classification.label,
                badge_token=classification.badge_token,
                reasons=reasons,
                user_note=row.user_note,
                created_at=_ensure_utc(row.created_at),
            )
        )

    pagination = PaginationMeta.from_query(page=page, limit=limit, total_items=total_items)
    return items, pagination


def _build_waitlist_item_response(
    *,
    item_id: int,
    product_id: int,
    product_name: str,
    product_slug: str,
    store_id: int,
    store_name: str,
    score_id: int | None,
    initial_price: Decimal,
    current_price: Decimal,
    stock_quantity: int,
    raw_status: str,
    unlock_at: datetime,
    decided_at: datetime | None,
    created_at: datetime,
    now: datetime,
) -> WaitlistItemResponse:
    """Bekleme listesi satırını kalan süre ve efektif durum etiketiyle dönüştürür."""
    unlock_utc = _ensure_utc(unlock_at)
    created_utc = _ensure_utc(created_at)
    decided_utc = _ensure_utc(decided_at) if decided_at is not None else None

    remaining_seconds = max(0, int((unlock_utc - now).total_seconds()))
    is_unlocked = remaining_seconds == 0

    effective_status: WaitlistStatus
    if raw_status == "beklemede" and is_unlocked:
        effective_status = "sure_doldu"
    else:
        effective_status = raw_status  # type: ignore[assignment]

    if effective_status in ("vazgecildi", "satin_alindi"):
        countdown_label = (
            "Bu ürün için kararınız kaydedildi."
            if effective_status == "satin_alindi"
            else "Bu üründen vazgeçerek bütçenizi korudunuz."
        )
        remaining_seconds = 0
        is_unlocked = True
    else:
        countdown_label = _format_remaining_turkish(remaining_seconds)

    return WaitlistItemResponse(
        id=item_id,
        product_id=product_id,
        product_name=product_name,
        product_slug=product_slug,
        store_id=store_id,
        store_name=store_name,
        score_id=score_id,
        initial_price=float(initial_price),
        current_price=float(current_price),
        stock_quantity=stock_quantity,
        in_stock=stock_quantity > 0,
        status=effective_status,
        remaining_seconds=remaining_seconds,
        is_unlocked=is_unlocked,
        countdown_label=countdown_label,
        unlock_at=unlock_utc,
        decided_at=decided_utc,
        created_at=created_utc,
    )


def add_to_waitlist(
    db: Session,
    *,
    current_user: User,
    payload: WaitlistCreateRequest,
) -> WaitlistItemResponse:
    """Ürünü tam 72 saat sonraya kilitli olarak kullanıcının bekleme listesine ekler."""
    product, store_name, _, _ = _get_accessible_product(db, payload.product_id)

    if payload.score_id is not None:
        score_row = db.execute(
            select(SmartFilterScore.id, SmartFilterScore.user_id, SmartFilterScore.product_id).where(
                SmartFilterScore.id == payload.score_id
            )
        ).first()
        if score_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Belirtilen Akıllı Ürün Süzgeci değerlendirmesi bulunamadı.",
            )
        verify_ownership(
            resource_owner_id=score_row.user_id,
            current_user=current_user,
            allow_admin=False,
            resource_label="değerlendirme kaydı",
        )
        if score_row.product_id != payload.product_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Seçilen değerlendirme kaydı bu ürüne ait değil.",
            )

    existing_active = db.scalar(
        select(WaitlistItem.id).where(
            WaitlistItem.user_id == current_user.id,
            WaitlistItem.product_id == product.id,
            WaitlistItem.status.in_(ACTIVE_WAITLIST_STATUSES),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu ürün zaten aktif 72 Saat Bekleme Listenizde bulunuyor.",
        )

    now = utc_now()
    unlock_at = now + timedelta(hours=COOLING_OFF_HOURS)

    item = WaitlistItem(
        user_id=current_user.id,
        product_id=product.id,
        score_id=payload.score_id,
        initial_price=product.price,
        status="beklemede",
        unlock_at=unlock_at,
        created_at=now,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return _build_waitlist_item_response(
        item_id=item.id,
        product_id=product.id,
        product_name=product.name,
        product_slug=product.slug,
        store_id=product.store_id,
        store_name=store_name,
        score_id=item.score_id,
        initial_price=item.initial_price,
        current_price=product.price,
        stock_quantity=product.stock_quantity,
        raw_status=item.status,
        unlock_at=item.unlock_at,
        decided_at=item.decided_at,
        created_at=item.created_at,
        now=now,
    )


def list_waitlist_items(
    db: Session,
    *,
    current_user: User,
    page: int,
    limit: int,
    status_filter: WaitlistStatus | None = None,
) -> tuple[list[WaitlistItemResponse], PaginationMeta]:
    """Kullanıcının 72 Saat Bekleme Listesi kayıtlarını sayfalı olarak döndürür."""
    now = utc_now()
    conditions = [WaitlistItem.user_id == current_user.id]

    if status_filter == "beklemede":
        conditions.append(WaitlistItem.status == "beklemede")
        conditions.append(WaitlistItem.unlock_at > now)
    elif status_filter == "sure_doldu":
        conditions.append(
            (WaitlistItem.status == "sure_doldu")
            | ((WaitlistItem.status == "beklemede") & (WaitlistItem.unlock_at <= now))
        )
    elif status_filter in ("vazgecildi", "satin_alindi"):
        conditions.append(WaitlistItem.status == status_filter)

    total_items = db.scalar(select(func.count(WaitlistItem.id)).where(*conditions)) or 0
    offset = (page - 1) * limit

    stmt = (
        select(
            WaitlistItem.id,
            WaitlistItem.product_id,
            WaitlistItem.score_id,
            WaitlistItem.initial_price,
            WaitlistItem.status,
            WaitlistItem.unlock_at,
            WaitlistItem.decided_at,
            WaitlistItem.created_at,
            Product.name.label("product_name"),
            Product.slug.label("product_slug"),
            Product.price.label("current_price"),
            Product.stock_quantity.label("stock_quantity"),
            Product.store_id.label("store_id"),
            Store.name.label("store_name"),
        )
        .join(Product, Product.id == WaitlistItem.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(*conditions)
        .order_by(WaitlistItem.created_at.desc(), WaitlistItem.id.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(stmt).all()

    items = [
        _build_waitlist_item_response(
            item_id=row.id,
            product_id=row.product_id,
            product_name=row.product_name,
            product_slug=row.product_slug,
            store_id=row.store_id,
            store_name=row.store_name,
            score_id=row.score_id,
            initial_price=row.initial_price,
            current_price=row.current_price,
            stock_quantity=row.stock_quantity,
            raw_status=row.status,
            unlock_at=row.unlock_at,
            decided_at=row.decided_at,
            created_at=row.created_at,
            now=now,
        )
        for row in rows
    ]

    pagination = PaginationMeta.from_query(page=page, limit=limit, total_items=total_items)
    return items, pagination


def _get_waitlist_item_for_owner(
    db: Session,
    *,
    item_id: int,
    current_user: User,
) -> tuple[WaitlistItem, Product, str]:
    """Bekleme listesi kaydını yükler ve IDOR'a karşı sahiplik doğrulaması yapar."""
    stmt = (
        select(WaitlistItem)
        .options(
            load_only(
                WaitlistItem.id,
                WaitlistItem.user_id,
                WaitlistItem.product_id,
                WaitlistItem.score_id,
                WaitlistItem.initial_price,
                WaitlistItem.status,
                WaitlistItem.unlock_at,
                WaitlistItem.decided_at,
                WaitlistItem.created_at,
            )
        )
        .where(WaitlistItem.id == item_id)
    )
    item = db.scalars(stmt).first()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bekleme listesi kaydı bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=item.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="bekleme listesi kaydı",
    )

    product_row = db.execute(
        select(
            Product.id,
            Product.name,
            Product.slug,
            Product.price,
            Product.stock_quantity,
            Product.store_id,
            Store.name.label("store_name"),
        )
        .join(Store, Store.id == Product.store_id)
        .where(Product.id == item.product_id)
    ).first()
    if product_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bekleme listesindeki ürün artık mevcut değil.",
        )

    product = Product(
        id=product_row.id,
        name=product_row.name,
        slug=product_row.slug,
        price=product_row.price,
        stock_quantity=product_row.stock_quantity,
        store_id=product_row.store_id,
    )
    return item, product, product_row.store_name


def decide_waitlist_item(
    db: Session,
    *,
    item_id: int,
    current_user: User,
    payload: WaitlistDecisionRequest,
) -> WaitlistDecisionResponse:
    """Bekleme listesi ürünü için 'vazgecildi' veya 'satin_alindi' kararını işler."""
    item, product, store_name = _get_waitlist_item_for_owner(
        db, item_id=item_id, current_user=current_user
    )
    if item.status in ("vazgecildi", "satin_alindi"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu bekleme listesi kaydı için daha önce karar verilmiş.",
        )

    now = utc_now()
    unlock_utc = _ensure_utc(item.unlock_at)
    remaining_seconds = max(0, int((unlock_utc - now).total_seconds()))

    if payload.decision == "satin_alindi" and remaining_seconds > 0 and not payload.override_confirmed:
        remaining_text = _format_remaining_turkish(remaining_seconds)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"72 saatlik bekleme süreniz henüz dolmadı ({remaining_text}) "
                "Dürtüsel harcamayı önlemek için sürenin dolmasını beklemeniz önerilir; "
                "yine de satın almak istiyorsanız açık onay (override_confirmed=true) göndermelisiniz."
            ),
        )

    item.status = payload.decision
    item.decided_at = now
    db.commit()
    db.refresh(item)

    if payload.decision == "vazgecildi":
        saved_amount = round(float(item.initial_price), 2)
        feedback_message = (
            f"Harika bir öz-kontrol adımı! '{product.name}' ürününden vazgeçerek "
            f"{saved_amount:.2f} TL tutarındaki bütçenizi korudunuz."
        )
    else:
        saved_amount = 0.0
        if remaining_seconds > 0:
            feedback_message = (
                f"Açık onayınızla '{product.name}' için satın alma kararı kaydedildi. "
                "Bilinçli kullanım dileriz."
            )
        else:
            feedback_message = (
                f"72 saatlik düşünme süresinin ardından '{product.name}' için bilinçli satın alma kararınız kaydedildi."
            )

    item_response = _build_waitlist_item_response(
        item_id=item.id,
        product_id=product.id,
        product_name=product.name,
        product_slug=product.slug,
        store_id=product.store_id,
        store_name=store_name,
        score_id=item.score_id,
        initial_price=item.initial_price,
        current_price=product.price,
        stock_quantity=product.stock_quantity,
        raw_status=item.status,
        unlock_at=item.unlock_at,
        decided_at=item.decided_at,
        created_at=item.created_at,
        now=now,
    )

    return WaitlistDecisionResponse(
        item=item_response,
        saved_amount_tl=saved_amount,
        feedback_message=feedback_message,
    )


def delete_waitlist_item(
    db: Session,
    *,
    item_id: int,
    current_user: User,
) -> None:
    """Bekleme listesi kaydını sahiplik kontrolüyle güvenli şekilde siler."""
    item, _product, _store_name = _get_waitlist_item_for_owner(
        db, item_id=item_id, current_user=current_user
    )
    db.delete(item)
    db.commit()


def get_conscious_summary(
    db: Session,
    *,
    current_user: User,
) -> SmartFilterSummaryResponse:
    """Kullanıcının Akıllı Ürün Süzgeci ve 72 Saat Bekleme Listesi tasarruf özetini hesaplar."""
    score_agg = db.execute(
        select(
            func.count(SmartFilterScore.id).label("total_evaluated"),
            func.coalesce(func.avg(SmartFilterScore.score), 0.0).label("avg_score"),
        ).where(SmartFilterScore.user_id == current_user.id)
    ).one()

    waitlist_agg = db.execute(
        select(
            func.coalesce(
                func.sum(case((WaitlistItem.status.in_(ACTIVE_WAITLIST_STATUSES), 1), else_=0)),
                0,
            ).label("active_count"),
            func.coalesce(
                func.sum(case((WaitlistItem.status == "vazgecildi", 1), else_=0)),
                0,
            ).label("abandoned_count"),
            func.coalesce(
                func.sum(case((WaitlistItem.status == "satin_alindi", 1), else_=0)),
                0,
            ).label("purchased_count"),
            func.coalesce(
                func.sum(
                    case(
                        (WaitlistItem.status == "vazgecildi", WaitlistItem.initial_price),
                        else_=0,
                    )
                ),
                0,
            ).label("protected_budget"),
        ).where(WaitlistItem.user_id == current_user.id)
    ).one()

    total_evaluated = int(score_agg.total_evaluated or 0)
    average_score = round(float(score_agg.avg_score or 0.0), 2)
    active_count = int(waitlist_agg.active_count or 0)
    abandoned_count = int(waitlist_agg.abandoned_count or 0)
    purchased_count = int(waitlist_agg.purchased_count or 0)
    protected_budget_tl = round(float(waitlist_agg.protected_budget or 0.0), 2)

    if abandoned_count > 0:
        supportive_message = (
            f"72 saat kuralıyla {abandoned_count} üründen vazgeçerek toplam "
            f"{protected_budget_tl:.2f} TL bütçenizi korudunuz. Harika bir bilinçli tüketim alışkanlığı!"
        )
    elif total_evaluated > 0 or active_count > 0:
        supportive_message = (
            "Alışveriş kararlarınızı Akıllı Ürün Süzgeci ile tartmanız dürtüsel harcamaları "
            "önlemenin en etkili yoludur."
        )
    else:
        supportive_message = (
            "Henüz bir ürün değerlendirmesi yapmadınız. Beğendiğiniz bir ürünü Akıllı Ürün Süzgeci "
            "ile değerlendirerek bilinçli alışveriş yolculuğunuza başlayabilirsiniz."
        )

    return SmartFilterSummaryResponse(
        total_evaluated_count=total_evaluated,
        average_score=average_score,
        active_waitlist_count=active_count,
        abandoned_count=abandoned_count,
        purchased_count=purchased_count,
        protected_budget_tl=protected_budget_tl,
        supportive_message=supportive_message,
    )
