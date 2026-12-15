from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, joinedload

from app.auth import ALL_PERMISSIONS, get_current_user, require_any_permission, require_permission
from app.config import get_settings
from app.database import Base, SessionLocal, check_db_connection, engine, get_db
from app.models import ActivityLog, Branch, Category, Product, Sale, SaleItem, StockLoss, Supplier, SupplierOrder, User
from app.schemas import (
    ActivityLogOut,
    BranchOut,
    CategoryCreate,
    CategoryOut,
    DailySalesReport,
    InventoryAdjustRequest,
    InventoryItemOut,
    InventoryReportOut,
    LoginRequest,
    LoginResponse,
    ProductCreate,
    ProductOut,
    ProductPriceUpdate,
    SaleCreate,
    SaleItemOut,
    SaleOut,
    StockLossCreate,
    StockLossOut,
    StockReceiptCreate,
    SupplierOrderCreate,
    SupplierOrderOut,
    SupplierOut,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.seed import seed_reference_data
from app.services import (
    adjust_inventory,
    authenticate_user,
    build_daily_sales_report,
    build_inventory_report,
    create_category,
    create_product,
    create_supplier_order,
    list_branch_inventory,
    receive_supplier_order,
    record_direct_stock_receipt,
    record_sale,
    record_stock_loss,
    register_user,
    to_user_out,
    update_product_price,
    update_user_permissions,
)


def ensure_schema_upgrades(target_engine) -> None:
    """Safely add upgrade columns when running against an existing database volume."""
    inspector = inspect(target_engine)
    existing_tables = set(inspector.get_table_names())
    alter_statements: list[str] = []

    if "products" in existing_tables:
        product_cols = {c["name"] for c in inspector.get_columns("products")}
        if "category_id" not in product_cols:
            alter_statements.append(
                "ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL"
            )
    if "supplier_orders" in existing_tables:
        po_cols = {c["name"] for c in inspector.get_columns("supplier_orders")}
        if "received_by" not in po_cols:
            alter_statements.append("ALTER TABLE supplier_orders ADD COLUMN received_by VARCHAR(100)")
    if "sales" in existing_tables:
        sale_cols = {c["name"] for c in inspector.get_columns("sales")}
        if "cashier_user_id" not in sale_cols:
            alter_statements.append(
                "ALTER TABLE sales ADD COLUMN cashier_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL"
            )

    if alter_statements:
        with target_engine.begin() as conn:
            for stmt in alter_statements:
                conn.execute(text(stmt))


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    with SessionLocal() as db:
        seed_reference_data(db)
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)) -> dict:
    db_ok = check_db_connection(db)
    if not db_ok:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unreachable")
    return {
        "status": "healthy",
        "service": "freshmart-api",
        "version": settings.app_version,
        "environment": settings.environment,
        "database": "connected",
    }


@app.get("/ready", tags=["Health"])
def ready(db: Session = Depends(get_db)) -> dict:
    if not check_db_connection(db):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Not ready")
    return {"ready": True}


@app.post("/api/auth/login", response_model=LoginResponse, tags=["Auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return authenticate_user(db, payload.username, payload.password)


@app.get("/api/auth/me", response_model=UserOut, tags=["Auth"])
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loaded = db.scalar(select(User).options(joinedload(User.branch)).where(User.id == current_user.id))
    return to_user_out(loaded)


@app.get("/api/branches", response_model=list[BranchOut], tags=["Branches"])
def get_branches(db: Session = Depends(get_db)):
    return db.scalars(select(Branch).order_by(Branch.id)).all()


@app.get("/api/admin/permissions", response_model=list[str], tags=["Admin"])
def get_available_permissions(_: User = Depends(require_permission("users:manage"))):
    return ALL_PERMISSIONS


@app.get("/api/admin/users", response_model=list[UserOut], tags=["Admin"])
def list_users(
    _: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).options(joinedload(User.branch)).order_by(User.id)).all()
    return [to_user_out(u) for u in users]


@app.post("/api/admin/users", response_model=UserOut, status_code=status.HTTP_201_CREATED, tags=["Admin"])
def create_staff_user(
    payload: UserCreate,
    actor: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    return register_user(db, payload, actor)


@app.patch("/api/admin/users/{user_id}", response_model=UserOut, tags=["Admin"])
def patch_staff_user(
    user_id: int,
    payload: UserUpdate,
    actor: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    return update_user_permissions(db, user_id, payload, actor)


@app.get("/api/admin/activity", response_model=list[ActivityLogOut], tags=["Admin"])
def get_activity_logs(
    limit: int = Query(default=50, le=200),
    _: User = Depends(require_permission("activity:view")),
    db: Session = Depends(get_db),
):
    return db.scalars(select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(limit)).all()


@app.get("/api/categories", response_model=list[CategoryOut], tags=["Catalog"])
def get_categories(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Category).order_by(Category.name)).all()


@app.post("/api/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED, tags=["Catalog"])
def post_category(
    payload: CategoryCreate,
    actor: User = Depends(require_permission("catalog:manage")),
    db: Session = Depends(get_db),
):
    return create_category(db, payload, actor)


@app.get("/api/products", response_model=list[ProductOut], tags=["Catalog"])
def get_products(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Product).order_by(Product.id)).all()


@app.post("/api/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED, tags=["Catalog"])
def post_product(
    payload: ProductCreate,
    actor: User = Depends(require_permission("catalog:manage")),
    db: Session = Depends(get_db),
):
    return create_product(db, payload, actor)


@app.patch("/api/products/{product_id}/price", response_model=ProductOut, tags=["Catalog"])
def patch_product_price(
    product_id: int,
    payload: ProductPriceUpdate,
    actor: User = Depends(require_permission("prices:manage")),
    db: Session = Depends(get_db),
):
    return update_product_price(db, product_id, payload, actor)


@app.get("/api/inventory", response_model=list[InventoryItemOut], tags=["Inventory"])
def get_inventory(
    branch_id: int | None = Query(default=None),
    low_stock_only: bool = Query(default=False),
    _: User = Depends(require_any_permission("inventory:view", "pos:sell")),
    db: Session = Depends(get_db),
):
    return list_branch_inventory(db, branch_id=branch_id, low_stock_only=low_stock_only)


@app.post("/api/inventory/adjust", response_model=InventoryItemOut, tags=["Inventory"])
def post_inventory_adjust(
    payload: InventoryAdjustRequest,
    actor: User = Depends(require_permission("inventory:receive")),
    db: Session = Depends(get_db),
):
    return adjust_inventory(db, payload, actor)


@app.post(
    "/api/inventory/receive",
    response_model=SupplierOrderOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Inventory"],
)
def post_direct_receipt(
    payload: StockReceiptCreate,
    actor: User = Depends(require_permission("inventory:receive")),
    db: Session = Depends(get_db),
):
    return record_direct_stock_receipt(db, payload, actor)


@app.get("/api/inventory/losses", response_model=list[StockLossOut], tags=["Inventory"])
def get_stock_losses(
    branch_id: int | None = Query(default=None),
    _: User = Depends(require_permission("inventory:view")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(StockLoss)
        .options(joinedload(StockLoss.branch), joinedload(StockLoss.product))
        .order_by(StockLoss.created_at.desc())
        .limit(100)
    )
    if branch_id is not None:
        stmt = stmt.where(StockLoss.branch_id == branch_id)
    rows = db.scalars(stmt).all()
    return [
        StockLossOut(
            id=r.id,
            reference_number=r.reference_number,
            branch_id=r.branch.id,
            branch_name=r.branch.name,
            product_id=r.product.id,
            product_sku=r.product.sku,
            product_name=r.product.name,
            quantity=r.quantity,
            loss_type=r.loss_type,
            reason=r.reason,
            unit_value=r.unit_value,
            total_loss_value=r.total_loss_value,
            recorded_by=r.recorded_by,
            created_at=r.created_at,
        )
        for r in rows
    ]


@app.post("/api/inventory/losses", response_model=StockLossOut, status_code=status.HTTP_201_CREATED, tags=["Inventory"])
def post_stock_loss(
    payload: StockLossCreate,
    actor: User = Depends(require_permission("inventory:loss")),
    db: Session = Depends(get_db),
):
    return record_stock_loss(db, payload, actor)


@app.get("/api/suppliers", response_model=list[SupplierOut], tags=["Suppliers"])
def get_suppliers(
    _: User = Depends(require_permission("inventory:view")),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Supplier).order_by(Supplier.id)).all()


@app.get("/api/supplier-orders", response_model=list[SupplierOrderOut], tags=["Suppliers"])
def get_supplier_orders(
    branch_id: int | None = Query(default=None),
    _: User = Depends(require_permission("inventory:view")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(SupplierOrder)
        .options(
            joinedload(SupplierOrder.branch),
            joinedload(SupplierOrder.supplier),
            joinedload(SupplierOrder.product),
        )
        .order_by(SupplierOrder.ordered_at.desc())
    )
    if branch_id is not None:
        stmt = stmt.where(SupplierOrder.branch_id == branch_id)
    orders = db.scalars(stmt).all()
    return [
        SupplierOrderOut(
            id=o.id,
            order_number=o.order_number,
            branch_id=o.branch.id,
            branch_name=o.branch.name,
            supplier_id=o.supplier.id,
            supplier_name=o.supplier.name,
            product_id=o.product.id,
            product_name=o.product.name,
            quantity=o.quantity,
            unit_cost=o.unit_cost,
            status=o.status,
            received_by=o.received_by,
            ordered_at=o.ordered_at,
            received_at=o.received_at,
        )
        for o in orders
    ]


@app.post(
    "/api/supplier-orders",
    response_model=SupplierOrderOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Suppliers"],
)
def post_supplier_order(
    payload: SupplierOrderCreate,
    actor: User = Depends(require_permission("inventory:receive")),
    db: Session = Depends(get_db),
):
    return create_supplier_order(db, payload, actor)


@app.post("/api/supplier-orders/{order_id}/receive", response_model=SupplierOrderOut, tags=["Suppliers"])
def post_receive_supplier_order(
    order_id: int,
    actor: User = Depends(require_permission("inventory:receive")),
    db: Session = Depends(get_db),
):
    return receive_supplier_order(db, order_id, actor)


@app.get("/api/sales", response_model=list[SaleOut], tags=["POS"])
def get_sales(
    branch_id: int | None = Query(default=None),
    limit: int = Query(default=25, le=100),
    _: User = Depends(require_permission("pos:sell")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Sale)
        .options(joinedload(Sale.branch), joinedload(Sale.items).joinedload(SaleItem.product))
        .order_by(Sale.created_at.desc())
        .limit(limit)
    )
    if branch_id is not None:
        stmt = stmt.where(Sale.branch_id == branch_id)
    sales = db.scalars(stmt).unique().all()
    return [
        SaleOut(
            id=s.id,
            receipt_number=s.receipt_number,
            branch_id=s.branch.id,
            branch_name=s.branch.name,
            customer_id=s.customer_id,
            cashier_name=s.cashier_name,
            payment_method=s.payment_method,
            subtotal=s.subtotal,
            loyalty_discount=s.loyalty_discount,
            total_amount=s.total_amount,
            points_earned=s.points_earned,
            points_redeemed=s.points_redeemed,
            created_at=s.created_at,
            items=[
                SaleItemOut(
                    product_id=i.product_id,
                    product_name=i.product.name,
                    quantity=i.quantity,
                    unit_price=i.unit_price,
                    line_total=i.line_total,
                )
                for i in s.items
            ],
        )
        for s in sales
    ]


@app.post("/api/sales", response_model=SaleOut, status_code=status.HTTP_201_CREATED, tags=["POS"])
def post_sale(
    payload: SaleCreate,
    actor: User = Depends(require_permission("pos:sell")),
    db: Session = Depends(get_db),
):
    return record_sale(db, payload, actor)


@app.get("/api/reports/daily-sales", response_model=DailySalesReport, tags=["Reporting"])
def get_daily_sales_report(
    report_date: date | None = Query(default=None),
    _: User = Depends(require_permission("reports:sales")),
    db: Session = Depends(get_db),
):
    return build_daily_sales_report(db, target_date=report_date)


@app.get("/api/reports/today", response_model=DailySalesReport, tags=["Reporting"])
def get_today_sales_report(
    _: User = Depends(require_permission("pos:sell")),
    db: Session = Depends(get_db),
):
    return build_daily_sales_report(db, target_date=None)


@app.get("/api/reports/inventory", response_model=InventoryReportOut, tags=["Reporting"])
def get_inventory_report(
    branch_id: int | None = Query(default=None),
    _: User = Depends(require_permission("reports:inventory")),
    db: Session = Depends(get_db),
):
    return build_inventory_report(db, branch_id=branch_id)
