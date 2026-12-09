"""Simulation service functions."""

from __future__ import annotations

from fastapi import HTTPException, status

from app.config import Settings
from app.data.models import SimulationStateORM
from app.data.repo import MediSyncRepository
from app.schemas import (
    DashboardSummaryOut,
    RiskLevel,
    SimulationComparisonOut,
    SimulationRequest,
    SimulationScopeLineOut,
)
from app.services.network_snapshot import compute_network_snapshot, invalidate_snapshot_cache
from app.services.network_views import build_dashboard_summary


def apply_simulation(
    repo: MediSyncRepository,
    req: SimulationRequest,
    settings: Settings,
) -> DashboardSummaryOut:
    """Apply or reset a what-if simulation scenario and recompute proposals."""
    if req.reset:
        repo.save_simulation_state(
            active=False,
            event_type=None,
            facility_id=None,
            medicine_id=None,
            demand_multiplier=1.0,
            extra_lead_time_days=0,
        )
        invalidate_snapshot_cache(settings.database_url)
        snapshot = compute_network_snapshot(
            repo, settings, force_refresh=True, regenerate_transfers=True
        )
        return build_dashboard_summary(snapshot, settings.currency_symbol)

    if req.facility_id and repo.get_facility(req.facility_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Facility {req.facility_id} not found.",
        )
    if req.medicine_id and repo.get_medicine(req.medicine_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine {req.medicine_id} not found.",
        )

    untouched_baseline = SimulationStateORM(
        id=1,
        active=False,
        event_type=None,
        facility_id=None,
        medicine_id=None,
        demand_multiplier=1.0,
        extra_lead_time_days=0,
    )
    baseline_snapshot = compute_network_snapshot(
        repo,
        settings,
        force_refresh=True,
        regenerate_transfers=True,
        sim_override=untouched_baseline,
        persist_transfers=False,
    )
    baseline_summary = build_dashboard_summary(baseline_snapshot, settings.currency_symbol)
    baseline_critical_ids = {
        a.alert_id for a in baseline_snapshot.stockout_alerts if a.risk_level == RiskLevel.CRITICAL
    }

    repo.save_simulation_state(
        active=True,
        event_type=req.event_type.value,
        facility_id=req.facility_id,
        medicine_id=req.medicine_id,
        demand_multiplier=req.demand_multiplier,
        extra_lead_time_days=req.extra_lead_time_days,
    )

    invalidate_snapshot_cache(settings.database_url)
    after_snapshot = compute_network_snapshot(
        repo, settings, force_refresh=True, regenerate_transfers=True
    )
    after_summary = build_dashboard_summary(after_snapshot, settings.currency_symbol)

    scope_lines: list[SimulationScopeLineOut] = []
    before_demands: list[float] = []
    after_demands: list[float] = []
    for (f_id, m_id), after_fc in after_snapshot.forecasts.items():
        if req.facility_id and f_id != req.facility_id:
            continue
        if req.medicine_id and m_id != req.medicine_id:
            continue
        base_fc = baseline_snapshot.forecasts.get((f_id, m_id))
        if base_fc is None:
            continue
        before_demands.append(base_fc.avg_daily_demand)
        after_demands.append(after_fc.avg_daily_demand)
        scope_lines.append(
            SimulationScopeLineOut(
                facility_id=f_id,
                facility_name=after_snapshot.facilities[f_id].name,
                medicine_id=m_id,
                medicine_name=after_snapshot.medicines[m_id].name,
                before_days_of_cover=base_fc.days_of_cover,
                after_days_of_cover=after_fc.days_of_cover,
                before_daily_demand=base_fc.avg_daily_demand,
                after_daily_demand=after_fc.avg_daily_demand,
                before_risk=base_fc.risk_level,
                after_risk=after_fc.risk_level,
            )
        )

    scope_lines.sort(
        key=lambda x: (
            -(x.before_days_of_cover - x.after_days_of_cover),
            x.after_days_of_cover,
        )
    )
    fac_label = (
        after_snapshot.facilities[req.facility_id].name
        if req.facility_id and req.facility_id in after_snapshot.facilities
        else "All facilities"
    )
    med_label = (
        after_snapshot.medicines[req.medicine_id].name
        if req.medicine_id and req.medicine_id in after_snapshot.medicines
        else "All medicines"
    )

    after_summary.simulation_comparison = SimulationComparisonOut(
        before_at_risk=baseline_summary.at_risk_medicines_count,
        after_at_risk=after_summary.at_risk_medicines_count,
        before_critical=baseline_summary.critical_alerts_count,
        after_critical=after_summary.critical_alerts_count,
        before_transfers=baseline_summary.proposed_transfers_count,
        after_transfers=after_summary.proposed_transfers_count,
        before_order_qty=sum(p.recommended_qty for p in baseline_snapshot.procurement),
        after_order_qty=sum(p.recommended_qty for p in after_snapshot.procurement),
        scope_label=f"{fac_label} / {med_label}",
        scope_lines_count=len(scope_lines),
        before_min_cover_days=(
            min(line.before_days_of_cover for line in scope_lines) if scope_lines else None
        ),
        after_min_cover_days=(
            min(line.after_days_of_cover for line in scope_lines) if scope_lines else None
        ),
        before_scope_daily_demand=round(sum(before_demands), 2),
        after_scope_daily_demand=round(sum(after_demands), 2),
        affected_lines=scope_lines[:6],
        new_critical_items=[
            a
            for a in after_snapshot.stockout_alerts
            if a.risk_level == RiskLevel.CRITICAL and a.alert_id not in baseline_critical_ids
        ],
    )
    return after_summary
