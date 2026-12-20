"""Add craft_stories and neighbor_badges tables (Phase 20)

Revision ID: 0005_add_craft_stories_and_neighbor_badges
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 03:35:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_add_craft_stories_and_neighbor_badges"
down_revision: Union[str, None] = "0004_add_search_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "craft_stories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("story_text", sa.Text(), nullable=False),
        sa.Column("care_tip", sa.String(length=300), nullable=True),
        sa.Column("years_of_craft", sa.Integer(), nullable=True),
        sa.Column("image_url", sa.String(length=255), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_craft_stories_store_pub_created",
        "craft_stories",
        ["store_id", "is_published", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_craft_stories_pub_created",
        "craft_stories",
        ["is_published", "created_at"],
        unique=False,
    )
    op.create_index("ix_craft_stories_product_id", "craft_stories", ["product_id"], unique=False)

    op.create_table(
        "neighbor_badges",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("badge_code", sa.String(length=40), nullable=False),
        sa.Column("badge_name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=False),
        sa.Column("progress_current", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("progress_target", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("is_earned", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("earned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "badge_code", name="uq_neighbor_badges_user_code"),
    )
    op.create_index("ix_neighbor_badges_user_id", "neighbor_badges", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_neighbor_badges_user_id", table_name="neighbor_badges")
    op.drop_table("neighbor_badges")

    op.drop_index("ix_craft_stories_product_id", table_name="craft_stories")
    op.drop_index("ix_craft_stories_pub_created", table_name="craft_stories")
    op.drop_index("ix_craft_stories_store_pub_created", table_name="craft_stories")
    op.drop_table("craft_stories")
