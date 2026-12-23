from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    location: str
    phone: str


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    branch_id: int | None
    branch_name: str | None = None
    permissions: list[str]
    is_active: bool
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    user: UserOut


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["ADMIN", "CASHIER", "INVENTORY_MANAGER"]
    branch_id: int | None = None
    permissions: list[str] | None = None


class UserUpdate(BaseModel):
    role: Literal["ADMIN", "CASHIER", "INVENTORY_MANAGER"] | None = None
    branch_id: int | None = None
    permissions: list[str] | None = None
    is_active: bool | None = None


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=255)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str


class InventoryItemOut(BaseModel):
    product_id: int
    sku: str
    name: str
    category: str
    unit_price: Decimal
    reorder_level: int
    branch_id: int
    branch_name: str
    quantity: int
    low_stock: bool


class InventoryAdjustRequest(BaseModel):
    branch_id: int
    product_id: int
    delta: int = Field(..., description="Positive to add stock, negative to deduct stock")


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=3, max_length=32)
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(..., min_length=2, max_length=64)
    unit_price: Decimal = Field(..., gt=0)
    reorder_level: int = Field(default=15, ge=0)
    initial_stock: int = Field(default=0, ge=0)


class ProductPriceUpdate(BaseModel):
    unit_price: Decimal = Field(..., gt=0)
    reorder_level: int | None = Field(default=None, ge=0)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    category: str
    unit_price: Decimal
    reorder_level: int


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_person: str
    phone: str
    email: str
    category: str


class SupplierOrderCreate(BaseModel):
    branch_id: int
    supplier_id: int
    product_id: int
    quantity: int = Field(..., gt=0)
    unit_cost: Decimal = Field(..., gt=0)


class StockReceiptCreate(BaseModel):
    branch_id: int
    supplier_id: int
    product_id: int
    quantity: int = Field(..., gt=0)
    unit_cost: Decimal = Field(..., gt=0)


class SupplierOrderOut(BaseModel):
    id: int
    order_number: str
    branch_id: int
    branch_name: str
    supplier_id: int
    supplier_name: str
    product_id: int
    product_name: str
    quantity: int
    unit_cost: Decimal
    status: str
    received_by: str | None = None
    ordered_at: datetime
    received_at: datetime | None = None


class StockLossCreate(BaseModel):
    branch_id: int
    product_id: int
    quantity: int = Field(..., gt=0)
    loss_type: Literal["DAMAGED", "EXPIRED"]
    reason: str = Field(..., min_length=3, max_length=255)


class StockLossOut(BaseModel):
    id: int
    reference_number: str
    branch_id: int
    branch_name: str
    product_id: int
    product_sku: str
    product_name: str
    quantity: int
    loss_type: str
    reason: str
    unit_value: Decimal
    total_loss_value: Decimal
    recorded_by: str
    created_at: datetime


class CustomerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=6, max_length=32)
    email: str | None = Field(default=None, max_length=120)
    home_branch_id: int | None = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loyalty_code: str
    full_name: str
    phone: str
    email: str | None
    points: int
    tier: str
    home_branch_id: int | None


class SaleItemInput(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0)


class SaleCreate(BaseModel):
    branch_id: int
    customer_id: int | None = None
    cashier_name: str | None = Field(default=None, max_length=100)
    payment_method: Literal["CASH", "MOMO", "CARD"] = "CASH"
    redeem_points: int = Field(default=0, ge=0)
    items: list[SaleItemInput] = Field(..., min_length=1)


class SaleItemOut(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class SaleOut(BaseModel):
    id: int
    receipt_number: str
    branch_id: int
    branch_name: str
    customer_id: int | None
    cashier_name: str
    payment_method: str
    subtotal: Decimal
    loyalty_discount: Decimal
    total_amount: Decimal
    points_earned: int
    points_redeemed: int
    created_at: datetime
    items: list[SaleItemOut]


class BranchDailySummary(BaseModel):
    branch_id: int
    branch_code: str
    branch_name: str
    transactions: int
    revenue: Decimal
    items_sold: int


class PaymentMethodSummary(BaseModel):
    payment_method: str
    transactions: int
    revenue: Decimal


class TopProductSummary(BaseModel):
    product_id: int
    sku: str
    name: str
    units_sold: int
    revenue: Decimal


class DailySalesReport(BaseModel):
    report_date: str
    total_transactions: int
    total_revenue: Decimal
    total_loyalty_discounts: Decimal
    branches: list[BranchDailySummary]
    payment_methods: list[PaymentMethodSummary]
    top_products: list[TopProductSummary]


class InventoryReportOut(BaseModel):
    generated_at: datetime
    branch_id: int | None
    total_skus: int
    total_units_in_stock: int
    total_stock_valuation: Decimal
    low_stock_count: int
    total_damaged_units: int
    total_expired_units: int
    total_loss_value: Decimal
    low_stock_items: list[InventoryItemOut]
    recent_receipts: list[SupplierOrderOut]
    loss_evidence: list[StockLossOut]


class ActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    username: str
    role: str
    action: str
    entity_type: str
    details: str
    created_at: datetime
