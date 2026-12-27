"""Mahallede Var mı? Ters Talep (İhtiyaç Panosu) ve Esnaf Teklif modelleri."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class DemandRequest(Base):
    """Müşterinin mahalle/ilçe bazlı ters ürün ihtiyaç talebi."""

    __tablename__ = "demand_requests"
    __table_args__ = (
        Index(
            "ix_demand_requests_location_cat_status",
            "city",
            "district",
            "category_id",
            "status",
        ),
        Index("ix_demand_requests_user_status", "user_id", "status"),
        Index("ix_demand_requests_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    # Ayrıntı, kategori ve bütçe isteğe bağlıdır: müşteri tek cümleyle de sorabilir
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=True,
    )
    city: Mapped[str] = mapped_column(String(60), nullable=False)
    district: Mapped[str] = mapped_column(String(60), nullable=False)
    neighborhood: Mapped[str] = mapped_column(String(60), nullable=False)
    max_budget: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    # Aciliyet: normal | bugun_lazim
    urgency: Mapped[str] = mapped_column(String(20), default="normal", nullable=False)
    # Durum: acik | karsilandi | kapali | suresi_doldu
    status: Mapped[str] = mapped_column(String(20), default="acik", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    offers: Mapped[list["MerchantOffer"]] = relationship(
        "MerchantOffer",
        back_populates="demand",
        cascade="all, delete-orphan",
    )


class MerchantOffer(Base):
    """Doğrulanmış esnafın müşteri ihtiyaç talebine sunduğu teklif."""

    __tablename__ = "merchant_offers"
    __table_args__ = (
        UniqueConstraint("demand_id", "store_id", name="uq_merchant_offers_demand_store"),
        Index("ix_merchant_offers_demand_status", "demand_id", "status"),
        Index("ix_merchant_offers_store_status", "store_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    demand_id: Mapped[int] = mapped_column(
        ForeignKey("demand_requests.id", ondelete="CASCADE"),
        nullable=False,
    )
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    offered_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    pickup_ready_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Durum: beklemede | kabul_edildi | reddedildi
    status: Mapped[str] = mapped_column(String(20), default="beklemede", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    demand: Mapped["DemandRequest"] = relationship("DemandRequest", back_populates="offers")
