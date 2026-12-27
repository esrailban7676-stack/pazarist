"""Add two-factor login columns to users

Revision ID: 0008_admin_two_factor
Revises: 0007_unify_final_features
Create Date: 2026-12-27 18:40:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_admin_two_factor"
down_revision: Union[str, None] = "0007_unify_final_features"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_nonce", sa.String(32), nullable=True))
    op.add_column("users", sa.Column("totp_last_step", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("totp_last_step")
        batch.drop_column("totp_nonce")
