"""Add store theme/highlights, product price_updated_at and product_price_history

Revision ID: 0006_store_theme_scorecard_price_freshness
Revises: 0005_add_craft_stories_and_neighbor_badges
Create Date: 2026-12-21 14:40:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_store_theme_scorecard_price_freshness"
down_revision: Union[str, None] = "0005_add_craft_stories_and_neighbor_badges"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("stores") as batch_op:
        batch_op.add_column(sa.Column("primary_category_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("sale_highlights", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            "fk_stores_primary_category_id",
            "categories",
            ["primary_category_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_stores_primary_category_id", ["primary_category_id"], unique=False)

    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("price_updated_at", sa.DateTime(timezone=True), nullable=True))

    op.execute(
        "UPDATE products SET price_updated_at = updated_at WHERE price_updated_at IS NULL"
    )

    with op.batch_alter_table("products") as batch_op:
        batch_op.alter_column(
            "price_updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
        )

    op.create_table(
        "product_price_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("old_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("new_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_pph_product_changed_at",
        "product_price_history",
        ["product_id", "changed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_pph_product_changed_at", table_name="product_price_history")
    op.drop_table("product_price_history")

    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_column("price_updated_at")

    with op.batch_alter_table("stores") as batch_op:
        batch_op.drop_index("ix_stores_primary_category_id")
        batch_op.drop_constraint("fk_stores_primary_category_id", type_="foreignkey")
        batch_op.drop_column("sale_highlights")
        batch_op.drop_column("primary_category_id")
