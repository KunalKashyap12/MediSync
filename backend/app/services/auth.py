"""Demo authentication: bcrypt password hashing, JWT HttpOnly cookies, RBAC, and throttling."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Callable

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.models import UserORM
from app.data.repo import get_db
from app.schemas import UserOut, UserRole

# In-memory sliding-window failed login tracker keyed by client IP
_FAILED_LOGINS: dict[str, list[float]] = {}
_FAILED_LOGINS_LOCK = Lock()


def reset_login_throttle() -> None:
    """Clear login throttle state (used in tests)."""
    with _FAILED_LOGINS_LOCK:
        _FAILED_LOGINS.clear()


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=10))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except ValueError:
        return False


def check_login_throttle(client_ip: str, settings: Settings) -> None:
    """Reserve an attempt atomically, raising 429 after the configured limit."""
    now = time.monotonic()
    cutoff = now - settings.login_rate_limit_window_seconds
    with _FAILED_LOGINS_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(client_ip, []) if t >= cutoff]
        if len(attempts) >= settings.login_rate_limit_attempts:
            _FAILED_LOGINS[client_ip] = attempts
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please wait one minute and try again.",
            )
        attempts.append(now)
        _FAILED_LOGINS[client_ip] = attempts


def clear_failed_logins(client_ip: str) -> None:
    """Reset failed login counter for client_ip after successful authentication."""
    with _FAILED_LOGINS_LOCK:
        _FAILED_LOGINS.pop(client_ip, None)


def create_access_token(user: UserORM, settings: Settings) -> str:
    """Sign a short-lived HS256 JWT token for the authenticated user."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user.id,
        "email": user.email,
        "role": user.role,
        "facility_id": user.facility_id,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return str(jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm))


def authenticate_user(db: Session, email: str, password: str) -> UserORM | None:
    """Look up active user by email and verify password."""
    stmt = select(UserORM).where(UserORM.email == email.strip().lower())
    user = db.scalar(stmt)
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserOut:
    """Extract and verify JWT session cookie and return current UserOut."""
    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        claims = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = str(claims.get("sub", ""))
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        ) from exc

    user = db.get(UserORM, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account unavailable.",
        )
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=UserRole(user.role),
        facility_id=user.facility_id,
    )


def require_role(*allowed_roles: UserRole) -> Callable[..., UserOut]:
    """Dependency enforcing that the authenticated user holds one of allowed_roles."""

    def _checker(current_user: UserOut = Depends(get_current_user)) -> UserOut:
        if allowed_roles and current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {current_user.role.value} does not have permission for this action.",
            )
        return current_user

    return _checker
