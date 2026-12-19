"""Add user_budgets table for personal monthly budget guardrails (Phase 13)

Revision ID: 0005_add_user_budgets
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 02:15:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_user_budgets"
down_revision: Union[str, None] = "0004_add_search_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_budgets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("year_month", sa.String(length=7), nullable=False),
        sa.Column("monthly_limit", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("warning_threshold_pct", sa.Integer(), server_default="80", nullable=False),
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


def downgrade() -> None:
    op.drop_index("ix_user_budgets_user_month", table_name="user_budgets")
    op.drop_table("user_budgets")
