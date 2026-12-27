"""Kişisel aylık bütçe limiti modeli (`user_budgets`)."""

from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class UserBudget(TimestampMixin, Base):
    __tablename__ = "user_budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "year_month", name="uq_user_budgets_user_month"),
        Index("ix_user_budgets_user_month", "user_id", "year_month"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Format: YYYY-MM
    year_month: Mapped[str] = mapped_column(String(7), nullable=False)
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    warning_threshold_pct: Mapped[int] = mapped_column(Integer, default=80, nullable=False)

    user: Mapped["User"] = relationship("User")


class SavingsGoal(TimestampMixin, Base):
    """Müşterinin tasarruf kumbarası hedefi (kullanıcı başına bir tane)."""

    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
