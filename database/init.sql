-- FreshMart Supermarket Management System - PostgreSQL Schema & Seed Data
-- Kigali 3-Branch Supermarket (RBAC, POS, Inventory, Spoilage Evidence, Reporting)

CREATE TABLE IF NOT EXISTS branches (
    id SERIAL PRIMARY KEY,
    code VARCHAR(16) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    location VARCHAR(120) NOT NULL,
    phone VARCHAR(32) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) UNIQUE NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('ADMIN', 'CASHIER', 'INVENTORY_MANAGER')),
    branch_id INTEGER REFERENCES branches(id) ON DELETE SET NULL,
    permissions TEXT NOT NULL DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(80) UNIQUE NOT NULL,
    description VARCHAR(255) NOT NULL DEFAULT '',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    category VARCHAR(64) NOT NULL,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    reorder_level INTEGER NOT NULL DEFAULT 15 CHECK (reorder_level >= 0),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS branch_inventory (
    id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE (branch_id, product_id)
);

CREATE TABLE IF NOT EXISTS suppliers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    contact_person VARCHAR(120) NOT NULL,
    phone VARCHAR(32) NOT NULL,
    email VARCHAR(120) NOT NULL,
    category VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS supplier_orders (
    id SERIAL PRIMARY KEY,
    order_number VARCHAR(32) UNIQUE NOT NULL,
    branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_cost NUMERIC(12, 2) NOT NULL CHECK (unit_cost >= 0),
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'RECEIVED', 'CANCELLED')),
    received_by VARCHAR(100),
    ordered_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    received_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS stock_losses (
    id SERIAL PRIMARY KEY,
    reference_number VARCHAR(32) UNIQUE NOT NULL,
    branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    loss_type VARCHAR(24) NOT NULL CHECK (loss_type IN ('DAMAGED', 'EXPIRED')),
    reason VARCHAR(255) NOT NULL,
    unit_value NUMERIC(12, 2) NOT NULL CHECK (unit_value >= 0),
    total_loss_value NUMERIC(12, 2) NOT NULL CHECK (total_loss_value >= 0),
    recorded_by VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    loyalty_code VARCHAR(32) UNIQUE NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(32) UNIQUE NOT NULL,
    email VARCHAR(120),
    points INTEGER NOT NULL DEFAULT 0 CHECK (points >= 0),
    tier VARCHAR(24) NOT NULL DEFAULT 'BRONZE',
    home_branch_id INTEGER REFERENCES branches(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sales (
    id SERIAL PRIMARY KEY,
    receipt_number VARCHAR(32) UNIQUE NOT NULL,
    branch_id INTEGER NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    cashier_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    cashier_name VARCHAR(100) NOT NULL,
    payment_method VARCHAR(32) NOT NULL DEFAULT 'CASH',
    subtotal NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0),
    loyalty_discount NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (loyalty_discount >= 0),
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    points_earned INTEGER NOT NULL DEFAULT 0,
    points_redeemed INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sale_items (
    id SERIAL PRIMARY KEY,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(12, 2) NOT NULL CHECK (line_total >= 0)
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username VARCHAR(64) NOT NULL,
    role VARCHAR(32) NOT NULL,
    action VARCHAR(64) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    details VARCHAR(300) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Seed 3 Kigali branches
INSERT INTO branches (code, name, location, phone) VALUES
    ('KGL-DTN', 'FreshMart Downtown', 'KN 4 Ave, Nyarugenge, Kigali', '+250 788 100 101'),
    ('KGL-KMT', 'FreshMart Kigali Heights', 'KG 7 Ave, Kimihurura, Kigali', '+250 788 100 102'),
    ('KGL-KMR', 'FreshMart Kimironko', 'KG 11 Ave, Gasabo, Kigali', '+250 788 100 103')
ON CONFLICT (code) DO NOTHING;

-- Seed categories
INSERT INTO categories (name, description) VALUES
    ('Food', 'Staple groceries, grains, sugar, and cooking essentials'),
    ('Drinks', 'Milk, coffee, juices, and bottled beverages'),
    ('Household Products', 'Cleaning supplies, soap, and home care items'),
    ('Produce', 'Fresh fruits and vegetables'),
    ('Bakery', 'Freshly baked bread and pastries')
ON CONFLICT (name) DO NOTHING;
