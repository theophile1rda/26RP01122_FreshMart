from decimal import Decimal
import pytest
from fastapi import HTTPException

from app.auth import create_access_token, decode_access_token, hash_password, verify_password
from app.models import User
from app.services import calculate_loyalty_tier, compute_sale_totals


@pytest.mark.unit
def test_password_hashing_and_verification():
    hashed = hash_password("Secret#2026")
    assert "$" in hashed
    assert hashed != "Secret#2026"
    assert verify_password("Secret#2026", hashed) is True
    assert verify_password("WrongPass", hashed) is False


@pytest.mark.unit
def test_access_token_roundtrip():
    user = User(
        id=42,
        username="cashier_test",
        full_name="Test Cashier",
        password_hash=hash_password("TestToken#1"),
        role="CASHIER",
        permissions="pos:sell",
        is_active=True,
    )
    token = create_access_token(user)
    payload = decode_access_token(token)
    assert payload["uid"] == 42
    assert payload["sub"] == "cashier_test"
    assert payload["role"] == "CASHIER"


@pytest.mark.unit
def test_calculate_loyalty_tier_boundaries():
    assert calculate_loyalty_tier(0) == "BRONZE"
    assert calculate_loyalty_tier(199) == "BRONZE"
    assert calculate_loyalty_tier(200) == "SILVER"
    assert calculate_loyalty_tier(499) == "SILVER"
    assert calculate_loyalty_tier(500) == "GOLD"


@pytest.mark.unit
def test_compute_sale_totals_without_redemption():
    subtotal, discount, total, earned, redeemed = compute_sale_totals(
        line_amounts=[Decimal("4500.00"), Decimal("2400.00")],
        redeem_points=0,
        available_points=100,
        earn_rate_rwf=1000,
        point_value_rwf=50,
    )
    assert subtotal == Decimal("6900.00")
    assert discount == Decimal("0.00")
    assert total == Decimal("6900.00")
    assert earned == 6
    assert redeemed == 0


@pytest.mark.unit
def test_compute_sale_totals_rejects_excess_points():
    with pytest.raises(HTTPException) as exc:
        compute_sale_totals(
            line_amounts=[Decimal("5000.00")],
            redeem_points=200,
            available_points=50,
            earn_rate_rwf=1000,
            point_value_rwf=50,
        )
    assert exc.value.status_code == 400
