from decimal import Decimal
import os
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import ROLE_DEFAULT_PERMISSIONS, encode_permissions, hash_password
from app.models import (
    Branch,
    BranchInventory,
    Category,
    Customer,
    Product,
    Supplier,
    SupplierOrder,
    User,
)


def seed_reference_data(db: Session) -> None:
    """Idempotently populate branches, users, categories, products, and suppliers."""
    branches = db.scalars(select(Branch).order_by(Branch.id)).all()
    if not branches:
        branches = [
            Branch(
                code="KGL-DTN",
                name="FreshMart Downtown",
                location="KN 4 Ave, Nyarugenge, Kigali",
                phone="+250 788 100 101",
            ),
            Branch(
                code="KGL-KMT",
                name="FreshMart Kigali Heights",
                location="KG 7 Ave, Kimihurura, Kigali",
                phone="+250 788 100 102",
            ),
            Branch(
                code="KGL-KMR",
                name="FreshMart Kimironko",
                location="KG 11 Ave, Gasabo, Kigali",
                phone="+250 788 100 103",
            ),
        ]
        db.add_all(branches)
        db.flush()

    default_categories = [
        ("Food", "Staple groceries, rice, sugar, and cooking essentials"),
        ("Drinks", "Milk, coffee, juices, and bottled beverages"),
        ("Household Products", "Cleaning supplies, soap, and home care items"),
        ("Produce", "Fresh fruits and vegetables"),
        ("Bakery", "Freshly baked bread and pastries"),
    ]
    existing_categories = {c.name: c for c in db.scalars(select(Category)).all()}
    for name, desc in default_categories:
        if name not in existing_categories:
            cat = Category(name=name, description=desc)
            db.add(cat)
            db.flush()
            existing_categories[name] = cat

    if db.scalar(select(Product.id).limit(1)) is None:
        seed_products = [
            ("FM-1001", "Inyange Fresh Milk 1L", "Drinks", Decimal("1200.00"), 25),
            ("FM-1002", "Rwandan Highland Coffee 250g", "Drinks", Decimal("4500.00"), 15),
            ("FM-1003", "Basmati Rice 5kg", "Food", Decimal("9500.00"), 20),
            ("FM-1004", "White Sugar 1kg", "Food", Decimal("1800.00"), 25),
            ("FM-1005", "Sunflower Cooking Oil 2L", "Food", Decimal("5800.00"), 18),
            ("FM-1006", "Multi-Purpose Soap Bar", "Household Products", Decimal("900.00"), 30),
            ("FM-1007", "Fresh Avocados (kg)", "Produce", Decimal("1500.00"), 30),
            ("FM-1008", "Whole Wheat Bread", "Bakery", Decimal("1800.00"), 20),
        ]
        for idx, (sku, name, cat_name, price, reorder) in enumerate(seed_products):
            prod = Product(
                sku=sku,
                name=name,
                category=cat_name,
                category_id=existing_categories[cat_name].id,
                unit_price=price,
                reorder_level=reorder,
            )
            db.add(prod)
            db.flush()
            for branch in branches:
                qty = 8 if (branch.code == "KGL-KMR" and idx == 1) else 50
                db.add(BranchInventory(branch_id=branch.id, product_id=prod.id, quantity=qty))

    if db.scalar(select(Supplier.id).limit(1)) is None:
        suppliers = [
            Supplier(
                name="Inyange Industries Ltd",
                contact_person="Jean Bosco Mugisha",
                phone="+250 788 201 301",
                email="orders@inyange.rw",
                category="Drinks",
            ),
            Supplier(
                name="Rwanda Grain & Oil Distributors",
                contact_person="Eric Ndayisaba",
                phone="+250 788 203 303",
                email="supply@rwandagrains.rw",
                category="Food",
            ),
            Supplier(
                name="Kigali Household Supplies",
                contact_person="Aline Uwimana",
                phone="+250 788 202 302",
                email="sales@kigalihousehold.rw",
                category="Household Products",
            ),
        ]
        db.add_all(suppliers)
        db.flush()
        first_product = db.scalar(select(Product).order_by(Product.id).limit(1))
        if first_product:
            db.add(
                SupplierOrder(
                    order_number="PO-2026-0001",
                    branch_id=branches[0].id,
                    supplier_id=suppliers[0].id,
                    product_id=first_product.id,
                    quantity=30,
                    unit_cost=Decimal("950.00"),
                    status="PENDING",
                )
            )

    if db.scalar(select(Customer.id).limit(1)) is None:
        db.add(
            Customer(
                loyalty_code="LOY-1001",
                full_name="Walk-In Loyalty Program",
                phone="+250 788 300 001",
                email=None,
                points=200,
                tier="SILVER",
                home_branch_id=branches[0].id,
            )
        )

    default_users = [
        (
            "admin",
            "System Administrator",
            os.getenv("FRESHMART_SEED_ADMIN_PW", "Admin@123"),
            "ADMIN",
            branches[0].id,
        ),
        (
            "cashier1",
            "Diane Uwase (Cashier)",
            os.getenv("FRESHMART_SEED_CASHIER_PW", "Cashier@123"),
            "CASHIER",
            branches[0].id,
        ),
        (
            "stock1",
            "Emmanuel Habimana (Stock Manager)",
            os.getenv("FRESHMART_SEED_STOCK_PW", "Stock@123"),
            "INVENTORY_MANAGER",
            branches[0].id,
        ),
    ]
    existing_usernames = {u for u in db.scalars(select(User.username)).all()}
    for username, full_name, raw_pw, role, branch_id in default_users:
        if username not in existing_usernames:
            db.add(
                User(
                    username=username,
                    full_name=full_name,
                    password_hash=hash_password(raw_pw),
                    role=role,
                    branch_id=branch_id,
                    permissions=encode_permissions(ROLE_DEFAULT_PERMISSIONS[role]),
                    is_active=True,
                )
            )

    db.commit()
