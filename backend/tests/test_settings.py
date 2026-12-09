"""Tests for SettingsService overrides, RBAC on threshold edits, and reset-to-defaults."""

from pathlib import Path
from typing import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.repo import create_session_factory, get_db
from app.data.seed import seed_database
from app.main import create_app
from app.services.auth import reset_login_throttle
from app.services.network_snapshot import invalidate_snapshot_cache


def test_settings_overrides_rbac_and_reset(tmp_path: Path) -> None:
    db_file = tmp_path / "test_settings.db"
    test_settings = Settings(database_url=f"sqlite:///{db_file}")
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
    client = TestClient(app)

    # Non-admin can read settings but cannot edit thresholds or reseed
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "rahul.verma@medisync.demo", "password": test_settings.demo_password},
        ).status_code
        == 200
    )
    read_resp = client.get("/api/v1/settings")
    assert read_resp.status_code == 200
    assert read_resp.json()["thresholds"]["safety_stock_days"] == test_settings.safety_stock_days

    payload = read_resp.json()["thresholds"]
    payload["safety_stock_days"] = 12
    assert client.put("/api/v1/settings/thresholds", json=payload).status_code == 403
    assert client.post("/api/v1/data/reseed").status_code == 403

    # Network admin updates thresholds -> persisted and triggers recompute
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "priya.sharma@medisync.demo", "password": test_settings.demo_password},
        ).status_code
        == 200
    )
    upd = client.put("/api/v1/settings/thresholds", json=payload)
    assert upd.status_code == 200
    assert upd.json()["thresholds"]["safety_stock_days"] == 12
    assert upd.json()["last_recompute_at"] is not None

    # Reset restores config defaults
    rst = client.post("/api/v1/settings/thresholds/reset")
    assert rst.status_code == 200
    assert rst.json()["thresholds"]["safety_stock_days"] == test_settings.safety_stock_days
