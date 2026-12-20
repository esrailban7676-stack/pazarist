"""Bilinçli Komşu Profili rozet ve katkı kuralları servisi (reklamsız, manipülasyonsuz)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, load_only

from app.db.base import utc_now
from app.models.commerce import Order, OrderItem
from app.models.neighbor import NeighborBadge
from app.models.smart_filter import WaitlistItem
from app.models.user import User
from app.schemas.neighbor import (
    NeighborBadgeResponse,
    NeighborProfileSummaryResponse,
    NeighborSummaryStats,
)

NEIGHBOR_MANIFESTO = (
    "Pazarist'te daha çok harcadığınız için değil; ihtiyacınızı 72 saat düşünüp "
    "dürtüsel alımdan vazgeçtiğinizde, mahalle esnafınızdan Gel-Al ile alışveriş "
    "yaptığınızda, onarımı ve dayanışmayı seçtiğinizde takdir edilirsiniz."
)


@dataclass(frozen=True, slots=True)
class _BadgeRule:
    code: str
    name: str
    description: str
    criteria_note: str
    target: int


BADGE_RULES: tuple[_BadgeRule, ...] = (
    _BadgeRule(
        code="bilincli_karar_verici",
        name="Bilinçli Karar Verici",
        description="72 Saat Bekleme Listesi'ni kullanarak dürtüsel harcamadan bilinçli biçimde vazgeçer.",
        criteria_note="72 Saat Bekleme Listesi'nde en az 1 üründen vazgeçildiğinde kazanılır.",
        target=1,
    ),
    _BadgeRule(
        code="mahalle_dostu",
        name="Mahalle Dostu",
        description="Kargo paketi yerine dükkândan Gel-Al teslimatıyla mahalle esnafını doğrudan destekler.",
        criteria_note="En az 1 adet Mağazadan Teslim (Gel-Al) siparişi ile kazanılır.",
        target=1,
    ),
    _BadgeRule(
        code="onarim_savunucusu",
        name="Onarım Savunucusu",
        description="Yenisini almak yerine tamir, bakım ve onarım hizmetini tercih ederek israfı önler.",
        criteria_note="Tamir/bakım hizmeti veya onarım odaklı işlem tercihi ile kazanılır.",
        target=1,
    ),
    _BadgeRule(
        code="dayanisma_komsusu",
        name="Dayanışma Komşusu",
        description="Askıda Mahalle ve yerel dayanışma katkılarına katılarak komşularına destek olur.",
        criteria_note="En az 1 Askıda Mahalle dayanışma katkısı ile kazanılır.",
        target=1,
    ),
)


def _compute_user_metrics(db: Session, *, user_id: int) -> NeighborSummaryStats:
    """Kullanıcının bilinçli davranış metriklerini yalnızca gerekli sütunlarla hesaplar."""
    waitlist_total = (
        db.scalar(
            select(func.count(WaitlistItem.id)).where(WaitlistItem.user_id == user_id)
        )
        or 0
    )
    waitlist_abandoned = (
        db.scalar(
            select(func.count(WaitlistItem.id)).where(
                WaitlistItem.user_id == user_id,
                WaitlistItem.status == "vazgecildi",
            )
        )
        or 0
    )
    saved_sum = db.scalar(
        select(func.coalesce(func.sum(WaitlistItem.initial_price), 0)).where(
            WaitlistItem.user_id == user_id,
            WaitlistItem.status == "vazgecildi",
        )
    )
    estimated_saved_amount = Decimal(str(saved_sum or "0.00")).quantize(Decimal("0.01"))

    pickup_orders_count = (
        db.scalar(
            select(func.count(Order.id)).where(
                Order.user_id == user_id,
                Order.delivery_method == "magazadan_teslim",
                Order.status != "iptal",
            )
        )
        or 0
    )
    local_delivery_orders_count = (
        db.scalar(
            select(func.count(Order.id)).where(
                Order.user_id == user_id,
                Order.delivery_method == "yerel_teslimat",
                Order.status != "iptal",
            )
        )
        or 0
    )

    repair_preference_count = (
        db.scalar(
            select(func.count(OrderItem.id))
            .join(Order, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != "iptal",
                or_(
                    func.lower(OrderItem.product_name_snapshot).like("%tamir%"),
                    func.lower(OrderItem.product_name_snapshot).like("%onarım%"),
                    func.lower(OrderItem.product_name_snapshot).like("%onarim%"),
                    func.lower(OrderItem.product_name_snapshot).like("%bakım%"),
                    func.lower(OrderItem.product_name_snapshot).like("%bakim%"),
                ),
            )
        )
        or 0
    )

    solidarity_contribution_count = (
        db.scalar(
            select(func.count(OrderItem.id))
            .join(Order, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                Order.status != "iptal",
                or_(
                    func.lower(OrderItem.product_name_snapshot).like("%askıda%"),
                    func.lower(OrderItem.product_name_snapshot).like("%askida%"),
                    func.lower(OrderItem.product_name_snapshot).like("%dayanışma%"),
                    func.lower(OrderItem.product_name_snapshot).like("%dayanisma%"),
                ),
            )
        )
        or 0
    )

    return NeighborSummaryStats(
        waitlist_total=waitlist_total,
        waitlist_abandoned=waitlist_abandoned,
        estimated_saved_amount=estimated_saved_amount,
        pickup_orders_count=pickup_orders_count,
        local_delivery_orders_count=local_delivery_orders_count,
        repair_preference_count=repair_preference_count,
        solidarity_contribution_count=solidarity_contribution_count,
    )


def get_neighbor_profile_summary(
    db: Session,
    *,
    current_user: User,
) -> NeighborProfileSummaryResponse:
    """Kullanıcının Bilinçli Komşu Profili özetini hesaplar, rozetleri günceller ve döndürür."""
    stats = _compute_user_metrics(db, user_id=current_user.id)

    progress_by_code: dict[str, int] = {
        "bilincli_karar_verici": stats.waitlist_abandoned,
        "mahalle_dostu": stats.pickup_orders_count,
        "onarim_savunucusu": stats.repair_preference_count,
        "dayanisma_komsusu": stats.solidarity_contribution_count,
    }

    existing_rows = list(
        db.scalars(
            select(NeighborBadge)
            .options(
                load_only(
                    NeighborBadge.id,
                    NeighborBadge.user_id,
                    NeighborBadge.badge_code,
                    NeighborBadge.badge_name,
                    NeighborBadge.description,
                    NeighborBadge.progress_current,
                    NeighborBadge.progress_target,
                    NeighborBadge.is_earned,
                    NeighborBadge.earned_at,
                )
            )
            .where(NeighborBadge.user_id == current_user.id)
        ).all()
    )
    existing_by_code = {row.badge_code: row for row in existing_rows}

    now = utc_now()
    badge_responses: list[NeighborBadgeResponse] = []
    dirty = False

    for rule in BADGE_RULES:
        current_progress = progress_by_code.get(rule.code, 0)
        is_earned = current_progress >= rule.target
        row = existing_by_code.get(rule.code)

        if row is None:
            row = NeighborBadge(
                user_id=current_user.id,
                badge_code=rule.code,
                badge_name=rule.name,
                description=rule.description,
                progress_current=current_progress,
                progress_target=rule.target,
                is_earned=is_earned,
                earned_at=now if is_earned else None,
            )
            db.add(row)
            dirty = True
        else:
            if (
                row.progress_current != current_progress
                or row.is_earned != is_earned
                or row.badge_name != rule.name
                or row.description != rule.description
            ):
                row.progress_current = current_progress
                row.progress_target = rule.target
                row.badge_name = rule.name
                row.description = rule.description
                row.is_earned = is_earned
                if is_earned and row.earned_at is None:
                    row.earned_at = now
                elif not is_earned:
                    row.earned_at = None
                dirty = True

        badge_responses.append(
            NeighborBadgeResponse(
                badge_code=rule.code,
                badge_name=rule.name,
                description=rule.description,
                criteria_note=rule.criteria_note,
                progress_current=current_progress,
                progress_target=rule.target,
                is_earned=is_earned,
                earned_at=row.earned_at,
            )
        )

    if dirty:
        db.commit()

    earned_count = sum(1 for b in badge_responses if b.is_earned)

    return NeighborProfileSummaryResponse(
        user_id=current_user.id,
        full_name=current_user.full_name,
        role=current_user.role,
        earned_badges_count=earned_count,
        total_badges_count=len(badge_responses),
        neighbor_manifesto=NEIGHBOR_MANIFESTO,
        stats=stats,
        badges=badge_responses,
    )
