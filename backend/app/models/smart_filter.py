"""Akıllı Ürün Süzgeci skorları ve 72 Saat Bekleme Listesi modelleri."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class SmartFilterScore(Base):
    __tablename__ = "smart_filter_scores"
    __table_args__ = (
        Index("ix_smart_filter_user_created", "user_id", "created_at"),
        Index("ix_smart_filter_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    need_level: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_fit: Mapped[int] = mapped_column(Integer, nullable=False)
    usage_frequency: Mapped[int] = mapped_column(Integer, nullable=False)
    already_own_similar: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    planned_purchase: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    recommendation_level: Mapped[str] = mapped_column(String(30), nullable=False)
    reasons_json: Mapped[str] = mapped_column(Text, nullable=False)
    user_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class WaitlistItem(Base):
    __tablename__ = "waitlist_items"
    __table_args__ = (
        Index("ix_waitlist_user_unlock", "user_id", "unlock_at"),
        Index("ix_waitlist_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    score_id: Mapped[int | None] = mapped_column(
        ForeignKey("smart_filter_scores.id", ondelete="SET NULL"),
        nullable=True,
    )
    initial_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Durum: beklemede | sure_doldu | vazgecildi | satin_alindi
    status: Mapped[str] = mapped_column(String(20), default="beklemede", nullable=False)
    unlock_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
