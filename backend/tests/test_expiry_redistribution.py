"""Unit tests for FEFO expiry evaluation and MILP redistribution constraints."""

from datetime import timedelta

from app.config import Settings
from app.core.utils import sort_batches_fefo
from app.data.models import FacilityORM, InventoryBatchORM, MedicineORM
from app.schemas import TransferProposalOut
from app.services.expiry import compute_waste_reconciliation, evaluate_fefo_batches
from app.services.forecast import predict_stockout
from app.services.redistribution import generate_redistribution_proposals


def test_fefo_and_expiry_at_risk_calculation() -> None:
    settings = Settings()
    ref = settings.reference_date
    b_late = InventoryBatchORM(
        batch_id="B-LATE",
        facility_id="FAC-B",
        medicine_id="MED-X",
        qty=40,
        expiry_date=ref + timedelta(days=150),
        unit_cost=2.5,
    )
    b_early = InventoryBatchORM(
        batch_id="B-EARLY",
        facility_id="FAC-B",
        medicine_id="MED-X",
        qty=60,
        expiry_date=ref + timedelta(days=25),
        unit_cost=2.5,
    )

    ordered = sort_batches_fefo([b_late, b_early], ref)
    assert [b.batch_id for b in ordered] == ["B-EARLY", "B-LATE"]

    evals = {
        ev.batch_id: ev
        for ev in evaluate_fefo_batches(
            batches=[b_late, b_early], avg_daily_demand=1.1, reference_date=ref
        )
    }
    assert evals["B-EARLY"].projected_consumption == 27.5
    assert evals["B-EARLY"].at_risk_qty == 33
    assert evals["B-LATE"].at_risk_qty == 0


def test_redistribution_respects_donor_floor_expiry_and_capacity() -> None:
    settings = Settings(vehicle_capacity_units=15, max_transfer_distance_km=100.0)
    ref = settings.reference_date

    fac_a = FacilityORM(
        id="FAC-A", name="A", facility_type="Hospital", lat=12.97, lon=77.59, storage_capacity=1000
    )
    fac_b = FacilityORM(
        id="FAC-B", name="B", facility_type="Clinic", lat=13.03, lon=77.60, storage_capacity=1000
    )
    fac_far = FacilityORM(
        id="FAC-FAR",
        name="Far",
        facility_type="Clinic",
        lat=19.07,
        lon=72.87,
        storage_capacity=1000,
    )
    med = MedicineORM(
        id="MED-X",
        name="Amoxicillin 500mg",
        generic_name="Amoxicillin",
        category="Antibiotics",
        form="capsule",
        strength="500mg",
        unit="capsules",
        pack_size=10,
        unit_cost=2.5,
        shelf_life_days=730,
        lead_time_days=7,
        cold_chain=False,
        criticality="essential",
        is_critical=True,
    )

    batches = [
        InventoryBatchORM(
            batch_id="B-A1",
            facility_id="FAC-A",
            medicine_id="MED-X",
            qty=5,
            expiry_date=ref + timedelta(days=90),
            unit_cost=2.5,
        ),
        InventoryBatchORM(
            batch_id="B-B1",
            facility_id="FAC-B",
            medicine_id="MED-X",
            qty=60,
            expiry_date=ref + timedelta(days=25),
            unit_cost=2.5,
        ),
        InventoryBatchORM(
            batch_id="B-B2",
            facility_id="FAC-B",
            medicine_id="MED-X",
            qty=40,
            expiry_date=ref + timedelta(days=150),
            unit_cost=2.5,
        ),
        InventoryBatchORM(
            batch_id="B-FAR1",
            facility_id="FAC-FAR",
            medicine_id="MED-X",
            qty=200,
            expiry_date=ref + timedelta(days=120),
            unit_cost=2.5,
        ),
    ]

    fc_a = predict_stockout(
        facility_id="FAC-A",
        medicine_id="MED-X",
        history_values=[1.25] * 45,
        usable_stock=5,
        expired_qty=0,
        lead_time_days=7,
        settings=settings,
    )
    fc_b = predict_stockout(
        facility_id="FAC-B",
        medicine_id="MED-X",
        history_values=[1.1] * 45,
        usable_stock=100,
        expired_qty=0,
        lead_time_days=7,
        settings=settings,
    )
    fc_far = predict_stockout(
        facility_id="FAC-FAR",
        medicine_id="MED-X",
        history_values=[1.0] * 45,
        usable_stock=200,
        expired_qty=0,
        lead_time_days=7,
        settings=settings,
    )

    evals = {}
    for f_id, fc in [("FAC-A", fc_a), ("FAC-B", fc_b), ("FAC-FAR", fc_far)]:
        for ev in evaluate_fefo_batches(
            batches=[b for b in batches if b.facility_id == f_id],
            avg_daily_demand=fc.avg_daily_demand,
            reference_date=ref,
        ):
            evals[ev.batch_id] = ev

    proposals = generate_redistribution_proposals(
        facilities={"FAC-A": fac_a, "FAC-B": fac_b, "FAC-FAR": fac_far},
        medicines={"MED-X": med},
        batches=batches,
        forecasts={
            ("FAC-A", "MED-X"): fc_a,
            ("FAC-B", "MED-X"): fc_b,
            ("FAC-FAR", "MED-X"): fc_far,
        },
        expiry_evals=evals,
        settings=settings,
    )

    assert len(proposals) == 1
    p = proposals[0]
    assert p.from_facility_id == "FAC-B"
    assert p.to_facility_id == "FAC-A"
    assert p.batch_id == "B-B1"  # prioritizes expiring-soon batch
    assert p.qty <= settings.vehicle_capacity_units
    assert p.waste_avoided_units == p.qty
    assert p.distance_km <= settings.max_transfer_distance_km
    # Donor floor: B keeps at least horizon + safety stock
    assert 100 - p.qty >= 41


def test_waste_avoided_never_exceeds_expiring_value_at_risk() -> None:
    from datetime import datetime, timezone

    settings = Settings()
    ref = settings.reference_date
    batches = [
        InventoryBatchORM(
            batch_id="B-EXP-1",
            facility_id="FAC-B",
            medicine_id="MED-X",
            qty=40,
            expiry_date=ref + timedelta(days=20),
            unit_cost=3.0,
        )
    ]
    evals = {
        ev.batch_id: ev
        for ev in evaluate_fefo_batches(
            batches=batches, avg_daily_demand=1.0, reference_date=ref
        )
    }
    # Even if multiple pending proposals reference the same batch, reconciled waste <= at_risk
    overclaimed = [
        TransferProposalOut(
            id="TRF-1",
            from_facility_id="FAC-B",
            from_facility_name="B",
            to_facility_id="FAC-A",
            to_facility_name="A",
            medicine_id="MED-X",
            medicine_name="Med X",
            batch_id="B-EXP-1",
            qty=15,
            distance_km=7.0,
            est_cost=15.0,
            stockout_averted_days=10.0,
            waste_avoided_units=15,
            waste_avoided_value=45.0,
            confidence=0.9,
            status="PENDING",
            alert_id="STK-FAC-A-MED-X",
            created_at=datetime.now(timezone.utc),
        ),
        TransferProposalOut(
            id="TRF-2",
            from_facility_id="FAC-B",
            from_facility_name="B",
            to_facility_id="FAC-C",
            to_facility_name="C",
            medicine_id="MED-X",
            medicine_name="Med X",
            batch_id="B-EXP-1",
            qty=15,
            distance_km=10.0,
            est_cost=18.0,
            stockout_averted_days=10.0,
            waste_avoided_units=15,
            waste_avoided_value=45.0,
            confidence=0.9,
            status="PENDING",
            alert_id="STK-FAC-C-MED-X",
            created_at=datetime.now(timezone.utc),
        ),
    ]
    at_risk_val, avoided_units, avoided_val = compute_waste_reconciliation(evals, overclaimed)
    assert at_risk_val == 60.0  # 20 at-risk units * 3.0
    assert avoided_units <= 20
    assert avoided_val <= at_risk_val


def test_cold_chain_transfer_blocked_when_facility_lacks_cold_chain() -> None:
    settings = Settings()
    ref = settings.reference_date

    fac_recv = FacilityORM(
        id="FAC-NO-CC",
        name="Rural PHC",
        facility_type="PHC",
        lat=12.98,
        lon=77.60,
        storage_capacity=500,
        cold_chain_capable=False,
    )
    fac_donor = FacilityORM(
        id="FAC-CC",
        name="Hub",
        facility_type="Hospital",
        lat=12.97,
        lon=77.59,
        storage_capacity=2000,
        cold_chain_capable=True,
    )
    cold_med = MedicineORM(
        id="MED-Z",
        name="Insulin Glargine 100U/mL",
        generic_name="Insulin Glargine",
        category="Diabetes",
        form="vial",
        strength="100U/mL",
        unit="vials",
        pack_size=5,
        unit_cost=18.0,
        shelf_life_days=365,
        lead_time_days=10,
        cold_chain=True,
        criticality="essential",
        is_critical=True,
    )
    batches = [
        InventoryBatchORM(
            batch_id="B-CC-1",
            facility_id="FAC-NO-CC",
            medicine_id="MED-Z",
            qty=2,
            expiry_date=ref + timedelta(days=90),
            unit_cost=18.0,
        ),
        InventoryBatchORM(
            batch_id="B-CC-2",
            facility_id="FAC-CC",
            medicine_id="MED-Z",
            qty=100,
            expiry_date=ref + timedelta(days=60),
            unit_cost=18.0,
        ),
    ]
    fc_recv = predict_stockout(
        facility_id="FAC-NO-CC",
        medicine_id="MED-Z",
        history_values=[1.5] * 45,
        usable_stock=2,
        expired_qty=0,
        lead_time_days=10,
        settings=settings,
    )
    fc_donor = predict_stockout(
        facility_id="FAC-CC",
        medicine_id="MED-Z",
        history_values=[1.0] * 45,
        usable_stock=100,
        expired_qty=0,
        lead_time_days=10,
        settings=settings,
    )
    proposals = generate_redistribution_proposals(
        facilities={"FAC-NO-CC": fac_recv, "FAC-CC": fac_donor},
        medicines={"MED-Z": cold_med},
        batches=batches,
        forecasts={("FAC-NO-CC", "MED-Z"): fc_recv, ("FAC-CC", "MED-Z"): fc_donor},
        expiry_evals={},
        settings=settings,
    )
    assert proposals == []
