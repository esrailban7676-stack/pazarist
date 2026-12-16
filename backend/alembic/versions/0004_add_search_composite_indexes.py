"""Add composite search and discovery indexes (Phase 5)

Revision ID: 0004_add_search_composite_indexes
Revises: 0003_add_store_verifications
Create Date: 2026-12-16 11:00:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0004_add_search_composite_indexes"
down_revision: Union[str, None] = "0003_add_store_verifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_stores_location_published",
        "stores",
        ["city", "district", "neighborhood", "is_published"],
        unique=False,
    )
    # 3 sütunlu ön-ek indeksini (category_id, visibility_status, price) 4 sütunlu bileşik indeksle genişlet
    op.drop_index("ix_products_cat_vis_price", table_name="products")
    op.create_index(
        "ix_products_cat_vis_price_stock",
        "products",
        ["category_id", "visibility_status", "price", "stock_quantity"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_products_cat_vis_price_stock", table_name="products")
    op.create_index(
        "ix_products_cat_vis_price",
        "products",
        ["category_id", "visibility_status", "price"],
        unique=False,
    )
    op.drop_index("ix_stores_location_published", table_name="stores")
