"""Min-cost inter-facility redistribution optimizer using SciPy HiGHS MILP."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import date, datetime, timezone

import numpy as np
from scipy.optimize import linprog

from app.config import Settings
from app.core.utils import (
    days_between,
    estimate_travel_minutes,
    haversine_km,
    sort_batches_fefo,
)
from app.data.models import FacilityORM, InventoryBatchORM, MedicineORM, TransferProposalORM
from app.schemas import (
    DonorExclusionReason,
    NearbySourceCandidateOut,
    RiskLevel,
    TransferProposalOut,
    TransferStatus,
)
from app.services.expiry import BatchExpiryEvaluation
from app.services.forecast import ForecastResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CandidateArc:
    """Feasible batch-to-receiver transfer variable in the MILP."""

    batch: InventoryBatchORM
    from_facility: FacilityORM
    to_facility: FacilityORM
    distance_km: float
    max_qty: int
    unit_transport_cost: float
    is_expiring_priority: bool
    at_risk_qty: int


@dataclass(frozen=True)
class DonorEligibilityResult:
    """Shared eligibility evaluation for one candidate donor supplying one receiver."""

    arcs: list[CandidateArc]
    eligible: bool
    exclusion_reason: DonorExclusionReason | None
    surplus_qty: int
    nearest_usable_expiry: date | None
    cold_chain_ok: bool
    distance_km: float


def compute_donor_surplus(
    *,
    fc: ForecastResult | None,
    fac_batches: list[InventoryBatchORM],
    expiry_evals: dict[str, BatchExpiryEvaluation],
    settings: Settings,
) -> int:
    """Compute transferable surplus units above safety floor for a facility-medicine pair."""
    if fc is None or not fac_batches:
        return 0
    if fc.target_shortfall_units > 0 and (
        fc.lead_time_shortfall_units > 0
        or fc.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
    ):
        return 0

    safety_need = int(math.ceil(settings.safety_stock_days * fc.avg_daily_demand))
    horizon_need = int(
        math.ceil(sum(p.predicted for p in fc.forecast_points) + safety_need)
    )
    regular_surplus = max(0, fc.usable_stock - horizon_need)
    expiring_surplus = sum(
        expiry_evals[b.batch_id].at_risk_qty
        for b in fac_batches
        if b.batch_id in expiry_evals
    )
    return min(
        max(0, fc.usable_stock - safety_need),
        max(regular_surplus, expiring_surplus),
    )


def evaluate_donor_to_receiver(
    *,
    medicine: MedicineORM,
    donor_facility: FacilityORM,
    receiver_facility: FacilityORM,
    donor_fc: ForecastResult | None,
    receiver_fc: ForecastResult | None,
    donor_batches: list[InventoryBatchORM],
    receiver_batches: list[InventoryBatchORM],
    receiver_deficit: int,
    expiry_evals: dict[str, BatchExpiryEvaluation],
    settings: Settings,
) -> DonorEligibilityResult:
    """Shared eligibility check reused by both MILP optimizer and nearby-sources endpoint."""
    sorted_donor_batches = sort_batches_fefo(donor_batches, settings.reference_date)
    dist = haversine_km(
        donor_facility.lat,
        donor_facility.lon,
        receiver_facility.lat,
        receiver_facility.lon,
    )
    cold_chain_ok = (not medicine.cold_chain) or (
        donor_facility.cold_chain_capable and receiver_facility.cold_chain_capable
    )
    surplus_qty = compute_donor_surplus(
        fc=donor_fc,
        fac_batches=sorted_donor_batches,
        expiry_evals=expiry_evals,
        settings=settings,
    )
    nearest_exp = sorted_donor_batches[0].expiry_date if sorted_donor_batches else None

    if not cold_chain_ok:
        return DonorEligibilityResult(
            arcs=[],
            eligible=False,
            exclusion_reason=DonorExclusionReason.COLD_CHAIN_UNSUPPORTED,
            surplus_qty=surplus_qty,
            nearest_usable_expiry=nearest_exp,
            cold_chain_ok=False,
            distance_km=dist,
        )

    if dist > settings.max_transfer_distance_km:
        return DonorEligibilityResult(
            arcs=[],
            eligible=False,
            exclusion_reason=DonorExclusionReason.BEYOND_MAX_DISTANCE,
            surplus_qty=surplus_qty,
            nearest_usable_expiry=nearest_exp,
            cold_chain_ok=True,
            distance_km=dist,
        )

    if surplus_qty < settings.min_transfer_qty or not sorted_donor_batches:
        return DonorEligibilityResult(
            arcs=[],
            eligible=False,
            exclusion_reason=DonorExclusionReason.NO_SURPLUS,
            surplus_qty=surplus_qty,
            nearest_usable_expiry=nearest_exp,
            cold_chain_ok=True,
            distance_km=dist,
        )

    if settings.vehicle_capacity_units < settings.min_transfer_qty:
        return DonorEligibilityResult(
            arcs=[],
            eligible=False,
            exclusion_reason=DonorExclusionReason.INSUFFICIENT_CAPACITY,
            surplus_qty=surplus_qty,
            nearest_usable_expiry=nearest_exp,
            cold_chain_ok=True,
            distance_km=dist,
        )

    receiver_daily_demand = receiver_fc.avg_daily_demand if receiver_fc else 0.0
    unit_t_cost = round(dist * settings.transport_cost_per_km_per_unit, 4)
    arcs: list[CandidateArc] = []

    for b in sorted_donor_batches:
        ev = expiry_evals.get(b.batch_id)
        at_risk = ev.at_risk_qty if ev else 0
        recv_cap = _max_receivable_before_expiry(
            batch=b,
            receiver_batches=receiver_batches,
            receiver_daily_demand=receiver_daily_demand,
            settings=settings,
        )
        demand_cap = receiver_deficit if receiver_deficit > 0 else surplus_qty
        cap = min(
            surplus_qty,
            b.qty,
            demand_cap,
            recv_cap,
            settings.vehicle_capacity_units,
        )
        if cap < settings.min_transfer_qty:
            continue
        arcs.append(
            CandidateArc(
                batch=b,
                from_facility=donor_facility,
                to_facility=receiver_facility,
                distance_km=dist,
                max_qty=cap,
                unit_transport_cost=unit_t_cost,
                is_expiring_priority=at_risk > 0,
                at_risk_qty=at_risk,
            )
        )

    if not arcs:
        return DonorEligibilityResult(
            arcs=[],
            eligible=False,
            exclusion_reason=DonorExclusionReason.EXPIRY_INFEASIBLE,
            surplus_qty=surplus_qty,
            nearest_usable_expiry=nearest_exp,
            cold_chain_ok=True,
            distance_km=dist,
        )

    return DonorEligibilityResult(
        arcs=arcs,
        eligible=True,
        exclusion_reason=None,
        surplus_qty=surplus_qty,
        nearest_usable_expiry=nearest_exp,
        cold_chain_ok=True,
        distance_km=dist,
    )


def build_transfer_proposal_from_arc(
    *,
    arc: CandidateArc,
    qty: int,
    medicine: MedicineORM,
    receiver_fc: ForecastResult | None,
    settings: Settings,
    now_utc: datetime | None = None,
) -> TransferProposalORM:
    """Construct a TransferProposalORM with grounded cost, averted stockout, and waste metrics."""
    ts = now_utc or datetime.now(timezone.utc)
    est_cost = round(settings.fixed_transfer_cost + qty * arc.unit_transport_cost, 2)
    avg_demand = receiver_fc.avg_daily_demand if receiver_fc else 0.1
    averted_days = round(qty / max(avg_demand, 0.1), 1)
    waste_units = min(qty, arc.at_risk_qty)
    waste_value = round(waste_units * medicine.unit_cost, 2)
    mape = receiver_fc.mape if receiver_fc else 10.0
    confidence = round(max(0.55, min(0.98, 1.0 - mape / 100.0)), 2)

    return TransferProposalORM(
        id=f"TRF-{medicine.id}-{arc.from_facility.id}-{arc.to_facility.id}-{arc.batch.batch_id}",
        from_facility_id=arc.from_facility.id,
        to_facility_id=arc.to_facility.id,
        medicine_id=medicine.id,
        batch_id=arc.batch.batch_id,
        qty=qty,
        distance_km=arc.distance_km,
        est_cost=est_cost,
        stockout_averted_days=averted_days,
        waste_avoided_units=waste_units,
        waste_avoided_value=waste_value,
        confidence=confidence,
        status=TransferStatus.PENDING.value,
        alert_id=f"STK-{arc.to_facility.id}-{medicine.id}",
        created_at=ts,
    )


def _max_receivable_before_expiry(
    *,
    batch: InventoryBatchORM,
    receiver_batches: list[InventoryBatchORM],
    receiver_daily_demand: float,
    settings: Settings,
) -> int:
    """Ensure receiver will consume transferred batch before its expiry date under FEFO."""
    days_to_exp = days_between(settings.reference_date, batch.expiry_date)
    if days_to_exp <= 1 or receiver_daily_demand <= 1e-6:
        return 0

    earlier_stock = sum(
        b.qty
        for b in sort_batches_fefo(receiver_batches, settings.reference_date)
        if b.expiry_date < batch.expiry_date
    )
    consumable = int(math.floor(days_to_exp * receiver_daily_demand)) - earlier_stock
    return max(0, consumable)


def _solve_medicine_redistribution(
    *,
    medicine: MedicineORM,
    facilities: dict[str, FacilityORM],
    batches_by_fac: dict[str, list[InventoryBatchORM]],
    forecasts_by_fac: dict[str, ForecastResult],
    expiry_evals: dict[str, BatchExpiryEvaluation],
    settings: Settings,
) -> list[TransferProposalORM]:
    """Solve integer min-cost flow for one medicine across donor batches and deficits."""
    receivers: list[tuple[str, int, ForecastResult]] = []
    donors: list[tuple[str, int, list[InventoryBatchORM]]] = []

    for f_id, fc in forecasts_by_fac.items():
        if fc.target_shortfall_units > 0 and (
            fc.lead_time_shortfall_units > 0
            or fc.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
        ):
            receivers.append((f_id, fc.target_shortfall_units, fc))
            continue

        fac_batches = sort_batches_fefo(
            batches_by_fac.get(f_id, []), settings.reference_date
        )
        max_out = compute_donor_surplus(
            fc=fc,
            fac_batches=fac_batches,
            expiry_evals=expiry_evals,
            settings=settings,
        )
        if max_out >= settings.min_transfer_qty and fac_batches:
            donors.append((f_id, max_out, fac_batches))

    if not receivers or not donors:
        return []

    arcs: list[CandidateArc] = []
    for d_id, _, d_batches in donors:
        d_fac = facilities[d_id]
        d_fc = forecasts_by_fac.get(d_id)
        for r_id, r_deficit, r_fc in receivers:
            if r_id == d_id:
                continue
            r_fac = facilities[r_id]
            eligibility = evaluate_donor_to_receiver(
                medicine=medicine,
                donor_facility=d_fac,
                receiver_facility=r_fac,
                donor_fc=d_fc,
                receiver_fc=r_fc,
                donor_batches=d_batches,
                receiver_batches=batches_by_fac.get(r_id, []),
                receiver_deficit=r_deficit,
                expiry_evals=expiry_evals,
                settings=settings,
            )
            arcs.extend(eligibility.arcs)

    if not arcs:
        return []

    n_arcs = len(arcs)
    n_recv = len(receivers)
    # Decision variables: [arc_0..arc_{n_arcs-1}, unmet_0..unmet_{n_recv-1}]
    n_vars = n_arcs + n_recv
    c = np.zeros(n_vars, dtype=float)
    bounds: list[tuple[float, float]] = []

    shortage_reward = max(12.0, medicine.unit_cost * 3.0 + 10.0)
    for idx, arc in enumerate(arcs):
        expiry_bonus = (
            settings.expiry_priority_bonus_per_unit + medicine.unit_cost
            if arc.is_expiring_priority
            else 0.0
        )
        c[idx] = arc.unit_transport_cost - shortage_reward - expiry_bonus
        bounds.append((0.0, float(arc.max_qty)))

    for r_idx, (_, r_deficit, r_fc) in enumerate(receivers):
        penalty = 50.0 if r_fc.risk_level == RiskLevel.CRITICAL else 25.0
        c[n_arcs + r_idx] = penalty
        bounds.append((0.0, float(r_deficit)))

    a_ub_rows: list[np.ndarray] = []
    b_ub_vals: list[float] = []

    # 1. Donor facility safety floor: sum of outgoing from donor i <= max_out_i
    for d_id, max_out, _ in donors:
        row = np.zeros(n_vars, dtype=float)
        has_arc = False
        for idx, arc in enumerate(arcs):
            if arc.from_facility.id == d_id:
                row[idx] = 1.0
                has_arc = True
        if has_arc:
            a_ub_rows.append(row)
            b_ub_vals.append(float(max_out))

    # 2. Batch conservation: sum outgoing from batch b <= b.qty
    seen_batches: dict[str, int] = {}
    for arc in arcs:
        seen_batches[arc.batch.batch_id] = arc.batch.qty
    for batch_id, b_qty in seen_batches.items():
        row = np.zeros(n_vars, dtype=float)
        for idx, arc in enumerate(arcs):
            if arc.batch.batch_id == batch_id:
                row[idx] = 1.0
        a_ub_rows.append(row)
        b_ub_vals.append(float(b_qty))

    # 3. Receiver demand balance: sum_incoming + unmet == r_deficit
    a_eq_rows: list[np.ndarray] = []
    b_eq_vals: list[float] = []
    for r_idx, (r_id, r_deficit, _) in enumerate(receivers):
        row = np.zeros(n_vars, dtype=float)
        for idx, arc in enumerate(arcs):
            if arc.to_facility.id == r_id:
                row[idx] = 1.0
        row[n_arcs + r_idx] = 1.0
        a_eq_rows.append(row)
        b_eq_vals.append(float(r_deficit))

    res = linprog(
        c=c,
        A_ub=np.vstack(a_ub_rows) if a_ub_rows else None,
        b_ub=np.asarray(b_ub_vals, dtype=float) if b_ub_vals else None,
        A_eq=np.vstack(a_eq_rows),
        b_eq=np.asarray(b_eq_vals, dtype=float),
        bounds=bounds,
        integrality=np.ones(n_vars, dtype=int),
        method="highs",
    )

    if not res.success or res.x is None:
        logger.warning("Redistribution LP did not converge for %s: %s", medicine.id, res.message)
        return []

    proposals: list[TransferProposalORM] = []
    now_utc = datetime.now(timezone.utc)
    recv_map = {r_id: r_fc for r_id, _, r_fc in receivers}

    for idx, arc in enumerate(arcs):
        qty = int(round(float(res.x[idx])))
        if qty < settings.min_transfer_qty:
            continue

        proposals.append(
            build_transfer_proposal_from_arc(
                arc=arc,
                qty=qty,
                medicine=medicine,
                receiver_fc=recv_map[arc.to_facility.id],
                settings=settings,
                now_utc=now_utc,
            )
        )

    return proposals


def evaluate_nearby_sources(
    *,
    receiver_facility: FacilityORM,
    medicine: MedicineORM,
    facilities: dict[str, FacilityORM],
    batches_by_fac: dict[str, list[InventoryBatchORM]],
    forecasts_by_fac: dict[str, ForecastResult],
    expiry_evals: dict[str, BatchExpiryEvaluation],
    current_proposals: list[TransferProposalOut],
    settings: Settings,
) -> list[NearbySourceCandidateOut]:
    """Evaluate and sort all other stocking facilities for a target receiver and medicine."""
    receiver_fc = forecasts_by_fac.get(receiver_facility.id)
    receiver_batches = batches_by_fac.get(receiver_facility.id, [])
    receiver_deficit = receiver_fc.target_shortfall_units if receiver_fc else 0

    rec_by_donor: dict[str, TransferProposalOut] = {}
    for prop in current_proposals:
        if (
            prop.medicine_id == medicine.id
            and prop.to_facility_id == receiver_facility.id
            and prop.status == TransferStatus.PENDING
            and prop.from_facility_id not in rec_by_donor
        ):
            rec_by_donor[prop.from_facility_id] = prop

    candidates: list[NearbySourceCandidateOut] = []
    for d_id, d_fac in facilities.items():
        if d_id == receiver_facility.id:
            continue
        raw_batches = [b for b in batches_by_fac.get(d_id, []) if b.qty > 0]
        d_fc = forecasts_by_fac.get(d_id)
        if not raw_batches and d_fc is None:
            continue

        result = evaluate_donor_to_receiver(
            medicine=medicine,
            donor_facility=d_fac,
            receiver_facility=receiver_facility,
            donor_fc=d_fc,
            receiver_fc=receiver_fc,
            donor_batches=raw_batches,
            receiver_batches=receiver_batches,
            receiver_deficit=receiver_deficit,
            expiry_evals=expiry_evals,
            settings=settings,
        )
        rec = rec_by_donor.get(d_id)
        best_arc = result.arcs[0] if result.arcs else None
        candidates.append(
            NearbySourceCandidateOut(
                facility_id=d_id,
                name=d_fac.name,
                lat=d_fac.lat,
                lon=d_fac.lon,
                distance_km=result.distance_km,
                est_travel_min=estimate_travel_minutes(result.distance_km, settings),
                surplus_qty=result.surplus_qty,
                nearest_usable_expiry=result.nearest_usable_expiry,
                cold_chain_ok=result.cold_chain_ok,
                eligible=result.eligible,
                exclusion_reason=result.exclusion_reason,
                is_recommended=rec is not None,
                recommended_transfer_id=rec.id if rec else None,
                recommended_qty=rec.qty if rec else None,
                feasible_transfer_qty=best_arc.max_qty if best_arc else 0,
            )
        )

    candidates.sort(key=lambda c: (not c.eligible, c.distance_km, c.facility_id))
    return candidates


def generate_redistribution_proposals(
    *,
    facilities: dict[str, FacilityORM],
    medicines: dict[str, MedicineORM],
    batches: list[InventoryBatchORM],
    forecasts: dict[tuple[str, str], ForecastResult],
    expiry_evals: dict[str, BatchExpiryEvaluation],
    settings: Settings,
) -> list[TransferProposalORM]:
    """Generate ranked inter-facility redistribution proposals across all medicines."""
    all_proposals: list[TransferProposalORM] = []

    for m_id, med in medicines.items():
        med_batches_by_fac: dict[str, list[InventoryBatchORM]] = {}
        for b in batches:
            if b.medicine_id == m_id and b.qty > 0:
                med_batches_by_fac.setdefault(b.facility_id, []).append(b)

        med_forecasts = {
            f_id: fc
            for (f_id, fm_id), fc in forecasts.items()
            if fm_id == m_id
        }

        all_proposals.extend(
            _solve_medicine_redistribution(
                medicine=med,
                facilities=facilities,
                batches_by_fac=med_batches_by_fac,
                forecasts_by_fac=med_forecasts,
                expiry_evals=expiry_evals,
                settings=settings,
            )
        )

    all_proposals.sort(
        key=lambda p: (p.waste_avoided_units, p.stockout_averted_days, -p.est_cost),
        reverse=True,
    )
    return all_proposals
