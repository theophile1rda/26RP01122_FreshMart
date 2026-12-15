from datetime import date, datetime, time, timezone
from decimal import Decimal
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth import (
    ROLE_DEFAULT_PERMISSIONS,
    create_access_token,
    encode_permissions,
    hash_password,
    parse_permissions,
    verify_password,
)
from app.config import get_settings
from app.models import (
    ActivityLog,
    Branch,
    BranchInventory,
    Category,
    Customer,
    Product,
    Sale,
    SaleItem,
    StockLoss,
    Supplier,
    SupplierOrder,
    User,
)
from app.schemas import (
    BranchDailySummary,
    CategoryCreate,
    CustomerCreate,
    DailySalesReport,
    InventoryAdjustRequest,
    InventoryItemOut,
    InventoryReportOut,
    LoginResponse,
    PaymentMethodSummary,
    ProductCreate,
    ProductPriceUpdate,
    SaleCreate,
    SaleItemOut,
    SaleOut,
    StockLossCreate,
    StockLossOut,
    StockReceiptCreate,
    SupplierOrderCreate,
    SupplierOrderOut,
    TopProductSummary,
    UserCreate,
    UserOut,
    UserUpdate,
)


def calculate_loyalty_tier(points: int) -> str:
    """Determine customer loyalty tier from accumulated points."""
    if points >= 500:
        return "GOLD"
    if points >= 200:
        return "SILVER"
    return "BRONZE"


def compute_sale_totals(
    line_amounts: list[Decimal],
    redeem_points: int,
    available_points: int,
    earn_rate_rwf: int,
    point_value_rwf: int,
) -> tuple[Decimal, Decimal, Decimal, int, int]:
    """Compute subtotal, loyalty discount, net total, earned points, and redeemed points."""
    subtotal = sum(line_amounts, Decimal("0.00"))
    if redeem_points > available_points:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Customer only has {available_points} loyalty points available",
        )

    max_discount = Decimal(redeem_points * point_value_rwf)
    loyalty_discount = min(subtotal, max_discount)
    effective_points_redeemed = int(loyalty_discount // Decimal(point_value_rwf)) if point_value_rwf > 0 else 0
    loyalty_discount = Decimal(effective_points_redeemed * point_value_rwf)
    total_amount = subtotal - loyalty_discount
    points_earned = int(total_amount // Decimal(earn_rate_rwf)) if earn_rate_rwf > 0 else 0
    return subtotal, loyalty_discount, total_amount, points_earned, effective_points_redeemed


def record_activity(
    db: Session,
    user: User,
    action: str,
    entity_type: str,
    details: str,
) -> None:
    db.add(
        ActivityLog(
            user_id=user.id,
            username=user.username,
            role=user.role,
            action=action,
            entity_type=entity_type,
            details=details[:300],
        )
    )


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        role=user.role,
        branch_id=user.branch_id,
        branch_name=user.branch.name if user.branch else None,
        permissions=parse_permissions(user.permissions),
        is_active=user.is_active,
        created_at=user.created_at,
    )


def authenticate_user(db: Session, username: str, password: str) -> LoginResponse:
    user = db.scalar(
        select(User).options(joinedload(User.branch)).where(User.username == username.strip())
    )
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    record_activity(db, user, "LOGIN", "USER", f"{user.username} signed in as {user.role}")
    db.commit()
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=to_user_out(user))


def register_user(db: Session, payload: UserCreate, actor: User) -> UserOut:
    clean_username = payload.username.strip().lower()
    existing = db.scalar(select(User).where(User.username == clean_username))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Username '{clean_username}' already exists")
    if payload.branch_id is not None and not db.get(Branch, payload.branch_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")

    perms = payload.permissions if payload.permissions is not None else ROLE_DEFAULT_PERMISSIONS[payload.role]
    user = User(
        username=clean_username,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        branch_id=payload.branch_id,
        permissions=encode_permissions(perms),
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_activity(
        db,
        actor,
        "REGISTER_USER",
        "USER",
        f"Registered {user.role} account '{user.username}' ({user.full_name})",
    )
    db.commit()
    loaded = db.scalar(select(User).options(joinedload(User.branch)).where(User.id == user.id))
    return to_user_out(loaded)


def update_user_permissions(db: Session, user_id: int, payload: UserUpdate, actor: User) -> UserOut:
    target = db.scalar(select(User).options(joinedload(User.branch)).where(User.id == user_id))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    changes: list[str] = []
    if payload.role is not None and payload.role != target.role:
        target.role = payload.role
        changes.append(f"role={payload.role}")
        if payload.permissions is None:
            target.permissions = encode_permissions(ROLE_DEFAULT_PERMISSIONS[payload.role])
    if payload.branch_id is not None:
        if not db.get(Branch, payload.branch_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")
        target.branch_id = payload.branch_id
        changes.append(f"branch_id={payload.branch_id}")
    if payload.permissions is not None:
        target.permissions = encode_permissions(payload.permissions)
        changes.append(f"permissions={len(payload.permissions)}")
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes.append(f"is_active={payload.is_active}")

    record_activity(
        db,
        actor,
        "UPDATE_PERMISSIONS",
        "USER",
        f"Updated '{target.username}': {', '.join(changes) or 'no changes'}",
    )
    db.commit()
    db.refresh(target)
    loaded = db.scalar(select(User).options(joinedload(User.branch)).where(User.id == target.id))
    return to_user_out(loaded)


def create_category(db: Session, payload: CategoryCreate, actor: User) -> Category:
    clean_name = payload.name.strip()
    existing = db.scalar(select(Category).where(Category.name == clean_name))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Category '{clean_name}' already exists")
    category = Category(name=clean_name, description=payload.description.strip())
    db.add(category)
    record_activity(db, actor, "CREATE_CATEGORY", "CATEGORY", f"Created category '{clean_name}'")
    db.commit()
    db.refresh(category)
    return category


def list_branch_inventory(
    db: Session,
    branch_id: int | None = None,
    low_stock_only: bool = False,
) -> list[InventoryItemOut]:
    stmt = (
        select(BranchInventory)
        .options(joinedload(BranchInventory.branch), joinedload(BranchInventory.product))
        .order_by(BranchInventory.branch_id, BranchInventory.product_id)
    )
    if branch_id is not None:
        stmt = stmt.where(BranchInventory.branch_id == branch_id)

    rows = db.scalars(stmt).all()
    items: list[InventoryItemOut] = []
    for row in rows:
        is_low = row.quantity <= row.product.reorder_level
        if low_stock_only and not is_low:
            continue
        items.append(
            InventoryItemOut(
                product_id=row.product.id,
                sku=row.product.sku,
                name=row.product.name,
                category=row.product.category,
                unit_price=row.product.unit_price,
                reorder_level=row.product.reorder_level,
                branch_id=row.branch.id,
                branch_name=row.branch.name,
                quantity=row.quantity,
                low_stock=is_low,
            )
        )
    return items


def adjust_inventory(db: Session, payload: InventoryAdjustRequest, actor: User | None = None) -> InventoryItemOut:
    record = db.scalar(
        select(BranchInventory)
        .options(joinedload(BranchInventory.branch), joinedload(BranchInventory.product))
        .where(
            BranchInventory.branch_id == payload.branch_id,
            BranchInventory.product_id == payload.product_id,
        )
    )
    if not record:
        branch = db.get(Branch, payload.branch_id)
        product = db.get(Product, payload.product_id)
        if not branch or not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch or product not found")
        if payload.delta < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock for deduction")
        record = BranchInventory(branch_id=payload.branch_id, product_id=payload.product_id, quantity=payload.delta)
        db.add(record)
        db.flush()
        record = db.scalar(
            select(BranchInventory)
            .options(joinedload(BranchInventory.branch), joinedload(BranchInventory.product))
            .where(BranchInventory.id == record.id)
        )
    else:
        new_qty = record.quantity + payload.delta
        if new_qty < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock for adjustment")
        record.quantity = new_qty

    if actor:
        record_activity(
            db,
            actor,
            "ADJUST_STOCK",
            "INVENTORY",
            f"Adjusted {record.product.name} at {record.branch.code} by {payload.delta:+d} (new qty {record.quantity})",
        )
    db.commit()
    db.refresh(record)

    return InventoryItemOut(
        product_id=record.product.id,
        sku=record.product.sku,
        name=record.product.name,
        category=record.product.category,
        unit_price=record.product.unit_price,
        reorder_level=record.product.reorder_level,
        branch_id=record.branch.id,
        branch_name=record.branch.name,
        quantity=record.quantity,
        low_stock=record.quantity <= record.product.reorder_level,
    )


def create_product(db: Session, payload: ProductCreate, actor: User | None = None) -> Product:
    existing = db.scalar(select(Product).where(Product.sku == payload.sku.strip()))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"SKU {payload.sku} already exists")

    cat_name = payload.category.strip()
    cat_obj = db.scalar(select(Category).where(Category.name == cat_name))
    if not cat_obj:
        cat_obj = Category(name=cat_name, description=f"{cat_name} products")
        db.add(cat_obj)
        db.flush()

    product = Product(
        sku=payload.sku.strip(),
        name=payload.name.strip(),
        category=cat_name,
        category_id=cat_obj.id,
        unit_price=payload.unit_price,
        reorder_level=payload.reorder_level,
    )
    db.add(product)
    db.flush()

    branches = db.scalars(select(Branch)).all()
    for branch in branches:
        db.add(BranchInventory(branch_id=branch.id, product_id=product.id, quantity=payload.initial_stock))
    if actor:
        record_activity(
            db,
            actor,
            "ADD_PRODUCT",
            "PRODUCT",
            f"Added {product.sku} ({product.name}) at {product.unit_price} RWF in '{cat_name}'",
        )
    db.commit()
    db.refresh(product)
    return product


def update_product_price(db: Session, product_id: int, payload: ProductPriceUpdate, actor: User) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    old_price = product.unit_price
    product.unit_price = payload.unit_price
    if payload.reorder_level is not None:
        product.reorder_level = payload.reorder_level
    record_activity(
        db,
        actor,
        "UPDATE_PRICE",
        "PRODUCT",
        f"Updated price for {product.name} ({product.sku}) from {old_price} to {payload.unit_price} RWF",
    )
    db.commit()
    db.refresh(product)
    return product


def create_customer(db: Session, payload: CustomerCreate) -> Customer:
    existing = db.scalar(select(Customer).where(Customer.phone == payload.phone))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone number already registered")
    code = f"LOY-{uuid.uuid4().hex[:6].upper()}"
    customer = Customer(
        loyalty_code=code,
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        home_branch_id=payload.home_branch_id,
        points=0,
        tier="BRONZE",
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def create_supplier_order(db: Session, payload: SupplierOrderCreate, actor: User | None = None) -> SupplierOrderOut:
    branch = db.get(Branch, payload.branch_id)
    supplier = db.get(Supplier, payload.supplier_id)
    product = db.get(Product, payload.product_id)
    if not branch or not supplier or not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch, supplier, or product not found")

    order = SupplierOrder(
        order_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
        branch_id=branch.id,
        supplier_id=supplier.id,
        product_id=product.id,
        quantity=payload.quantity,
        unit_cost=payload.unit_cost,
        status="PENDING",
    )
    db.add(order)
    if actor:
        record_activity(
            db,
            actor,
            "CREATE_PO",
            "SUPPLIER_ORDER",
            f"Created {order.order_number} for {payload.quantity}x {product.name}",
        )
    db.commit()
    db.refresh(order)
    return SupplierOrderOut(
        id=order.id,
        order_number=order.order_number,
        branch_id=branch.id,
        branch_name=branch.name,
        supplier_id=supplier.id,
        supplier_name=supplier.name,
        product_id=product.id,
        product_name=product.name,
        quantity=order.quantity,
        unit_cost=order.unit_cost,
        status=order.status,
        received_by=order.received_by,
        ordered_at=order.ordered_at,
        received_at=order.received_at,
    )


def receive_supplier_order(db: Session, order_id: int, actor: User | None = None) -> SupplierOrderOut:
    order = db.scalar(
        select(SupplierOrder)
        .options(
            joinedload(SupplierOrder.branch),
            joinedload(SupplierOrder.supplier),
            joinedload(SupplierOrder.product),
        )
        .where(SupplierOrder.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier order not found")
    if order.status == "RECEIVED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supplier order already received")
    if order.status == "CANCELLED":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancelled order cannot be received")

    inventory = db.scalar(
        select(BranchInventory).where(
            BranchInventory.branch_id == order.branch_id,
            BranchInventory.product_id == order.product_id,
        )
    )
    if inventory:
        inventory.quantity += order.quantity
    else:
        db.add(BranchInventory(branch_id=order.branch_id, product_id=order.product_id, quantity=order.quantity))

    order.status = "RECEIVED"
    order.received_at = datetime.now(timezone.utc)
    order.received_by = actor.full_name if actor else "System"
    if actor:
        record_activity(
            db,
            actor,
            "RECEIVE_STOCK",
            "SUPPLIER_ORDER",
            f"Received {order.order_number}: +{order.quantity}x {order.product.name} at {order.branch.code}",
        )
    db.commit()
    db.refresh(order)

    return SupplierOrderOut(
        id=order.id,
        order_number=order.order_number,
        branch_id=order.branch.id,
        branch_name=order.branch.name,
        supplier_id=order.supplier.id,
        supplier_name=order.supplier.name,
        product_id=order.product.id,
        product_name=order.product.name,
        quantity=order.quantity,
        unit_cost=order.unit_cost,
        status=order.status,
        received_by=order.received_by,
        ordered_at=order.ordered_at,
        received_at=order.received_at,
    )


def record_direct_stock_receipt(db: Session, payload: StockReceiptCreate, actor: User) -> SupplierOrderOut:
    branch = db.get(Branch, payload.branch_id)
    supplier = db.get(Supplier, payload.supplier_id)
    product = db.get(Product, payload.product_id)
    if not branch or not supplier or not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch, supplier, or product not found")

    inventory = db.scalar(
        select(BranchInventory).where(
            BranchInventory.branch_id == branch.id,
            BranchInventory.product_id == product.id,
        )
    )
    if inventory:
        inventory.quantity += payload.quantity
    else:
        db.add(BranchInventory(branch_id=branch.id, product_id=product.id, quantity=payload.quantity))

    now = datetime.now(timezone.utc)
    order = SupplierOrder(
        order_number=f"GRN-{uuid.uuid4().hex[:8].upper()}",
        branch_id=branch.id,
        supplier_id=supplier.id,
        product_id=product.id,
        quantity=payload.quantity,
        unit_cost=payload.unit_cost,
        status="RECEIVED",
        received_by=actor.full_name,
        ordered_at=now,
        received_at=now,
    )
    db.add(order)
    record_activity(
        db,
        actor,
        "RECEIVE_STOCK",
        "INVENTORY",
        f"Recorded delivery {order.order_number} from {supplier.name}: +{payload.quantity}x {product.name}",
    )
    db.commit()
    db.refresh(order)
    return SupplierOrderOut(
        id=order.id,
        order_number=order.order_number,
        branch_id=branch.id,
        branch_name=branch.name,
        supplier_id=supplier.id,
        supplier_name=supplier.name,
        product_id=product.id,
        product_name=product.name,
        quantity=order.quantity,
        unit_cost=order.unit_cost,
        status=order.status,
        received_by=order.received_by,
        ordered_at=order.ordered_at,
        received_at=order.received_at,
    )


def record_stock_loss(db: Session, payload: StockLossCreate, actor: User) -> StockLossOut:
    inv = db.scalar(
        select(BranchInventory)
        .options(joinedload(BranchInventory.branch), joinedload(BranchInventory.product))
        .where(
            BranchInventory.branch_id == payload.branch_id,
            BranchInventory.product_id == payload.product_id,
        )
    )
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product inventory not found for branch")
    if inv.quantity < payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot record {payload.quantity} lost units; only {inv.quantity} in stock",
        )

    inv.quantity -= payload.quantity
    unit_value = inv.product.unit_price
    total_loss_value = (unit_value * Decimal(payload.quantity)).quantize(Decimal("0.01"))
    loss = StockLoss(
        reference_number=f"LOSS-{uuid.uuid4().hex[:8].upper()}",
        branch_id=inv.branch.id,
        product_id=inv.product.id,
        quantity=payload.quantity,
        loss_type=payload.loss_type,
        reason=payload.reason.strip(),
        unit_value=unit_value,
        total_loss_value=total_loss_value,
        recorded_by=actor.full_name,
    )
    db.add(loss)
    record_activity(
        db,
        actor,
        f"RECORD_{payload.loss_type}",
        "STOCK_LOSS",
        (
            f"Recorded {payload.quantity}x {inv.product.name} as {payload.loss_type} "
            f"at {inv.branch.code} ({total_loss_value} RWF)"
        ),
    )
    db.commit()
    db.refresh(loss)
    return StockLossOut(
        id=loss.id,
        reference_number=loss.reference_number,
        branch_id=inv.branch.id,
        branch_name=inv.branch.name,
        product_id=inv.product.id,
        product_sku=inv.product.sku,
        product_name=inv.product.name,
        quantity=loss.quantity,
        loss_type=loss.loss_type,
        reason=loss.reason,
        unit_value=loss.unit_value,
        total_loss_value=loss.total_loss_value,
        recorded_by=loss.recorded_by,
        created_at=loss.created_at,
    )


def record_sale(db: Session, payload: SaleCreate, actor: User | None = None) -> SaleOut:
    settings = get_settings()
    branch = db.get(Branch, payload.branch_id)
    if not branch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")

    customer: Customer | None = None
    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if not customer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    elif payload.redeem_points > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select a loyalty customer to redeem points",
        )

    aggregated_qty: dict[int, int] = {}
    for item in payload.items:
        aggregated_qty[item.product_id] = aggregated_qty.get(item.product_id, 0) + item.quantity

    line_models: list[tuple[Product, BranchInventory, int, Decimal]] = []
    line_amounts: list[Decimal] = []

    for product_id, qty in aggregated_qty.items():
        inv = db.scalar(
            select(BranchInventory)
            .options(joinedload(BranchInventory.product))
            .where(BranchInventory.branch_id == branch.id, BranchInventory.product_id == product_id)
        )
        if not inv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product {product_id} is not stocked at {branch.name}",
            )
        if inv.quantity < qty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock for {inv.product.name}: {inv.quantity} available, {qty} requested",
            )
        line_total = (inv.product.unit_price * Decimal(qty)).quantize(Decimal("0.01"))
        line_models.append((inv.product, inv, qty, line_total))
        line_amounts.append(line_total)

    available_points = customer.points if customer else 0
    subtotal, loyalty_discount, total_amount, points_earned, points_redeemed = compute_sale_totals(
        line_amounts=line_amounts,
        redeem_points=payload.redeem_points,
        available_points=available_points,
        earn_rate_rwf=settings.loyalty_earn_rate_rwf,
        point_value_rwf=settings.loyalty_point_value_rwf,
    )

    if customer:
        customer.points = customer.points - points_redeemed + points_earned
        customer.tier = calculate_loyalty_tier(customer.points)
    else:
        points_earned = 0

    cashier_display = actor.full_name if actor else (payload.cashier_name or "POS Cashier")
    sale = Sale(
        receipt_number=f"RCP-{uuid.uuid4().hex[:8].upper()}",
        branch_id=branch.id,
        customer_id=customer.id if customer else None,
        cashier_user_id=actor.id if actor else None,
        cashier_name=cashier_display,
        payment_method=payload.payment_method,
        subtotal=subtotal,
        loyalty_discount=loyalty_discount,
        total_amount=total_amount,
        points_earned=points_earned,
        points_redeemed=points_redeemed,
    )
    db.add(sale)
    db.flush()

    sale_items_out: list[SaleItemOut] = []
    for product, inv, qty, line_total in line_models:
        inv.quantity -= qty
        db.add(
            SaleItem(
                sale_id=sale.id,
                product_id=product.id,
                quantity=qty,
                unit_price=product.unit_price,
                line_total=line_total,
            )
        )
        sale_items_out.append(
            SaleItemOut(
                product_id=product.id,
                product_name=product.name,
                quantity=qty,
                unit_price=product.unit_price,
                line_total=line_total,
            )
        )

    if actor:
        record_activity(
            db,
            actor,
            "COMPLETE_SALE",
            "SALE",
            f"Processed {sale.receipt_number} ({len(sale_items_out)} SKUs, "
            f"{total_amount} RWF via {sale.payment_method})",
        )

    db.commit()
    db.refresh(sale)

    return SaleOut(
        id=sale.id,
        receipt_number=sale.receipt_number,
        branch_id=branch.id,
        branch_name=branch.name,
        customer_id=sale.customer_id,
        cashier_name=sale.cashier_name,
        payment_method=sale.payment_method,
        subtotal=sale.subtotal,
        loyalty_discount=sale.loyalty_discount,
        total_amount=sale.total_amount,
        points_earned=sale.points_earned,
        points_redeemed=sale.points_redeemed,
        created_at=sale.created_at,
        items=sale_items_out,
    )


def build_daily_sales_report(db: Session, target_date: date | None = None) -> DailySalesReport:
    report_day = target_date or datetime.now(timezone.utc).date()
    start_dt = datetime.combine(report_day, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(report_day, time.max, tzinfo=timezone.utc)

    branches = db.scalars(select(Branch).order_by(Branch.id)).all()
    sales = db.scalars(
        select(Sale)
        .options(joinedload(Sale.items).joinedload(SaleItem.product))
        .where(Sale.created_at >= start_dt, Sale.created_at <= end_dt)
    ).unique().all()

    branch_stats: dict[int, dict] = {
        b.id: {
            "branch_id": b.id,
            "branch_code": b.code,
            "branch_name": b.name,
            "transactions": 0,
            "revenue": Decimal("0.00"),
            "items_sold": 0,
        }
        for b in branches
    }
    payment_stats: dict[str, dict] = {}
    product_stats: dict[int, dict] = {}
    total_revenue = Decimal("0.00")
    total_discounts = Decimal("0.00")

    for sale in sales:
        total_revenue += sale.total_amount
        total_discounts += sale.loyalty_discount
        b_stat = branch_stats.get(sale.branch_id)
        if b_stat:
            b_stat["transactions"] += 1
            b_stat["revenue"] += sale.total_amount
        p_method = payment_stats.setdefault(
            sale.payment_method,
            {"payment_method": sale.payment_method, "transactions": 0, "revenue": Decimal("0.00")},
        )
        p_method["transactions"] += 1
        p_method["revenue"] += sale.total_amount

        for item in sale.items:
            if b_stat:
                b_stat["items_sold"] += item.quantity
            p_stat = product_stats.setdefault(
                item.product_id,
                {
                    "product_id": item.product_id,
                    "sku": item.product.sku,
                    "name": item.product.name,
                    "units_sold": 0,
                    "revenue": Decimal("0.00"),
                },
            )
            p_stat["units_sold"] += item.quantity
            p_stat["revenue"] += item.line_total

    top_products = sorted(product_stats.values(), key=lambda x: x["revenue"], reverse=True)[:5]

    return DailySalesReport(
        report_date=report_day.isoformat(),
        total_transactions=len(sales),
        total_revenue=total_revenue,
        total_loyalty_discounts=total_discounts,
        branches=[BranchDailySummary(**v) for v in branch_stats.values()],
        payment_methods=[PaymentMethodSummary(**m) for m in payment_stats.values()],
        top_products=[TopProductSummary(**p) for p in top_products],
    )


def build_inventory_report(db: Session, branch_id: int | None = None) -> InventoryReportOut:
    items = list_branch_inventory(db, branch_id=branch_id)
    low_stock_items = [item for item in items if item.low_stock]
    total_units = sum(item.quantity for item in items)
    total_valuation = sum((item.unit_price * Decimal(item.quantity) for item in items), Decimal("0.00"))

    receipt_stmt = (
        select(SupplierOrder)
        .options(
            joinedload(SupplierOrder.branch),
            joinedload(SupplierOrder.supplier),
            joinedload(SupplierOrder.product),
        )
        .where(SupplierOrder.status == "RECEIVED")
        .order_by(SupplierOrder.received_at.desc())
        .limit(20)
    )
    if branch_id is not None:
        receipt_stmt = receipt_stmt.where(SupplierOrder.branch_id == branch_id)
    receipts = db.scalars(receipt_stmt).all()

    loss_stmt = (
        select(StockLoss)
        .options(joinedload(StockLoss.branch), joinedload(StockLoss.product))
        .order_by(StockLoss.created_at.desc())
        .limit(50)
    )
    if branch_id is not None:
        loss_stmt = loss_stmt.where(StockLoss.branch_id == branch_id)
    losses = db.scalars(loss_stmt).all()

    damaged_units = sum(entry.quantity for entry in losses if entry.loss_type == "DAMAGED")
    expired_units = sum(entry.quantity for entry in losses if entry.loss_type == "EXPIRED")
    total_loss_value = sum((entry.total_loss_value for entry in losses), Decimal("0.00"))

    return InventoryReportOut(
        generated_at=datetime.now(timezone.utc),
        branch_id=branch_id,
        total_skus=len(items),
        total_units_in_stock=total_units,
        total_stock_valuation=total_valuation,
        low_stock_count=len(low_stock_items),
        total_damaged_units=damaged_units,
        total_expired_units=expired_units,
        total_loss_value=total_loss_value,
        low_stock_items=low_stock_items,
        recent_receipts=[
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
            for o in receipts
        ],
        loss_evidence=[
            StockLossOut(
                id=entry.id,
                reference_number=entry.reference_number,
                branch_id=entry.branch.id,
                branch_name=entry.branch.name,
                product_id=entry.product.id,
                product_sku=entry.product.sku,
                product_name=entry.product.name,
                quantity=entry.quantity,
                loss_type=entry.loss_type,
                reason=entry.reason,
                unit_value=entry.unit_value,
                total_loss_value=entry.total_loss_value,
                recorded_by=entry.recorded_by,
                created_at=entry.created_at,
            )
            for entry in losses
        ],
    )
