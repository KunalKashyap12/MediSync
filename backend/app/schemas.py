"""Canonical Pydantic v2 domain and API schemas (single source of truth)."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    """Stockout risk classification tiers."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ExpiryAction(str, Enum):
    """Recommended mitigation actions for expiring batches."""

    TRANSFER = "TRANSFER"
    DISCOUNT_USE_FIRST = "DISCOUNT_USE_FIRST"
    RETURN_TO_SUPPLIER = "RETURN_TO_SUPPLIER"
    WRITE_OFF = "WRITE_OFF"


class TransferStatus(str, Enum):
    """Human-in-the-loop approval status for transfer proposals."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ProcurementUrgency(str, Enum):
    """Urgency classification for supplier purchase orders."""

    IMMEDIATE = "IMMEDIATE"
    SOON = "SOON"
    ROUTINE = "ROUTINE"


class ForecastModelType(str, Enum):
    """Forecasting model selected for a series."""

    HOLT_WINTERS = "HOLT_WINTERS"
    MOVING_AVERAGE = "MOVING_AVERAGE"


class SimulationEventType(str, Enum):
    """Supported what-if disruption scenarios."""

    DEMAND_SPIKE = "DEMAND_SPIKE"
    SUPPLIER_DELAY = "SUPPLIER_DELAY"


class UserRole(str, Enum):
    """Role-based access control tiers for demo auth."""

    NETWORK_ADMIN = "NETWORK_ADMIN"
    FACILITY_MANAGER = "FACILITY_MANAGER"
    PHARMACIST = "PHARMACIST"


class DonorExclusionReason(str, Enum):
    """Reasons why a candidate facility cannot supply a medicine transfer."""

    NO_SURPLUS = "NO_SURPLUS"
    COLD_CHAIN_UNSUPPORTED = "COLD_CHAIN_UNSUPPORTED"
    EXPIRY_INFEASIBLE = "EXPIRY_INFEASIBLE"
    BEYOND_MAX_DISTANCE = "BEYOND_MAX_DISTANCE"
    INSUFFICIENT_CAPACITY = "INSUFFICIENT_CAPACITY"


class UserOut(BaseModel):
    """Authenticated user profile returned by /auth endpoints."""

    id: str
    email: str
    name: str
    role: UserRole
    facility_id: str | None = None


class LoginRequest(BaseModel):
    """Email + password login payload."""

    email: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=1, max_length=128)


class DemoAccountOut(BaseModel):
    """Demo account entry for one-click fill in Login UI."""

    name: str
    email: str
    role: UserRole
    facility_id: str | None = None
    password: str


class AuditLogOut(BaseModel):
    """Audit trail entry for human-in-the-loop decisions and config changes."""

    id: int
    entity_type: str
    entity_id: str
    action: str
    actor: str
    actor_role: str
    details_json: str
    created_at: datetime


class ThresholdSettingsValues(BaseModel):
    """Validated operational thresholds merged from config defaults and DB overrides."""

    safety_stock_days: int = Field(ge=1, le=30)
    expiry_warning_window_days: int = Field(ge=7, le=180)
    forecast_horizon_days: int = Field(ge=7, le=90)
    max_transfer_distance_km: float = Field(ge=10.0, le=1000.0)
    transport_cost_per_km_per_unit: float = Field(ge=0.01, le=10.0)
    vehicle_capacity_units: int = Field(ge=10, le=2000)


class GeneralSettingsUpdate(BaseModel):
    """General application display and AI settings."""

    currency_symbol: str = Field(default="₹", min_length=1, max_length=4)
    ai_explanations_enabled: bool = True


class SettingsOut(BaseModel):
    """Merged settings view exposed to the frontend Settings page."""

    currency_symbol: str
    ai_explanations_enabled: bool
    gemini_configured: bool
    thresholds: ThresholdSettingsValues
    defaults: ThresholdSettingsValues
    seed_version: str
    last_recompute_at: datetime | None = None


class ErrorResponse(BaseModel):
    """Consistent API error envelope."""

    error: str
    detail: str
    code: int


class FacilityOut(BaseModel):
    """Healthcare facility node metadata."""

    id: str
    name: str
    facility_type: str
    lat: float
    lon: float
    storage_capacity: int
    cold_chain_capable: bool = True
    simulated: bool = True


class MedicineOut(BaseModel):
    """Essential medicine catalog entry."""

    id: str
    name: str
    generic_name: str
    category: str
    form: str
    strength: str
    unit: str
    pack_size: int
    unit_cost: float
    shelf_life_days: int
    lead_time_days: int
    cold_chain: bool
    criticality: Literal["essential", "standard"]
    is_critical: bool
    demo_tag: str | None = None
    simulated: bool = True


class BatchOut(BaseModel):
    """Inventory batch lot record."""

    batch_id: str
    facility_id: str
    medicine_id: str
    qty: int
    expiry_date: date
    unit_cost: float
    days_to_expiry: int
    is_expired: bool
    simulated: bool = True


class HistoryPoint(BaseModel):
    """Historical daily consumption observation."""

    date: date
    qty: float


class ForecastPoint(BaseModel):
    """Forecasted daily consumption with prediction interval."""

    date: date
    predicted: float
    lower: float
    upper: float


class ForecastDetailOut(BaseModel):
    """Detailed demand forecast, stock trajectory, and batch outlook."""

    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    model_used: ForecastModelType
    mape: float
    avg_daily_demand: float
    on_hand_usable: int
    expired_qty: int
    days_of_cover: float
    stockout_date: date | None
    risk_level: RiskLevel
    lead_time_days: int
    history: list[HistoryPoint]
    forecast: list[ForecastPoint]
    batches: list[BatchOut]
    simulated: bool = True


class StockoutAlertOut(BaseModel):
    """Predicted stockout risk alert for a facility-medicine pair."""

    alert_id: str
    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    usable_stock: int
    avg_daily_demand: float
    days_of_cover: float
    stockout_date: date | None
    lead_time_days: int
    safety_stock_days: int
    risk_level: RiskLevel
    shortfall_units: int
    mape: float
    model_used: ForecastModelType
    simulated: bool = True


class ExpiryAlertOut(BaseModel):
    """Batch-level expiry risk intelligence item."""

    alert_id: str
    batch_id: str
    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    qty: int
    unit_cost: float
    expiry_date: date
    days_to_expiry: int
    projected_consumption_before_expiry: float
    at_risk_qty: int
    at_risk_value: float
    recommended_action: ExpiryAction
    value_saved_est: float
    simulated: bool = True


class TransferProposalOut(BaseModel):
    """Human-approved inter-facility redistribution proposal."""

    id: str
    from_facility_id: str
    from_facility_name: str
    to_facility_id: str
    to_facility_name: str
    medicine_id: str
    medicine_name: str
    batch_id: str
    qty: int
    distance_km: float
    est_cost: float
    stockout_averted_days: float
    waste_avoided_units: int
    waste_avoided_value: float
    confidence: float
    status: TransferStatus
    alert_id: str
    created_at: datetime
    decided_at: datetime | None = None
    decided_by: str | None = None
    simulated: bool = True


class TransferDecisionRequest(BaseModel):
    """Request body for approving or rejecting a transfer proposal."""

    decided_by: str = Field(default="Network Coordinator", min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=300)


class TransferDecisionResponse(BaseModel):
    """Result of a human-in-the-loop transfer decision."""

    proposal: TransferProposalOut
    audit_log_id: int
    message: str


class ProcurementRecommendationOut(BaseModel):
    """Netted supplier procurement plan row."""

    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    on_hand_usable: int
    in_transit_qty: int
    redistribution_inflow_qty: int
    forecast_demand_window: float
    safety_stock_units: float
    recommended_qty: int
    pack_size: int
    estimated_cost: float
    lead_time_days: int
    days_of_cover: float
    urgency: ProcurementUrgency
    covered_by_redistribution: bool
    simulated: bool = True


class ExplanationFacts(BaseModel):
    """Structured deterministic facts backing every explanation."""

    alert_id: str
    alert_type: Literal["STOCKOUT", "EXPIRY", "TRANSFER"]
    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    cause_drivers: list[str]
    metrics: dict[str, float | int | str]
    affected_facilities: list[str]
    recommended_action: str
    alternatives: list[str]
    expected_impact: str


class ExplanationOut(BaseModel):
    """Grounded explanation paired with its source facts JSON."""

    alert_id: str
    facts: ExplanationFacts
    explanation_text: str
    source: Literal["template", "gemini"]
    validated: bool
    simulated: bool = True


class HeatmapCell(BaseModel):
    """Facility x Medicine risk matrix cell."""

    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    days_of_cover: float
    risk_level: RiskLevel
    usable_stock: int
    stocked: bool = True


class InventoryRowOut(BaseModel):
    """Aggregated facility-medicine inventory with underlying FEFO batches."""

    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    usable_qty: int
    expired_qty: int
    expiring_soon_qty: int
    batches: list[BatchOut]
    simulated: bool = True


class SimulationRequest(BaseModel):
    """Request to inject or reset a simulated network disruption."""

    event_type: SimulationEventType = SimulationEventType.DEMAND_SPIKE
    facility_id: str | None = None
    medicine_id: str | None = None
    demand_multiplier: float = Field(default=1.4, ge=0.5, le=5.0)
    extra_lead_time_days: int = Field(default=0, ge=0, le=30)
    reset: bool = False


class SimulationStateOut(BaseModel):
    """Current active scenario simulation parameters."""

    active: bool
    event_type: SimulationEventType | None = None
    facility_id: str | None = None
    medicine_id: str | None = None
    demand_multiplier: float = 1.0
    extra_lead_time_days: int = 0
    summary: str


class SimulationScopeLineOut(BaseModel):
    """Per-line before/after impact within the selected simulation scope."""

    facility_id: str
    facility_name: str
    medicine_id: str
    medicine_name: str
    before_days_of_cover: float
    after_days_of_cover: float
    before_daily_demand: float
    after_daily_demand: float
    before_risk: RiskLevel
    after_risk: RiskLevel


class SimulationComparisonOut(BaseModel):
    """Baseline vs active scenario comparison computed in the same request."""

    before_at_risk: int
    after_at_risk: int
    before_critical: int
    after_critical: int
    before_transfers: int
    after_transfers: int
    before_order_qty: int
    after_order_qty: int
    scope_label: str = "Network"
    scope_lines_count: int = 0
    before_min_cover_days: float | None = None
    after_min_cover_days: float | None = None
    before_scope_daily_demand: float = 0.0
    after_scope_daily_demand: float = 0.0
    affected_lines: list[SimulationScopeLineOut] = Field(default_factory=list)
    new_critical_items: list[StockoutAlertOut] = Field(default_factory=list)


class DashboardSummaryOut(BaseModel):
    """Top-level network dashboard KPIs, heatmap, and priority alerts."""

    at_risk_medicines_count: int
    critical_alerts_count: int
    expiring_value_total: float
    proposed_transfers_count: int
    pending_transfers_count: int
    shortages_covered_by_transfers_count: int = 0
    projected_waste_avoided_value: float
    projected_waste_avoided_units: int
    avg_backtest_mape: float
    currency_symbol: str = "₹"
    facilities: list[FacilityOut]
    medicines: list[MedicineOut]
    heatmap: list[HeatmapCell]
    top_stockout_alerts: list[StockoutAlertOut]
    top_expiry_alerts: list[ExpiryAlertOut]
    active_simulation: SimulationStateOut
    simulation_comparison: SimulationComparisonOut | None = None
    simulated: bool = True


class PaginatedStockoutAlerts(BaseModel):
    items: list[StockoutAlertOut]
    total: int
    page: int
    page_size: int


class PaginatedExpiryAlerts(BaseModel):
    items: list[ExpiryAlertOut]
    total: int
    page: int
    page_size: int


class PaginatedInventory(BaseModel):
    items: list[InventoryRowOut]
    total: int
    page: int
    page_size: int


class PaginatedTransfers(BaseModel):
    items: list[TransferProposalOut]
    total: int
    page: int
    page_size: int


class NearbySourceCandidateOut(BaseModel):
    """Candidate donor facility evaluated for supplying a medicine to a target receiver."""

    facility_id: str
    name: str
    lat: float
    lon: float
    distance_km: float
    est_travel_min: float
    surplus_qty: int
    nearest_usable_expiry: date | None = None
    cold_chain_ok: bool
    eligible: bool
    exclusion_reason: DonorExclusionReason | None = None
    is_recommended: bool
    recommended_transfer_id: str | None = None
    recommended_qty: int | None = None
    feasible_transfer_qty: int = 0
    simulated: bool = True


class NearbySourcesResponse(BaseModel):
    """All candidate donor stockists ranked for a target receiver and medicine."""

    receiver_facility_id: str
    receiver_name: str
    medicine_id: str
    medicine_name: str
    distance_rings_km: list[float]
    candidates: list[NearbySourceCandidateOut]
    simulated: bool = True


class CreateTransferProposalRequest(BaseModel):
    """Request payload to create a human-reviewed transfer proposal from a candidate source."""

    from_facility_id: str
    to_facility_id: str
    medicine_id: str
    qty: int | None = Field(default=None, ge=1)


class PaginatedProcurement(BaseModel):
    items: list[ProcurementRecommendationOut]
    total: int
    page: int
    page_size: int
