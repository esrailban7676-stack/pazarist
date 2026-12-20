"""Add product_view_events and qr_scan_events tables for Merchant BI Analytics (Phase 14)

Revision ID: 0005_add_analytics_events
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 02:35:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_analytics_events"
down_revision: Union[str, None] = "0005_add_user_budgets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "product_view_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("visibility_snapshot", sa.String(length=20), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pve_store_created", "product_view_events", ["store_id", "created_at"], unique=False)
    op.create_index("ix_pve_product_created", "product_view_events", ["product_id", "created_at"], unique=False)
    op.create_index(
        "ix_pve_store_vis_created",
        "product_view_events",
        ["store_id", "visibility_snapshot", "created_at"],
        unique=False,
    )

    op.create_table(
        "analytics_qr_scan_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("scan_source", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_qse_store_created", "analytics_qr_scan_events", ["store_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_qse_store_created", table_name="analytics_qr_scan_events")
    op.drop_table("analytics_qr_scan_events")
    op.drop_index("ix_pve_store_vis_created", table_name="product_view_events")
    op.drop_index("ix_pve_product_created", table_name="product_view_events")
    op.drop_index("ix_pve_store_created", table_name="product_view_events")
    op.drop_table("product_view_events")
