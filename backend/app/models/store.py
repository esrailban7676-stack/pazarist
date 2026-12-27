"""Yerel Esnaf Dijital Mağaza / Vitrin ve Mağaza Doğrulama modelleri."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


class Store(TimestampMixin, Base):
    __tablename__ = "stores"
    __table_args__ = (
        Index("ix_stores_owner_id", "owner_id"),
        Index("ix_stores_location", "city", "district", "neighborhood"),
        Index(
            "ix_stores_location_published",
            "city",
            "district",
            "neighborhood",
            "is_published",
        ),
        Index("ix_stores_verification_published", "verification_status", "is_published"),
        Index("ix_stores_primary_category_id", "primary_category_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    tagline: Mapped[str | None] = mapped_column(String(180), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Konu ve satış etiketleri
    primary_category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sale_highlights: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    # Konum (MariaDB 10.4 utf8mb4 bileşik indeks sınırı için 60'ar karakter)
    city: Mapped[str] = mapped_column(String(60), nullable=False)
    district: Mapped[str] = mapped_column(String(60), nullable=False)
    neighborhood: Mapped[str] = mapped_column(String(60), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    working_hours: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Dükkânın türü ve yapılandırılmış çalışma saatleri (Türkiye saati)
    primary_category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    opens_at: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "09:00"
    closes_at: Mapped[str | None] = mapped_column(String(5), nullable=True)  # "19:00"
    open_days: Mapped[str | None] = mapped_column(String(7), nullable=True)  # Pzt-Paz: "1111110"

    # Teslimat ve doğrulama
    offers_pickup: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    offers_local_delivery: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="beklemede", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Görsel ve özet istatistikler
    logo_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    average_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.00"), nullable=False)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    primary_category: Mapped["Category | None"] = relationship("Category")
    owner: Mapped["User"] = relationship("User", back_populates="stores")
    primary_category: Mapped["Category | None"] = relationship("Category")
    products: Mapped[list["Product"]] = relationship("Product", back_populates="store")
    verifications: Mapped[list["StoreVerification"]] = relationship(
        "StoreVerification",
        back_populates="store",
        cascade="all, delete-orphan",
    )


class StoreVerification(Base):
    """Mağaza doğrulama başvuruları ve Admin onay/red işlem geçmişi."""

    __tablename__ = "store_verifications"
    __table_args__ = (
        Index("ix_store_verifications_store_created", "store_id", "created_at"),
        Index("ix_store_verifications_status", "status"),
        Index("ix_store_verifications_reviewed_by", "reviewed_by"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Durum: beklemede | onaylandi | reddedildi
    status: Mapped[str] = mapped_column(String(20), default="beklemede", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    store: Mapped["Store"] = relationship("Store", back_populates="verifications")
