"""Add price_history, coupons, coupon_usages, bundles, bundle_items (Phase 12)

Revision ID: 0006_add_promotions_and_price_history
Revises: 0005_add_qr_favorites_stock_alerts
Create Date: 2026-12-17 11:20:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_add_promotions_and_price_history"
down_revision: Union[str, None] = "0005_add_qr_favorites_stock_alerts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "price_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("previous_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_price_history_product_changed_at",
        "price_history",
        ["product_id", "changed_at"],
        unique=False,
    )

    op.create_table(
        "coupons",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("discount_value", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("min_cart_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("usage_limit", sa.Integer(), nullable=False),
        sa.Column("used_count", sa.Integer(), nullable=False),
        sa.Column("per_user_limit", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("store_id", "code", name="uq_coupons_store_code"),
    )
    op.create_index("ix_coupons_store_code", "coupons", ["store_id", "code"], unique=False)
    op.create_index(
        "ix_coupons_store_active_dates",
        "coupons",
        ["store_id", "is_active", "starts_at", "ends_at"],
        unique=False,
    )

    with op.batch_alter_table("orders") as batch_op:
        batch_op.add_column(sa.Column("coupon_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("coupon_code", sa.String(length=32), nullable=True))
        batch_op.add_column(
            sa.Column("discount_amount", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
        )
        batch_op.create_foreign_key(
            "fk_orders_coupon_id",
            "coupons",
            ["coupon_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "coupon_usages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("coupon_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["coupon_id"], ["coupons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_coupon_usages_coupon_user", "coupon_usages", ["coupon_id", "user_id"], unique=False)

    op.create_table(
        "bundles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=True),
        sa.Column("bundle_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bundles_store_active", "bundles", ["store_id", "is_active"], unique=False)

    op.create_table(
        "bundle_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bundle_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["bundle_id"], ["bundles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("bundle_id", "product_id", name="uq_bundle_items_bundle_product"),
    )
    op.create_index("ix_bundle_items_bundle_id", "bundle_items", ["bundle_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_bundle_items_bundle_id", table_name="bundle_items")
    op.drop_table("bundle_items")
    op.drop_index("ix_bundles_store_active", table_name="bundles")
    op.drop_table("bundles")
    op.drop_index("ix_coupon_usages_coupon_user", table_name="coupon_usages")
    op.drop_table("coupon_usages")
    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_constraint("fk_orders_coupon_id", type_="foreignkey")
        batch_op.drop_column("discount_amount")
        batch_op.drop_column("coupon_code")
        batch_op.drop_column("coupon_id")
    op.drop_index("ix_coupons_store_active_dates", table_name="coupons")
    op.drop_index("ix_coupons_store_code", table_name="coupons")
    op.drop_table("coupons")
    op.drop_index("ix_price_history_product_changed_at", table_name="price_history")
    op.drop_table("price_history")
