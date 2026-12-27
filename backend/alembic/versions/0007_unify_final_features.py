"""Unify final features: opening hours, accounts, contact, payment method, savings, optional demand fields

Revision ID: 0007_unify_final_features
Revises: 0006_store_theme_scorecard_price_freshness
Create Date: 2026-12-27 14:30:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_unify_final_features"
down_revision: Union[str, None] = "0006_store_theme_scorecard_price_freshness"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OPTIONAL_DEMAND_FIELDS = (
    ("description", sa.Text(), "''"),
    ("max_budget", sa.Numeric(10, 2), "0"),
)


def upgrade() -> None:
    with op.batch_alter_table("stores") as batch:
        batch.add_column(sa.Column("opens_at", sa.String(5), nullable=True))
        batch.add_column(sa.Column("closes_at", sa.String(5), nullable=True))
        batch.add_column(sa.Column("open_days", sa.String(7), nullable=True))
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("payment_method", sa.String(20), nullable=True))
    # Modelde tanımlı olup önceki göçlerde unutulan sipariş listeleme indeksleri
    op.create_index("ix_orders_user_status_created", "orders", ["user_id", "status", "created_at"])
    op.create_index("ix_orders_store_status_created", "orders", ["store_id", "status", "created_at"])

    with op.batch_alter_table("demand_requests") as batch:
        batch.alter_column("category_id", existing_type=sa.Integer(), nullable=True)
        for name, kind, _default in OPTIONAL_DEMAND_FIELDS:
            batch.alter_column(name, existing_type=kind, nullable=True)

    op.create_table(
        "password_resets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_resets_user_created", "password_resets", ["user_id", "created_at"])
    op.create_table(
        "contact_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(191), nullable=False),
        sa.Column("message", sa.String(1000), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contact_messages_read_created", "contact_messages", ["is_read", "created_at"])
    op.create_table(
        "savings_goals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("target_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for table in ("savings_goals", "contact_messages", "password_resets"):
        op.drop_table(table)
    # Eski şemada kategori zorunluydu: kategorisiz talepler geri dönüşte saklanamaz
    op.execute("DELETE FROM demand_requests WHERE category_id IS NULL")
    for name, _kind, default in OPTIONAL_DEMAND_FIELDS:
        op.execute(f"UPDATE demand_requests SET {name} = {default} WHERE {name} IS NULL")
    with op.batch_alter_table("demand_requests") as batch:
        batch.alter_column("category_id", existing_type=sa.Integer(), nullable=False)
        for name, kind, _default in OPTIONAL_DEMAND_FIELDS:
            batch.alter_column(name, existing_type=kind, nullable=False)
    op.drop_index("ix_orders_store_status_created", table_name="orders")
    op.drop_index("ix_orders_user_status_created", table_name="orders")
    with op.batch_alter_table("orders") as batch:
        batch.drop_column("payment_method")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("terms_accepted_at")
    with op.batch_alter_table("stores") as batch:
        for column in ("open_days", "closes_at", "opens_at"):
            batch.drop_column(column)
