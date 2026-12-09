"""Network snapshot service functions."""

from __future__ import annotations

import gc
import threading
from dataclasses import dataclass

from app.config import Settings
from app.data.models import (
    FacilityORM,
    InventoryBatchORM,
    MedicineORM,
    SimulationStateORM,
    TransferProposalORM,
)
from app.data.repo import MediSyncRepository
from app.schemas import (
    ExpiryAlertOut,
    ProcurementRecommendationOut,
    RiskLevel,
    SimulationEventType,
    SimulationStateOut,
    StockoutAlertOut,
    TransferProposalOut,
    TransferStatus,
)
from app.services.expiry import BatchExpiryEvaluation, build_expiry_alerts
from app.services.forecast import ForecastResult, predict_stockout
from app.services.procurement import generate_procurement_plan
from app.services.redistribution import generate_redistribution_proposals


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
        summary = f"Active supplier delay: +{sim.extra_lead_time_days}d lead time ({scope})."
    return SimulationStateOut(
        active=True,
        event_type=SimulationEventType(sim.event_type) if sim.event_type else None,
        facility_id=sim.facility_id,
        medicine_id=sim.medicine_id,
        demand_multiplier=sim.demand_multiplier,
        extra_lead_time_days=sim.extra_lead_time_days,
        summary=summary,
    )


def proposal_to_schema(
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


def unique_proposal_ids(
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
        if fc.risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH) and fc.target_shortfall_units > 0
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
        generated = unique_proposal_ids(generated, decided_ids)
        if persist_transfers:
            repo.replace_pending_transfers(generated)
            existing_transfers = repo.list_transfers()
        else:
            existing_transfers = decided + generated

    transfer_schemas = [proposal_to_schema(t, facilities, medicines) for t in existing_transfers]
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
