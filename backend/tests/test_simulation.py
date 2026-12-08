from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


def _login_admin(client: TestClient) -> None:
    pw = get_settings().demo_password
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "priya.sharma@medisync.demo", "password": pw},
    )
    assert res.status_code == 200


def _cover(summary_json: dict, facility_id: str, medicine_id: str) -> float:
    for cell in summary_json["heatmap"]:
        if cell["facility_id"] == facility_id and cell["medicine_id"] == medicine_id:
            return float(cell["days_of_cover"])
    raise AssertionError(f"Missing cell {facility_id}/{medicine_id}")


def test_simulation_monotonicity_baseline_diff_and_names() -> None:
    with TestClient(app) as client:
        _login_admin(client)

        # Reset first to guarantee clean baseline
        base_res = client.post("/api/v1/simulate", json={"reset": True})
        assert base_res.status_code == 200
        base = base_res.json()
        base_cover_x = _cover(base, "FAC-A", "MED-X")

        # 1. Multiplier 1.0 gives zero change
        zero_res = client.post(
            "/api/v1/simulate",
            json={
                "event_type": "DEMAND_SPIKE",
                "facility_id": "FAC-A",
                "medicine_id": "MED-X",
                "demand_multiplier": 1.0,
                "extra_lead_time_days": 0,
                "reset": False,
            },
        )
        assert zero_res.status_code == 200
        zero = zero_res.json()
        comp0 = zero["simulation_comparison"]
        assert comp0["before_at_risk"] == comp0["after_at_risk"]
        assert comp0["before_critical"] == comp0["after_critical"]
        assert comp0["before_order_qty"] == comp0["after_order_qty"]
        assert comp0["new_critical_items"] == []
        assert _cover(zero, "FAC-A", "MED-X") == base_cover_x

        # 2. Amoxicillin (MED-X) at Facility A gives different results at 40% vs 100%,
        #    and summary shows medicine/facility names instead of raw IDs.
        res40 = client.post(
            "/api/v1/simulate",
            json={
                "event_type": "DEMAND_SPIKE",
                "facility_id": "FAC-A",
                "medicine_id": "MED-X",
                "demand_multiplier": 1.4,
                "extra_lead_time_days": 0,
                "reset": False,
            },
        ).json()
        res100 = client.post(
            "/api/v1/simulate",
            json={
                "event_type": "DEMAND_SPIKE",
                "facility_id": "FAC-A",
                "medicine_id": "MED-X",
                "demand_multiplier": 2.0,
                "extra_lead_time_days": 0,
                "reset": False,
            },
        ).json()

        cover40 = _cover(res40, "FAC-A", "MED-X")
        cover100 = _cover(res100, "FAC-A", "MED-X")
        assert cover100 < cover40 < base_cover_x
        comp40 = res40["simulation_comparison"]
        comp100 = res100["simulation_comparison"]
        assert comp40["after_order_qty"] != comp100["after_order_qty"]
        assert "Amoxicillin 500mg" in res40["active_simulation"]["summary"]
        assert "Metro General Hospital" in res40["active_simulation"]["summary"]
        assert "MED-X" not in res40["active_simulation"]["summary"]
        assert "FAC-A" not in res40["active_simulation"]["summary"]

        # 3. Switching to another scenario (e.g., BCG Vaccine +40% after an earlier surge)
        #    replaces the previous scenario and compares against untouched baseline.
        client.post(
            "/api/v1/simulate",
            json={
                "event_type": "DEMAND_SPIKE",
                "facility_id": None,
                "medicine_id": "MED-X",
                "demand_multiplier": 1.4,
                "extra_lead_time_days": 0,
                "reset": False,
            },
        )
        bcg = client.post(
            "/api/v1/simulate",
            json={
                "event_type": "DEMAND_SPIKE",
                "facility_id": None,
                "medicine_id": "MED-49",
                "demand_multiplier": 1.4,
                "extra_lead_time_days": 0,
                "reset": False,
            },
        ).json()
        bcg_comp = bcg["simulation_comparison"]
        assert bcg_comp["before_at_risk"] == base["at_risk_medicines_count"]
        assert bcg_comp["after_at_risk"] >= bcg_comp["before_at_risk"]
        assert "BCG Vaccine" in bcg["active_simulation"]["summary"]
        assert "MED-49" not in bcg["active_simulation"]["summary"]

        # 4. Reset restores exact baseline
        reset_res = client.post("/api/v1/simulate", json={"reset": True}).json()
        assert reset_res["active_simulation"]["active"] is False
        assert reset_res["simulation_comparison"] is None
        assert reset_res["at_risk_medicines_count"] == base["at_risk_medicines_count"]
        assert _cover(reset_res, "FAC-A", "MED-X") == base_cover_x
