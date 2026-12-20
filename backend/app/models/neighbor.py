"""Reklamsız, manipülasyonsuz Bilinçli Komşu Profili rozet modeli."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class NeighborBadge(TimestampMixin, Base):
    """Kullanıcının bilinçli ve yerel davranış rozetleri."""

    __tablename__ = "neighbor_badges"
    __table_args__ = (
        UniqueConstraint("user_id", "badge_code", name="uq_neighbor_badges_user_code"),
        Index("ix_neighbor_badges_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    badge_code: Mapped[str] = mapped_column(String(40), nullable=False)
    badge_name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    progress_current: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_target: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_earned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    earned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User")
