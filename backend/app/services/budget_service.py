"""Kişisel Aylık Bütçe Limiti, Harcama Analizi ve Dürtüsel Alışveriş Tasarruf Raporu servisleri."""

from __future__ import annotations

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
    BudgetCategoryBreakdown,
    BudgetStatusResponse,
    BudgetUpsertRequest,
    BudgetUpsertResponse,
    CartBudgetWarning,
    MonthlySavingsItem,
    SavingsReportResponse,
    SmartFilterBudgetContext,
    validate_year_month_str,
)

TURKISH_MONTH_NAMES: dict[int, str] = {
    1: "Ocak",
    2: "Şubat",
    3: "Mart",
    4: "Nisan",
    5: "Mayıs",
    6: "Haziran",
    7: "Temmuz",
    8: "Ağustos",
    9: "Eylül",
    10: "Ekim",
    11: "Kasım",
    12: "Aralık",
}


def current_year_month() -> str:
    """UTC zamanına göre içinde bulunulan ayı `YYYY-MM` biçiminde döndürür."""
    return utc_now().strftime("%Y-%m")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _month_date_range(year_month: str) -> tuple[datetime, datetime]:
    """`YYYY-MM` için [ay başı, sonraki ay başı) UTC aralığını döndürür."""
    year_str, month_str = year_month.split("-")
    year, month = int(year_str), int(month_str)
    start = datetime(year, month, 1, 0, 0, 0, tzinfo=timezone.utc)
    if month == 12:
        end = datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    else:
        end = datetime(year, month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    return start, end


def _shift_year_month(year_month: str, delta_months: int) -> str:
    """`YYYY-MM` değerini verilen ay sayısı kadar ileri/geri kaydırır."""
    year_str, month_str = year_month.split("-")
    total_months = int(year_str) * 12 + (int(month_str) - 1) + delta_months
    new_year, new_month_zero = divmod(total_months, 12)
    return f"{new_year:04d}-{new_month_zero + 1:02d}"


def _format_month_label(year_month: str) -> str:
    year_str, month_str = year_month.split("-")
    month_name = TURKISH_MONTH_NAMES.get(int(month_str), month_str)
    return f"{month_name} {year_str}"


def _get_user_budget_record(
    db: Session,
    *,
    user_id: int,
    year_month: str,
) -> UserBudget | None:
    return db.scalars(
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
            UserBudget.user_id == user_id,
            UserBudget.year_month == year_month,
        )
    ).first()


def _get_monthly_spent(
    db: Session,
    *,
    user_id: int,
    start: datetime,
    end: datetime,
) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.user_id == user_id,
            Order.status != "iptal",
            Order.created_at >= start,
            Order.created_at < end,
        )
    )
    return Decimal(str(total or 0)).quantize(Decimal("0.01"))


def _get_category_breakdown(
    db: Session,
    *,
    user_id: int,
    start: datetime,
    end: datetime,
    total_spent: Decimal,
) -> list[BudgetCategoryBreakdown]:
    rows = db.execute(
        select(
            Category.id,
            func.coalesce(Category.name, "Diğer").label("category_name"),
            func.coalesce(func.sum(OrderItem.line_total), 0).label("cat_total"),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .outerjoin(Category, Category.id == Product.category_id)
        .where(
            Order.user_id == user_id,
            Order.status != "iptal",
            Order.created_at >= start,
            Order.created_at < end,
        )
        .group_by(Category.id, Category.name)
        .order_by(func.sum(OrderItem.line_total).desc())
    ).all()

    breakdown: list[BudgetCategoryBreakdown] = []
    for cat_id, cat_name, cat_total in rows:
        amount = Decimal(str(cat_total or 0)).quantize(Decimal("0.01"))
        pct = round(float(amount / total_spent * 100), 1) if total_spent > 0 else 0.0
        breakdown.append(
            BudgetCategoryBreakdown(
                category_id=cat_id,
                category_name=cat_name,
                total_spent=amount,
                percentage=min(100.0, max(0.0, pct)),
            )
        )
    return breakdown


def upsert_user_budget(
    db: Session,
    *,
    current_user: User,
    payload: BudgetUpsertRequest,
) -> BudgetUpsertResponse:
    """Kullanıcının belirtilen ay için kişisel alışveriş bütçesini oluşturur veya günceller."""
    target_month = payload.year_month or current_year_month()
    limit_val = payload.monthly_limit.quantize(Decimal("0.01"))

    record = _get_user_budget_record(
        db, user_id=current_user.id, year_month=target_month
    )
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
    db.refresh(record)

    return BudgetUpsertResponse(
        id=record.id,
        user_id=record.user_id,
        year_month=record.year_month,
        monthly_limit=Decimal(record.monthly_limit).quantize(Decimal("0.01")),
        warning_threshold_pct=record.warning_threshold_pct,
    )


def get_budget_status(
    db: Session,
    *,
    current_user: User,
    month: str | None = None,
) -> BudgetStatusResponse:
    """Belirtilen ayın bütçe limitini, harcamasını, kalan tutarını ve kategori dağılımını döndürür."""
    try:
        target_month = validate_year_month_str(month) or current_year_month()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    start, end = _month_date_range(target_month)
    total_spent = _get_monthly_spent(
        db, user_id=current_user.id, start=start, end=end
    )
    category_breakdown = _get_category_breakdown(
        db,
        user_id=current_user.id,
        start=start,
        end=end,
        total_spent=total_spent,
    )

    budget = _get_user_budget_record(
        db, user_id=current_user.id, year_month=target_month
    )
    if budget is None:
        return BudgetStatusResponse(
            has_budget=False,
            year_month=target_month,
            monthly_limit=None,
            warning_threshold_pct=None,
            total_spent=total_spent,
            remaining_budget=None,
            usage_pct=0.0,
            status_token="unset",
            is_warning_reached=False,
            is_over_budget=False,
            status_message=(
                f"{_format_month_label(target_month)} için henüz bir alışveriş bütçesi belirlemediniz. "
                "Hedef bütçenizi tanımlayarak harcamalarınızı takip edebilirsiniz."
            ),
            category_breakdown=category_breakdown,
        )

    monthly_limit = Decimal(budget.monthly_limit).quantize(Decimal("0.01"))
    remaining_budget = (monthly_limit - total_spent).quantize(Decimal("0.01"))
    usage_pct = round(float(total_spent / monthly_limit * 100), 1) if monthly_limit > 0 else 0.0
    is_over_budget = total_spent > monthly_limit
    is_warning_reached = usage_pct >= budget.warning_threshold_pct

    if is_over_budget:
        over_amount = (total_spent - monthly_limit).quantize(Decimal("0.01"))
        status_token = "danger"
        status_message = (
            f"Bu ay bütçenizi {over_amount:.2f} TL aştınız. "
            "Yeni alımlarda 72 Saat Bekleme Listesi'ni kullanarak harcamalarınızı dengeleyebilirsiniz."
        )
    elif is_warning_reached:
        status_token = "warning"
        status_message = (
            f"Aylık bütçenizin %{usage_pct:.1f}'ini kullandınız (uyarı eşiği: %{budget.warning_threshold_pct}). "
            f"Kalan bütçeniz: {remaining_budget:.2f} TL."
        )
    else:
        status_token = "success"
        status_message = (
            f"Bütçeniz dengede! Aylık limitinizin %{usage_pct:.1f}'ini kullandınız; "
            f"kalan bütçeniz {remaining_budget:.2f} TL."
        )

    return BudgetStatusResponse(
        has_budget=True,
        year_month=target_month,
        monthly_limit=monthly_limit,
        warning_threshold_pct=budget.warning_threshold_pct,
        total_spent=total_spent,
        remaining_budget=remaining_budget,
        usage_pct=usage_pct,
        status_token=status_token,
        is_warning_reached=is_warning_reached,
        is_over_budget=is_over_budget,
        status_message=status_message,
        category_breakdown=category_breakdown,
    )


def get_savings_report(
    db: Session,
    *,
    current_user: User,
    months: int = 6,
) -> SavingsReportResponse:
    """Son N ayın aylık harcaması vs. 72 Saat Bekleme Listesi'nden vazgeçilen tasarrufu döndürür."""
    cur_month = current_year_month()
    month_keys = [
        _shift_year_month(cur_month, -offset)
        for offset in range(months - 1, -1, -1)
    ]
    range_start, _ = _month_date_range(month_keys[0])
    _, range_end = _month_date_range(month_keys[-1])

    order_rows = db.execute(
        select(Order.created_at, Order.total_amount).where(
            Order.user_id == current_user.id,
            Order.status != "iptal",
            Order.created_at >= range_start,
            Order.created_at < range_end,
        )
    ).all()

    waitlist_rows = db.execute(
        select(
            func.coalesce(WaitlistItem.decided_at, WaitlistItem.created_at).label("decision_dt"),
            WaitlistItem.initial_price,
        ).where(
            WaitlistItem.user_id == current_user.id,
            WaitlistItem.status == "vazgecildi",
            func.coalesce(WaitlistItem.decided_at, WaitlistItem.created_at) >= range_start,
            func.coalesce(WaitlistItem.decided_at, WaitlistItem.created_at) < range_end,
        )
    ).all()

    spent_by_month: dict[str, Decimal] = {m: Decimal("0.00") for m in month_keys}
    orders_by_month: dict[str, int] = {m: 0 for m in month_keys}
    savings_by_month: dict[str, Decimal] = {m: Decimal("0.00") for m in month_keys}
    abandoned_by_month: dict[str, int] = {m: 0 for m in month_keys}

    for created_at, total_amount in order_rows:
        ym = _ensure_utc(created_at).strftime("%Y-%m")
        if ym in spent_by_month:
            spent_by_month[ym] += Decimal(str(total_amount or 0))
            orders_by_month[ym] += 1

    for decision_dt, initial_price in waitlist_rows:
        ym = _ensure_utc(decision_dt).strftime("%Y-%m")
        if ym in savings_by_month:
            savings_by_month[ym] += Decimal(str(initial_price or 0))
            abandoned_by_month[ym] += 1

    monthly_series: list[MonthlySavingsItem] = []
    total_spent = Decimal("0.00")
    total_savings = Decimal("0.00")
    total_abandoned = 0

    for ym in month_keys:
        m_spent = spent_by_month[ym].quantize(Decimal("0.01"))
        m_savings = savings_by_month[ym].quantize(Decimal("0.01"))
        m_abandoned = abandoned_by_month[ym]
        total_spent += m_spent
        total_savings += m_savings
        total_abandoned += m_abandoned
        monthly_series.append(
            MonthlySavingsItem(
                year_month=ym,
                month_label=_format_month_label(ym),
                total_spent=m_spent,
                prevented_impulse_savings=m_savings,
                abandoned_count=m_abandoned,
                order_count=orders_by_month[ym],
            )
        )

    total_spent = total_spent.quantize(Decimal("0.01"))
    total_savings = total_savings.quantize(Decimal("0.01"))
    combined = total_spent + total_savings
    savings_ratio = (
        round(float(total_savings / combined * 100), 1) if combined > 0 else 0.0
    )

    if total_abandoned > 0:
        supportive_message = (
            f"Son {months} ayda 72 Saat Bekleme Listesi'nden vazgeçtiğiniz {total_abandoned} ürünle "
            f"{total_savings:.2f} TL tutarında dürtüsel harcamayı önlediniz."
        )
    else:
        supportive_message = (
            f"Son {months} ayda henüz bekleme listesinden vazgeçilen bir ürün bulunmuyor. "
            "Kararsız kaldığınız ürünleri 72 Saat Bekleme Listesi'ne alarak tasarrufunuzu burada izleyebilirsiniz."
        )

    return SavingsReportResponse(
        months=months,
        total_spent=total_spent,
        total_prevented_savings=total_savings,
        total_abandoned_count=total_abandoned,
        savings_ratio_pct=savings_ratio,
        supportive_message=supportive_message,
        monthly_series=monthly_series,
    )


def evaluate_cart_budget_warning(
    db: Session,
    *,
    user_id: int,
    cart_total: Decimal,
) -> CartBudgetWarning | None:
    """Sepet tutarını kullanıcının aktif aylık bütçesiyle karşılaştırır; eşik/aşım varsa uyarı döner."""
    if cart_total <= Decimal("0.00"):
        return None

    ym = current_year_month()
    budget = _get_user_budget_record(db, user_id=user_id, year_month=ym)
    if budget is None:
        return None

    start, end = _month_date_range(ym)
    current_spent = _get_monthly_spent(db, user_id=user_id, start=start, end=end)
    monthly_limit = Decimal(budget.monthly_limit).quantize(Decimal("0.01"))
    remaining_budget = (monthly_limit - current_spent).quantize(Decimal("0.01"))
    projected_spent = (current_spent + cart_total).quantize(Decimal("0.01"))
    usage_pct_after = (
        round(float(projected_spent / monthly_limit * 100), 1)
        if monthly_limit > 0
        else 0.0
    )

    exceeds_budget = projected_spent > monthly_limit
    warning_reached = usage_pct_after >= budget.warning_threshold_pct

    if not exceeds_budget and not warning_reached:
        return None

    if exceeds_budget:
        exceeded_amount = (projected_spent - monthly_limit).quantize(Decimal("0.01"))
        return CartBudgetWarning(
            active=True,
            exceeds_budget=True,
            warning_reached=True,
            year_month=ym,
            monthly_limit=monthly_limit,
            current_spent=current_spent,
            remaining_budget=remaining_budget,
            cart_total=cart_total.quantize(Decimal("0.01")),
            projected_spent=projected_spent,
            exceeded_amount=exceeded_amount,
            usage_pct_after_cart=usage_pct_after,
            badge_token="danger",
            message=(
                f"Bu sipariş aylık bütçenizi {exceeded_amount:.2f} TL aşıyor; "
                "dilerseniz 72 Saat Bekleme Listesi'ne alabilirsiniz."
            ),
        )

    return CartBudgetWarning(
        active=True,
        exceeds_budget=False,
        warning_reached=True,
        year_month=ym,
        monthly_limit=monthly_limit,
        current_spent=current_spent,
        remaining_budget=remaining_budget,
        cart_total=cart_total.quantize(Decimal("0.01")),
        projected_spent=projected_spent,
        exceeded_amount=Decimal("0.00"),
        usage_pct_after_cart=usage_pct_after,
        badge_token="warning",
        message=(
            f"Bu siparişle aylık bütçenizin %{usage_pct_after:.1f}'ine ulaşıyorsunuz "
            f"(uyarı eşiği: %{budget.warning_threshold_pct}). Dilerseniz 72 Saat Bekleme Listesi'ne alabilirsiniz."
        ),
    )


def get_smart_filter_budget_context(
    db: Session,
    *,
    user_id: int,
    product_price: Decimal,
) -> SmartFilterBudgetContext:
    """Akıllı Ürün Süzgeci değerlendirmesi için aktif aylık kalan bütçe bağlamını döndürür."""
    ym = current_year_month()
    budget = _get_user_budget_record(db, user_id=user_id, year_month=ym)
    if budget is None:
        return SmartFilterBudgetContext(
            has_budget=False,
            year_month=ym,
            advisory_message=(
                "Henüz aylık alışveriş bütçesi belirlemediniz. Bütçem sayfasından limit tanımlayarak "
                "bütçe uyumunuzu otomatik ölçebilirsiniz."
            ),
        )

    start, end = _month_date_range(ym)
    current_spent = _get_monthly_spent(db, user_id=user_id, start=start, end=end)
    monthly_limit = Decimal(budget.monthly_limit).quantize(Decimal("0.01"))
    remaining_budget = (monthly_limit - current_spent).quantize(Decimal("0.01"))
    remaining_ratio_pct = (
        round(max(0.0, float(remaining_budget / monthly_limit * 100)), 1)
        if monthly_limit > 0
        else 0.0
    )

    fits = remaining_budget >= product_price
    if remaining_budget > 0:
        product_share = round(float(product_price / remaining_budget * 100), 1)
    else:
        product_share = 100.0

    if remaining_budget <= 0:
        advisory = (
            f"Bu ayki {monthly_limit:.2f} TL bütçeniz dolmuş görünüyor; bu ürün bütçenizi zorlayabilir."
        )
    elif not fits:
        over = (product_price - remaining_budget).quantize(Decimal("0.01"))
        advisory = (
            f"Kalan aylık bütçeniz {remaining_budget:.2f} TL (%{remaining_ratio_pct:.1f}); "
            f"bu ürün kalan bütçenizi {over:.2f} TL aşıyor."
        )
    else:
        advisory = (
            f"Kalan aylık bütçeniz {remaining_budget:.2f} TL (%{remaining_ratio_pct:.1f}); "
            f"bu ürün kalan bütçenizin %{product_share:.1f}'ini oluşturuyor."
        )

    return SmartFilterBudgetContext(
        has_budget=True,
        year_month=ym,
        monthly_limit=monthly_limit,
        remaining_budget=remaining_budget,
        remaining_ratio_pct=remaining_ratio_pct,
        product_share_of_remaining_pct=product_share,
        fits_remaining_budget=fits,
        advisory_message=advisory,
    )
