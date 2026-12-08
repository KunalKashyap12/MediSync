/**
 * Domain types derived directly from the OpenAPI-generated schema (no hand-duplication).
 */
import type { components } from "./api.d.ts";

export type RiskLevel = components["schemas"]["RiskLevel"];
export type ExpiryAction = components["schemas"]["ExpiryAction"];
export type TransferStatus = components["schemas"]["TransferStatus"];
export type ProcurementUrgency = components["schemas"]["ProcurementUrgency"];
export type ForecastModelType = components["schemas"]["ForecastModelType"];
export type SimulationEventType = components["schemas"]["SimulationEventType"];

export type FacilityOut = components["schemas"]["FacilityOut"];
export type MedicineOut = components["schemas"]["MedicineOut"];
export type BatchOut = components["schemas"]["BatchOut"];
export type HistoryPoint = components["schemas"]["HistoryPoint"];
export type ForecastPoint = components["schemas"]["ForecastPoint"];
export type ForecastDetailOut = components["schemas"]["ForecastDetailOut"];
export type StockoutAlertOut = components["schemas"]["StockoutAlertOut"];
export type ExpiryAlertOut = components["schemas"]["ExpiryAlertOut"];
export type TransferProposalOut = components["schemas"]["TransferProposalOut"];
export type TransferDecisionRequest = components["schemas"]["TransferDecisionRequest"];
export type TransferDecisionResponse = components["schemas"]["TransferDecisionResponse"];
export type ProcurementRecommendationOut = components["schemas"]["ProcurementRecommendationOut"];
export type ExplanationFacts = components["schemas"]["ExplanationFacts"];
export type ExplanationOut = components["schemas"]["ExplanationOut"];
export type HeatmapCell = components["schemas"]["HeatmapCell"];
export type InventoryRowOut = components["schemas"]["InventoryRowOut"];
export type SimulationRequest = components["schemas"]["SimulationRequest"];
export type SimulationStateOut = components["schemas"]["SimulationStateOut"];
export type SimulationScopeLineOut = components["schemas"]["SimulationScopeLineOut"];
export type SimulationComparisonOut = components["schemas"]["SimulationComparisonOut"];
export type DashboardSummaryOut = components["schemas"]["DashboardSummaryOut"];

export type PaginatedStockoutAlerts = components["schemas"]["PaginatedStockoutAlerts"];
export type PaginatedExpiryAlerts = components["schemas"]["PaginatedExpiryAlerts"];
export type PaginatedInventory = components["schemas"]["PaginatedInventory"];
export type PaginatedTransfers = components["schemas"]["PaginatedTransfers"];
export type PaginatedProcurement = components["schemas"]["PaginatedProcurement"];
export type DonorExclusionReason = components["schemas"]["DonorExclusionReason"];
export type NearbySourceCandidateOut = components["schemas"]["NearbySourceCandidateOut"];
export type NearbySourcesResponse = components["schemas"]["NearbySourcesResponse"];
export type CreateTransferProposalRequest =
  components["schemas"]["CreateTransferProposalRequest"];
export type UserRole = components["schemas"]["UserRole"];
export type UserOut = components["schemas"]["UserOut"];
export type LoginRequest = components["schemas"]["LoginRequest"];
export type DemoAccountOut = components["schemas"]["DemoAccountOut"];
export type AuditLogOut = components["schemas"]["AuditLogOut"];
export type ThresholdSettingsValues = components["schemas"]["ThresholdSettingsValues"];
export type GeneralSettingsUpdate = components["schemas"]["GeneralSettingsUpdate"];
export type SettingsOut = components["schemas"]["SettingsOut"];
