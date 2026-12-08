"""Network intelligence orchestrator combining forecast, expiry, redistribution, procurement."""

from __future__ import annotations

import gc
import threading
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.config import Settings
from app.core.utils import days_between
from app.data.models import (
    FacilityORM,
    InventoryBatchORM,
    MedicineORM,
    SimulationStateORM,
    TransferProposalORM,
)
from app.data.repo import MediSyncRepository
from app.schemas import (
    BatchOut,
    CreateTransferProposalRequest,
    DashboardSummaryOut,
    ExpiryAlertOut,
    ExplanationFacts,
    ExplanationOut,
    FacilityOut,
    ForecastDetailOut,
    HeatmapCell,
    HistoryPoint,
    InventoryRowOut,
    MedicineOut,
    NearbySourcesResponse,
    ProcurementRecommendationOut,
    RiskLevel,
    SimulationComparisonOut,
    SimulationEventType,
    SimulationRequest,
    SimulationScopeLineOut,
    SimulationStateOut,
    StockoutAlertOut,
    TransferDecisionRequest,
    TransferDecisionResponse,
    TransferProposalOut,
    TransferStatus,
    UserOut,
    UserRole,
)
from app.services.expiry import (
    BatchExpiryEvaluation,
    build_expiry_alerts,
    compute_waste_reconciliation,
)
from app.services.explain import build_explanation
from app.services.forecast import ForecastResult, predict_stockout
from app.services.procurement import generate_procurement_plan
from app.services.redistribution import (
    build_transfer_proposal_from_arc,
    evaluate_donor_to_receiver,
    evaluate_nearby_sources,
    generate_redistribution_proposals,
)


@dataclass
class NetworkSnapshot:
    """Computed analytical state of the MediSync network."""

    facilities: dict[str, FacilityORM]
    medicines: dict[str, MedicineORM]
    batches: list[InventoryBatchORM]
    forecasts: dict[tuple[str, str], ForecastResult]
    stockout_alerts: list[StockoutAlertOut]
    expiry_alerts: list[ExpiryAlertOut]
    expiry_evals: dict[str, BatchExpiryEvaluation]
    transfers: list[TransferProposalOut]
    procurement: list[ProcurementRecommendationOut]
    simulation: SimulationStateOut


_SNAPSHOT_CACHE: dict[str, NetworkSnapshot] = {}
_CACHE_LOCK = threading.Lock()


def invalidate_snapshot_cache(db_url: str | None = None) -> None:
    """Clear cached network snapshots after mutations or simulations."""
    if db_url is None:
        _SNAPSHOT_CACHE.clear()
    else:
        _SNAPSHOT_CACHE.pop(db_url, None)


def _sim_to_schema(
    sim: SimulationStateORM,
    facilities: dict[str, FacilityORM] | None = None,
    medicines: dict[str, MedicineORM] | None = None,
) -> SimulationStateOut:
    if not sim.active:
        return SimulationStateOut(
            active=False,
            summary="Baseline network state (no disruption injected).",
        )
    fac_label = (
        facilities[sim.facility_id].name
        if sim.facility_id and facilities and sim.facility_id in facilities
        else (sim.facility_id or "All facilities")
    )
    med_label = (
        medicines[sim.medicine_id].name
        if sim.medicine_id and medicines and sim.medicine_id in medicines
        else (sim.medicine_id or "All medicines")
    )
    scope = f"{fac_label} / {med_label}"
    if sim.event_type == SimulationEventType.DEMAND_SPIKE.value:
        pct = round((sim.demand_multiplier - 1.0) * 100)
        summary = f"Active outbreak spike: +{pct}% demand ({scope})."
    else:
        summary = (
            f"Active supplier delay: +{sim.extra_lead_time_days}d lead time ({scope})."
        )
    return SimulationStateOut(
        active=True,
        event_type=SimulationEventType(sim.event_type) if sim.event_type else None,
        facility_id=sim.facility_id,
        medicine_id=sim.medicine_id,
        demand_multiplier=sim.demand_multiplier,
        extra_lead_time_days=sim.extra_lead_time_days,
        summary=summary,
    )


def _proposal_to_schema(
    row: TransferProposalORM,
    facilities: dict[str, FacilityORM],
    medicines: dict[str, MedicineORM],
) -> TransferProposalOut:
    return TransferProposalOut(
        id=row.id,
        from_facility_id=row.from_facility_id,
        from_facility_name=facilities[row.from_facility_id].name,
        to_facility_id=row.to_facility_id,
        to_facility_name=facilities[row.to_facility_id].name,
        medicine_id=row.medicine_id,
        medicine_name=medicines[row.medicine_id].name,
        batch_id=row.batch_id,
        qty=row.qty,
        distance_km=row.distance_km,
        est_cost=row.est_cost,
        stockout_averted_days=row.stockout_averted_days,
        waste_avoided_units=row.waste_avoided_units,
        waste_avoided_value=row.waste_avoided_value,
        confidence=row.confidence,
        status=TransferStatus(row.status),
        alert_id=row.alert_id,
        created_at=row.created_at,
        decided_at=row.decided_at,
        decided_by=row.decided_by,
    )


def _unique_proposal_ids(
    proposals: list[TransferProposalORM],
    existing_decided_ids: set[str],
) -> list[TransferProposalORM]:
    """Ensure newly generated pending transfer IDs never collide with decided historical rows."""
    for idx, prop in enumerate(proposals):
        candidate = prop.id
        suffix = 1
        while candidate in existing_decided_ids:
            suffix += 1
            candidate = f"{prop.id}-R{suffix}-{idx}"
        prop.id = candidate
    return proposals


def compute_network_snapshot(
    repo: MediSyncRepository,
    settings: Settings,
    *,
    force_refresh: bool = False,
    regenerate_transfers: bool = False,
    sim_override: SimulationStateORM | None = None,
    persist_transfers: bool = True,
) -> NetworkSnapshot:
    """Compute or return cached network analytics snapshot."""
    cache_key = settings.database_url
    if (
        sim_override is None
        and persist_transfers
        and not force_refresh
        and not regenerate_transfers
        and cache_key in _SNAPSHOT_CACHE
    ):
        return _SNAPSHOT_CACHE[cache_key]

    with _CACHE_LOCK:
        if (
            sim_override is None
            and persist_transfers
            and not force_refresh
            and not regenerate_transfers
            and cache_key in _SNAPSHOT_CACHE
        ):
            return _SNAPSHOT_CACHE[cache_key]
        return _compute_network_snapshot_locked(
            repo,
            settings,
            force_refresh=force_refresh,
            regenerate_transfers=regenerate_transfers,
            sim_override=sim_override,
            persist_transfers=persist_transfers,
        )


def _compute_network_snapshot_locked(
    repo: MediSyncRepository,
    settings: Settings,
    *,
    force_refresh: bool = False,
    regenerate_transfers: bool = False,
    sim_override: SimulationStateORM | None = None,
    persist_transfers: bool = True,
) -> NetworkSnapshot:
    cache_key = settings.database_url

    facilities = {f.id: f for f in repo.list_facilities()}
    medicines = {m.id: m for m in repo.list_medicines()}
    batches = repo.list_batches()
    history_map = repo.get_history_values_grouped()
    in_transit_map = repo.get_in_transit_map()
    sim_orm = sim_override if sim_override is not None else repo.get_simulation_state()
    sim_out = _sim_to_schema(sim_orm, facilities, medicines)

    batches_by_pair: dict[tuple[str, str], list[InventoryBatchORM]] = {}
    for b in batches:
        batches_by_pair.setdefault((b.facility_id, b.medicine_id), []).append(b)

    forecasts: dict[tuple[str, str], ForecastResult] = {}
    stockout_alerts: list[StockoutAlertOut] = []

    for f_id, fac in facilities.items():
        for m_id, med in medicines.items():
            pair_batches = batches_by_pair.get((f_id, m_id), [])
            usable_stock = sum(
                b.qty for b in pair_batches if b.expiry_date > settings.reference_date
            )
            expired_qty = sum(
                b.qty for b in pair_batches if b.expiry_date <= settings.reference_date
            )
            hist_vals = history_map.get((f_id, m_id), [])
            if not hist_vals and not pair_batches:
                continue

            matches_sim = sim_orm.active and (
                (sim_orm.facility_id is None or sim_orm.facility_id == f_id)
                and (sim_orm.medicine_id is None or sim_orm.medicine_id == m_id)
            )
            mult = sim_orm.demand_multiplier if matches_sim else 1.0
            extra_lt = sim_orm.extra_lead_time_days if matches_sim else 0

            fc = predict_stockout(
                facility_id=f_id,
                medicine_id=m_id,
                history_values=hist_vals,
                usable_stock=usable_stock,
                expired_qty=expired_qty,
                lead_time_days=med.lead_time_days,
                settings=settings,
                demand_multiplier=mult,
                extra_lead_time_days=extra_lt,
            )
            forecasts[(f_id, m_id)] = fc

            if fc.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH, RiskLevel.MEDIUM):
                stockout_alerts.append(
                    StockoutAlertOut(
                        alert_id=f"STK-{f_id}-{m_id}",
                        facility_id=f_id,
                        facility_name=fac.name,
                        medicine_id=m_id,
                        medicine_name=med.name,
                        usable_stock=fc.usable_stock,
                        avg_daily_demand=fc.avg_daily_demand,
                        days_of_cover=fc.days_of_cover,
                        stockout_date=fc.stockout_date,
                        lead_time_days=fc.effective_lead_time_days,
                        safety_stock_days=settings.safety_stock_days,
                        risk_level=fc.risk_level,
                        shortfall_units=fc.target_shortfall_units,
                        mape=fc.mape,
                        model_used=fc.model_used,
                    )
                )

    risk_order = {
        RiskLevel.CRITICAL: 0,
        RiskLevel.HIGH: 1,
        RiskLevel.MEDIUM: 2,
        RiskLevel.LOW: 3,
    }
    stockout_alerts.sort(
        key=lambda a: (risk_order[a.risk_level], a.days_of_cover, -a.shortfall_units)
    )

    deficit_medicines = {
        fc.medicine_id
        for fc in forecasts.values()
        if fc.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
        and fc.target_shortfall_units > 0
    }
    expiry_alerts, expiry_evals = build_expiry_alerts(
        batches=batches,
        forecasts=forecasts,
        facilities=facilities,
        medicines=medicines,
        deficit_medicines=deficit_medicines,
        settings=settings,
    )

    existing_transfers = repo.list_transfers()
    if regenerate_transfers or len(existing_transfers) == 0:
        decided = [t for t in existing_transfers if t.status != "PENDING"]
        decided_ids = {t.id for t in decided}
        generated = generate_redistribution_proposals(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            forecasts=forecasts,
            expiry_evals=expiry_evals,
            settings=settings,
        )
        generated = _unique_proposal_ids(generated, decided_ids)
        if persist_transfers:
            repo.replace_pending_transfers(generated)
            existing_transfers = repo.list_transfers()
        else:
            existing_transfers = decided + generated

    transfer_schemas = [
        _proposal_to_schema(t, facilities, medicines) for t in existing_transfers
    ]
    procurement = generate_procurement_plan(
        facilities=facilities,
        medicines=medicines,
        forecasts=forecasts,
        in_transit_map=in_transit_map,
        pending_transfers=existing_transfers,
        settings=settings,
    )

    snapshot = NetworkSnapshot(
        facilities=facilities,
        medicines=medicines,
        batches=batches,
        forecasts=forecasts,
        stockout_alerts=stockout_alerts,
        expiry_alerts=expiry_alerts,
        expiry_evals=expiry_evals,
        transfers=transfer_schemas,
        procurement=procurement,
        simulation=sim_out,
    )
    if sim_override is None and persist_transfers:
        _SNAPSHOT_CACHE[cache_key] = snapshot
    gc.collect()
    return snapshot


def build_dashboard_summary(
    snapshot: NetworkSnapshot, currency_symbol: str = "₹"
) -> DashboardSummaryOut:
    """Assemble DashboardSummaryOut from the current NetworkSnapshot."""
    at_risk = [
        a
        for a in snapshot.stockout_alerts
        if a.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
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


def decide_transfer(
    repo: MediSyncRepository,
    transfer_id: str,
    decision: TransferStatus,
    req: TransferDecisionRequest,
    settings: Settings,
    acting_user: UserOut | None = None,
) -> TransferDecisionResponse:
    """Approve or reject a pending transfer proposal, updating simulated stock & audit log."""
    proposal = repo.get_transfer(transfer_id)
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transfer proposal {transfer_id} not found.",
        )
    if (
        acting_user is not None
        and acting_user.role == UserRole.FACILITY_MANAGER
        and acting_user.facility_id
        not in (proposal.from_facility_id, proposal.to_facility_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Facility managers may only decide transfers involving their own facility.",
        )
    if proposal.status != TransferStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Transfer proposal {transfer_id} already {proposal.status}.",
        )

    now_utc = datetime.now(timezone.utc)
    if decision == TransferStatus.APPROVED:
        src_batch = repo.db.get(InventoryBatchORM, proposal.batch_id)
        if src_batch is None or src_batch.qty < proposal.qty:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Source batch {proposal.batch_id} has insufficient stock.",
            )
        src_batch.qty -= proposal.qty
        dest_batch_id = f"{proposal.batch_id}-T-{proposal.to_facility_id.split('-')[-1]}"
        dest_batch = repo.db.get(InventoryBatchORM, dest_batch_id)
        if dest_batch is None:
            repo.db.add(
                InventoryBatchORM(
                    batch_id=dest_batch_id,
                    facility_id=proposal.to_facility_id,
                    medicine_id=proposal.medicine_id,
                    qty=proposal.qty,
                    expiry_date=src_batch.expiry_date,
                    unit_cost=src_batch.unit_cost,
                )
            )
        else:
            dest_batch.qty += proposal.qty

    actor_name = acting_user.name if acting_user else req.decided_by
    actor_role = acting_user.role.value if acting_user else UserRole.NETWORK_ADMIN.value

    proposal.status = decision.value
    proposal.decided_at = now_utc
    proposal.decided_by = f"{actor_name} ({actor_role})"

    audit = repo.write_audit_log(
        entity_type="TRANSFER",
        entity_id=proposal.id,
        action=decision.value,
        actor=actor_name,
        actor_role=actor_role,
        details={
            "from_facility_id": proposal.from_facility_id,
            "to_facility_id": proposal.to_facility_id,
            "medicine_id": proposal.medicine_id,
            "batch_id": proposal.batch_id,
            "qty": proposal.qty,
            "note": req.note,
        },
    )
    repo.db.commit()
    invalidate_snapshot_cache(settings.database_url)

    facilities = {f.id: f for f in repo.list_facilities()}
    medicines = {m.id: m for m in repo.list_medicines()}
    return TransferDecisionResponse(
        proposal=_proposal_to_schema(proposal, facilities, medicines),
        audit_log_id=audit.id,
        message=f"Transfer {proposal.id} {decision.value.lower()} by {actor_name} ({actor_role}).",
    )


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
    baseline_summary = build_dashboard_summary(
        baseline_snapshot, settings.currency_symbol
    )
    baseline_critical_ids = {
        a.alert_id
        for a in baseline_snapshot.stockout_alerts
        if a.risk_level == RiskLevel.CRITICAL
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
            min(line.before_days_of_cover for line in scope_lines)
            if scope_lines
            else None
        ),
        after_min_cover_days=(
            min(line.after_days_of_cover for line in scope_lines)
            if scope_lines
            else None
        ),
        before_scope_daily_demand=round(sum(before_demands), 2),
        after_scope_daily_demand=round(sum(after_demands), 2),
        affected_lines=scope_lines[:6],
        new_critical_items=[
            a
            for a in after_snapshot.stockout_alerts
            if a.risk_level == RiskLevel.CRITICAL
            and a.alert_id not in baseline_critical_ids
        ],
    )
    return after_summary


def explain_alert(
    snapshot: NetworkSnapshot,
    alert_id: str,
    settings: Settings,
) -> ExplanationOut:
    """Build structured facts JSON and grounded explanation for any alert or transfer ID."""
    for stk in snapshot.stockout_alerts:
        if stk.alert_id == alert_id:
            matching_trf = next(
                (t for t in snapshot.transfers if t.alert_id == alert_id), None
            )
            drivers = [
                f"Only {stk.days_of_cover} days of cover remaining "
                f"({stk.usable_stock} units on hand)",
                f"Forecast demand is {stk.avg_daily_demand} units/day "
                f"(30-day backtest MAPE {stk.mape}%)",
                f"Supplier lead time is {stk.lead_time_days} days plus "
                f"{stk.safety_stock_days} days safety buffer",
            ]
            if matching_trf:
                rec_action = (
                    f"Approve transfer of {matching_trf.qty} units from "
                    f"{matching_trf.from_facility_name} (batch {matching_trf.batch_id})"
                )
                impact = (
                    f"Averts {matching_trf.stockout_averted_days} days of stockout "
                    f"and saves {matching_trf.waste_avoided_units} expiring units "
                    f"({settings.currency_symbol}{matching_trf.waste_avoided_value:.2f})"
                )
                affected = [stk.facility_name, matching_trf.from_facility_name]
                alts = [
                    f"Place emergency supplier order ({stk.shortfall_units} units, "
                    f"{stk.lead_time_days}d lead time)"
                ]
            else:
                rec_action = (
                    f"Place urgent procurement order for {stk.shortfall_units} units"
                )
                impact = f"Covers {stk.lead_time_days + stk.safety_stock_days} days of demand"
                affected = [stk.facility_name]
                alts = ["Check neighboring facilities manually for partial stock sharing"]

            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="STOCKOUT",
                facility_id=stk.facility_id,
                facility_name=stk.facility_name,
                medicine_id=stk.medicine_id,
                medicine_name=stk.medicine_name,
                cause_drivers=drivers,
                metrics={
                    "usable_stock": stk.usable_stock,
                    "avg_daily_demand": stk.avg_daily_demand,
                    "days_of_cover": stk.days_of_cover,
                    "lead_time_days": stk.lead_time_days,
                    "safety_stock_days": stk.safety_stock_days,
                    "shortfall_units": stk.shortfall_units,
                    "mape_pct": stk.mape,
                },
                affected_facilities=affected,
                recommended_action=rec_action,
                alternatives=alts,
                expected_impact=impact,
            )
            return build_explanation(facts, settings)

    for exp in snapshot.expiry_alerts:
        if exp.alert_id == alert_id:
            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="EXPIRY",
                facility_id=exp.facility_id,
                facility_name=exp.facility_name,
                medicine_id=exp.medicine_id,
                medicine_name=exp.medicine_name,
                cause_drivers=[
                    f"Batch {exp.batch_id} has {exp.qty} units expiring in "
                    f"{exp.days_to_expiry} days ({exp.expiry_date.isoformat()})",
                    f"Projected FEFO consumption before expiry is "
                    f"{exp.projected_consumption_before_expiry} units",
                    f"{exp.at_risk_qty} units ({settings.currency_symbol}{exp.at_risk_value:.2f}) "
                    f"may expire unused",
                ],
                metrics={
                    "batch_qty": exp.qty,
                    "days_to_expiry": exp.days_to_expiry,
                    "projected_consumption": exp.projected_consumption_before_expiry,
                    "at_risk_qty": exp.at_risk_qty,
                    "at_risk_value": exp.at_risk_value,
                    "value_saved_est": exp.value_saved_est,
                },
                affected_facilities=[exp.facility_name],
                recommended_action=f"{exp.recommended_action.value} for batch {exp.batch_id}",
                alternatives=["Return to supplier if contract permits", "FEFO discount rotation"],
                expected_impact=(
                    f"Recovers estimated {settings.currency_symbol}{exp.value_saved_est:.2f} "
                    "in inventory value"
                ),
            )
            return build_explanation(facts, settings)

    for trf in snapshot.transfers:
        if trf.id == alert_id:
            batch_eval = snapshot.expiry_evals.get(trf.batch_id)
            days_to_exp = batch_eval.days_to_expiry if batch_eval else 0
            facts = ExplanationFacts(
                alert_id=alert_id,
                alert_type="TRANSFER",
                facility_id=trf.to_facility_id,
                facility_name=trf.to_facility_name,
                medicine_id=trf.medicine_id,
                medicine_name=trf.medicine_name,
                cause_drivers=[
                    f"{trf.to_facility_name} faces imminent stockout; {trf.from_facility_name} "
                    f"holds surplus batch {trf.batch_id}",
                    f"Transfer covers {trf.distance_km} km at estimated cost "
                    f"{settings.currency_symbol}{trf.est_cost:.2f}",
                    f"Batch {trf.batch_id} has {days_to_exp} days before expiry and passes "
                    "oldest-expiry-first consumption check",
                ],
                metrics={
                    "qty": trf.qty,
                    "distance_km": trf.distance_km,
                    "est_cost": trf.est_cost,
                    "stockout_averted_days": trf.stockout_averted_days,
                    "waste_avoided_units": trf.waste_avoided_units,
                    "waste_avoided_value": trf.waste_avoided_value,
                    "confidence": trf.confidence,
                    "batch_days_to_expiry": days_to_exp,
                    "expiry_check": "Passed — consumed before expiry",
                },
                affected_facilities=[trf.from_facility_name, trf.to_facility_name],
                recommended_action=(
                    f"Human approval to transfer {trf.qty} units from "
                    f"{trf.from_facility_name} to {trf.to_facility_name}"
                ),
                alternatives=["Emergency procurement from external supplier"],
                expected_impact=(
                    f"Averts {trf.stockout_averted_days} stockout days and prevents "
                    f"{trf.waste_avoided_units} units "
                    f"({settings.currency_symbol}{trf.waste_avoided_value:.2f}) of expiry waste"
                ),
            )
            return build_explanation(facts, settings)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Alert or transfer '{alert_id}' not found.",
    )


def get_nearby_sources(
    snapshot: NetworkSnapshot,
    facility_id: str,
    medicine_id: str,
    settings: Settings,
) -> NearbySourcesResponse:
    """Return all candidate donor stockists for a receiver facility and medicine."""
    if facility_id not in snapshot.facilities or medicine_id not in snapshot.medicines:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown facility ({facility_id}) or medicine ({medicine_id}).",
        )

    med = snapshot.medicines[medicine_id]
    receiver_fac = snapshot.facilities[facility_id]
    batches_by_fac: dict[str, list[InventoryBatchORM]] = {}
    for b in snapshot.batches:
        if b.medicine_id == medicine_id and b.qty > 0:
            batches_by_fac.setdefault(b.facility_id, []).append(b)

    forecasts_by_fac = {
        f_id: fc
        for (f_id, m_id), fc in snapshot.forecasts.items()
        if m_id == medicine_id
    }

    candidates = evaluate_nearby_sources(
        receiver_facility=receiver_fac,
        medicine=med,
        facilities=snapshot.facilities,
        batches_by_fac=batches_by_fac,
        forecasts_by_fac=forecasts_by_fac,
        expiry_evals=snapshot.expiry_evals,
        current_proposals=snapshot.transfers,
        settings=settings,
    )

    return NearbySourcesResponse(
        receiver_facility_id=receiver_fac.id,
        receiver_name=receiver_fac.name,
        medicine_id=med.id,
        medicine_name=med.name,
        distance_rings_km=list(settings.distance_rings_km),
        candidates=candidates,
    )


def create_transfer_proposal(
    repo: MediSyncRepository,
    req: CreateTransferProposalRequest,
    settings: Settings,
    acting_user: UserOut | None = None,
) -> TransferProposalOut:
    """Create a pending human-reviewed transfer proposal from an eligible candidate source."""
    if (
        acting_user is not None
        and acting_user.role == UserRole.FACILITY_MANAGER
        and acting_user.facility_id
        not in (req.from_facility_id, req.to_facility_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Facility managers may only propose transfers involving their own facility.",
        )

    if req.from_facility_id == req.to_facility_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source and receiving facilities must differ.",
        )

    snapshot = compute_network_snapshot(repo, settings)
    if (
        req.from_facility_id not in snapshot.facilities
        or req.to_facility_id not in snapshot.facilities
        or req.medicine_id not in snapshot.medicines
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown facility or medicine for transfer proposal.",
        )

    for existing in repo.list_transfers(status=TransferStatus.PENDING.value):
        if (
            existing.from_facility_id == req.from_facility_id
            and existing.to_facility_id == req.to_facility_id
            and existing.medicine_id == req.medicine_id
        ):
            return _proposal_to_schema(existing, snapshot.facilities, snapshot.medicines)

    med = snapshot.medicines[req.medicine_id]
    donor_fac = snapshot.facilities[req.from_facility_id]
    receiver_fac = snapshot.facilities[req.to_facility_id]
    donor_batches = [
        b
        for b in snapshot.batches
        if b.facility_id == req.from_facility_id
        and b.medicine_id == req.medicine_id
        and b.qty > 0
    ]
    receiver_batches = [
        b
        for b in snapshot.batches
        if b.facility_id == req.to_facility_id
        and b.medicine_id == req.medicine_id
        and b.qty > 0
    ]
    donor_fc = snapshot.forecasts.get((req.from_facility_id, req.medicine_id))
    receiver_fc = snapshot.forecasts.get((req.to_facility_id, req.medicine_id))
    receiver_deficit = receiver_fc.target_shortfall_units if receiver_fc else 0

    result = evaluate_donor_to_receiver(
        medicine=med,
        donor_facility=donor_fac,
        receiver_facility=receiver_fac,
        donor_fc=donor_fc,
        receiver_fc=receiver_fc,
        donor_batches=donor_batches,
        receiver_batches=receiver_batches,
        receiver_deficit=receiver_deficit,
        expiry_evals=snapshot.expiry_evals,
        settings=settings,
    )
    if not result.eligible or not result.arcs:
        reason = result.exclusion_reason.value if result.exclusion_reason else "INELIGIBLE"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Candidate source {req.from_facility_id} is ineligible ({reason}).",
        )

    arc = result.arcs[0]
    qty = min(req.qty, arc.max_qty) if req.qty is not None else arc.max_qty
    if qty < settings.min_transfer_qty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transfer quantity must be at least {settings.min_transfer_qty} units.",
        )

    proposal = build_transfer_proposal_from_arc(
        arc=arc,
        qty=qty,
        medicine=med,
        receiver_fc=receiver_fc,
        settings=settings,
    )
    existing_ids = {t.id for t in repo.list_transfers()}
    proposal = _unique_proposal_ids([proposal], existing_ids)[0]

    repo.db.add(proposal)
    actor_name = acting_user.name if acting_user else "Network Coordinator"
    actor_role = acting_user.role.value if acting_user else UserRole.NETWORK_ADMIN.value
    repo.write_audit_log(
        entity_type="TRANSFER",
        entity_id=proposal.id,
        action="PROPOSED",
        actor=actor_name,
        actor_role=actor_role,
        details={
            "from_facility_id": proposal.from_facility_id,
            "to_facility_id": proposal.to_facility_id,
            "medicine_id": proposal.medicine_id,
            "batch_id": proposal.batch_id,
            "qty": proposal.qty,
        },
    )
    repo.db.commit()
    invalidate_snapshot_cache(settings.database_url)
    return _proposal_to_schema(proposal, snapshot.facilities, snapshot.medicines)
