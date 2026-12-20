"""Add demand_requests and merchant_offers tables (Phase 17)

Revision ID: 0005_add_demand_offers
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 03:10:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_demand_offers"
down_revision: Union[str, None] = "0005_add_audit_logs_and_content_reports"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "demand_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("city", sa.String(length=60), nullable=False),
        sa.Column("district", sa.String(length=60), nullable=False),
        sa.Column("neighborhood", sa.String(length=60), nullable=False),
        sa.Column("max_budget", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("urgency", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_demand_requests_location_cat_status",
        "demand_requests",
        ["city", "district", "category_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_demand_requests_user_status",
        "demand_requests",
        ["user_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_demand_requests_expires_at",
        "demand_requests",
        ["expires_at"],
        unique=False,
    )

    op.create_table(
        "merchant_offers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("offered_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("pickup_ready_minutes", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["demand_id"], ["demand_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("demand_id", "store_id", name="uq_merchant_offers_demand_store"),
    )
    op.create_index(
        "ix_merchant_offers_demand_status",
        "merchant_offers",
        ["demand_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_merchant_offers_store_status",
        "merchant_offers",
        ["store_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_merchant_offers_store_status", table_name="merchant_offers")
    op.drop_index("ix_merchant_offers_demand_status", table_name="merchant_offers")
    op.drop_table("merchant_offers")
    op.drop_index("ix_demand_requests_expires_at", table_name="demand_requests")
    op.drop_index("ix_demand_requests_user_status", table_name="demand_requests")
    op.drop_index("ix_demand_requests_location_cat_status", table_name="demand_requests")
    op.drop_table("demand_requests")
