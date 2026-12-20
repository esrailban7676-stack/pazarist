"""Add Askida Mahalle and Community Collections tables (Phase 19)

Revision ID: 0005_add_askida_and_collections
Revises: 0004_add_search_composite_indexes
Create Date: 2026-12-20 03:30:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_add_askida_and_collections"
down_revision: Union[str, None] = "0004_add_search_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("is_suspendable", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "suspended_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("donor_user_id", sa.Integer(), nullable=False),
        sa.Column("is_anonymous", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("quantity_total", sa.Integer(), nullable=False),
        sa.Column("quantity_remaining", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["donor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_suspended_items_store_status", "suspended_items", ["store_id", "status"], unique=False)
    op.create_index("ix_suspended_items_product_id", "suspended_items", ["product_id"], unique=False)
    op.create_index("ix_suspended_items_donor_user_id", "suspended_items", ["donor_user_id"], unique=False)

    op.create_table(
        "suspended_redemptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("suspended_item_id", sa.Integer(), nullable=False),
        sa.Column("claim_code", sa.String(length=24), nullable=False),
        sa.Column("claimed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.ForeignKeyConstraint(["claimed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["suspended_item_id"], ["suspended_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_code"),
    )
    op.create_index(
        "ix_suspended_redemptions_item_status",
        "suspended_redemptions",
        ["suspended_item_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_suspended_redemptions_claimer_created",
        "suspended_redemptions",
        ["claimed_by_user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "community_collections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("slug", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("district", sa.String(length=80), nullable=True),
        sa.Column("created_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_community_collections_slug", "community_collections", ["slug"], unique=True)
    op.create_index(
        "ix_community_collections_pub_city_dist",
        "community_collections",
        ["is_published", "city", "district"],
        unique=False,
    )

    op.create_table(
        "collection_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("editor_note", sa.String(length=255), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["collection_id"], ["community_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "product_id", name="uq_collection_items_collection_product"),
    )
    op.create_index(
        "ix_collection_items_collection_order",
        "collection_items",
        ["collection_id", "display_order"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_collection_items_collection_order", table_name="collection_items")
    op.drop_table("collection_items")
    op.drop_index("ix_community_collections_pub_city_dist", table_name="community_collections")
    op.drop_index("ix_community_collections_slug", table_name="community_collections")
    op.drop_table("community_collections")
    op.drop_index("ix_suspended_redemptions_claimer_created", table_name="suspended_redemptions")
    op.drop_index("ix_suspended_redemptions_item_status", table_name="suspended_redemptions")
    op.drop_table("suspended_redemptions")
    op.drop_index("ix_suspended_items_donor_user_id", table_name="suspended_items")
    op.drop_index("ix_suspended_items_product_id", table_name="suspended_items")
    op.drop_index("ix_suspended_items_store_status", table_name="suspended_items")
    op.drop_table("suspended_items")
    op.drop_column("products", "is_suspendable")
