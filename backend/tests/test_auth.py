"""Tests for demo authentication, HttpOnly/SameSite cookie flags, throttling, and RBAC."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Generator

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.repo import create_session_factory, get_db
from app.data.seed import seed_database
from app.main import create_app
from app.services.auth import check_login_throttle, reset_login_throttle
from app.services.network_snapshot import invalidate_snapshot_cache


def test_production_requires_explicit_jwt_secret_and_secure_cookie() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET must be explicitly configured"):
        Settings(app_env="production")

    with pytest.raises(ValidationError, match="AUTH_COOKIE_SECURE must be true"):
        Settings(
            app_env="production",
            jwt_secret="a-production-secret-that-is-long-enough",
            auth_cookie_secure=False,
            demo_manager_password="manager-private-secret",
            demo_admin_password="admin-private-secret",
        )

    settings = Settings(
        app_env="production",
        jwt_secret="a-production-secret-that-is-long-enough",
        auth_cookie_secure=True,
        demo_manager_password="manager-private-secret",
        demo_admin_password="admin-private-secret",
    )
    assert settings.app_env == "production"

    with pytest.raises(ValidationError, match="must differ from DEMO_PASSWORD"):
        Settings(
            app_env="production",
            jwt_secret="a-production-secret-that-is-long-enough",
            auth_cookie_secure=True,
            demo_password="public-demo-secret",
            demo_manager_password="public-demo-secret",
            demo_admin_password="admin-private-secret",
        )


def test_login_throttle_reserves_concurrent_attempts_atomically() -> None:
    settings = Settings(login_rate_limit_attempts=5)
    reset_login_throttle()

    def attempt() -> bool:
        try:
            check_login_throttle("concurrent-test", settings)
        except HTTPException as exc:
            assert exc.status_code == 429
            return False
        return True

    try:
        with ThreadPoolExecutor(max_workers=20) as executor:
            accepted = list(executor.map(lambda _: attempt(), range(20)))
        assert sum(accepted) == settings.login_rate_limit_attempts
    finally:
        reset_login_throttle()


def _make_auth_client(tmp_path: Path) -> tuple[TestClient, Settings]:
    db_file = tmp_path / "test_auth.db"
    test_settings = Settings(
        database_url=f"sqlite:///{db_file}",
        demo_manager_password="manager-private-test-secret",
        demo_admin_password="admin-private-test-secret",
    )
    factory = create_session_factory(test_settings)
    with factory() as seed_db:
        seed_database(seed_db, settings=test_settings)

    invalidate_snapshot_cache()
    reset_login_throttle()
    app = create_app()

    def override_settings() -> Settings:
        return test_settings

    def override_db() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = override_settings
    app.dependency_overrides[get_db] = override_db
    return TestClient(app), test_settings


def test_login_cookie_flags_logout_and_throttling(tmp_path: Path) -> None:
    client, settings = _make_auth_client(tmp_path)

    # Unauthenticated request rejected
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # 5 failed logins trigger 429 throttling
    for _ in range(settings.login_rate_limit_attempts):
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": "priya.sharma@medisync.demo", "password": "wrong"},
        )
        assert bad.status_code == 401

    throttled = client.post(
        "/api/v1/auth/login",
        json={"email": "priya.sharma@medisync.demo", "password": "wrong"},
    )
    assert throttled.status_code == 429

    # Reset throttle and verify valid login + HttpOnly SameSite=Lax cookie
    reset_login_throttle()
    ok = client.post(
        "/api/v1/auth/login",
        json={
            "email": "priya.sharma@medisync.demo",
            "password": settings.demo_admin_password,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["role"] == "NETWORK_ADMIN"

    set_cookie = ok.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert settings.auth_cookie_name in set_cookie

    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "priya.sharma@medisync.demo"

    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_role_enforcement_on_transfer_approve_and_audit_logs(tmp_path: Path) -> None:
    client, settings = _make_auth_client(tmp_path)

    # Login as public Pharmacist (Anita Singh): read-only, cannot approve or read audit logs.
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "anita.singh@medisync.demo", "password": settings.demo_password},
        ).status_code
        == 200
    )
    transfers = client.get("/api/v1/transfers").json()["items"]
    med_x_trf = next(
        t for t in transfers if t["medicine_id"] == "MED-X" and t["to_facility_id"] == "FAC-A"
    )
    other_trf = next(
        (
            t
            for t in transfers
            if t["from_facility_id"] != "FAC-A" and t["to_facility_id"] != "FAC-A"
        ),
        None,
    )

    assert client.post(f"/api/v1/transfers/{med_x_trf['id']}/approve").status_code == 403
    assert client.get("/api/v1/audit-logs").status_code == 403

    # Facility Manager (FAC-A): blocked on unrelated facility, allowed on FAC-A
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "rahul.verma@medisync.demo",
                "password": settings.demo_manager_password,
            },
        ).status_code
        == 200
    )
    if other_trf is not None:
        assert client.post(f"/api/v1/transfers/{other_trf['id']}/approve").status_code == 403

    ok_approve = client.post(f"/api/v1/transfers/{med_x_trf['id']}/approve")
    assert ok_approve.status_code == 200
    assert "FACILITY_MANAGER" in ok_approve.json()["proposal"]["decided_by"]

    # Admin can view audit logs containing actor and role
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "priya.sharma@medisync.demo",
                "password": settings.demo_admin_password,
            },
        ).status_code
        == 200
    )
    logs = client.get("/api/v1/audit-logs")
    assert logs.status_code == 200
    assert logs.json()[0]["actor"] == "Rahul Verma"
    assert logs.json()[0]["actor_role"] == "FACILITY_MANAGER"


def test_demo_account_listing_exposes_only_public_pharmacist_credentials(
    tmp_path: Path,
) -> None:
    client, settings = _make_auth_client(tmp_path)

    response = client.get("/api/v1/auth/demo-accounts")
    assert response.status_code == 200
    accounts = response.json()
    assert len(accounts) == 1
    assert accounts[0]["role"] == "PHARMACIST"
    assert accounts[0]["email"] == "anita.singh@medisync.demo"
    assert accounts[0]["password"] == settings.demo_password

    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "priya.sharma@medisync.demo",
                "password": settings.demo_password,
            },
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "email": "rahul.verma@medisync.demo",
                "password": settings.demo_password,
            },
        ).status_code
        == 401
    )


def test_public_pharmacist_cannot_change_shared_simulation_state(
    tmp_path: Path,
) -> None:
    client, settings = _make_auth_client(tmp_path)
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "anita.singh@medisync.demo",
            "password": settings.demo_password,
        },
    )
    assert login.status_code == 200
    response = client.post("/api/v1/simulate", json={"reset": True})
    assert response.status_code == 403


def test_startup_seed_rotates_existing_private_demo_passwords(tmp_path: Path) -> None:
    client, settings = _make_auth_client(tmp_path)
    factory = create_session_factory(settings)
    rotated_settings = Settings(
        database_url=settings.database_url,
        demo_password=settings.demo_password,
        demo_manager_password="rotated-manager-private-test-secret",
        demo_admin_password="rotated-admin-private-test-secret",
    )
    with factory() as db:
        seed_database(db, settings=rotated_settings)

    reset_login_throttle()
    old_admin_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "priya.sharma@medisync.demo",
            "password": settings.demo_admin_password,
        },
    )
    assert old_admin_login.status_code == 401

    new_admin_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "priya.sharma@medisync.demo",
            "password": rotated_settings.demo_admin_password,
        },
    )
    assert new_admin_login.status_code == 200


def test_validation_errors_do_not_echo_submitted_password(tmp_path: Path) -> None:
    client, _settings = _make_auth_client(tmp_path)
    submitted_password = "sensitive-password-" * 8

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "priya.sharma@medisync.demo",
            "password": submitted_password,
        },
    )

    assert response.status_code == 422
    assert submitted_password not in response.text
