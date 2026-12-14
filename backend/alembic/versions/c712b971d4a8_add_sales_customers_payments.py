"""add_sales_customers_payments

Revision ID: c712b971d4a8
Revises: 0002_add_items_is_active
Create Date: 2026-12-14 23:26:03.632881
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c712b971d4a8'
down_revision: Union[str, None] = '0002_add_items_is_active'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "customers" not in existing_tables:
        op.create_table(
            "customers",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("phone", sa.String(length=40), nullable=True),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_customers_id", "customers", ["id"], unique=False)
        op.create_index("ix_customers_name", "customers", ["name"], unique=False)
        op.create_index("ix_customers_phone", "customers", ["phone"], unique=False)
        op.create_index("ix_customers_created_at", "customers", ["created_at"], unique=False)

    if "sales" not in existing_tables:
        op.create_table(
            "sales",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("invoice_no", sa.String(length=64), nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
            sa.Column(
                "has_discount",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("discount_type", sa.String(length=16), server_default="none", nullable=False),
            sa.Column(
                "discount_value",
                sa.Numeric(precision=12, scale=2),
                server_default="0.00",
                nullable=False,
            ),
            sa.Column(
                "discount_amount",
                sa.Numeric(precision=12, scale=2),
                server_default="0.00",
                nullable=False,
            ),
            sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
            sa.Column("payment_method", sa.String(length=64), server_default="Cash", nullable=False),
            sa.Column("payment_status", sa.String(length=16), server_default="paid", nullable=False),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("payment_reference", sa.String(length=120), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "discount_type IN ('none', 'percent', 'fixed')",
                name="ck_sales_discount_type",
            ),
            sa.CheckConstraint(
                "payment_status IN ('paid', 'unpaid', 'partial')",
                name="ck_sales_payment_status",
            ),
            sa.CheckConstraint("discount_amount >= 0", name="ck_sales_discount_amount_nonneg"),
            sa.CheckConstraint("discount_value >= 0", name="ck_sales_discount_value_nonneg"),
            sa.CheckConstraint("subtotal >= 0", name="ck_sales_subtotal_nonneg"),
            sa.CheckConstraint("total_amount >= 0", name="ck_sales_total_amount_nonneg"),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("invoice_no"),
        )
        op.create_index("ix_sales_id", "sales", ["id"], unique=False)
        op.create_index("ix_sales_invoice_no", "sales", ["invoice_no"], unique=True)
        op.create_index("ix_sales_customer_id", "sales", ["customer_id"], unique=False)
        op.create_index("ix_sales_user_id", "sales", ["user_id"], unique=False)
        op.create_index("ix_sales_has_discount", "sales", ["has_discount"], unique=False)
        op.create_index("ix_sales_payment_method", "sales", ["payment_method"], unique=False)
        op.create_index("ix_sales_payment_status", "sales", ["payment_status"], unique=False)
        op.create_index("ix_sales_paid_at", "sales", ["paid_at"], unique=False)
        op.create_index("ix_sales_created_at", "sales", ["created_at"], unique=False)
        op.create_index(
            "ix_sales_payment_method_created",
            "sales",
            ["payment_method", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_sales_status_created",
            "sales",
            ["payment_status", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_sales_customer_created",
            "sales",
            ["customer_id", "created_at"],
            unique=False,
        )

    if "sale_items" not in existing_tables:
        op.create_table(
            "sale_items",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("sale_id", sa.Integer(), nullable=False),
            sa.Column("item_id", sa.Integer(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
            sa.Column(
                "item_discount",
                sa.Numeric(precision=12, scale=2),
                server_default="0.00",
                nullable=False,
            ),
            sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
            sa.CheckConstraint("item_discount >= 0", name="ck_sale_items_item_discount_nonneg"),
            sa.CheckConstraint("line_total >= 0", name="ck_sale_items_line_total_nonneg"),
            sa.CheckConstraint("quantity > 0", name="ck_sale_items_quantity_pos"),
            sa.CheckConstraint("unit_price >= 0", name="ck_sale_items_unit_price_nonneg"),
            sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["sale_id"], ["sales.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_sale_items_id", "sale_items", ["id"], unique=False)
        op.create_index("ix_sale_items_sale_id", "sale_items", ["sale_id"], unique=False)
        op.create_index("ix_sale_items_item_id", "sale_items", ["item_id"], unique=False)
        op.create_index("ix_sale_items_item_sale", "sale_items", ["item_id", "sale_id"], unique=False)

    existing_movement_cols = {col["name"] for col in inspector.get_columns("stock_movements")}
    if "sale_id" not in existing_movement_cols:
        with op.batch_alter_table("stock_movements", schema=None) as batch_op:
            batch_op.add_column(sa.Column("sale_id", sa.Integer(), nullable=True))
            batch_op.create_index("ix_stock_movements_sale_id", ["sale_id"], unique=False)
            batch_op.create_foreign_key(
                "fk_stock_movements_sale_id_sales",
                "sales",
                ["sale_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    with op.batch_alter_table("stock_movements", schema=None) as batch_op:
        batch_op.drop_constraint("fk_stock_movements_sale_id_sales", type_="foreignkey")
        batch_op.drop_index("ix_stock_movements_sale_id")
        batch_op.drop_column("sale_id")

    op.drop_table("sale_items")
    op.drop_table("sales")
    op.drop_table("customers")
