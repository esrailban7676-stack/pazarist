"""Tasarruf kumbarası iş mantığı."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.budget import SavingsGoal
from app.models.catalog import Product
from app.models.smart_filter import WaitlistItem
from app.models.user import User
from app.schemas.savings import SavingsEntry, SavingsGoalRequest, SavingsGoalResponse, SavingsResponse

SAVINGS_ENTRY_LIMIT = 50


def get_savings(db: Session, *, user: User) -> SavingsResponse:
    """Bekleyip vazgeçilen ürünlerin tutarını kumbarada toplar."""
    abandoned = (WaitlistItem.user_id == user.id, WaitlistItem.status == "vazgecildi")
    total, entry_count = db.execute(
        select(func.coalesce(func.sum(WaitlistItem.initial_price), 0), func.count(WaitlistItem.id)).where(
            *abandoned
        )
    ).one()
    rows = db.execute(
        select(WaitlistItem.id, Product.name, WaitlistItem.initial_price, WaitlistItem.decided_at)
        .join(Product, Product.id == WaitlistItem.product_id)
        .where(*abandoned)
        .order_by(WaitlistItem.decided_at.desc(), WaitlistItem.id.desc())
        .limit(SAVINGS_ENTRY_LIMIT)
    ).all()
    goal = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user.id)).first()
    return SavingsResponse(
        total_saved=Decimal(str(total)).quantize(Decimal("0.01")),
        entry_count=int(entry_count),
        entries=[
            SavingsEntry(waitlist_id=r[0], product_name=r[1], amount=r[2], decided_at=r[3]) for r in rows
        ],
        goal=SavingsGoalResponse(title=goal.title, target_amount=goal.target_amount) if goal else None,
    )


def set_savings_goal(db: Session, *, user: User, payload: SavingsGoalRequest) -> SavingsResponse:
    goal = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user.id)).first()
    if goal is None:
        goal = SavingsGoal(user_id=user.id)
        db.add(goal)
    goal.title = payload.title
    goal.target_amount = payload.target_amount.quantize(Decimal("0.01"))
    db.commit()
    return get_savings(db, user=user)
