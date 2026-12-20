"""Yerel Tamir / Bakım / Tadilat Hizmetleri ve Randevu modelleri."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


class RepairService(TimestampMixin, Base):
    """Esnafın sunduğu yerel tamir, bakım veya tadilat hizmeti."""

    __tablename__ = "repair_services"
    __table_args__ = (
        Index("ix_repair_services_store_cat_active", "store_id", "category_id", "is_active"),
        Index("ix_repair_services_cat_active", "category_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    estimated_min_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estimated_max_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    turnaround_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship("Store")
    category: Mapped["Category"] = relationship("Category")
    appointments: Mapped[list["RepairAppointment"]] = relationship(
        "RepairAppointment",
        back_populates="service",
        cascade="all, delete-orphan",
    )


class RepairAppointment(Base):
    """Müşterinin yerel tamir ustasına oluşturduğu tamir/bakım randevu talebi."""

    __tablename__ = "repair_appointments"
    __table_args__ = (
        Index("ix_repair_appointments_store_status", "store_id", "status"),
        Index("ix_repair_appointments_user_created", "user_id", "created_at"),
        Index("ix_repair_appointments_service_id", "service_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("repair_services.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_description: Mapped[str] = mapped_column(String(500), nullable=False)
    preferred_date: Mapped[date] = mapped_column(Date, nullable=False)
    # Durum: talep_edildi | onaylandi | tamamlandi | iptal_edildi
    status: Mapped[str] = mapped_column(String(25), default="talep_edildi", nullable=False)
    merchant_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    service: Mapped["RepairService"] = relationship("RepairService", back_populates="appointments")
    user: Mapped["User"] = relationship("User")
    store: Mapped["Store"] = relationship("Store")
