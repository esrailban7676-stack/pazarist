"""Esnafın emeğini ve arka raf ürünlerinin öyküsünü anlatan Zanaat Kartı (CraftStory) modeli."""

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class CraftStory(TimestampMixin, Base):
    """Yerel esnafın dükkân ve ürün zanaat hikâyesi kartları."""

    __tablename__ = "craft_stories"
    __table_args__ = (
        Index(
            "ix_craft_stories_store_pub_created",
            "store_id",
            "is_published",
            "created_at",
        ),
        Index("ix_craft_stories_pub_created", "is_published", "created_at"),
        Index("ix_craft_stories_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    story_text: Mapped[str] = mapped_column(Text, nullable=False)
    care_tip: Mapped[str | None] = mapped_column(String(300), nullable=True)
    years_of_craft: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship("Store")
    product: Mapped["Product | None"] = relationship("Product")
