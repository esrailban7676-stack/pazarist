"""Add repair_services and repair_appointments tables (Phase 18)

Revision ID: 0005_add_repair_tables
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 03:15:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_add_repair_tables"
down_revision: Union[str, None] = "0004_add_search_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "repair_services",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("estimated_min_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("estimated_max_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("turnaround_days", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_repair_services_store_cat_active",
        "repair_services",
        ["store_id", "category_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_repair_services_cat_active",
        "repair_services",
        ["category_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "repair_appointments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("item_description", sa.String(length=500), nullable=False),
        sa.Column("preferred_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=25), nullable=False),
        sa.Column("merchant_note", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["service_id"], ["repair_services.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_repair_appointments_store_status",
        "repair_appointments",
        ["store_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_repair_appointments_user_created",
        "repair_appointments",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_repair_appointments_service_id",
        "repair_appointments",
        ["service_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_repair_appointments_service_id", table_name="repair_appointments")
    op.drop_index("ix_repair_appointments_user_created", table_name="repair_appointments")
    op.drop_index("ix_repair_appointments_store_status", table_name="repair_appointments")
    op.drop_table("repair_appointments")

    op.drop_index("ix_repair_services_cat_active", table_name="repair_services")
    op.drop_index("ix_repair_services_store_cat_active", table_name="repair_services")
    op.drop_table("repair_services")
