"""Versioned /api/v1 REST endpoints (thin layer delegating to services)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.data.repo import MediSyncRepository, get_db
from app.schemas import (
    AuditLogOut,
    CreateTransferProposalRequest,
    DashboardSummaryOut,
    ExplanationOut,
    ForecastDetailOut,
    GeneralSettingsUpdate,
    NearbySourcesResponse,
    PaginatedExpiryAlerts,
    PaginatedInventory,
    PaginatedProcurement,
    PaginatedStockoutAlerts,
    PaginatedTransfers,
    RiskLevel,
    SettingsOut,
    SimulationRequest,
    ThresholdSettingsValues,
    TransferDecisionRequest,
    TransferDecisionResponse,
    TransferProposalOut,
    TransferStatus,
    UserOut,
    UserRole,
)
from app.services.alert_explanations import explain_alert
from app.services.auth import require_role
from app.services.network_snapshot import compute_network_snapshot
from app.services.network_views import (
    build_dashboard_summary,
    build_inventory_rows,
    get_forecast_detail,
)
from app.services.settings_service import SettingsService
from app.services.simulation import apply_simulation
from app.services.transfers import (
    create_transfer_proposal,
    decide_transfer,
    get_nearby_sources,
)

router = APIRouter()

_ALL_ROLES = (
    UserRole.NETWORK_ADMIN,
    UserRole.FACILITY_MANAGER,
    UserRole.PHARMACIST,
)


def _paginate(items: list, page: int, page_size: int) -> tuple[list, int]:
    total = len(items)
    start = (page - 1) * page_size
    return items[start : start + page_size], total


def _eff(db: Session, settings: Settings) -> Settings:
    return SettingsService(db, settings).get_effective_settings()


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DashboardSummaryOut:
    """Return network KPIs, risk heatmap, and top stockout/expiry alerts."""
    eff = _eff(db, settings)
    snapshot = compute_network_snapshot(MediSyncRepository(db), eff)
    return build_dashboard_summary(snapshot, eff.currency_symbol)


@router.get("/alerts/stockouts", response_model=PaginatedStockoutAlerts)
def list_stockout_alerts(
    risk_level: RiskLevel | None = None,
    facility_id: str | None = None,
    medicine_id: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedStockoutAlerts:
    """List predicted stockout alerts with filtering and pagination."""
    snapshot = compute_network_snapshot(MediSyncRepository(db), _eff(db, settings))
    filtered = [
        a
        for a in snapshot.stockout_alerts
        if (risk_level is None or a.risk_level == risk_level)
        and (facility_id is None or a.facility_id == facility_id)
        and (medicine_id is None or a.medicine_id == medicine_id)
    ]
    paged, total = _paginate(filtered, page, page_size)
    return PaginatedStockoutAlerts(items=paged, total=total, page=page, page_size=page_size)


@router.get("/alerts/expiry", response_model=PaginatedExpiryAlerts)
def list_expiry_alerts(
    facility_id: str | None = None,
    medicine_id: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedExpiryAlerts:
    """List batch-level expiry risks ranked by estimated value saved."""
    snapshot = compute_network_snapshot(MediSyncRepository(db), _eff(db, settings))
    filtered = [
        a
        for a in snapshot.expiry_alerts
        if (facility_id is None or a.facility_id == facility_id)
        and (medicine_id is None or a.medicine_id == medicine_id)
    ]
    paged, total = _paginate(filtered, page, page_size)
    return PaginatedExpiryAlerts(items=paged, total=total, page=page, page_size=page_size)


@router.get("/inventory", response_model=PaginatedInventory)
def list_inventory(
    facility_id: str | None = None,
    medicine_id: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedInventory:
    """List facility-medicine inventory balances with underlying FEFO batches."""
    eff = _eff(db, settings)
    snapshot = compute_network_snapshot(MediSyncRepository(db), eff)
    rows = build_inventory_rows(snapshot, eff, facility_id=facility_id, medicine_id=medicine_id)
    paged, total = _paginate(rows, page, page_size)
    return PaginatedInventory(items=paged, total=total, page=page, page_size=page_size)


@router.get("/forecast/{facility_id}/{medicine_id}", response_model=ForecastDetailOut)
def get_facility_medicine_forecast(
    facility_id: str,
    medicine_id: str,
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ForecastDetailOut:
    """Return 90-day history, horizon forecast with intervals, and FEFO batches."""
    repo = MediSyncRepository(db)
    eff = _eff(db, settings)
    snapshot = compute_network_snapshot(repo, eff)
    return get_forecast_detail(repo, snapshot, facility_id, medicine_id, eff)


@router.get("/transfers", response_model=PaginatedTransfers)
def list_transfers(
    status_filter: TransferStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedTransfers:
    """List redistribution transfer proposals."""
    snapshot = compute_network_snapshot(MediSyncRepository(db), _eff(db, settings))
    filtered = [t for t in snapshot.transfers if status_filter is None or t.status == status_filter]
    paged, total = _paginate(filtered, page, page_size)
    return PaginatedTransfers(items=paged, total=total, page=page, page_size=page_size)


@router.get("/transfers/nearby", response_model=NearbySourcesResponse)
def list_nearby_transfer_sources(
    facility_id: str = Query(..., min_length=1),
    medicine_id: str = Query(..., min_length=1),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> NearbySourcesResponse:
    """List all other facilities stocking a medicine, ranked by eligibility and distance."""
    eff = _eff(db, settings)
    snapshot = compute_network_snapshot(MediSyncRepository(db), eff)
    return get_nearby_sources(snapshot, facility_id, medicine_id, eff)


@router.post("/transfers", response_model=TransferProposalOut)
def propose_transfer(
    body: CreateTransferProposalRequest,
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN, UserRole.FACILITY_MANAGER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TransferProposalOut:
    """Create a pending transfer proposal from an eligible nearby source."""
    return create_transfer_proposal(
        MediSyncRepository(db),
        body,
        _eff(db, settings),
        acting_user=user,
    )


@router.post("/transfers/generate", response_model=PaginatedTransfers)
def generate_transfers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN, UserRole.FACILITY_MANAGER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedTransfers:
    """Re-solve min-cost redistribution optimization and persist fresh pending proposals."""
    snapshot = compute_network_snapshot(
        MediSyncRepository(db), _eff(db, settings), force_refresh=True, regenerate_transfers=True
    )
    paged, total = _paginate(snapshot.transfers, page, page_size)
    return PaginatedTransfers(items=paged, total=total, page=page, page_size=page_size)


@router.post("/transfers/{transfer_id}/approve", response_model=TransferDecisionResponse)
def approve_transfer(
    transfer_id: str,
    body: TransferDecisionRequest | None = None,
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN, UserRole.FACILITY_MANAGER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TransferDecisionResponse:
    """Approve a pending transfer proposal, updating simulated inventory and audit log."""
    return decide_transfer(
        MediSyncRepository(db),
        transfer_id,
        TransferStatus.APPROVED,
        body or TransferDecisionRequest(decided_by=user.name),
        _eff(db, settings),
        acting_user=user,
    )


@router.post("/transfers/{transfer_id}/reject", response_model=TransferDecisionResponse)
def reject_transfer(
    transfer_id: str,
    body: TransferDecisionRequest | None = None,
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN, UserRole.FACILITY_MANAGER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TransferDecisionResponse:
    """Reject a pending transfer proposal and record an audit log entry."""
    return decide_transfer(
        MediSyncRepository(db),
        transfer_id,
        TransferStatus.REJECTED,
        body or TransferDecisionRequest(decided_by=user.name),
        _eff(db, settings),
        acting_user=user,
    )


@router.get("/procurement", response_model=PaginatedProcurement)
def list_procurement(
    facility_id: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedProcurement:
    """List netted procurement recommendations after accounting for redistribution inflows."""
    snapshot = compute_network_snapshot(MediSyncRepository(db), _eff(db, settings))
    filtered = [
        p for p in snapshot.procurement if facility_id is None or p.facility_id == facility_id
    ]
    paged, total = _paginate(filtered, page, page_size)
    return PaginatedProcurement(items=paged, total=total, page=page, page_size=page_size)


@router.get("/explain/{alert_id}", response_model=ExplanationOut)
def get_explanation(
    alert_id: str,
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ExplanationOut:
    """Return structured facts JSON and validated explanation for an alert or transfer."""
    eff = _eff(db, settings)
    snapshot = compute_network_snapshot(MediSyncRepository(db), eff)
    return explain_alert(snapshot, alert_id, eff)


@router.post("/simulate", response_model=DashboardSummaryOut)
def run_simulation(
    body: SimulationRequest,
    _user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN, UserRole.FACILITY_MANAGER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DashboardSummaryOut:
    """Inject or reset a simulated demand spike or supplier delay and recompute network."""
    return apply_simulation(MediSyncRepository(db), body, _eff(db, settings))


@router.get("/settings", response_model=SettingsOut)
def get_runtime_settings(
    _user: UserOut = Depends(require_role(*_ALL_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    """Return merged runtime settings and defaults."""
    return SettingsService(db, settings).get_settings_out()


@router.put("/settings/thresholds", response_model=SettingsOut)
def update_threshold_settings(
    body: ThresholdSettingsValues,
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    """Update operational thresholds and recompute network (NETWORK_ADMIN only)."""
    return SettingsService(db, settings).update_thresholds(body, user)


@router.post("/settings/thresholds/reset", response_model=SettingsOut)
def reset_threshold_settings(
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    """Reset thresholds to config.py defaults and recompute (NETWORK_ADMIN only)."""
    return SettingsService(db, settings).reset_thresholds(user)


@router.put("/settings/general", response_model=SettingsOut)
def update_general_settings(
    body: GeneralSettingsUpdate,
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    """Update backend currency symbol and AI explanation toggle (NETWORK_ADMIN only)."""
    return SettingsService(db, settings).update_general(body, user)


@router.post("/data/reseed", response_model=SettingsOut)
def reseed_simulated_data(
    user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    """Re-seed simulated database and recompute network (NETWORK_ADMIN only)."""
    return SettingsService(db, settings).reseed_data(user)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _user: UserOut = Depends(require_role(UserRole.NETWORK_ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    """List human-in-the-loop audit log entries (NETWORK_ADMIN only)."""
    rows = MediSyncRepository(db).list_audit_logs(limit=limit)
    return [
        AuditLogOut(
            id=r.id,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            action=r.action,
            actor=r.actor,
            actor_role=r.actor_role,
            details_json=r.details_json,
            created_at=r.created_at,
        )
        for r in rows
    ]
