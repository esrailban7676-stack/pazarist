"""Esnaf İş Zekâsı (BI) ve Dönüşüm Analitiği için olay modelleri (`product_view_events`, `qr_scan_events`)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class ProductViewEvent(Base):
    """Ürün detay sayfası veya QR üzerinden gerçekleşen ürün görüntülenme olayı."""

    __tablename__ = "product_view_events"
    __table_args__ = (
        Index("ix_pve_store_created", "store_id", "created_at"),
        Index("ix_pve_product_created", "product_id", "created_at"),
        Index("ix_pve_store_vis_created", "store_id", "visibility_snapshot", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    visibility_snapshot: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="web", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class QrScanEvent(Base):
    """Fiziksel mağaza QR afişi tarama olayı (BI analitik tablosu)."""

    __tablename__ = "analytics_qr_scan_events"
    __table_args__ = (
        Index("ix_qse_store_created", "store_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    scan_source: Mapped[str] = mapped_column(
        String(40), default="store_poster", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
