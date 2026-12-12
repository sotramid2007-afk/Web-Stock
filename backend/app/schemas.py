from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


RoleType = Literal["admin", "staff"]
MovementType = Literal["stock_in", "stock_out", "adjustment"]
StockStatusType = Literal["in_stock", "low_stock", "out_of_stock"]


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    role: RoleType = "staff"

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip()
        if " " in cleaned:
            raise ValueError("Username cannot contain spaces.")
        return cleaned


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=128)


class UserRoleUpdate(BaseModel):
    role: RoleType


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    role: RoleType
    created_at: datetime


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, description="Username or email")
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------------
# WebAuthn / Passkeys
# ---------------------------------------------------------------------------
class PasskeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    credential_id: str
    sign_count: int
    device_name: str
    created_at: datetime


class PasskeyOptionsResponse(BaseModel):
    challenge_id: str
    options: Dict[str, Any]


class PasskeyRegisterVerifyRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8)
    device_name: str = Field(default="Passkey Device", min_length=1, max_length=120)
    credential: Dict[str, Any]


class PasskeyLoginOptionsRequest(BaseModel):
    identifier: Optional[str] = Field(
        default=None,
        description="Optional username or email to narrow allowed credentials.",
    )


class PasskeyLoginVerifyRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8)
    credential: Dict[str, Any]


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Category name must be at least 2 characters.")
        return cleaned


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Category name must be at least 2 characters.")
        return cleaned


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None
    item_count: int = 0
    total_units: int = 0
    total_value: float = 0.0


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------
class SupplierBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    contact_name: str = Field(..., min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    contact_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name", "contact_name")
    @classmethod
    def strip_required_names(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    item_count: int = 0


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------
class ItemBase(BaseModel):
    sku: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    category_id: int = Field(..., gt=0)
    supplier_id: int = Field(..., gt=0)
    cost_price: Decimal = Field(..., ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)
    selling_price: Decimal = Field(..., ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)
    quantity: int = Field(default=0, ge=0, le=1_000_000_000)
    reorder_level: int = Field(default=10, ge=0, le=1_000_000_000)
    unit: str = Field(default="pcs", min_length=1, max_length=32)
    image_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) < 2:
            raise ValueError("SKU must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("name", "unit")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace.")
        return cleaned

    @field_validator("image_url", mode="before")
    @classmethod
    def clean_image_url(cls, value):
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            lower = cleaned.lower()
            if lower.startswith(("javascript:", "vbscript:", "data:text/html")):
                raise ValueError("Disallowed URI scheme in image_url.")
            return cleaned
        return value


class ItemCreate(ItemBase):
    pass


class ItemUpdate(BaseModel):
    sku: Optional[str] = Field(default=None, min_length=2, max_length=64)
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    category_id: Optional[int] = Field(default=None, gt=0)
    supplier_id: Optional[int] = Field(default=None, gt=0)
    cost_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False
    )
    selling_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False
    )
    quantity: Optional[int] = Field(default=None, ge=0, le=1_000_000_000)
    reorder_level: Optional[int] = Field(default=None, ge=0, le=1_000_000_000)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=32)
    image_url: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if len(cleaned) < 2:
            raise ValueError("SKU must be at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Item name must be at least 2 characters.")
        return cleaned

    @field_validator("image_url", mode="before")
    @classmethod
    def clean_image_url(cls, value):
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            lower = cleaned.lower()
            if lower.startswith(("javascript:", "vbscript:", "data:text/html")):
                raise ValueError("Disallowed URI scheme in image_url.")
            return cleaned
        return value


class ItemOut(BaseModel):
    id: int
    sku: str
    name: str
    category_id: int
    category_name: str
    supplier_id: int
    supplier_name: str
    cost_price: float
    selling_price: float
    quantity: int
    reorder_level: int
    unit: str
    image_url: Optional[str] = None
    is_active: bool = True
    stock_status: StockStatusType
    inventory_value: float
    retail_value: float
    updated_at: datetime


class ItemDeleteOut(BaseModel):
    action: Literal["archived", "deleted"]
    id: int
    sku: str
    is_active: bool
    message: str


class PaginatedItemsOut(BaseModel):
    items: List[ItemOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class StockSheetSummary(BaseModel):
    total_items: int
    total_units: int
    total_cost_value: float
    total_retail_value: float
    low_stock_count: int
    out_of_stock_count: int


class StockSheetReportOut(BaseModel):
    generated_at: datetime
    applied_filters: dict
    summary: StockSheetSummary
    items: List[ItemOut]


class BulkImportRowError(BaseModel):
    row: int
    sku: Optional[str] = None
    error: str


class BulkImportResultOut(BaseModel):
    filename: str
    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    auto_created_categories: List[str]
    auto_created_suppliers: List[str]
    errors: List[BulkImportRowError]


# ---------------------------------------------------------------------------
# Settings & Data Management
# ---------------------------------------------------------------------------
class DataSummaryOut(BaseModel):
    items_count: int
    archived_items_count: int = 0
    movements_count: int
    categories_count: int
    suppliers_count: int
    admin_users_count: int
    staff_users_count: int
    is_empty: bool


class BackupRestoreOut(BaseModel):
    message: str
    restored_categories: int
    restored_suppliers: int
    restored_items: int
    restored_movements: int


class ClearSampleDataRequest(BaseModel):
    confirmation: str = Field(..., description="Must match 'CLEAR' exactly.")
    remove_staff_users: bool = Field(
        default=False,
        description="Optional: also remove non-admin staff accounts while preserving all admins.",
    )


class ClearSampleDataOut(BaseModel):
    message: str
    deleted_items: int
    deleted_movements: int
    deleted_categories: int
    deleted_suppliers: int
    deleted_staff_users: int
    preserved_admin_users: int
    sequences_reset: bool


# ---------------------------------------------------------------------------
# Stock Movements
# ---------------------------------------------------------------------------
class StockMovementCreate(BaseModel):
    item_id: int = Field(..., gt=0)
    movement_type: MovementType
    quantity: int = Field(
        ...,
        description=(
            "Positive quantity for stock_in/stock_out; signed delta (non-zero) for adjustment "
            "unless target_quantity is provided."
        ),
    )
    target_quantity: Optional[int] = Field(
        default=None,
        ge=0,
        description="Optional absolute audited stock count for adjustment movements.",
    )
    note: Optional[str] = Field(default=None, max_length=1000)


class StockMovementOut(BaseModel):
    id: int
    item_id: int
    item_sku: str
    item_name: str
    item_unit: str
    item_is_active: bool = True
    user_id: int
    username: str
    movement_type: MovementType
    quantity_change: int
    resulting_quantity: Optional[int] = None
    note: Optional[str] = None
    created_at: datetime


class PaginatedMovementsOut(BaseModel):
    movements: List[StockMovementOut]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Dashboard & Reports
# ---------------------------------------------------------------------------
class DashboardKPIs(BaseModel):
    total_skus: int
    total_units: int
    total_inventory_value: float
    total_retail_value: float
    low_stock_count: int
    out_of_stock_count: int
    in_stock_count: int


class CategoryDistributionPoint(BaseModel):
    category_id: int
    category_name: str
    item_count: int
    total_units: int
    total_value: float


class TrendPoint(BaseModel):
    date: str
    stock_in: int
    stock_out: int
    adjustments: int


class DashboardOverviewOut(BaseModel):
    kpis: DashboardKPIs
    category_distribution: List[CategoryDistributionPoint]
    stock_trends_30d: List[TrendPoint]
    recent_movements: List[StockMovementOut]


class LowStockAlertItem(BaseModel):
    id: int
    sku: str
    name: str
    category_id: int
    category_name: str
    supplier_id: int
    supplier_name: str
    supplier_contact: str
    supplier_phone: Optional[str] = None
    supplier_email: Optional[str] = None
    quantity: int
    reorder_level: int
    deficit: int
    suggested_reorder_qty: int
    unit: str
    cost_price: float
    estimated_restock_cost: float
    image_url: Optional[str] = None
    stock_status: StockStatusType
    updated_at: datetime


class AlertsSummaryOut(BaseModel):
    total_alerts: int
    out_of_stock_count: int
    low_stock_count: int
    estimated_total_restock_cost: float
    items: List[LowStockAlertItem]


class ValuationCategoryRow(BaseModel):
    category_id: int
    category_name: str
    sku_count: int
    total_units: int
    cost_value: float
    retail_value: float
    potential_profit: float
    margin_percent: float


class ValuationReportOut(BaseModel):
    generated_at: datetime
    total_skus: int
    total_units: int
    total_cost_value: float
    total_retail_value: float
    total_potential_profit: float
    average_margin_percent: float
    by_category: List[ValuationCategoryRow]
    items: List[ItemOut]


class MovementReportSummary(BaseModel):
    total_transactions: int
    total_stock_in: int
    total_stock_out: int
    net_adjustment: int
    net_change: int


class MovementReportOut(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    summary: MovementReportSummary
    daily_breakdown: List[TrendPoint]
    movements: List[StockMovementOut]
