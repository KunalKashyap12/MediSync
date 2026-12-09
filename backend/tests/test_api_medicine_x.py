"""Integration test verifying the full Medicine X scenario over REST API."""

from pathlib import Path
from typing import Generator

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.models import AuditLogORM
from app.data.repo import create_session_factory, get_db
from app.data.seed import seed_database
from app.main import create_app
from app.services.network_snapshot import invalidate_snapshot_cache


def test_medicine_x_end_to_end_api(tmp_path: Path) -> None:
    db_file = tmp_path / "integration_medx.db"
    test_settings = Settings(database_url=f"sqlite:///{db_file}")
    factory = create_session_factory(test_settings)
    with factory() as seed_db:
        seed_database(seed_db, settings=test_settings)

    invalidate_snapshot_cache()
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

    # 0. Login as Facility Manager for FAC-A (Rahul Verma)
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "rahul.verma@medisync.demo", "password": test_settings.demo_password},
    )
    assert login_resp.status_code == 200

    # 1. Dashboard summary reflects simulated data and Medicine X critical alert
    dash = client.get("/api/v1/dashboard/summary")
    assert dash.status_code == 200
    dash_json = dash.json()
    assert dash_json["simulated"] is True
    assert dash_json["at_risk_medicines_count"] >= 1

    # 2. Stockout alerts include FAC-A + MED-X at ~4 days cover (CRITICAL)
    stockouts = client.get(
        "/api/v1/alerts/stockouts",
        params={"facility_id": "FAC-A", "medicine_id": "MED-X"},
    )
    assert stockouts.status_code == 200
    items = stockouts.json()["items"]
    assert len(items) == 1
    med_x_alert = items[0]
    assert med_x_alert["risk_level"] == "CRITICAL"
    assert med_x_alert["usable_stock"] == 5
    assert 3.0 <= med_x_alert["days_of_cover"] <= 5.5

    # 3. Forecast detail for FAC-A / MED-X includes prediction intervals
    fc_resp = client.get("/api/v1/forecast/FAC-A/MED-X")
    assert fc_resp.status_code == 200
    fc_json = fc_resp.json()
    assert len(fc_json["forecast"]) == test_settings.forecast_horizon_days
    assert fc_json["mape"] >= 0.0

    # 4. Transfers propose FAC-B -> FAC-A using expiring batch B-X-B1
    trf_resp = client.get("/api/v1/transfers")
    assert trf_resp.status_code == 200
    transfers = trf_resp.json()["items"]
    med_x_trf = next(
        t
        for t in transfers
        if t["medicine_id"] == "MED-X"
        and t["from_facility_id"] == "FAC-B"
        and t["to_facility_id"] == "FAC-A"
    )
    assert med_x_trf["batch_id"] == "B-X-B1"
    assert med_x_trf["status"] == "PENDING"
    assert med_x_trf["waste_avoided_units"] > 0

    # 5. Explanation endpoint returns grounded facts JSON + validated template text
    exp_resp = client.get(f"/api/v1/explain/{med_x_trf['id']}")
    assert exp_resp.status_code == 200
    exp_json = exp_resp.json()
    assert exp_json["validated"] is True
    assert exp_json["source"] == "template"
    assert exp_json["facts"]["metrics"]["qty"] == med_x_trf["qty"]

    # 6. Human approval updates simulated inventory and writes audit log
    approve_resp = client.post(
        f"/api/v1/transfers/{med_x_trf['id']}/approve",
        json={"decided_by": "Dr. Rao", "note": "Approved in demo"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["proposal"]["status"] == "APPROVED"

    inv_a = client.get(
        "/api/v1/inventory",
        params={"facility_id": "FAC-A", "medicine_id": "MED-X"},
    ).json()["items"][0]
    assert inv_a["usable_qty"] == 5 + med_x_trf["qty"]

    with factory() as check_db:
        audit_count = check_db.scalar(select(func.count(AuditLogORM.id))) or 0
        assert audit_count == 1

    # 7. Simulator injects outbreak spike and resets cleanly
    sim_resp = client.post(
        "/api/v1/simulate",
        json={
            "event_type": "DEMAND_SPIKE",
            "facility_id": "FAC-C",
            "medicine_id": "MED-X",
            "demand_multiplier": 1.4,
            "reset": False,
        },
    )
    assert sim_resp.status_code == 200
    assert sim_resp.json()["active_simulation"]["active"] is True

    reset_resp = client.post("/api/v1/simulate", json={"reset": True})
    assert reset_resp.status_code == 200
    assert reset_resp.json()["active_simulation"]["active"] is False
