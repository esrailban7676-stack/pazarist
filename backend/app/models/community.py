"""Askıda Mahalle (sosyal dayanışma) ve Yerel Topluluk Koleksiyonları modelleri."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class SuspendedItem(Base):
    """Mahalledeki bağışlanmış askıda ürün havuzu kaydı."""

    __tablename__ = "suspended_items"
    __table_args__ = (
        Index("ix_suspended_items_store_status", "store_id", "status"),
        Index("ix_suspended_items_product_id", "product_id"),
        Index("ix_suspended_items_donor_user_id", "donor_user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    donor_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quantity_total: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    # Durum: active | completed | cancelled
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    store: Mapped["Store"] = relationship("Store")
    product: Mapped["Product"] = relationship("Product")
    donor: Mapped["User"] = relationship("User")
    redemptions: Mapped[list["SuspendedRedemption"]] = relationship(
        "SuspendedRedemption",
        back_populates="suspended_item",
        cascade="all, delete-orphan",
    )


class SuspendedRedemption(Base):
    """Tek kullanımlık anonim teslim kodu ve askıda ürün talep kaydı."""

    __tablename__ = "suspended_redemptions"
    __table_args__ = (
        Index("ix_suspended_redemptions_item_status", "suspended_item_id", "status"),
        Index(
            "ix_suspended_redemptions_claimer_created",
            "claimed_by_user_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    suspended_item_id: Mapped[int] = mapped_column(
        ForeignKey("suspended_items.id", ondelete="CASCADE"), nullable=False
    )
    claim_code: Mapped[str] = mapped_column(
        String(24), unique=True, nullable=False
    )
    claimed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    redeemed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Durum: pending | redeemed | expired | cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)

    suspended_item: Mapped["SuspendedItem"] = relationship(
        "SuspendedItem", back_populates="redemptions"
    )
    claimer: Mapped["User | None"] = relationship("User")


class CommunityCollection(Base):
    """Mevsimlik ve tematik yerel topluluk koleksiyonları."""

    __tablename__ = "community_collections"
    __table_args__ = (
        Index(
            "ix_community_collections_pub_city_dist",
            "is_published",
            "city",
            "district",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(180), unique=True, index=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    created_by: Mapped["User"] = relationship("User")
    items: Mapped[list["CollectionItem"]] = relationship(
        "CollectionItem",
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="CollectionItem.display_order",
    )


class CollectionItem(Base):
    """Topluluk koleksiyonu içindeki seçili esnaf ürünü ve editör notu."""

    __tablename__ = "collection_items"
    __table_args__ = (
        UniqueConstraint(
            "collection_id",
            "product_id",
            name="uq_collection_items_collection_product",
        ),
        Index("ix_collection_items_collection_order", "collection_id", "display_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        ForeignKey("community_collections.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    editor_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    collection: Mapped["CommunityCollection"] = relationship(
        "CommunityCollection", back_populates="items"
    )
    product: Mapped["Product"] = relationship("Product")
