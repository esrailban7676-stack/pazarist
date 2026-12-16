"""Add favorite_stores, favorite_products, stock_alerts and qr_scan_events tables (Phase 11)

Revision ID: 0005_add_qr_favorites_stock_alerts
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-16 12:35:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_qr_favorites_stock_alerts"
down_revision: Union[str, None] = "0004_add_search_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "favorite_stores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "store_id", name="uq_favorite_stores_user_store"),
    )
    op.create_index("ix_favorite_stores_user_created", "favorite_stores", ["user_id", "created_at"])
    op.create_index("ix_favorite_stores_store_id", "favorite_stores", ["store_id"])

    op.create_table(
        "favorite_products",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "product_id", name="uq_favorite_products_user_product"),
    )
    op.create_index("ix_favorite_products_user_created", "favorite_products", ["user_id", "created_at"])
    op.create_index("ix_favorite_products_product_id", "favorite_products", ["product_id"])

    op.create_table(
        "stock_alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "product_id", name="uq_stock_alerts_user_product"),
    )
    op.create_index("ix_stock_alerts_product_active", "stock_alerts", ["product_id", "is_active"])
    op.create_index("ix_stock_alerts_user_active", "stock_alerts", ["user_id", "is_active"])

    op.create_table(
        "qr_scan_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_qr_scan_events_store_source_scanned",
        "qr_scan_events",
        ["store_id", "source", "scanned_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_qr_scan_events_store_source_scanned", table_name="qr_scan_events")
    op.drop_table("qr_scan_events")

    op.drop_index("ix_stock_alerts_user_active", table_name="stock_alerts")
    op.drop_index("ix_stock_alerts_product_active", table_name="stock_alerts")
    op.drop_table("stock_alerts")

    op.drop_index("ix_favorite_products_product_id", table_name="favorite_products")
    op.drop_index("ix_favorite_products_user_created", table_name="favorite_products")
    op.drop_table("favorite_products")

    op.drop_index("ix_favorite_stores_store_id", table_name="favorite_stores")
    op.drop_index("ix_favorite_stores_user_created", table_name="favorite_stores")
    op.drop_table("favorite_stores")
