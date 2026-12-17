"""Kişisel aylık bütçe limiti, harcama takibi ve dürtüsel alışveriş tasarruf raporu servisleri."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.db.base import utc_now
from app.models.budget import UserBudget
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.smart_filter import WaitlistItem
from app.models.user import User
from app.schemas.budget import (
    YEAR_MONTH_PATTERN,
    BudgetCategoryBreakdownItem,
    BudgetSavingsReportResponse,
    BudgetStatusLevel,
    BudgetStatusResponse,
    BudgetUpsertRequest,
    MonthlySavingsItem,
)
from app.schemas.commerce import CartBudgetWarning
from app.schemas.smart_filter import SmartFilterBudgetContext

TURKISH_MONTH_ABBR: tuple[str, ...] = (
    "Oca",
    "Şub",
    "Mar",
    "Nis",
    "May",
    "Haz",
    "Tem",
    "Ağu",
    "Eyl",
    "Eki",
    "Kas",
    "Ara",
)


@dataclass(frozen=True, slots=True)
class ActiveBudgetSnapshot:
    """Aktif ayın bütçe limiti ve güncel harcama özeti."""

    year_month: str
    monthly_limit: Decimal
    warning_threshold_pct: int
    total_spent: Decimal
    remaining_budget: Decimal


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def current_year_month() -> str:
    """Geçerli UTC yıl-ay anahtarını (`YYYY-MM`) döndürür."""
    return utc_now().strftime("%Y-%m")


def resolve_year_month(month: str | None) -> str:
    """Opsiyonel ay parametresini doğrular veya geçerli aya düşer."""
    if month is None or not month.strip():
        return current_year_month()
    cleaned = month.strip()
    if not YEAR_MONTH_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ay formatı 'YYYY-MM' biçiminde olmalıdır (ör. 2026-12).",
        )
    return cleaned


def month_utc_bounds(year_month: str) -> tuple[datetime, datetime]:
    """`YYYY-MM` için `[ay_başı, sonraki_ay_başı)` UTC zaman aralığını döndürür."""
    year_str, month_str = year_month.split("-")
    year = int(year_str)
    month = int(month_str)
    start = datetime(year, month, 1, tzinfo=timezone.utc)
    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(year, month + 1, 1, tzinfo=timezone.utc)
    return start, end


def format_month_label(year_month: str) -> str:
    """`2026-12` değerini `Ara 2026` etiketine dönüştürür."""
    year_str, month_str = year_month.split("-")
    month_idx = int(month_str) - 1
    return f"{TURKISH_MONTH_ABBR[month_idx]} {year_str}"


def build_recent_months(months: int) -> list[str]:
    """Geçerli ay dahil geriye doğru `months` adet `YYYY-MM` listesi üretir (eskiden yeniye)."""
    now = utc_now()
    year = now.year
    month = now.month
    keys: list[str] = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    keys.reverse()
    return keys


def _fetch_monthly_spent(
    db: Session,
    *,
    user_id: int,
    start_dt: datetime,
    end_dt: datetime,
) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.user_id == user_id,
            Order.status != "iptal",
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
        )
    )
    return Decimal(total or 0).quantize(Decimal("0.01"))


def get_active_budget_snapshot(
    db: Session,
    *,
    user_id: int,
    year_month: str | None = None,
) -> ActiveBudgetSnapshot | None:
    """Kullanıcının hedef ayda tanımlı bütçesi varsa harcama özetiyle döndürür."""
    target_month = resolve_year_month(year_month)
    budget = db.scalars(
        select(UserBudget)
        .options(
            load_only(
                UserBudget.id,
                UserBudget.monthly_limit,
                UserBudget.warning_threshold_pct,
            )
        )
        .where(
            UserBudget.user_id == user_id,
            UserBudget.year_month == target_month,
        )
    ).first()
    if budget is None:
        return None

    start_dt, end_dt = month_utc_bounds(target_month)
    total_spent = _fetch_monthly_spent(db, user_id=user_id, start_dt=start_dt, end_dt=end_dt)
    monthly_limit = Decimal(budget.monthly_limit).quantize(Decimal("0.01"))
    remaining = (monthly_limit - total_spent).quantize(Decimal("0.01"))
    return ActiveBudgetSnapshot(
        year_month=target_month,
        monthly_limit=monthly_limit,
        warning_threshold_pct=int(budget.warning_threshold_pct),
        total_spent=total_spent,
        remaining_budget=remaining,
    )


def upsert_my_budget(
    db: Session,
    *,
    current_user: User,
    payload: BudgetUpsertRequest,
) -> BudgetStatusResponse:
    """Kullanıcının aylık alışveriş bütçe limitini oluşturur veya günceller."""
    target_month = payload.year_month or current_year_month()
    limit_val = payload.monthly_limit.quantize(Decimal("0.01"))

    record = db.scalars(
        select(UserBudget)
        .options(
            load_only(
                UserBudget.id,
                UserBudget.user_id,
                UserBudget.year_month,
                UserBudget.monthly_limit,
                UserBudget.warning_threshold_pct,
            )
        )
        .where(
            UserBudget.user_id == current_user.id,
            UserBudget.year_month == target_month,
        )
    ).first()

    if record is None:
        record = UserBudget(
            user_id=current_user.id,
            year_month=target_month,
            monthly_limit=limit_val,
            warning_threshold_pct=payload.warning_threshold_pct,
        )
        db.add(record)
    else:
        record.monthly_limit = limit_val
        record.warning_threshold_pct = payload.warning_threshold_pct

    db.commit()
    return get_my_budget_status(db, current_user=current_user, year_month=target_month)


def get_my_budget_status(
    db: Session,
    *,
    current_user: User,
    year_month: str | None = None,
) -> BudgetStatusResponse:
    """Aylık bütçe durumunu, kalan tutarı ve kategori harcama dağılımını döndürür."""
    target_month = resolve_year_month(year_month)
    start_dt, end_dt = month_utc_bounds(target_month)

    budget = db.scalars(
        select(UserBudget)
        .options(
            load_only(
                UserBudget.id,
                UserBudget.monthly_limit,
                UserBudget.warning_threshold_pct,
            )
        )
        .where(
            UserBudget.user_id == current_user.id,
            UserBudget.year_month == target_month,
        )
    ).first()

    total_spent = _fetch_monthly_spent(
        db,
        user_id=current_user.id,
        start_dt=start_dt,
        end_dt=end_dt,
    )

    cat_rows = db.execute(
        select(
            Category.id,
            Category.name,
            func.coalesce(func.sum(OrderItem.line_total), 0).label("cat_total"),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .join(Category, Category.id == Product.category_id)
        .where(
            Order.user_id == current_user.id,
            Order.status != "iptal",
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
        )
        .group_by(Category.id, Category.name)
        .order_by(func.sum(OrderItem.line_total).desc(), Category.id.asc())
    ).all()

    breakdown: list[BudgetCategoryBreakdownItem] = []
    for cat_id, cat_name, cat_total in cat_rows:
        spent_dec = Decimal(cat_total or 0).quantize(Decimal("0.01"))
        pct = (
            round(float(spent_dec / total_spent * Decimal("100")), 1)
            if total_spent > 0
            else 0.0
        )
        breakdown.append(
            BudgetCategoryBreakdownItem(
                category_id=cat_id,
                category_name=cat_name,
                total_spent=spent_dec,
                percentage=min(100.0, pct),
            )
        )

    if budget is None:
        return BudgetStatusResponse(
            year_month=target_month,
            has_budget=False,
            monthly_limit=None,
            warning_threshold_pct=80,
            total_spent=total_spent,
            remaining_budget=None,
            usage_pct=0.0,
            is_warning=False,
            is_exceeded=False,
            status_level="none",
            status_message=(
                "Bu ay için henüz kişisel alışveriş bütçe limiti belirlemediniz. "
                "Aylık hedefinizi tanımlayarak harcamalarınızı kolayca takip edebilirsiniz."
            ),
            category_breakdown=breakdown,
        )

    monthly_limit = Decimal(budget.monthly_limit).quantize(Decimal("0.01"))
    threshold_pct = int(budget.warning_threshold_pct)
    remaining_budget = (monthly_limit - total_spent).quantize(Decimal("0.01"))
    usage_pct = (
        round(float(total_spent / monthly_limit * Decimal("100")), 1)
        if monthly_limit > 0
        else 0.0
    )

    is_exceeded = total_spent > monthly_limit
    is_warning = not is_exceeded and usage_pct >= float(threshold_pct)

    if is_exceeded:
        over_amount = (total_spent - monthly_limit).quantize(Decimal("0.01"))
        status_level: BudgetStatusLevel = "danger"
        status_message = (
            f"Bu ayki alışverişleriniz belirlediğiniz {monthly_limit:.2f} TL bütçeyi "
            f"{over_amount:.2f} TL aştı. Yeni alımlar için 72 Saat Bekleme Listesi'nden destek alabilirsiniz."
        )
    elif is_warning:
        status_level = "warning"
        status_message = (
            f"Aylık bütçenizin %{usage_pct:.1f}'ini kullandınız (uyarı eşiğiniz %{threshold_pct}). "
            f"Kalan bütçeniz: {remaining_budget:.2f} TL."
        )
    else:
        status_level = "success"
        status_message = (
            f"Bütçe planınızla uyumlusunuz. Kalan bütçeniz: {remaining_budget:.2f} TL "
            f"(kullanım %{usage_pct:.1f})."
        )

    return BudgetStatusResponse(
        year_month=target_month,
        has_budget=True,
        monthly_limit=monthly_limit,
        warning_threshold_pct=threshold_pct,
        total_spent=total_spent,
        remaining_budget=remaining_budget,
        usage_pct=usage_pct,
        is_warning=is_warning,
        is_exceeded=is_exceeded,
        status_level=status_level,
        status_message=status_message,
        category_breakdown=breakdown,
    )


def get_my_savings_report(
    db: Session,
    *,
    current_user: User,
    months: int = 6,
) -> BudgetSavingsReportResponse:
    """Son N ayın harcama ve 72 Saat Bekleme Listesi'nde vazgeçilen tasarruf karşılaştırmasını döndürür."""
    month_keys = build_recent_months(months)
    oldest_start, _ = month_utc_bounds(month_keys[0])
    _, newest_end = month_utc_bounds(month_keys[-1])

    budget_rows = db.execute(
        select(UserBudget.year_month, UserBudget.monthly_limit).where(
            UserBudget.user_id == current_user.id,
            UserBudget.year_month.in_(month_keys),
        )
    ).all()
    budget_map: dict[str, Decimal] = {
        ym: Decimal(limit).quantize(Decimal("0.01")) for ym, limit in budget_rows
    }

    spent_by_month: dict[str, Decimal] = {ym: Decimal("0.00") for ym in month_keys}
    order_rows = db.execute(
        select(Order.created_at, Order.total_amount).where(
            Order.user_id == current_user.id,
            Order.status != "iptal",
            Order.created_at >= oldest_start,
            Order.created_at < newest_end,
        )
    ).all()
    for created_at, amount in order_rows:
        ym = _ensure_utc(created_at).strftime("%Y-%m")
        if ym in spent_by_month:
            spent_by_month[ym] = (spent_by_month[ym] + Decimal(amount or 0)).quantize(Decimal("0.01"))

    saved_by_month: dict[str, Decimal] = {ym: Decimal("0.00") for ym in month_keys}
    abandoned_by_month: dict[str, int] = {ym: 0 for ym in month_keys}
    waitlist_rows = db.execute(
        select(
            WaitlistItem.decided_at,
            WaitlistItem.created_at,
            WaitlistItem.initial_price,
        ).where(
            WaitlistItem.user_id == current_user.id,
            WaitlistItem.status == "vazgecildi",
        )
    ).all()
    for decided_at, created_at, initial_price in waitlist_rows:
        ref_dt = _ensure_utc(decided_at or created_at)
        if oldest_start <= ref_dt < newest_end:
            ym = ref_dt.strftime("%Y-%m")
            if ym in saved_by_month:
                saved_by_month[ym] = (
                    saved_by_month[ym] + Decimal(initial_price or 0)
                ).quantize(Decimal("0.01"))
                abandoned_by_month[ym] += 1

    series: list[MonthlySavingsItem] = []
    total_spent = Decimal("0.00")
    total_saved = Decimal("0.00")
    total_abandoned = 0

    for ym in month_keys:
        spent = spent_by_month[ym]
        saved = saved_by_month[ym]
        abandoned = abandoned_by_month[ym]
        total_spent += spent
        total_saved += saved
        total_abandoned += abandoned
        series.append(
            MonthlySavingsItem(
                year_month=ym,
                label=format_month_label(ym),
                monthly_limit=budget_map.get(ym),
                spent_amount=spent,
                saved_amount=saved,
                abandoned_count=abandoned,
            )
        )

    total_spent = total_spent.quantize(Decimal("0.01"))
    total_saved = total_saved.quantize(Decimal("0.01"))
    denom = total_spent + total_saved
    net_protection_rate_pct = (
        round(float(total_saved / denom * Decimal("100")), 1) if denom > 0 else 0.0
    )

    if total_saved > 0:
        supportive_summary = (
            f"Son {months} ayda 72 Saat Bekleme Listesi'nde {total_abandoned} dürtüsel alımdan "
            f"vazgeçerek toplam {total_saved:.2f} TL tasarruf sağladınız."
        )
    else:
        supportive_summary = (
            f"Son {months} ayda henüz bekleme listesinden vazgeçilen bir ürün bulunmuyor. "
            "Kararsız kaldığınız ürünleri 72 Saat Bekleme Listesi'ne ekleyerek tasarruf takibine başlayabilirsiniz."
        )

    return BudgetSavingsReportResponse(
        months=months,
        total_spent=total_spent,
        total_saved=total_saved,
        abandoned_count=total_abandoned,
        net_protection_rate_pct=min(100.0, net_protection_rate_pct),
        supportive_summary=supportive_summary,
        monthly_series=series,
    )


def evaluate_cart_budget_warning(
    db: Session,
    *,
    user_id: int,
    cart_total: Decimal,
) -> CartBudgetWarning | None:
    """Sepet tutarı aktif aylık kalan bütçeyi aşıyorsa destekleyici uyarı nesnesi döndürür."""
    if cart_total <= 0:
        return None
    snapshot = get_active_budget_snapshot(db, user_id=user_id)
    if snapshot is None:
        return None
    if cart_total <= snapshot.remaining_budget:
        return None

    exceeded_amount = (cart_total - snapshot.remaining_budget).quantize(Decimal("0.01"))
    return CartBudgetWarning(
        active=True,
        year_month=snapshot.year_month,
        monthly_limit=snapshot.monthly_limit,
        total_spent=snapshot.total_spent,
        remaining_budget=snapshot.remaining_budget,
        cart_total=cart_total.quantize(Decimal("0.01")),
        exceeded_amount=exceeded_amount,
        message=(
            f"Bu sipariş aylık bütçenizi {exceeded_amount:.2f} TL aşıyor; "
            "dilerseniz 72 Saat Bekleme Listesi'ne alabilirsiniz."
        ),
    )


def get_smart_filter_budget_context(
    db: Session,
    *,
    user_id: int,
    product_price: Decimal,
) -> SmartFilterBudgetContext | None:
    """Akıllı Ürün Süzgeci için kullanıcının kalan aylık bütçe oranını ve rehber mesajını üretir."""
    snapshot = get_active_budget_snapshot(db, user_id=user_id)
    if snapshot is None:
        return None

    remaining_ratio = (
        round(float(snapshot.remaining_budget / snapshot.monthly_limit * Decimal("100")), 1)
        if snapshot.monthly_limit > 0
        else 0.0
    )
    fits = product_price <= snapshot.remaining_budget
    price_ratio_of_remaining = (
        round(float(product_price / snapshot.remaining_budget * Decimal("100")), 1)
        if snapshot.remaining_budget > 0
        else None
    )

    if snapshot.remaining_budget <= 0:
        guidance = (
            f"Aktif aylık bütçenizin kalan tutarı {snapshot.remaining_budget:.2f} TL "
            f"(limitinizin %{remaining_ratio:.1f}'i). Bu ürün mevcut aylık bütçenizi zorlayabilir."
        )
    elif fits:
        guidance = (
            f"Aktif aylık bütçenizin %{remaining_ratio:.1f}'i ({snapshot.remaining_budget:.2f} TL) "
            f"kalmış durumda; bu ürün kalan bütçenizin %{price_ratio_of_remaining:.1f}'ine denk geliyor."
        )
    else:
        over = (product_price - snapshot.remaining_budget).quantize(Decimal("0.01"))
        guidance = (
            f"Aktif aylık bütçenizin %{remaining_ratio:.1f}'i ({snapshot.remaining_budget:.2f} TL) "
            f"kalmış durumda; bu ürün kalan bütçenizi {over:.2f} TL aşıyor."
        )

    return SmartFilterBudgetContext(
        has_budget=True,
        year_month=snapshot.year_month,
        monthly_limit=float(snapshot.monthly_limit),
        remaining_budget=float(snapshot.remaining_budget),
        remaining_budget_ratio_pct=remaining_ratio,
        product_price_ratio_of_remaining_pct=price_ratio_of_remaining,
        fits_remaining_budget=fits,
        guidance_message=guidance,
    )
