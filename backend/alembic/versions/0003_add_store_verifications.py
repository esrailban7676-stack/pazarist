"""Add store_verifications table (Phase 3)

Revision ID: 0003_add_store_verifications
Revises: 0002_add_revoked_tokens
Create Date: 2026-12-15 00:30:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_store_verifications"
down_revision: Union[str, None] = "0002_add_revoked_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "store_verifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("reviewed_by", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("rejection_reason", sa.String(length=300), nullable=True),
        sa.Column("admin_note", sa.String(length=300), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_store_verifications_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_store_verifications_reviewed_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_store_verifications")),
    )
    op.create_index(
        "ix_store_verifications_store_created",
        "store_verifications",
        ["store_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_store_verifications_status",
        "store_verifications",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_store_verifications_reviewed_by",
        "store_verifications",
        ["reviewed_by"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_store_verifications_reviewed_by", table_name="store_verifications")
    op.drop_index("ix_store_verifications_status", table_name="store_verifications")
    op.drop_index("ix_store_verifications_store_created", table_name="store_verifications")
    op.drop_table("store_verifications")
