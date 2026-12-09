import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import {
  Button,
  CapsuleGauge,
  EmptyState,
  PageHeader,
  Segmented,
  Slider,
  StatStrip,
  StatusBadge,
  Surface,
  Table,
  type TableColumn,
} from "../components/ui";
import { api } from "../lib/api";
import { COPY } from "../lib/copy";
import { formatCover, formatNumber } from "../lib/format";
import type {
  DashboardSummaryOut,
  SimulationComparisonOut,
  SimulationEventType,
  SimulationScopeLineOut,
  StockoutAlertOut,
} from "../types/domain";

interface ComparisonResult {
  beforeAtRisk: number;
  afterAtRisk: number;
  beforeTransfers: number;
  afterTransfers: number;
  beforeOrderQty: number;
  afterOrderQty: number;
  scopeLabel: string;
  scopeLinesCount: number;
  beforeMinCoverDays: number | null;
  afterMinCoverDays: number | null;
  beforeScopeDailyDemand: number;
  afterScopeDailyDemand: number;
  affectedLines: SimulationScopeLineOut[];
  newCriticalItems: StockoutAlertOut[];
}

function toComparisonResult(
  raw: SimulationComparisonOut | null | undefined
): ComparisonResult | null {
  if (!raw) return null;
  return {
    beforeAtRisk: raw.before_at_risk,
    afterAtRisk: raw.after_at_risk,
    beforeTransfers: raw.before_transfers,
    afterTransfers: raw.after_transfers,
    beforeOrderQty: raw.before_order_qty,
    afterOrderQty: raw.after_order_qty,
    scopeLabel: raw.scope_label ?? "Network",
    scopeLinesCount: raw.scope_lines_count ?? 0,
    beforeMinCoverDays: raw.before_min_cover_days ?? null,
    afterMinCoverDays: raw.after_min_cover_days ?? null,
    beforeScopeDailyDemand: raw.before_scope_daily_demand ?? 0,
    afterScopeDailyDemand: raw.after_scope_daily_demand ?? 0,
    affectedLines: raw.affected_lines ?? [],
    newCriticalItems: raw.new_critical_items ?? [],
  };
}

interface SimulatorViewProps {
  summary: DashboardSummaryOut;
  canSimulate: boolean;
}

export function SimulatorView({ summary, canSimulate }: SimulatorViewProps) {
  const queryClient = useQueryClient();
  const [eventType, setEventType] = useState<SimulationEventType>("DEMAND_SPIKE");
  const [facilityId, setFacilityId] = useState<string>("");
  const [medicineId, setMedicineId] = useState<string>("MED-X");
  const [surgePercent, setSurgePercent] = useState<number>(40);
  const [extraDays, setExtraDays] = useState<number>(4);
  const [comparison, setComparison] = useState<ComparisonResult | null>(() =>
    toComparisonResult(summary.simulation_comparison)
  );

  const simMutation = useMutation({
    mutationFn: async (payload: Parameters<typeof api.runSimulation>[0]) => {
      const updated = await api.runSimulation(payload);
      const comp = payload.reset
        ? null
        : toComparisonResult(updated.simulation_comparison);
      return { updated, comp };
    },
    onSuccess: ({ updated, comp }) => {
      setComparison(comp);
      queryClient.setQueryData(["dashboard"], updated);
      void queryClient.invalidateQueries({ queryKey: ["transfers"] });
      void queryClient.invalidateQueries({ queryKey: ["transfers-nearby"] });
      void queryClient.invalidateQueries({ queryKey: ["procurement"] });
      void queryClient.invalidateQueries({ queryKey: ["forecast"] });
    },
  });

  const handleInject = () => {
    simMutation.mutate({
      event_type: eventType,
      facility_id: facilityId || null,
      medicine_id: medicineId || null,
      demand_multiplier: eventType === "DEMAND_SPIKE" ? 1 + surgePercent / 100 : 1.0,
      extra_lead_time_days: eventType === "SUPPLIER_DELAY" ? extraDays : 0,
      reset: false,
    });
  };

  const sim = summary.active_simulation;

  const newCriticalCols: TableColumn<StockoutAlertOut>[] = [
    {
      key: "item",
      header: "Newly critical medicine and facility",
      render: (r) => (
        <div>
          <div className="font-medium text-ink">{r.medicine_name}</div>
          <div className="text-minimum text-muted">{r.facility_name}</div>
        </div>
      ),
    },
    {
      key: "stock",
      header: "Usable stock",
      align: "right",
      render: (r) => `${formatNumber(r.usable_stock)} u`,
    },
    {
      key: "cover",
      header: COPY.terms.daysOfStockLeft,
      align: "right",
      render: (r) => (
        <CapsuleGauge riskLevel="CRITICAL" label={formatCover(r.days_of_cover)} />
      ),
    },
  ];

  const scopeCols: TableColumn<SimulationScopeLineOut>[] = [
    {
      key: "line",
      header: "Affected line",
      render: (r) => (
        <div>
          <div className="font-medium text-ink">{r.medicine_name}</div>
          <div className="text-minimum text-muted">{r.facility_name}</div>
        </div>
      ),
    },
    {
      key: "demand",
      header: "Daily demand",
      align: "right",
      render: (r) => (
        <span className="tabular-nums text-ink">
          {r.before_daily_demand.toFixed(1)} to {r.after_daily_demand.toFixed(1)} u/d
        </span>
      ),
    },
    {
      key: "cover",
      header: COPY.terms.daysOfStockLeft,
      align: "right",
      render: (r) => (
        <span className="font-medium tabular-nums text-ink">
          {formatCover(r.before_days_of_cover)} to {formatCover(r.after_days_of_cover)}
        </span>
      ),
    },
    {
      key: "risk",
      header: "Risk",
      render: (r) => <StatusBadge status={r.after_risk} />,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        pill="Scenario planning"
        title="Predict"
        subtitle="Build a demand surge or supplier delay scenario to preview network impact before taking action."
        actions={
          <StatusBadge
            status={sim.active ? "HIGH" : "SAFE"}
            label={sim.active ? "Simulation active" : "Baseline"}
          />
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Sentence builder */}
        {canSimulate ? (
          <Surface padding="lg" className="space-y-5 lg:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-section text-ink">Scenario builder</h2>
            <Segmented
              value={eventType}
              onChange={setEventType}
              ariaLabel="Disruption type"
              options={[
                { value: "DEMAND_SPIKE", label: "Demand surge" },
                { value: "SUPPLIER_DELAY", label: "Supplier delay" },
              ]}
            />
          </div>

          <div className="space-y-4 text-body leading-relaxed text-ink">
            {eventType === "DEMAND_SPIKE" ? (
              <>
                <div className="space-y-2">
                  <span>If demand for </span>
                  <select
                    aria-label="Target medicine"
                    value={medicineId}
                    onChange={(e) => setMedicineId(e.target.value)}
                    className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary font-medium text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
                  >
                    <option value="">all medicines</option>
                    {summary.medicines.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <span>rises by</span>
                  <Slider
                    value={surgePercent}
                    min={0}
                    max={100}
                    step={5}
                    unit="%"
                    ariaLabel="Demand surge percentage"
                    onChange={setSurgePercent}
                  />
                </div>
              </>
            ) : (
              <>
                <div className="space-y-2">
                  <span>If supplier delivery for </span>
                  <select
                    aria-label="Target medicine"
                    value={medicineId}
                    onChange={(e) => setMedicineId(e.target.value)}
                    className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary font-medium text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
                  >
                    <option value="">all medicines</option>
                    {summary.medicines.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <span>slips by</span>
                  <Slider
                    value={extraDays}
                    min={1}
                    max={14}
                    step={1}
                    unit=" d"
                    ariaLabel="Extra supplier lead time days"
                    onChange={setExtraDays}
                  />
                </div>
              </>
            )}

            <div className="space-y-2">
              <span>at </span>
              <select
                aria-label="Target facility"
                value={facilityId}
                onChange={(e) => setFacilityId(e.target.value)}
                className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary font-medium text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
              >
                <option value="">all network facilities</option>
                {summary.facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
              <span className="block text-secondary text-muted">
                then recompute shortages, transfers, and supplier orders.
              </span>
            </div>
          </div>

          <div className="rounded-control bg-canvas p-3 text-minimum text-muted">
            <span className="font-medium text-ink">Current state: </span>
            {sim.summary}
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button
              variant="primary"
              size="md"
              disabled={simMutation.isPending}
              onClick={handleInject}
            >
              {simMutation.isPending ? "Recomputing..." : "Inject Disruption"}
            </Button>

            <Button
              variant="secondary"
              size="md"
              disabled={simMutation.isPending}
              onClick={() =>
                simMutation.mutate({
                  event_type: "DEMAND_SPIKE",
                  demand_multiplier: 1.0,
                  extra_lead_time_days: 0,
                  reset: true,
                })
              }
            >
              Reset to Baseline
            </Button>
          </div>

          {simMutation.error && (
            <Surface padding="sm" variant="critical" className="border-line">
              Simulation error: {simMutation.error.message}
            </Surface>
          )}
        </Surface>
        ) : (
          <Surface padding="lg" className="space-y-3 lg:col-span-5">
            <h2 className="font-display text-section text-ink">Read-only demo</h2>
            <p className="text-secondary text-muted">
              Scenario changes are disabled for public demo access so one visitor cannot
              alter the shared demo state for others.
            </p>
            <p className="text-minimum text-muted">
              The full simulator is available to authenticated facility managers and
              network admins.
            </p>
          </Surface>
        )}

        {/* Right: Live before/after result panel */}
        <div className="space-y-4 lg:col-span-7">
          {comparison ? (
            <div className="space-y-4">
              <Surface padding="md" className="space-y-4">
                <h2 className="font-display text-section text-ink">
                  Before vs After Impact Comparison
                </h2>
                <StatStrip
                  items={[
                    {
                      label: "Lines at risk",
                      value: `${comparison.beforeAtRisk} to ${comparison.afterAtRisk}`,
                      detail:
                        comparison.afterAtRisk > comparison.beforeAtRisk
                          ? `+${comparison.afterAtRisk - comparison.beforeAtRisk} lines`
                          : "No increase",
                    },
                    {
                      label: "New critical lines",
                      value: `+${comparison.newCriticalItems.length}`,
                      detail: "Crossed lead time",
                    },
                    {
                      label: "Transfers proposed",
                      value: `${comparison.beforeTransfers} to ${comparison.afterTransfers}`,
                      detail: `Delta ${
                        comparison.afterTransfers - comparison.beforeTransfers >= 0 ? "+" : ""
                      }${comparison.afterTransfers - comparison.beforeTransfers}`,
                    },
                    {
                      label: "Order qty change",
                      value: `${
                        comparison.afterOrderQty - comparison.beforeOrderQty >= 0 ? "+" : ""
                      }${formatNumber(comparison.afterOrderQty - comparison.beforeOrderQty)} u`,
                      detail: "Supplier orders",
                    },
                  ]}
                />
              </Surface>

              {comparison.scopeLinesCount === 0 ? (
                <EmptyState message={`No stocked lines found for ${comparison.scopeLabel}.`} />
              ) : (
                <Surface padding="md" className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-display text-card-title text-ink">
                        Selected scope impact ({comparison.scopeLabel})
                      </h3>
                      <p className="mt-0.5 text-minimum text-muted tabular-nums">
                        Daily demand {comparison.beforeScopeDailyDemand.toFixed(1)} to{" "}
                        {comparison.afterScopeDailyDemand.toFixed(1)} u/d
                        {comparison.beforeMinCoverDays !== null &&
                          comparison.afterMinCoverDays !== null && (
                            <>
                              {" "}
                              — Lowest stock left{" "}
                              {formatCover(comparison.beforeMinCoverDays)} to{" "}
                              {formatCover(comparison.afterMinCoverDays)}
                            </>
                          )}
                      </p>
                    </div>
                  </div>
                  <Table
                    columns={scopeCols}
                    rows={comparison.affectedLines}
                    rowKey={(r) => `${r.facility_id}-${r.medicine_id}`}
                  />
                </Surface>
              )}

              {comparison.newCriticalItems.length > 0 ? (
                <Table
                  columns={newCriticalCols}
                  rows={comparison.newCriticalItems}
                  rowKey={(r) => r.alert_id}
                  rowClassName={() => "bg-critical-bg"}
                />
              ) : (
                <EmptyState message="No additional lines crossed into critical cover under this scenario." />
              )}
            </div>
          ) : (
            <EmptyState
              message={
                canSimulate
                  ? "Adjust the scenario on the left and click Inject Disruption to compare before and after network impact."
                  : "Scenario comparisons appear here after an authorized operator runs a scenario."
              }
            />
          )}
        </div>
      </div>
    </div>
  );
}
