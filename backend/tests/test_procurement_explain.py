"""Unit tests for procurement netting, pack rounding, and LLM hallucination guard."""

from app.config import Settings
from app.data.models import FacilityORM, MedicineORM, TransferProposalORM
from app.schemas import ExplanationFacts, ProcurementUrgency
from app.services.explain import build_explanation, validate_rephrased_text
from app.services.forecast import predict_stockout
from app.services.procurement import generate_procurement_plan


def test_procurement_nets_redistribution_and_rounds_to_pack() -> None:
    settings = Settings()
    fac = FacilityORM(
        id="FAC-A",
        name="Facility A",
        facility_type="Hospital",
        lat=12.9,
        lon=77.5,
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
    fc = predict_stockout(
        facility_id="FAC-A",
        medicine_id="MED-X",
        history_values=[2.0] * 45,
        usable_stock=5,
        expired_qty=0,
        lead_time_days=7,
        settings=settings,
    )
    # Total window = 7 + 14 = 21d * 2 = 42 + 14 safety = 56 - 5 stock = 51 gross need.
    # If redistribution inflow covers 55 units, recommended_qty must be 0 and flagged covered.
    from datetime import datetime, timezone

    covered_trf = TransferProposalORM(
        id="TRF-1",
        from_facility_id="FAC-B",
        to_facility_id="FAC-A",
        medicine_id="MED-X",
        batch_id="B-1",
        qty=55,
        distance_km=7.0,
        est_cost=14.0,
        stockout_averted_days=20.0,
        waste_avoided_units=20,
        waste_avoided_value=50.0,
        confidence=0.9,
        status="PENDING",
        alert_id="STK-FAC-A-MED-X",
        created_at=datetime.now(timezone.utc),
    )
    plan_covered = generate_procurement_plan(
        facilities={"FAC-A": fac},
        medicines={"MED-X": med},
        forecasts={("FAC-A", "MED-X"): fc},
        in_transit_map={},
        pending_transfers=[covered_trf],
        settings=settings,
    )
    assert len(plan_covered) == 1
    assert plan_covered[0].recommended_qty == 0
    assert plan_covered[0].covered_by_redistribution is True

    # Without transfer, net need is rounded up to multiple of pack_size=10
    plan_order = generate_procurement_plan(
        facilities={"FAC-A": fac},
        medicines={"MED-X": med},
        forecasts={("FAC-A", "MED-X"): fc},
        in_transit_map={("FAC-A", "MED-X"): 5},
        pending_transfers=[],
        settings=settings,
    )
    assert len(plan_order) == 1
    assert plan_order[0].recommended_qty > 0
    assert plan_order[0].recommended_qty % med.pack_size == 0
    assert plan_order[0].urgency == ProcurementUrgency.IMMEDIATE


def test_explain_validation_rejects_ungrounded_numbers() -> None:
    facts = ExplanationFacts(
        alert_id="STK-FAC-A-MED-X",
        alert_type="STOCKOUT",
        facility_id="FAC-A",
        facility_name="Facility A",
        medicine_id="MED-X",
        medicine_name="Medicine X",
        cause_drivers=["Only 4.0 days of cover remaining (5 units on hand)"],
        metrics={"usable_stock": 5, "days_of_cover": 4.0},
        affected_facilities=["Facility A", "Facility B"],
        recommended_action="Transfer 13 units from Facility B",
        alternatives=["Order from supplier"],
        expected_impact="Averts 10.4 days of stockout",
    )
    assert validate_rephrased_text(
        "Facility A has 5 units (4.0 days cover); transfer 13 units from Facility B.",
        facts,
    )
    assert not validate_rephrased_text(
        "Facility A has 5 units; transfer 99 units immediately before Tuesday.",
        facts,
    )

    out = build_explanation(facts, Settings(gemini_api_key=None))
    assert out.source == "template"
    assert out.validated is True
