from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'staff')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="staff", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    movements: Mapped[List["StockMovement"]] = relationship(
        "StockMovement", back_populates="user"
    )
    sales: Mapped[List["Sale"]] = relationship(
        "Sale", back_populates="user"
    )
    passkeys: Mapped[List["UserPasskey"]] = relationship(
        "UserPasskey",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="desc(UserPasskey.created_at)",
    )


class UserPasskey(Base):
    __tablename__ = "user_passkeys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    credential_id: Mapped[str] = mapped_column(
        String(512), unique=True, nullable=False, index=True
    )
    public_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    sign_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    device_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Passkey Device"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    user: Mapped["User"] = relationship("User", back_populates="passkeys")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[List["Item"]] = relationship("Item", back_populates="category")


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[List["Item"]] = relationship("Item", back_populates="supplier")


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("cost_price >= 0", name="ck_items_cost_price_nonneg"),
        CheckConstraint("selling_price >= 0", name="ck_items_selling_price_nonneg"),
        CheckConstraint("quantity >= 0", name="ck_items_quantity_nonneg"),
        CheckConstraint("reorder_level >= 0", name="ck_items_reorder_level_nonneg"),
        Index("ix_items_category_supplier", "category_id", "supplier_id"),
        Index("ix_items_quantity_reorder", "quantity", "reorder_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    cost_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    reorder_level: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="pcs")
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true"), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now, index=True
    )

    category: Mapped["Category"] = relationship("Category", back_populates="items")
    supplier: Mapped["Supplier"] = relationship("Supplier", back_populates="items")
    movements: Mapped[List["StockMovement"]] = relationship(
        "StockMovement",
        back_populates="item",
        order_by="desc(StockMovement.created_at)",
    )
    sale_items: Mapped[List["SaleItem"]] = relationship(
        "SaleItem",
        back_populates="item",
    )

    @property
    def stock_status(self) -> str:
        if self.quantity <= 0:
            return "out_of_stock"
        if self.quantity <= self.reorder_level:
            return "low_stock"
        return "in_stock"


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('stock_in', 'stock_out', 'adjustment')",
            name="ck_stock_movements_type",
        ),
        Index("ix_movements_item_created", "item_id", "created_at"),
        Index("ix_movements_type_created", "movement_type", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sale_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sales.id", ondelete="SET NULL"), nullable=True, index=True
    )
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    quantity_change: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    item: Mapped["Item"] = relationship("Item", back_populates="movements")
    user: Mapped["User"] = relationship("User", back_populates="movements")
    sale: Mapped[Optional["Sale"]] = relationship("Sale", back_populates="movements")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    sales: Mapped[List["Sale"]] = relationship(
        "Sale",
        back_populates="customer",
        order_by="desc(Sale.created_at)",
    )


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("subtotal >= 0", name="ck_sales_subtotal_nonneg"),
        CheckConstraint("discount_value >= 0", name="ck_sales_discount_value_nonneg"),
        CheckConstraint("discount_amount >= 0", name="ck_sales_discount_amount_nonneg"),
        CheckConstraint("delivery_fee >= 0", name="ck_sales_delivery_fee_nonneg"),
        CheckConstraint("total_amount >= 0", name="ck_sales_total_amount_nonneg"),
        CheckConstraint(
            "discount_type IN ('none', 'percent', 'fixed')",
            name="ck_sales_discount_type",
        ),
        CheckConstraint(
            "payment_status IN ('paid', 'unpaid', 'partial')",
            name="ck_sales_payment_status",
        ),
        CheckConstraint(
            "delivery_fee_paid_by IN ('customer', 'shop_free')",
            name="ck_sales_delivery_fee_paid_by",
        ),
        CheckConstraint(
            "delivery_status IN ('picked_up', 'pending', 'shipped', 'delivered', 'cancelled')",
            name="ck_sales_delivery_status",
        ),
        Index("ix_sales_payment_method_created", "payment_method", "created_at"),
        Index("ix_sales_status_created", "payment_status", "created_at"),
        Index("ix_sales_customer_created", "customer_id", "created_at"),
        Index("ix_sales_delivery_status_created", "delivery_status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    invoice_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    has_discount: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false"), index=True
    )
    discount_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="none", server_default="none"
    )
    discount_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Cash", index=True
    )
    payment_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="paid", server_default="paid", index=True
    )
    paid_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    payment_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    delivery_by: Mapped[str] = mapped_column(
        String(80), nullable=False, default="Self Pickup", server_default="Self Pickup", index=True
    )
    delivery_contact: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    delivery_tracking_no: Mapped[Optional[str]] = mapped_column(
        String(120), nullable=True, index=True
    )
    delivery_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    delivery_fee_paid_by: Mapped[str] = mapped_column(
        String(16), nullable=False, default="customer", server_default="customer"
    )
    delivery_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="picked_up", server_default="picked_up", index=True
    )
    delivered_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    customer: Mapped[Optional["Customer"]] = relationship("Customer", back_populates="sales")
    user: Mapped["User"] = relationship("User", back_populates="sales")
    items: Mapped[List["SaleItem"]] = relationship(
        "SaleItem",
        back_populates="sale",
        cascade="all, delete-orphan",
    )
    movements: Mapped[List["StockMovement"]] = relationship(
        "StockMovement",
        back_populates="sale",
    )


class SaleItem(Base):
    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sale_items_quantity_pos"),
        CheckConstraint("unit_price >= 0", name="ck_sale_items_unit_price_nonneg"),
        CheckConstraint("item_discount >= 0", name="ck_sale_items_item_discount_nonneg"),
        CheckConstraint("line_total >= 0", name="ck_sale_items_line_total_nonneg"),
        Index("ix_sale_items_item_sale", "item_id", "sale_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    sale_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    item_discount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    sale: Mapped["Sale"] = relationship("Sale", back_populates="items")
    item: Mapped["Item"] = relationship("Item", back_populates="sale_items")
