import os
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.database import Base, create_db_engine, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db_url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test_freshmart.db'}"
    test_engine = create_db_engine(test_db_url)
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)

    Base.metadata.drop_all(bind=test_engine)
    monkeypatch.setattr("app.main.engine", test_engine)
    monkeypatch.setattr("app.main.SessionLocal", TestingSessionLocal)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.mark.integration
def test_health_branches_and_auth_enforcement(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/inventory").status_code == 401

    branches = client.get("/api/branches")
    assert branches.status_code == 200
    assert {b["code"] for b in branches.json()} == {"KGL-DTN", "KGL-KMT", "KGL-KMR"}


@pytest.mark.integration
def test_admin_registers_staff_manages_catalog_prices_and_monitors_activity(client):
    admin_hdr = auth_headers(client, "admin", "Admin@123")
    branch_id = client.get("/api/branches").json()[0]["id"]

    cashier_res = client.post(
        "/api/admin/users",
        headers=admin_hdr,
        json={
            "username": "cashier_simba",
            "full_name": "Alice Mukiza",
            "password": "Pass@1234",
            "role": "CASHIER",
            "branch_id": branch_id,
        },
    )
    assert cashier_res.status_code == 201
    cashier_id = cashier_res.json()["id"]

    perm_res = client.patch(
        f"/api/admin/users/{cashier_id}",
        headers=admin_hdr,
        json={"permissions": ["pos:sell", "inventory:view", "reports:sales"]},
    )
    assert perm_res.status_code == 200
    assert "reports:sales" in perm_res.json()["permissions"]

    cat_res = client.post(
        "/api/categories",
        headers=admin_hdr,
        json={"name": "Cleaning", "description": "Detergents and soaps"},
    )
    assert cat_res.status_code == 201

    prod_res = client.post(
        "/api/products",
        headers=admin_hdr,
        json={
            "sku": "FM-2001",
            "name": "Liquid Dish Soap 500ml",
            "category": "Cleaning",
            "unit_price": 2200,
            "reorder_level": 10,
            "initial_stock": 40,
        },
    )
    assert prod_res.status_code == 201
    prod_id = prod_res.json()["id"]

    price_res = client.patch(
        f"/api/products/{prod_id}/price",
        headers=admin_hdr,
        json={"unit_price": 2500},
    )
    assert price_res.status_code == 200
    assert float(price_res.json()["unit_price"]) == 2500.0

    logs = client.get("/api/admin/activity", headers=admin_hdr).json()
    actions = {entry["action"] for entry in logs}
    assert {"LOGIN", "REGISTER_USER", "UPDATE_PERMISSIONS", "CREATE_CATEGORY", "ADD_PRODUCT", "UPDATE_PRICE"} <= actions


@pytest.mark.integration
def test_cashier_confidential_shopping_list_sale_deducts_stock(client):
    cashier_hdr = auth_headers(client, "cashier1", "Cashier@123")
    branch_id = client.get("/api/branches").json()[0]["id"]

    # Cashier cannot access admin user management
    forbidden = client.get("/api/admin/users", headers=cashier_hdr)
    assert forbidden.status_code == 403

    inv_before = client.get(f"/api/inventory?branch_id={branch_id}", headers=cashier_hdr).json()
    rice = next(i for i in inv_before if i["sku"] == "FM-1003")
    sugar = next(i for i in inv_before if i["sku"] == "FM-1004")

    sale_res = client.post(
        "/api/sales",
        headers=cashier_hdr,
        json={
            "branch_id": branch_id,
            "payment_method": "MOMO",
            "items": [
                {"product_id": rice["product_id"], "quantity": 2},
                {"product_id": sugar["product_id"], "quantity": 3},
            ],
        },
    )
    assert sale_res.status_code == 201
    sale = sale_res.json()
    assert sale["customer_id"] is None
    assert len(sale["items"]) == 2
    expected_total = float(rice["unit_price"]) * 2 + float(sugar["unit_price"]) * 3
    assert float(sale["total_amount"]) == expected_total

    inv_after = client.get(f"/api/inventory?branch_id={branch_id}", headers=cashier_hdr).json()
    rice_after = next(i for i in inv_after if i["sku"] == "FM-1003")
    sugar_after = next(i for i in inv_after if i["sku"] == "FM-1004")
    assert rice_after["quantity"] == rice["quantity"] - 2
    assert sugar_after["quantity"] == sugar["quantity"] - 3

    # Cashier can view today's report only, not admin/inventory-manager privileged endpoints
    today_res = client.get("/api/reports/today", headers=cashier_hdr)
    assert today_res.status_code == 200
    assert today_res.json()["total_transactions"] >= 1
    assert client.get("/api/reports/daily-sales", headers=cashier_hdr).status_code == 403
    assert client.get("/api/reports/inventory", headers=cashier_hdr).status_code == 403
    assert client.post("/api/inventory/losses", headers=cashier_hdr, json={}).status_code == 403


@pytest.mark.integration
def test_inventory_manager_receives_stock_records_spoilage_and_prepares_report(client):
    stock_hdr = auth_headers(client, "stock1", "Stock@123")
    branch_id = client.get("/api/branches").json()[0]["id"]
    supplier_id = client.get("/api/suppliers", headers=stock_hdr).json()[0]["id"]
    inv_before = client.get(f"/api/inventory?branch_id={branch_id}", headers=stock_hdr).json()
    milk = next(i for i in inv_before if i["sku"] == "FM-1001")

    # Record supplier delivery
    recv_res = client.post(
        "/api/inventory/receive",
        headers=stock_hdr,
        json={
            "branch_id": branch_id,
            "supplier_id": supplier_id,
            "product_id": milk["product_id"],
            "quantity": 25,
            "unit_cost": 950,
        },
    )
    assert recv_res.status_code == 201
    assert recv_res.json()["status"] == "RECEIVED"

    # Record damaged/expired stock
    loss_res = client.post(
        "/api/inventory/losses",
        headers=stock_hdr,
        json={
            "branch_id": branch_id,
            "product_id": milk["product_id"],
            "quantity": 5,
            "loss_type": "EXPIRED",
            "reason": "Batch expired on shelf inspection",
        },
    )
    assert loss_res.status_code == 201
    loss = loss_res.json()
    assert loss["loss_type"] == "EXPIRED"
    assert float(loss["total_loss_value"]) == float(milk["unit_price"]) * 5

    inv_after = client.get(f"/api/inventory?branch_id={branch_id}", headers=stock_hdr).json()
    milk_after = next(i for i in inv_after if i["sku"] == "FM-1001")
    assert milk_after["quantity"] == milk["quantity"] + 25 - 5

    report_res = client.get(f"/api/reports/inventory?branch_id={branch_id}", headers=stock_hdr)
    assert report_res.status_code == 200
    report = report_res.json()
    assert report["total_expired_units"] >= 5
    assert len(report["loss_evidence"]) >= 1
    assert report["loss_evidence"][0]["reason"] == "Batch expired on shelf inspection"
