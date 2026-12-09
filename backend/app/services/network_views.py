"""Network views service functions."""

from __future__ import annotations

from fastapi import HTTPException, status

from app.config import Settings
from app.core.utils import days_between
from app.data.models import InventoryBatchORM
from app.data.repo import MediSyncRepository
from app.schemas import (
    BatchOut,
    DashboardSummaryOut,
    FacilityOut,
    ForecastDetailOut,
    HeatmapCell,
    HistoryPoint,
    InventoryRowOut,
    MedicineOut,
    RiskLevel,
    TransferStatus,
)
from app.services.expiry import compute_waste_reconciliation
from app.services.network_snapshot import NetworkSnapshot


def build_dashboard_summary(
    snapshot: NetworkSnapshot, currency_symbol: str = "₹"
) -> DashboardSummaryOut:
    """Assemble DashboardSummaryOut from the current NetworkSnapshot."""
    at_risk = [
        a for a in snapshot.stockout_alerts if a.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
    ]
    critical = [a for a in snapshot.stockout_alerts if a.risk_level == RiskLevel.CRITICAL]
    expiring_val, waste_units, waste_val = compute_waste_reconciliation(
        snapshot.expiry_evals, snapshot.transfers
    )
    pending_trfs = [t for t in snapshot.transfers if t.status == TransferStatus.PENDING]
    covered_shortages = len({t.alert_id for t in pending_trfs})
    mapes = [fc.mape for fc in snapshot.forecasts.values()]
    avg_mape = round(sum(mapes) / len(mapes), 2) if mapes else 0.0

    heatmap: list[HeatmapCell] = []
    for f_id, fac in snapshot.facilities.items():
        for m_id, med in snapshot.medicines.items():
            fc = snapshot.forecasts.get((f_id, m_id))
            if fc is None:
                heatmap.append(
                    HeatmapCell(
                        facility_id=f_id,
                        facility_name=fac.name,
                        medicine_id=m_id,
                        medicine_name=med.name,
                        days_of_cover=999.0,
                        risk_level=RiskLevel.LOW,
                        usable_stock=0,
                        stocked=False,
                    )
                )
            else:
                heatmap.append(
                    HeatmapCell(
                        facility_id=f_id,
                        facility_name=fac.name,
                        medicine_id=m_id,
                        medicine_name=med.name,
                        days_of_cover=fc.days_of_cover,
                        risk_level=fc.risk_level,
                        usable_stock=fc.usable_stock,
                        stocked=True,
                    )
                )

    return DashboardSummaryOut(
        at_risk_medicines_count=len(at_risk),
        critical_alerts_count=len(critical),
        expiring_value_total=expiring_val,
        proposed_transfers_count=len(snapshot.transfers),
        pending_transfers_count=len(pending_trfs),
        shortages_covered_by_transfers_count=covered_shortages,
        projected_waste_avoided_value=waste_val,
        projected_waste_avoided_units=waste_units,
        avg_backtest_mape=avg_mape,
        currency_symbol=currency_symbol,
        facilities=[
            FacilityOut(
                id=f.id,
                name=f.name,
                facility_type=f.facility_type,
                lat=f.lat,
                lon=f.lon,
                storage_capacity=f.storage_capacity,
                cold_chain_capable=f.cold_chain_capable,
            )
            for f in snapshot.facilities.values()
        ],
        medicines=[
            MedicineOut(
                id=m.id,
                name=m.name,
                generic_name=m.generic_name,
                category=m.category,
                form=m.form,
                strength=m.strength,
                unit=m.unit,
                pack_size=m.pack_size,
                unit_cost=m.unit_cost,
                shelf_life_days=m.shelf_life_days,
                lead_time_days=m.lead_time_days,
                cold_chain=m.cold_chain,
                criticality="essential" if m.criticality == "essential" else "standard",
                is_critical=m.is_critical,
                demo_tag=m.demo_tag,
            )
            for m in snapshot.medicines.values()
        ],
        heatmap=heatmap,
        top_stockout_alerts=snapshot.stockout_alerts[:8],
        top_expiry_alerts=snapshot.expiry_alerts[:8],
        active_simulation=snapshot.simulation,
    )


def build_inventory_rows(
    snapshot: NetworkSnapshot,
    settings: Settings,
    facility_id: str | None = None,
    medicine_id: str | None = None,
) -> list[InventoryRowOut]:
    """Build grouped facility-medicine inventory rows with FEFO batch details."""
    grouped: dict[tuple[str, str], list[InventoryBatchORM]] = {}
    for b in snapshot.batches:
        if facility_id and b.facility_id != facility_id:
            continue
        if medicine_id and b.medicine_id != medicine_id:
            continue
        grouped.setdefault((b.facility_id, b.medicine_id), []).append(b)

    rows: list[InventoryRowOut] = []
    for (f_id, m_id), pair_batches in sorted(grouped.items()):
        fac = snapshot.facilities[f_id]
        med = snapshot.medicines[m_id]
        usable = 0
        expired = 0
        exp_soon = 0
        batch_outs: list[BatchOut] = []

        for b in sorted(pair_batches, key=lambda x: x.expiry_date):
            d_exp = days_between(settings.reference_date, b.expiry_date)
            is_exp = d_exp <= 0
            if is_exp:
                expired += b.qty
            else:
                usable += b.qty
                if d_exp <= settings.expiry_warning_window_days:
                    exp_soon += b.qty
            batch_outs.append(
                BatchOut(
                    batch_id=b.batch_id,
                    facility_id=f_id,
                    medicine_id=m_id,
                    qty=b.qty,
                    expiry_date=b.expiry_date,
                    unit_cost=b.unit_cost,
                    days_to_expiry=d_exp,
                    is_expired=is_exp,
                )
            )

        rows.append(
            InventoryRowOut(
                facility_id=f_id,
                facility_name=fac.name,
                medicine_id=m_id,
                medicine_name=med.name,
                usable_qty=usable,
                expired_qty=expired,
                expiring_soon_qty=exp_soon,
                batches=batch_outs,
            )
        )
    return rows


def get_forecast_detail(
    repo: MediSyncRepository,
    snapshot: NetworkSnapshot,
    facility_id: str,
    medicine_id: str,
    settings: Settings,
) -> ForecastDetailOut:
    """Return full forecast, 90d history, and batch timeline for one facility-medicine."""
    if facility_id not in snapshot.facilities or medicine_id not in snapshot.medicines:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown facility ({facility_id}) or medicine ({medicine_id}).",
        )

    if (facility_id, medicine_id) not in snapshot.forecasts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{medicine_id} is not stocked at {facility_id}.",
        )
    fc = snapshot.forecasts[(facility_id, medicine_id)]
    fac = snapshot.facilities[facility_id]
    med = snapshot.medicines[medicine_id]
    history = repo.get_history_pair(facility_id, medicine_id)[-90:]
    batches = [
        BatchOut(
            batch_id=b.batch_id,
            facility_id=b.facility_id,
            medicine_id=b.medicine_id,
            qty=b.qty,
            expiry_date=b.expiry_date,
            unit_cost=b.unit_cost,
            days_to_expiry=days_between(settings.reference_date, b.expiry_date),
            is_expired=b.expiry_date <= settings.reference_date,
        )
        for b in repo.list_batches(facility_id, medicine_id)
        if b.qty > 0
    ]

    return ForecastDetailOut(
        facility_id=facility_id,
        facility_name=fac.name,
        medicine_id=medicine_id,
        medicine_name=med.name,
        model_used=fc.model_used,
        mape=fc.mape,
        avg_daily_demand=fc.avg_daily_demand,
        on_hand_usable=fc.usable_stock,
        expired_qty=fc.expired_qty,
        days_of_cover=fc.days_of_cover,
        stockout_date=fc.stockout_date,
        risk_level=fc.risk_level,
        lead_time_days=fc.effective_lead_time_days,
        history=[HistoryPoint(date=h.date, qty=h.qty) for h in history],
        forecast=fc.forecast_points,
        batches=batches,
    )
