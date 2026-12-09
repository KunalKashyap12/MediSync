"""Authentication endpoints (/api/v1/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.models import UserORM
from app.data.repo import get_db
from app.data.seed import DEMO_USERS
from app.schemas import DemoAccountOut, LoginRequest, UserOut, UserRole
from app.services.auth import (
    authenticate_user,
    check_login_throttle,
    clear_failed_logins,
    create_access_token,
    get_current_user,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/login", response_model=UserOut)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserOut:
    """Authenticate demo user and issue an HttpOnly SameSite=Lax JWT cookie."""
    client_ip = request.client.host if request.client else "unknown"
    check_login_throttle(client_ip, settings)

    user = authenticate_user(db, body.email, body.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    clear_failed_logins(client_ip)
    token = create_access_token(user, settings)
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
        max_age=settings.jwt_expire_minutes * 60,
        path="/",
    )
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=UserRole(user.role),
        facility_id=user.facility_id,
    )


@auth_router.post("/logout")
def logout(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Clear the session cookie."""
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
        path="/",
    )
    return {"message": "Logged out"}


@auth_router.get("/me", response_model=UserOut)
def me(current_user: UserOut = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user."""
    return current_user


@auth_router.get("/demo-accounts", response_model=list[DemoAccountOut])
def list_demo_accounts(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[DemoAccountOut]:
    """Return seeded demo accounts for one-click fill on the Login page."""
    if not settings.demo_password:
        return []
    passwords_by_role = {
        UserRole.PHARMACIST.value: settings.demo_password,
        UserRole.FACILITY_MANAGER.value: settings.demo_manager_password
        or settings.demo_password,
        UserRole.NETWORK_ADMIN.value: settings.demo_admin_password or settings.demo_password,
    }
    users = list(
        db.scalars(
            select(UserORM)
            .where(
                UserORM.is_active,
                UserORM.id.in_([str(user["id"]) for user in DEMO_USERS]),
            )
            .order_by(UserORM.id)
        )
    )
    accounts = []
    for user in users:
        password = passwords_by_role.get(user.role)
        if not password:
            continue
        accounts.append(
            DemoAccountOut(
                name=user.name,
                email=user.email,
                role=UserRole(user.role),
                facility_id=user.facility_id,
                password=password,
            )
        )
    return accounts
