import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User

ROLE_DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    "ADMIN": [
        "users:manage",
        "catalog:manage",
        "prices:manage",
        "pos:sell",
        "inventory:view",
        "inventory:receive",
        "inventory:loss",
        "reports:sales",
        "reports:inventory",
        "activity:view",
    ],
    "CASHIER": [
        "pos:sell",
    ],
    "INVENTORY_MANAGER": [
        "inventory:view",
        "inventory:receive",
        "inventory:loss",
        "reports:inventory",
    ],
}

ALL_PERMISSIONS: list[str] = sorted({perm for perms in ROLE_DEFAULT_PERMISSIONS.values() for perm in perms})

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(raw_password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw_password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(raw_password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    candidate = hashlib.pbkdf2_hmac("sha256", raw_password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(candidate, expected)


def parse_permissions(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def encode_permissions(perms: list[str]) -> str:
    cleaned = sorted({p.strip() for p in perms if p.strip()})
    return ",".join(cleaned)


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: User) -> str:
    settings = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.token_ttl_minutes)
    payload = {
        "sub": user.username,
        "uid": user.id,
        "role": user.role,
        "exp": int(exp.timestamp()),
    }
    payload_b64 = _b64_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(settings.secret_key.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64_encode(sig)}"


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    if "." not in token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")
    payload_b64, sig_b64 = token.split(".", 1)
    expected_sig = hmac.new(settings.secret_key.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    try:
        actual_sig = _b64_decode(sig_b64)
        if not hmac.compare_digest(actual_sig, expected_sig):
            raise ValueError("Signature mismatch")
        payload = json.loads(_b64_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token") from exc

    if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired, please log in again")
    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    payload = decode_access_token(credentials.credentials)
    user = db.scalar(select(User).where(User.id == payload.get("uid")))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found")
    return user


def require_permission(permission: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role == "ADMIN":
            return user
        if permission not in parse_permissions(user.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' is required for this operation",
            )
        return user

    return dependency


def require_any_permission(*permissions: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role == "ADMIN":
            return user
        user_perms = set(parse_permissions(user.permissions))
        if not any(p in user_perms for p in permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"One of permissions {list(permissions)} is required",
            )
        return user

    return dependency
