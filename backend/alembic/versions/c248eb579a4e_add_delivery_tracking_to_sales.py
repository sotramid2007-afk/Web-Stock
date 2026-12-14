"""add_delivery_tracking_to_sales

Revision ID: c248eb579a4e
Revises: c712b971d4a8
Create Date: 2026-12-14 23:50:38.204223
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c248eb579a4e'
down_revision: Union[str, None] = 'c712b971d4a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("sales")}
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("sales")}

    with op.batch_alter_table("sales", schema=None) as batch_op:
        if "delivery_by" not in existing_cols:
            batch_op.add_column(
                sa.Column(
                    "delivery_by",
                    sa.String(length=80),
                    server_default="Self Pickup",
                    nullable=False,
                )
            )
        if "delivery_contact" not in existing_cols:
            batch_op.add_column(sa.Column("delivery_contact", sa.String(length=160), nullable=True))
        if "delivery_tracking_no" not in existing_cols:
            batch_op.add_column(sa.Column("delivery_tracking_no", sa.String(length=120), nullable=True))
        if "delivery_address" not in existing_cols:
            batch_op.add_column(sa.Column("delivery_address", sa.Text(), nullable=True))
        if "delivery_fee" not in existing_cols:
            batch_op.add_column(
                sa.Column(
                    "delivery_fee",
                    sa.Numeric(precision=12, scale=2),
                    server_default="0.00",
                    nullable=False,
                )
            )
            batch_op.create_check_constraint("ck_sales_delivery_fee_nonneg", "delivery_fee >= 0")
        if "delivery_fee_paid_by" not in existing_cols:
            batch_op.add_column(
                sa.Column(
                    "delivery_fee_paid_by",
                    sa.String(length=16),
                    server_default="customer",
                    nullable=False,
                )
            )
            batch_op.create_check_constraint(
                "ck_sales_delivery_fee_paid_by",
                "delivery_fee_paid_by IN ('customer', 'shop_free')",
            )
        if "delivery_status" not in existing_cols:
            batch_op.add_column(
                sa.Column(
                    "delivery_status",
                    sa.String(length=16),
                    server_default="picked_up",
                    nullable=False,
                )
            )
            batch_op.create_check_constraint(
                "ck_sales_delivery_status",
                "delivery_status IN ('picked_up', 'pending', 'shipped', 'delivered', 'cancelled')",
            )
        if "delivered_at" not in existing_cols:
            batch_op.add_column(sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))

        if "ix_sales_delivery_by" not in existing_indexes:
            batch_op.create_index("ix_sales_delivery_by", ["delivery_by"], unique=False)
        if "ix_sales_delivery_tracking_no" not in existing_indexes:
            batch_op.create_index("ix_sales_delivery_tracking_no", ["delivery_tracking_no"], unique=False)
        if "ix_sales_delivery_status" not in existing_indexes:
            batch_op.create_index("ix_sales_delivery_status", ["delivery_status"], unique=False)
        if "ix_sales_delivered_at" not in existing_indexes:
            batch_op.create_index("ix_sales_delivered_at", ["delivered_at"], unique=False)
        if "ix_sales_delivery_status_created" not in existing_indexes:
            batch_op.create_index(
                "ix_sales_delivery_status_created",
                ["delivery_status", "created_at"],
                unique=False,
            )


def downgrade() -> None:
    with op.batch_alter_table("sales", schema=None) as batch_op:
        batch_op.drop_index("ix_sales_delivery_status_created")
        batch_op.drop_index("ix_sales_delivered_at")
        batch_op.drop_index("ix_sales_delivery_status")
        batch_op.drop_index("ix_sales_delivery_tracking_no")
        batch_op.drop_index("ix_sales_delivery_by")
        batch_op.drop_constraint("ck_sales_delivery_status", type_="check")
        batch_op.drop_constraint("ck_sales_delivery_fee_paid_by", type_="check")
        batch_op.drop_constraint("ck_sales_delivery_fee_nonneg", type_="check")
        batch_op.drop_column("delivered_at")
        batch_op.drop_column("delivery_status")
        batch_op.drop_column("delivery_fee_paid_by")
        batch_op.drop_column("delivery_fee")
        batch_op.drop_column("delivery_address")
        batch_op.drop_column("delivery_tracking_no")
        batch_op.drop_column("delivery_contact")
        batch_op.drop_column("delivery_by")
