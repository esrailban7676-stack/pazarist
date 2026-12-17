"""Add user_budgets table and orders(user_id, created_at, status) index (Phase 13)

Revision ID: 0007_add_user_budgets
Revises: 0006_add_promotions_and_price_history
Create Date: 2026-12-17 13:25:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_add_user_budgets"
down_revision: Union[str, None] = "0006_add_promotions_and_price_history"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_budgets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("year_month", sa.String(length=7), nullable=False),
        sa.Column("monthly_limit", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("warning_threshold_pct", sa.Integer(), nullable=False, server_default="80"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "year_month", name="uq_user_budgets_user_month"),
    )
    op.create_index(
        "ix_user_budgets_user_month",
        "user_budgets",
        ["user_id", "year_month"],
        unique=False,
    )
    op.create_index(
        "ix_orders_user_created_status",
        "orders",
        ["user_id", "created_at", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_orders_user_created_status", table_name="orders")
    op.drop_index("ix_user_budgets_user_month", table_name="user_budgets")
    op.drop_table("user_budgets")
