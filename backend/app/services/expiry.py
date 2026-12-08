"""FEFO expiry intelligence and mitigation action ranking."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from app.config import Settings
from app.core.utils import days_between, sort_batches_fefo
from app.data.models import FacilityORM, InventoryBatchORM, MedicineORM
from app.schemas import ExpiryAction, ExpiryAlertOut, TransferProposalOut, TransferStatus
from app.services.forecast import ForecastResult


@dataclass(frozen=True)
class BatchExpiryEvaluation:
    """Internal per-batch expiry projection used by both expiry alerts and redistribution."""

    batch_id: str
    facility_id: str
    medicine_id: str
    qty: int
    unit_cost: float
    expiry_date: date
    days_to_expiry: int
    projected_consumption: float
    at_risk_qty: int
    at_risk_value: float


def evaluate_fefo_batches(
    *,
    batches: list[InventoryBatchORM],
    avg_daily_demand: float,
    reference_date: date,
) -> list[BatchExpiryEvaluation]:
    """Project FEFO consumption and at-risk quantity for all batches of one facility-medicine."""
    results: list[BatchExpiryEvaluation] = []
    # Expired batches are flagged immediately with 0 projected consumption
    for b in batches:
        d_exp = days_between(reference_date, b.expiry_date)
        if b.qty > 0 and d_exp <= 0:
            results.append(
                BatchExpiryEvaluation(
                    batch_id=b.batch_id,
                    facility_id=b.facility_id,
                    medicine_id=b.medicine_id,
                    qty=b.qty,
                    unit_cost=b.unit_cost,
                    expiry_date=b.expiry_date,
                    days_to_expiry=d_exp,
                    projected_consumption=0.0,
                    at_risk_qty=b.qty,
                    at_risk_value=round(b.qty * b.unit_cost, 2),
                )
            )

    usable_fefo = sort_batches_fefo(batches, reference_date, include_expired=False)
    cursor_day = 0.0

    for b in usable_fefo:
        d_exp = days_between(reference_date, b.expiry_date)
        avail_days = max(0.0, float(d_exp) - cursor_day)
        max_consumable = avail_days * max(0.0, avg_daily_demand)
        consumed = min(float(b.qty), max_consumable)
        if avg_daily_demand > 1e-6:
            cursor_day += consumed / avg_daily_demand

        at_risk = max(0, int(math.ceil(max(0.0, float(b.qty) - consumed - 1e-6))))
        results.append(
            BatchExpiryEvaluation(
                batch_id=b.batch_id,
                facility_id=b.facility_id,
                medicine_id=b.medicine_id,
                qty=b.qty,
                unit_cost=b.unit_cost,
                expiry_date=b.expiry_date,
                days_to_expiry=d_exp,
                projected_consumption=round(consumed, 1),
                at_risk_qty=at_risk,
                at_risk_value=round(at_risk * b.unit_cost, 2),
            )
        )

    return results


def _choose_expiry_action(
    *,
    ev: BatchExpiryEvaluation,
    has_transfer_peer: bool,
    settings: Settings,
) -> tuple[ExpiryAction, float]:
    if ev.days_to_expiry <= 0 or ev.at_risk_qty <= 0:
        return ExpiryAction.WRITE_OFF, 0.0
    if has_transfer_peer and ev.days_to_expiry > 2:
        return ExpiryAction.TRANSFER, round(ev.at_risk_value * 0.9, 2)
    if ev.days_to_expiry >= settings.return_to_supplier_min_days:
        return ExpiryAction.RETURN_TO_SUPPLIER, round(ev.at_risk_value * 0.7, 2)
    if ev.days_to_expiry >= 3:
        return ExpiryAction.DISCOUNT_USE_FIRST, round(ev.at_risk_value * 0.5, 2)
    return ExpiryAction.WRITE_OFF, 0.0


def build_expiry_alerts(
    *,
    batches: list[InventoryBatchORM],
    forecasts: dict[tuple[str, str], ForecastResult],
    facilities: dict[str, FacilityORM],
    medicines: dict[str, MedicineORM],
    deficit_medicines: set[str],
    settings: Settings,
) -> tuple[list[ExpiryAlertOut], dict[str, BatchExpiryEvaluation]]:
    """Compute ranked expiry alerts and batch evaluations across the network."""
    grouped: dict[tuple[str, str], list[InventoryBatchORM]] = {}
    for b in batches:
        grouped.setdefault((b.facility_id, b.medicine_id), []).append(b)

    eval_by_batch: dict[str, BatchExpiryEvaluation] = {}
    alerts: list[ExpiryAlertOut] = []

    for (f_id, m_id), pair_batches in grouped.items():
        fc = forecasts.get((f_id, m_id))
        avg_daily = fc.avg_daily_demand if fc else 0.0
        evaluations = evaluate_fefo_batches(
            batches=pair_batches,
            avg_daily_demand=avg_daily,
            reference_date=settings.reference_date,
        )
        for ev in evaluations:
            eval_by_batch[ev.batch_id] = ev
            within_window = ev.days_to_expiry <= settings.expiry_warning_window_days
            if ev.at_risk_qty <= 0 and not (within_window and ev.qty > 0):
                continue
            if ev.at_risk_qty <= 0:
                continue

            action, value_saved = _choose_expiry_action(
                ev=ev,
                has_transfer_peer=(m_id in deficit_medicines),
                settings=settings,
            )
            fac = facilities[f_id]
            med = medicines[m_id]
            alerts.append(
                ExpiryAlertOut(
                    alert_id=f"EXP-{ev.batch_id}",
                    batch_id=ev.batch_id,
                    facility_id=f_id,
                    facility_name=fac.name,
                    medicine_id=m_id,
                    medicine_name=med.name,
                    qty=ev.qty,
                    unit_cost=ev.unit_cost,
                    expiry_date=ev.expiry_date,
                    days_to_expiry=ev.days_to_expiry,
                    projected_consumption_before_expiry=ev.projected_consumption,
                    at_risk_qty=ev.at_risk_qty,
                    at_risk_value=ev.at_risk_value,
                    recommended_action=action,
                    value_saved_est=value_saved,
                )
            )

    alerts.sort(key=lambda a: (a.value_saved_est, a.at_risk_value), reverse=True)
    return alerts, eval_by_batch


def compute_waste_reconciliation(
    expiry_evals: dict[str, BatchExpiryEvaluation],
    transfers: list[TransferProposalOut],
) -> tuple[float, int, float]:
    """Compute expiring value at risk and waste avoided from the same batch evaluations.

    Guarantees waste_avoided_value <= expiring_value_total by capping each batch's
    pending transfer waste savings by its current at_risk_qty.
    """
    expiring_value_total = round(
        sum(ev.at_risk_value for ev in expiry_evals.values() if ev.at_risk_qty > 0), 2
    )
    pending_by_batch: dict[str, int] = {}
    for trf in transfers:
        if trf.status == TransferStatus.PENDING and trf.waste_avoided_units > 0:
            pending_by_batch[trf.batch_id] = (
                pending_by_batch.get(trf.batch_id, 0) + trf.waste_avoided_units
            )

    avoided_units = 0
    avoided_value = 0.0
    for batch_id, claimed_units in pending_by_batch.items():
        ev = expiry_evals.get(batch_id)
        if ev is None or ev.at_risk_qty <= 0:
            continue
        capped_units = min(claimed_units, ev.at_risk_qty)
        avoided_units += capped_units
        avoided_value += capped_units * ev.unit_cost

    avoided_value = min(expiring_value_total, round(avoided_value, 2))
    return expiring_value_total, avoided_units, avoided_value
