"""Add is_active soft-delete flag to items table

Revision ID: 0002_add_items_is_active
Revises: 0001_initial_schema
Create Date: 2026-12-12 23:14:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_items_is_active"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("items")}

    if "is_active" not in existing_cols:
        with op.batch_alter_table("items") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "is_active",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.text("true"),
                )
            )
            batch_op.create_index("ix_items_is_active", ["is_active"])


def downgrade() -> None:
    with op.batch_alter_table("items") as batch_op:
        batch_op.drop_index("ix_items_is_active")
        batch_op.drop_column("is_active")
