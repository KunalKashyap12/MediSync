import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield } from "lucide-react";

import { AuditLogTable } from "../components/AuditLogTable";
import {
  Button,
  PageHeader,
  Segmented,
  SkeletonCard,
  StatusBadge,
  Surface,
  Switch,
  Table,
  type TableColumn,
} from "../components/ui";
import { api } from "../lib/api";
import { COPY } from "../lib/copy";
import { formatNumber } from "../lib/format";
import {
  usePreferences,
  type DateFormatOption,
  type TextSizeOption,
} from "../lib/preferences";
import type {
  FacilityOut,
  ThresholdSettingsValues,
  UserOut,
} from "../types/domain";

type SettingsTab = "general" | "thresholds" | "network" | "data";

interface SettingsViewProps {
  user: UserOut;
  facilities: FacilityOut[];
}

export function SettingsView({ user, facilities }: SettingsViewProps) {
  const queryClient = useQueryClient();
  const { prefs, updatePrefs } = usePreferences();
  const [activeTab, setActiveTab] = useState<SettingsTab>("general");
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<"reseed" | "resetWhatIf" | null>(null);

  const isAdmin = user.role === "NETWORK_ADMIN";

  const settingsQuery = useQuery({
    queryKey: ["runtime-settings"],
    queryFn: api.getSettings,
  });

  const [form, setForm] = useState<ThresholdSettingsValues | null>(null);

  useEffect(() => {
    if (settingsQuery.data) {
      setForm(settingsQuery.data.thresholds);
    }
  }, [settingsQuery.data]);

  const invalidateNetwork = () => {
    void queryClient.invalidateQueries({ queryKey: ["runtime-settings"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["transfers"] });
    void queryClient.invalidateQueries({ queryKey: ["transfers-nearby"] });
    void queryClient.invalidateQueries({ queryKey: ["procurement"] });
    void queryClient.invalidateQueries({ queryKey: ["forecast"] });
    void queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
  };

  const saveGeneralMut = useMutation({
    mutationFn: api.updateGeneralSettings,
    onSuccess: () => {
      setNotice("Display preferences saved.");
      invalidateNetwork();
    },
  });

  const saveThresholdsMut = useMutation({
    mutationFn: api.updateThresholds,
    onSuccess: () => {
      setNotice("Operational thresholds updated and network recomputed.");
      invalidateNetwork();
    },
  });

  const resetThresholdsMut = useMutation({
    mutationFn: api.resetThresholds,
    onSuccess: (res) => {
      setForm(res.thresholds);
      setNotice("Thresholds reset to defaults and network recomputed.");
      invalidateNetwork();
    },
  });

  const reseedMut = useMutation({
    mutationFn: api.reseedData,
    onSuccess: () => {
      setConfirmAction(null);
      setNotice("Simulated dataset re-seeded and network recomputed.");
      invalidateNetwork();
    },
  });

  const resetWhatIfMut = useMutation({
    mutationFn: () =>
      api.runSimulation({
        event_type: "DEMAND_SPIKE",
        demand_multiplier: 1.0,
        extra_lead_time_days: 0,
        reset: true,
      }),
    onSuccess: () => {
      setConfirmAction(null);
      setNotice("What-if scenario reset to baseline.");
      invalidateNetwork();
    },
  });

  const networkCols: TableColumn<FacilityOut>[] = [
    {
      key: "name",
      header: "Facility",
      render: (f) => (
        <div>
          <div className="font-medium text-ink">{f.name}</div>
          <div className="text-minimum tabular-nums text-muted">{f.id}</div>
        </div>
      ),
    },
    { key: "type", header: "Type", render: (f) => f.facility_type },
    {
      key: "loc",
      header: "Coordinates",
      render: (f) => (
        <span className="tabular-nums text-muted">
          {f.lat.toFixed(4)}, {f.lon.toFixed(4)}
        </span>
      ),
    },
    {
      key: "cap",
      header: "Storage capacity",
      align: "right",
      render: (f) => `${formatNumber(f.storage_capacity)} u`,
    },
    {
      key: "cold",
      header: "Cold-chain storage",
      render: (f) =>
        f.cold_chain_capable ? (
          <StatusBadge status="SAFE" label="Capable" />
        ) : (
          <StatusBadge status="ROUTINE" label="Ambient only" />
        ),
    },
  ];

  const subTabs: { id: SettingsTab; label: string }[] = [
    { id: "general", label: "General" },
    { id: "thresholds", label: "Thresholds" },
    { id: "network", label: "Network" },
    { id: "data", label: "Data & Audit" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        pill="Workspace & rules"
        title="Settings"
        subtitle="Display preferences, operational thresholds, facility directory, and audit controls."
      />

      {notice && (
        <Surface padding="sm" className="bg-safe-bg text-minimum font-medium text-safe">
          {notice}
        </Surface>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left sub-navigation */}
        <nav aria-label="Settings sections" className="lg:col-span-3">
          <Surface padding="sm" className="space-y-1">
            {subTabs.map((t) => {
              const active = activeTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`flex min-h-[2.5rem] w-full items-center rounded-pill px-4 py-2 text-left text-secondary transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${
                    active
                      ? "bg-forest font-medium text-on-forest"
                      : "font-medium text-muted hover:bg-canvas hover:text-ink"
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </Surface>
        </nav>

        {/* Right content */}
        <div className="lg:col-span-9">
          {activeTab === "general" && (
            <div className="space-y-6">
              <Surface padding="none" className="divide-y divide-line overflow-hidden">
                <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="font-medium text-ink" id="text-size-label">
                      Text size
                    </div>
                    <p className="text-minimum text-muted">
                      Default sets 16px base typography; Large increases base size to 18px for this account
                    </p>
                  </div>
                  <Segmented<TextSizeOption>
                    value={prefs.textSize}
                    onChange={(val) => updatePrefs({ textSize: val })}
                    ariaLabelledBy="text-size-label"
                    options={[
                      { value: "default", label: "Default" },
                      { value: "large", label: "Large" },
                    ]}
                  />
                </div>

                <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="font-medium text-ink" id="currency-setting-label">
                      Currency symbol
                    </div>
                    <p className="text-minimum text-muted">
                      Applied across expiry risk, transfer costs, and order plans
                    </p>
                  </div>
                  <Segmented<string>
                    value={prefs.currencySymbol}
                    onChange={(sym) => {
                      updatePrefs({ currencySymbol: sym });
                      if (isAdmin) {
                        saveGeneralMut.mutate({
                          currency_symbol: sym,
                          ai_explanations_enabled: prefs.aiExplanations,
                        });
                      }
                    }}
                    ariaLabelledBy="currency-setting-label"
                    options={[
                      { value: "₹", label: "₹ INR" },
                      { value: "$", label: "$ USD" },
                      { value: "€", label: "€ EUR" },
                    ]}
                  />
                </div>

                <div className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="font-medium text-ink" id="date-format-label">
                      Date format
                    </div>
                    <p className="text-minimum text-muted">
                      Used on stockout dates, expiry dates, and forecasts
                    </p>
                  </div>
                  <Segmented<DateFormatOption>
                    value={prefs.dateFormat}
                    onChange={(val) => updatePrefs({ dateFormat: val })}
                    ariaLabelledBy="date-format-label"
                    options={[
                      { value: "YYYY-MM-DD", label: "YYYY-MM-DD" },
                      { value: "DD/MM/YYYY", label: "DD/MM/YYYY" },
                    ]}
                  />
                </div>

                <div className="flex items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <div className="font-medium text-ink">Advanced details</div>
                    <p className="text-minimum text-muted">
                      Show MAPE accuracy, model names, and raw facts JSON
                    </p>
                  </div>
                  <Switch
                    checked={prefs.advancedMode}
                    onChange={(v) => updatePrefs({ advancedMode: v })}
                    label="Advanced details"
                  />
                </div>

                <div className="flex items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <div className="font-medium text-ink">AI explanations (Gemini rephrase)</div>
                    <p className="text-minimum text-muted">
                      {settingsQuery.data?.gemini_configured
                        ? "Rephrases structured facts when enabled; deterministic templates when off"
                        : "No API key configured — deterministic templates active"}
                    </p>
                  </div>
                  <Switch
                    checked={prefs.aiExplanations}
                    onChange={(enabled) => {
                      updatePrefs({ aiExplanations: enabled });
                      if (isAdmin) {
                        saveGeneralMut.mutate({
                          currency_symbol: prefs.currencySymbol,
                          ai_explanations_enabled: enabled,
                        });
                      }
                    }}
                    label="AI explanations"
                  />
                </div>

                <div className="flex items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <div className="font-medium text-ink">Critical stockout alerts</div>
                    <p className="text-minimum text-muted">
                      Simulated notifications only; no real SMS or email messages are dispatched
                    </p>
                  </div>
                  <Switch
                    checked={prefs.criticalNotifications}
                    onChange={(v) => updatePrefs({ criticalNotifications: v })}
                    label="Critical stockout alerts"
                  />
                </div>
              </Surface>
            </div>
          )}

          {activeTab === "thresholds" && (
            <Surface padding="none" className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-4">
                <div>
                  <h2 className="font-display text-section text-ink">
                    Operational thresholds
                  </h2>
                  <p className="text-minimum text-muted">
                    {isAdmin
                      ? "Saving updates runtime overrides and recomputes forecasts, transfers, and orders."
                      : "Read-only: only a Network admin can edit operational thresholds."}
                  </p>
                </div>
                {!isAdmin && <StatusBadge status="ROUTINE" label="Read-only" />}
              </div>

              {settingsQuery.isLoading && (
                <div className="p-6">
                  <SkeletonCard />
                </div>
              )}

              {form && (
                <div className="divide-y divide-line">
                  {(
                    [
                      [
                        "safety_stock_days",
                        "Safety stock buffer (days)",
                        "Minimum days of demand each facility keeps before sharing stock",
                        1,
                        30,
                        1,
                      ],
                      [
                        "expiry_warning_window_days",
                        "Expiry warning window (days)",
                        "Window used to flag batches at risk of expiring unused",
                        7,
                        180,
                        1,
                      ],
                      [
                        "forecast_horizon_days",
                        "Forecast horizon (days)",
                        "Future demand window used for transfers and orders",
                        7,
                        90,
                        1,
                      ],
                      [
                        "max_transfer_distance_km",
                        "Max transfer distance (km)",
                        "Maximum straight-line distance allowed between donor and receiver",
                        10,
                        1000,
                        5,
                      ],
                      [
                        "transport_cost_per_km_per_unit",
                        "Transport cost per km per unit",
                        "Cost factor used in min-cost redistribution optimization",
                        0.01,
                        10,
                        0.01,
                      ],
                      [
                        "vehicle_capacity_units",
                        "Vehicle capacity (units)",
                        "Maximum units permitted in a single transfer proposal",
                        10,
                        2000,
                        10,
                      ],
                    ] as const
                  ).map(([field, label, desc, min, max, step]) => (
                    <div
                      key={field}
                      className="flex flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div>
                        <label
                          htmlFor={`threshold-${field}`}
                          className="font-medium text-ink"
                        >
                          {label}
                        </label>
                        <p className="text-minimum text-muted">{desc}</p>
                      </div>
                      <input
                        id={`threshold-${field}`}
                        type="number"
                        min={min}
                        max={max}
                        step={step}
                        disabled={!isAdmin}
                        value={form[field]}
                        onChange={(e) =>
                          setForm({ ...form, [field]: Number(e.target.value) })
                        }
                        className="w-36 rounded-control border border-line bg-surface px-3 py-2 text-right text-secondary tabular-nums text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest disabled:bg-canvas disabled:text-muted"
                      />
                    </div>
                  ))}
                </div>
              )}

              {saveThresholdsMut.error && (
                <div className="border-t border-line bg-critical-bg px-6 py-3 text-minimum text-critical">
                  {saveThresholdsMut.error.message}
                </div>
              )}

              {isAdmin && form && (
                <div className="flex flex-wrap items-center gap-3 border-t border-line px-6 py-4">
                  <Button
                    variant="primary"
                    size="md"
                    disabled={saveThresholdsMut.isPending}
                    onClick={() => saveThresholdsMut.mutate(form)}
                  >
                    {saveThresholdsMut.isPending
                      ? "Saving..."
                      : COPY.actions.saveChanges}
                  </Button>
                  <Button
                    variant="secondary"
                    size="md"
                    disabled={resetThresholdsMut.isPending}
                    onClick={() => resetThresholdsMut.mutate()}
                  >
                    Reset to defaults
                  </Button>
                </div>
              )}
            </Surface>
          )}

          {activeTab === "network" && (
            <section className="space-y-3">
              <h2 className="font-display text-section text-ink">
                Healthcare facility directory
              </h2>
              <Table
                columns={networkCols}
                rows={facilities}
                rowKey={(f) => f.id}
                emptyMessage="No facilities registered."
              />
            </section>
          )}

          {activeTab === "data" && (
            <div className="space-y-6">
              <Surface padding="none" className="divide-y divide-line overflow-hidden">
                <div className="flex items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <div className="font-medium text-ink">Seed version</div>
                    <p className="text-minimum text-muted">Active synthetic dataset profile</p>
                  </div>
                  <span className="font-medium tabular-nums text-ink">
                    {settingsQuery.data?.seed_version ?? "—"}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <div className="font-medium text-ink">Last recompute</div>
                    <p className="text-minimum text-muted">Most recent network snapshot time</p>
                  </div>
                  <span className="font-medium tabular-nums text-ink">
                    {settingsQuery.data?.last_recompute_at
                      ? settingsQuery.data.last_recompute_at.replace("T", " ").slice(0, 19)
                      : "Startup pre-warm"}
                  </span>
                </div>

                <div className="px-6 py-4">
                  {isAdmin ? (
                    <div className="flex flex-wrap items-center gap-3">
                      <Button variant="danger" size="md" onClick={() => setConfirmAction("reseed")}>
                        Re-seed simulated data
                      </Button>
                      <Button
                        variant="secondary"
                        size="md"
                        onClick={() => setConfirmAction("resetWhatIf")}
                      >
                        Reset what-if
                      </Button>
                    </div>
                  ) : (
                    <p className="flex items-center gap-2 text-minimum text-muted">
                      <Shield className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                      <span>Data re-seed and audit logs require Network admin privileges.</span>
                    </p>
                  )}
                </div>
              </Surface>

              {isAdmin && (
                <section className="space-y-3">
                  <h2 className="font-display text-section text-ink">
                    Audit log
                  </h2>
                  <AuditLogTable />
                </section>
              )}
            </div>
          )}
        </div>
      </div>

      {confirmAction && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Confirm data action"
          className="fixed inset-0 z-50 flex items-center justify-center bg-backdrop p-4"
        >
          <Surface padding="md" className="w-full max-w-sm space-y-4 shadow-float">
            <h3 className="font-display text-section text-ink">
              {confirmAction === "reseed"
                ? "Confirm re-seed simulated data"
                : "Confirm reset what-if scenario"}
            </h3>
            <p className="text-secondary text-muted">
              {confirmAction === "reseed"
                ? "This restores all simulated batches, consumption history, and transfer proposals to the canonical seed."
                : "This clears any active demand spike or supplier delay simulation and recomputes baseline forecasts."}
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setConfirmAction(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                disabled={reseedMut.isPending || resetWhatIfMut.isPending}
                onClick={() =>
                  confirmAction === "reseed"
                    ? reseedMut.mutate()
                    : resetWhatIfMut.mutate()
                }
              >
                Confirm
              </Button>
            </div>
          </Surface>
        </div>
      )}
    </div>
  );
}
