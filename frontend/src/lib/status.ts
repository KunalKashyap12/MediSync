import type {
  ExpiryAction,
  ProcurementUrgency,
  RiskLevel,
  TransferStatus,
} from "../types/domain";

export type StatusKey =
  | RiskLevel
  | "SAFE"
  | "WATCH"
  | "INFO"
  | TransferStatus
  | ProcurementUrgency
  | ExpiryAction
  | "SIMULATED"
  | "COVERED"
  | "TRANSFER";

export interface StatusStyle {
  label: string;
  dotClass: string;
  badgeClass: string;
  capsuleClass: string;
  barClass: string;
  strokeVar: string;
  cellClass: string;
  iconChipClass: string;
}

const CRITICAL_STYLE: StatusStyle = {
  label: "Critical",
  dotClass: "bg-critical",
  badgeClass: "bg-critical-bg text-critical",
  capsuleClass: "bg-critical ring-2 ring-critical ring-offset-2 ring-offset-surface",
  barClass: "bg-critical",
  strokeVar: "var(--ms-critical-text)",
  cellClass: "bg-critical-bg text-critical",
  iconChipClass: "bg-critical-bg text-critical",
};

const HIGH_STYLE: StatusStyle = {
  label: "High",
  dotClass: "bg-high",
  badgeClass: "bg-high-bg text-high",
  capsuleClass: "bg-high",
  barClass: "bg-high",
  strokeVar: "var(--ms-high-text)",
  cellClass: "bg-high-bg text-high",
  iconChipClass: "bg-high-bg text-high",
};

const WATCH_STYLE: StatusStyle = {
  label: "Watch",
  dotClass: "bg-watch",
  badgeClass: "bg-watch-bg text-watch",
  capsuleClass: "bg-watch",
  barClass: "bg-watch",
  strokeVar: "var(--ms-watch-text)",
  cellClass: "bg-watch-bg text-watch",
  iconChipClass: "bg-watch-bg text-watch",
};

const SAFE_STYLE: StatusStyle = {
  label: "Safe",
  dotClass: "bg-safe",
  badgeClass: "bg-safe-bg text-safe",
  capsuleClass: "border border-safe bg-transparent",
  barClass: "bg-safe",
  strokeVar: "var(--ms-safe-text)",
  cellClass: "bg-safe-bg text-safe",
  iconChipClass: "bg-safe-bg text-safe",
};

const TRANSFER_STYLE: StatusStyle = {
  label: "Transfer",
  dotClass: "bg-forest",
  badgeClass: "bg-mint-soft text-forest-text",
  capsuleClass: "bg-forest",
  barClass: "bg-forest",
  strokeVar: "var(--ms-forest)",
  cellClass: "bg-mint-soft text-forest-text",
  iconChipClass: "bg-mint-soft text-forest-text",
};

export const STATUS_MAP: Record<StatusKey, StatusStyle> = {
  CRITICAL: CRITICAL_STYLE,
  IMMEDIATE: { ...CRITICAL_STYLE, label: "Immediate" },
  WRITE_OFF: { ...CRITICAL_STYLE, label: "Write off" },
  REJECTED: { ...CRITICAL_STYLE, label: "Rejected" },

  HIGH: HIGH_STYLE,
  SOON: { ...HIGH_STYLE, label: "Soon" },
  DISCOUNT_USE_FIRST: { ...HIGH_STYLE, label: "Use first" },
  PENDING: { ...HIGH_STYLE, label: "Pending" },

  MEDIUM: WATCH_STYLE,
  WATCH: WATCH_STYLE,
  INFO: WATCH_STYLE,
  RETURN_TO_SUPPLIER: { ...WATCH_STYLE, label: "Return to supplier" },
  ROUTINE: { ...WATCH_STYLE, label: "Routine" },
  SIMULATED: { ...WATCH_STYLE, label: "Simulated data" },

  TRANSFER: TRANSFER_STYLE,

  LOW: SAFE_STYLE,
  SAFE: SAFE_STYLE,
  APPROVED: { ...SAFE_STYLE, label: "Approved" },
  COVERED: { ...SAFE_STYLE, label: "Covered by transfer" },
};

export function getStatusStyle(key: StatusKey): StatusStyle {
  return STATUS_MAP[key] ?? WATCH_STYLE;
}
