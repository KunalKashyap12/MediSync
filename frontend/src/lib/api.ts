import type {
  AuditLogOut,
  CreateTransferProposalRequest,
  DashboardSummaryOut,
  DemoAccountOut,
  ExplanationOut,
  ForecastDetailOut,
  GeneralSettingsUpdate,
  LoginRequest,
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
} from "../types/domain";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) message = err.detail;
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(message, res.status);
  }
  return (await res.json()) as T;
}

function qs(params: Record<string, string | number | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") {
      sp.set(k, String(v));
    }
  }
  const str = sp.toString();
  return str ? `?${str}` : "";
}

export const api = {
  getDashboardSummary: () =>
    requestJson<DashboardSummaryOut>("/api/v1/dashboard/summary"),

  getStockoutAlerts: (params?: {
    risk_level?: RiskLevel;
    facility_id?: string;
    medicine_id?: string;
    page?: number;
    page_size?: number;
  }) =>
    requestJson<PaginatedStockoutAlerts>(
      `/api/v1/alerts/stockouts${qs(params ?? {})}`
    ),

  getExpiryAlerts: (params?: {
    facility_id?: string;
    medicine_id?: string;
    page?: number;
    page_size?: number;
  }) =>
    requestJson<PaginatedExpiryAlerts>(
      `/api/v1/alerts/expiry${qs(params ?? {})}`
    ),

  getInventory: (params?: {
    facility_id?: string;
    medicine_id?: string;
    page?: number;
    page_size?: number;
  }) =>
    requestJson<PaginatedInventory>(`/api/v1/inventory${qs(params ?? {})}`),

  getForecastDetail: (facilityId: string, medicineId: string) =>
    requestJson<ForecastDetailOut>(
      `/api/v1/forecast/${encodeURIComponent(facilityId)}/${encodeURIComponent(medicineId)}`
    ),

  getTransfers: (params?: {
    status?: TransferStatus;
    page?: number;
    page_size?: number;
  }) =>
    requestJson<PaginatedTransfers>(`/api/v1/transfers${qs(params ?? {})}`),

  getNearbySources: (facilityId: string, medicineId: string) =>
    requestJson<NearbySourcesResponse>(
      `/api/v1/transfers/nearby${qs({ facility_id: facilityId, medicine_id: medicineId })}`
    ),

  createTransferProposal: (body: CreateTransferProposalRequest) =>
    requestJson<TransferProposalOut>("/api/v1/transfers", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  generateTransfers: () =>
    requestJson<PaginatedTransfers>("/api/v1/transfers/generate", {
      method: "POST",
    }),

  approveTransfer: (id: string, body?: TransferDecisionRequest) =>
    requestJson<TransferDecisionResponse>(
      `/api/v1/transfers/${encodeURIComponent(id)}/approve`,
      {
        method: "POST",
        body: JSON.stringify(body ?? { decided_by: "Network Coordinator" }),
      }
    ),

  rejectTransfer: (id: string, body?: TransferDecisionRequest) =>
    requestJson<TransferDecisionResponse>(
      `/api/v1/transfers/${encodeURIComponent(id)}/reject`,
      {
        method: "POST",
        body: JSON.stringify(body ?? { decided_by: "Network Coordinator" }),
      }
    ),

  getProcurement: (params?: {
    facility_id?: string;
    page?: number;
    page_size?: number;
  }) =>
    requestJson<PaginatedProcurement>(
      `/api/v1/procurement${qs(params ?? {})}`
    ),

  getExplanation: (alertId: string) =>
    requestJson<ExplanationOut>(
      `/api/v1/explain/${encodeURIComponent(alertId)}`
    ),

  runSimulation: (body: SimulationRequest) =>
    requestJson<DashboardSummaryOut>("/api/v1/simulate", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  login: (body: LoginRequest) =>
    requestJson<UserOut>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  logout: () =>
    requestJson<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
    }),

  getMe: () => requestJson<UserOut>("/api/v1/auth/me"),

  getDemoAccounts: () =>
    requestJson<DemoAccountOut[]>("/api/v1/auth/demo-accounts"),

  getAuditLogs: (limit = 100) =>
    requestJson<AuditLogOut[]>(`/api/v1/audit-logs?limit=${limit}`),

  getSettings: () => requestJson<SettingsOut>("/api/v1/settings"),

  updateThresholds: (body: ThresholdSettingsValues) =>
    requestJson<SettingsOut>("/api/v1/settings/thresholds", {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  resetThresholds: () =>
    requestJson<SettingsOut>("/api/v1/settings/thresholds/reset", {
      method: "POST",
    }),

  updateGeneralSettings: (body: GeneralSettingsUpdate) =>
    requestJson<SettingsOut>("/api/v1/settings/general", {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  reseedData: () =>
    requestJson<SettingsOut>("/api/v1/data/reseed", {
      method: "POST",
    }),
};
