"""Tests for nearby donor candidate evaluation, sorting, exclusion reasons, and RBAC."""

from datetime import timedelta
from pathlib import Path
from typing import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.utils import estimate_travel_minutes
from app.data.models import FacilityORM, InventoryBatchORM, MedicineORM
from app.data.repo import create_session_factory, get_db
from app.data.seed import seed_database
from app.main import create_app
from app.schemas import DonorExclusionReason
from app.services.expiry import evaluate_fefo_batches
from app.services.forecast import predict_stockout
from app.services.network_snapshot import invalidate_snapshot_cache
from app.services.redistribution import evaluate_nearby_sources


def test_nearby_sources_ordering_and_exclusion_reasons() -> None:
    settings = Settings(max_transfer_distance_km=50.0, road_factor=1.3, avg_speed_kmh=30.0)
    ref = settings.reference_date

    med_cc = MedicineORM(
        id="MED-CC",
        name="Insulin Glargine 100U/mL",
        generic_name="Insulin Glargine",
        category="Diabetes",
        form="pen",
        strength="100U/mL",
        unit="pens",
        pack_size=5,
        unit_cost=18.0,
        shelf_life_days=365,
        lead_time_days=7,
        cold_chain=True,
        criticality="essential",
        is_critical=True,
    )

    fac_recv = FacilityORM(
        id="FAC-RECV",
        name="Receiver Hospital",
        facility_type="Hospital",
        lat=12.9716,
        lon=77.5946,
        storage_capacity=2000,
        cold_chain_capable=True,
    )
    fac_near_elig = FacilityORM(
        id="FAC-ELIG-1",
        name="Near Eligible Hub",
        facility_type="Clinic",
        lat=13.0000,
        lon=77.6000,
        storage_capacity=2000,
        cold_chain_capable=True,
    )
    fac_farther_elig = FacilityORM(
        id="FAC-ELIG-2",
        name="Farther Eligible Hub",
        facility_type="Clinic",
        lat=13.0800,
        lon=77.6400,
        storage_capacity=2000,
        cold_chain_capable=True,
    )
    fac_no_surplus = FacilityORM(
        id="FAC-LOW",
        name="Low Stock Clinic",
        facility_type="Clinic",
        lat=12.9800,
        lon=77.5950,
        storage_capacity=1000,
        cold_chain_capable=True,
    )
    fac_no_cc = FacilityORM(
        id="FAC-NO-CC",
        name="Dry Rural PHC",
        facility_type="PHC",
        lat=12.9850,
        lon=77.6000,
        storage_capacity=1000,
        cold_chain_capable=False,
    )
    fac_exp_infeasible = FacilityORM(
        id="FAC-EXP",
        name="Short Expiry Donor",
        facility_type="Clinic",
        lat=12.9900,
        lon=77.6100,
        storage_capacity=1000,
        cold_chain_capable=True,
    )
    fac_too_far = FacilityORM(
        id="FAC-FAR",
        name="Remote City Hub",
        facility_type="Hospital",
        lat=19.0760,
        lon=72.8777,
        storage_capacity=5000,
        cold_chain_capable=True,
    )

    facilities = {
        f.id: f
        for f in [
            fac_recv,
            fac_near_elig,
            fac_farther_elig,
            fac_no_surplus,
            fac_no_cc,
            fac_exp_infeasible,
            fac_too_far,
        ]
    }

    batches_by_fac = {
        # Receiver holds 14u expiring in 5d at 1.5/d demand,
        # so 7d expiry yields floor(7*1.5)-14 = -4 -> 0 (EXPIRY_INFEASIBLE).
        "FAC-RECV": [
            InventoryBatchORM(
                batch_id="B-RECV",
                facility_id="FAC-RECV",
                medicine_id="MED-CC",
                qty=14,
                expiry_date=ref + timedelta(days=5),
                unit_cost=18.0,
            ),
        ],
        "FAC-ELIG-1": [
            InventoryBatchORM(
                batch_id="B-E1",
                facility_id="FAC-ELIG-1",
                medicine_id="MED-CC",
                qty=120,
                expiry_date=ref + timedelta(days=90),
                unit_cost=18.0,
            )
        ],
        "FAC-ELIG-2": [
            InventoryBatchORM(
                batch_id="B-E2",
                facility_id="FAC-ELIG-2",
                medicine_id="MED-CC",
                qty=140,
                expiry_date=ref + timedelta(days=110),
                unit_cost=18.0,
            )
        ],
        "FAC-LOW": [
            InventoryBatchORM(
                batch_id="B-LOW",
                facility_id="FAC-LOW",
                medicine_id="MED-CC",
                qty=8,
                expiry_date=ref + timedelta(days=90),
                unit_cost=18.0,
            )
        ],
        "FAC-NO-CC": [
            InventoryBatchORM(
                batch_id="B-CC",
                facility_id="FAC-NO-CC",
                medicine_id="MED-CC",
                qty=100,
                expiry_date=ref + timedelta(days=90),
                unit_cost=18.0,
            )
        ],
        "FAC-EXP": [
            InventoryBatchORM(
                batch_id="B-EXP",
                facility_id="FAC-EXP",
                medicine_id="MED-CC",
                qty=100,
                expiry_date=ref + timedelta(days=7),
                unit_cost=18.0,
            )
        ],
        "FAC-FAR": [
            InventoryBatchORM(
                batch_id="B-FAR",
                facility_id="FAC-FAR",
                medicine_id="MED-CC",
                qty=200,
                expiry_date=ref + timedelta(days=120),
                unit_cost=18.0,
            )
        ],
    }

    forecasts = {
        "FAC-RECV": predict_stockout(
            facility_id="FAC-RECV",
            medicine_id="MED-CC",
            history_values=[1.5] * 45,
            usable_stock=14,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-ELIG-1": predict_stockout(
            facility_id="FAC-ELIG-1",
            medicine_id="MED-CC",
            history_values=[1.0] * 45,
            usable_stock=120,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-ELIG-2": predict_stockout(
            facility_id="FAC-ELIG-2",
            medicine_id="MED-CC",
            history_values=[1.0] * 45,
            usable_stock=140,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-LOW": predict_stockout(
            facility_id="FAC-LOW",
            medicine_id="MED-CC",
            history_values=[2.0] * 45,
            usable_stock=8,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-NO-CC": predict_stockout(
            facility_id="FAC-NO-CC",
            medicine_id="MED-CC",
            history_values=[1.0] * 45,
            usable_stock=100,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-EXP": predict_stockout(
            facility_id="FAC-EXP",
            medicine_id="MED-CC",
            history_values=[1.0] * 45,
            usable_stock=100,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
        "FAC-FAR": predict_stockout(
            facility_id="FAC-FAR",
            medicine_id="MED-CC",
            history_values=[1.0] * 45,
            usable_stock=200,
            expired_qty=0,
            lead_time_days=7,
            settings=settings,
        ),
    }

    evals = {}
    for f_id, b_list in batches_by_fac.items():
        for ev in evaluate_fefo_batches(
            batches=b_list,
            avg_daily_demand=forecasts[f_id].avg_daily_demand,
            reference_date=ref,
        ):
            evals[ev.batch_id] = ev

    candidates = evaluate_nearby_sources(
        receiver_facility=fac_recv,
        medicine=med_cc,
        facilities=facilities,
        batches_by_fac=batches_by_fac,
        forecasts_by_fac=forecasts,
        expiry_evals=evals,
        current_proposals=[],
        settings=settings,
    )

    # Eligible first sorted by ascending distance, then ineligible sorted by distance
    eligible_list = [c for c in candidates if c.eligible]
    ineligible_list = [c for c in candidates if not c.eligible]
    assert [c.facility_id for c in eligible_list] == ["FAC-ELIG-1", "FAC-ELIG-2"]
    assert candidates[:2] == eligible_list
    assert all(
        eligible_list[i].distance_km <= eligible_list[i + 1].distance_km
        for i in range(len(eligible_list) - 1)
    )
    assert all(
        ineligible_list[i].distance_km <= ineligible_list[i + 1].distance_km
        for i in range(len(ineligible_list) - 1)
    )

    by_id = {c.facility_id: c for c in candidates}
    assert by_id["FAC-LOW"].exclusion_reason == DonorExclusionReason.NO_SURPLUS
    assert by_id["FAC-NO-CC"].exclusion_reason == DonorExclusionReason.COLD_CHAIN_UNSUPPORTED
    assert by_id["FAC-NO-CC"].cold_chain_ok is False
    assert by_id["FAC-EXP"].exclusion_reason == DonorExclusionReason.EXPIRY_INFEASIBLE
    assert by_id["FAC-FAR"].exclusion_reason == DonorExclusionReason.BEYOND_MAX_DISTANCE
    assert by_id["FAC-ELIG-1"].est_travel_min == estimate_travel_minutes(
        by_id["FAC-ELIG-1"].distance_km, settings
    )


def test_seeded_nearby_api_and_propose_rbac(tmp_path: Path) -> None:
    db_file = tmp_path / "nearby_api.db"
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

    # Unauthenticated read rejected
    unauth = client.get(
        "/api/v1/transfers/nearby",
        params={"facility_id": "FAC-A", "medicine_id": "MED-X"},
    )
    assert unauth.status_code == 401

    # Login as Pharmacist -> allowed read, blocked from POST /transfers
    login_pharm = client.post(
        "/api/v1/auth/login",
        json={"email": "anita.singh@medisync.demo", "password": test_settings.demo_password},
    )
    assert login_pharm.status_code == 200

    nearby_resp = client.get(
        "/api/v1/transfers/nearby",
        params={"facility_id": "FAC-A", "medicine_id": "MED-X"},
    )
    assert nearby_resp.status_code == 200
    payload = nearby_resp.json()
    assert payload["receiver_facility_id"] == "FAC-A"
    assert payload["distance_rings_km"] == test_settings.distance_rings_km
    candidates = payload["candidates"]
    assert len(candidates) >= 2
    eligible = [c for c in candidates if c["eligible"]]
    assert eligible[0]["facility_id"] == "FAC-B"
    assert eligible[0]["is_recommended"] is True

    pharm_post = client.post(
        "/api/v1/transfers",
        json={"from_facility_id": "FAC-B", "to_facility_id": "FAC-A", "medicine_id": "MED-X"},
    )
    assert pharm_post.status_code == 403

    # Login as Facility Manager for FAC-A -> can propose a transfer to FAC-A
    login_mgr = client.post(
        "/api/v1/auth/login",
        json={"email": "rahul.verma@medisync.demo", "password": test_settings.demo_password},
    )
    assert login_mgr.status_code == 200

    other_eligible = next(
        (c for c in eligible if c["facility_id"] != "FAC-B"),
        None,
    )
    if other_eligible is not None:
        mgr_post = client.post(
            "/api/v1/transfers",
            json={
                "from_facility_id": other_eligible["facility_id"],
                "to_facility_id": "FAC-A",
                "medicine_id": "MED-X",
            },
        )
        assert mgr_post.status_code == 200
        created = mgr_post.json()
        assert created["from_facility_id"] == other_eligible["facility_id"]
        assert created["to_facility_id"] == "FAC-A"
        assert created["status"] == "PENDING"
