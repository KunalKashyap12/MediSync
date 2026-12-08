import { AlertTriangle, ArrowRightLeft, CalendarClock, ShieldCheck } from "lucide-react";

import { MedicineName } from "../components/MedicineName";
import {
  Button,
  CategoryCard,
  EmptyState,
  Pill,
  StatCard,
  StatusBadge,
  Surface,
} from "../components/ui";
import { EmptyNoShortages, HeroScene } from "../illustrations";
import { COPY } from "../lib/copy";
import { formatCover, formatCurrency, formatNumber } from "../lib/format";
import { usePreferences } from "../lib/preferences";
import type { DashboardSummaryOut, ExpiryAlertOut, RiskLevel } from "../types/domain";

interface DashboardViewProps {
  summary: DashboardSummaryOut;
  onNavigateTab: (
    tab: "detail" | "redistribution" | "procurement",
    facilityId?: string,
    medicineId?: string,
    statusFilter?: RiskLevel,
    categoryFilter?: string
  ) => void;
  onOpenInventoryPair: (facilityId: string, medicineId: string) => void;
  onExplain: (alertId: string) => void;
}

interface FacilityStockItem {
  facilityId: string;
  facilityName: string;
  medicineId: string;
  medicineName: string;
  daysOfCover: number;
  riskLevel: RiskLevel;
}

interface FacilityHealthRow {
  facilityId: string;
  shortName: string;
  facilityName: string;
  total: number;
  critical: number;
  high: number;
  watch: number;
  safe: number;
  topAtRiskItem: FacilityStockItem | null;
}

interface CategorySummary {
  category: string;
  lineCount: number;
  atRiskCount: number;
}

interface OverviewData {
  totalLines: number;
  linesAtRisk: number;
  criticalCount: number;
  highCount: number;
  watchCount: number;
  safeCount: number;
  pendingTransfersCount: number;
  coveredCount: number;
  facilityHealth: FacilityHealthRow[];
  categories: CategorySummary[];
}

const SEVERITY_ORDER: Record<RiskLevel, number> = {
  CRITICAL: 0,
  HIGH: 1,
  MEDIUM: 2,
  LOW: 3,
};

const FACILITY_SHORT_NAMES: Record<string, string> = {
  "FAC-A": "Metro General",
  "FAC-B": "Northside",
  "FAC-C": "Eastgate",
  "FAC-D": "Westview",
  "FAC-E": "Southpoint",
  "FAC-F": "Riverside",
  "FAC-G": "Central Hub",
};

function selectOverviewData(summary: DashboardSummaryOut): OverviewData {
  const counts: Record<RiskLevel, number> = {
    CRITICAL: 0,
    HIGH: 0,
    MEDIUM: 0,
    LOW: 0,
  };

  const medById = new Map(summary.medicines.map((m) => [m.id, m]));
  const itemsByFac = new Map<string, FacilityStockItem[]>();
  for (const fac of summary.facilities) {
    itemsByFac.set(fac.id, []);
  }

  const categoryCounts = new Map<string, { lineCount: number; atRiskCount: number }>();

  let totalLines = 0;
  for (const cell of summary.heatmap) {
    if (!cell.stocked) continue;
    totalLines += 1;
    counts[cell.risk_level] += 1;
    const list = itemsByFac.get(cell.facility_id);
    if (list) {
      list.push({
        facilityId: cell.facility_id,
        facilityName: cell.facility_name,
        medicineId: cell.medicine_id,
        medicineName: cell.medicine_name,
        daysOfCover: cell.days_of_cover,
        riskLevel: cell.risk_level,
      });
    }

    const cat = medById.get(cell.medicine_id)?.category ?? "General";
    const entry = categoryCounts.get(cat) ?? { lineCount: 0, atRiskCount: 0 };
    entry.lineCount += 1;
    if (cell.risk_level === "CRITICAL" || cell.risk_level === "HIGH") {
      entry.atRiskCount += 1;
    }
    categoryCounts.set(cat, entry);
  }

  const facilityHealth: FacilityHealthRow[] = summary.facilities.map((fac) => {
    const items = [...(itemsByFac.get(fac.id) ?? [])].sort(
      (a, b) =>
        SEVERITY_ORDER[a.riskLevel] - SEVERITY_ORDER[b.riskLevel] ||
        a.daysOfCover - b.daysOfCover
    );
    let critical = 0;
    let high = 0;
    let watch = 0;
    let safe = 0;
    for (const item of items) {
      if (item.riskLevel === "CRITICAL") critical += 1;
      else if (item.riskLevel === "HIGH") high += 1;
      else if (item.riskLevel === "MEDIUM") watch += 1;
      else safe += 1;
    }
    return {
      facilityId: fac.id,
      shortName: FACILITY_SHORT_NAMES[fac.id] ?? fac.name,
      facilityName: fac.name,
      total: items.length,
      critical,
      high,
      watch,
      safe,
      topAtRiskItem: items[0] ?? null,
    };
  });

  const categories: CategorySummary[] = [...categoryCounts.entries()]
    .map(([category, vals]) => ({ category, ...vals }))
    .sort((a, b) => b.atRiskCount - a.atRiskCount || b.lineCount - a.lineCount);

  return {
    totalLines,
    linesAtRisk: counts.CRITICAL + counts.HIGH,
    criticalCount: counts.CRITICAL,
    highCount: counts.HIGH,
    watchCount: counts.MEDIUM,
    safeCount: counts.LOW,
    pendingTransfersCount: summary.pending_transfers_count,
    coveredCount: summary.shortages_covered_by_transfers_count,
    facilityHealth,
    categories,
  };
}

interface NeedsAttentionItem {
  id: string;
  facilityId: string;
  facilityName: string;
  medicineId: string;
  medicineName: string;
  status: RiskLevel | "TRANSFER";
  reason: string;
  reviewTab: "redistribution" | "detail";
}

export function DashboardView({
  summary,
  onNavigateTab,
  onOpenInventoryPair,
  onExplain,
}: DashboardViewProps) {
  const { prefs } = usePreferences();

  const data = selectOverviewData(summary);
  const medMap = new Map(summary.medicines.map((m) => [m.id, m]));

  const needsAttention: NeedsAttentionItem[] = [
    ...summary.top_stockout_alerts.slice(0, 3).map((a) => ({
      id: a.alert_id,
      facilityId: a.facility_id,
      facilityName: a.facility_name,
      medicineId: a.medicine_id,
      medicineName: a.medicine_name,
      status: a.risk_level,
      reason: `${formatNumber(a.usable_stock)} units left, ${formatCover(a.days_of_cover)} cover vs ${a.lead_time_days} d lead time`,
      reviewTab: "redistribution" as const,
    })),
    ...summary.top_expiry_alerts.slice(0, 2).map((e) => ({
      id: e.alert_id,
      facilityId: e.facility_id,
      facilityName: e.facility_name,
      medicineId: e.medicine_id,
      medicineName: e.medicine_name,
      status: "TRANSFER" as const,
      reason: `${formatNumber(e.at_risk_qty)} units (${formatCurrency(e.at_risk_value, prefs.currencySymbol)}) expire in ${e.days_to_expiry} days`,
      reviewTab: "redistribution" as const,
    })),
  ].slice(0, 5);

  const expiryRows: ExpiryAlertOut[] = summary.top_expiry_alerts.slice(0, 5);
  const wasteAvoidedText = formatCurrency(
    summary.projected_waste_avoided_value,
    prefs.currencySymbol
  );

  return (
    <div className="space-y-10">
      {/* 1. Hero panel */}
      <section className="bg-hero-mint rounded-hero border border-line/80 p-6 sm:p-10">
        <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-[1.15fr_0.85fr]">
          <div className="space-y-5">
            <Pill>
              <span className="h-2 w-2 rounded-pill bg-forest" aria-hidden="true" />
              <span>{COPY.brand.simulatedNote}</span>
            </Pill>

            <h1 className="max-w-[20ch] font-display text-page-title text-ink sm:text-hero">
              {formatNumber(data.linesAtRisk)} lines need attention{" "}
              <span className="text-forest-text">
                across {formatNumber(data.facilityHealth.length)} facilities
              </span>
            </h1>

            <p className="max-w-[54ch] text-body text-muted">
              {formatNumber(data.pendingTransfersCount)} pending transfers cover{" "}
              {formatNumber(data.coveredCount)} of these shortages before wards run out.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                variant="primary"
                size="md"
                arrow
                onClick={() => onNavigateTab("redistribution")}
              >
                {COPY.actions.reviewTransfers}
              </Button>
              <Button
                variant="secondary"
                size="md"
                onClick={() => onNavigateTab("detail", undefined, undefined, "CRITICAL")}
              >
                {COPY.actions.seeAllAlerts}
              </Button>
            </div>
          </div>

          <HeroScene />
        </div>
      </section>

      {/* 2. Facility stock health breakdown */}
      <Surface padding="lg" className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-section text-ink">Facility stock health</h2>
            <p className="mt-1 text-minimum text-muted">
              Stock status across {formatNumber(data.totalLines)} stocked medicine lines. Click any facility to inspect its highest-risk item.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-minimum text-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-pill bg-critical" aria-hidden="true" />
              <span>Critical ({formatNumber(data.criticalCount)})</span>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-pill bg-high" aria-hidden="true" />
              <span>High ({formatNumber(data.highCount)})</span>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-pill bg-watch" aria-hidden="true" />
              <span>Watch ({formatNumber(data.watchCount)})</span>
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-pill bg-safe" aria-hidden="true" />
              <span>Safe ({formatNumber(data.safeCount)})</span>
            </span>
          </div>
        </div>

        <div className="divide-y divide-line">
          {data.facilityHealth.map((row) => {
            const pct = (n: number) => (row.total > 0 ? (n / row.total) * 100 : 0);
            return (
              <button
                key={row.facilityId}
                type="button"
                onClick={() =>
                  row.topAtRiskItem
                    ? onOpenInventoryPair(row.facilityId, row.topAtRiskItem.medicineId)
                    : onNavigateTab("detail", row.facilityId)
                }
                className="grid w-full grid-cols-1 items-center gap-3 py-3 text-left transition hover:bg-canvas/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest md:grid-cols-[12rem_1fr_auto] md:gap-6"
              >
                <div>
                  <div className="font-medium text-secondary text-ink">{row.shortName}</div>
                  <div className="text-minimum tabular-nums text-muted">
                    {formatNumber(row.total)} stocked lines
                  </div>
                </div>

                <div
                  className="flex h-3 w-full overflow-hidden rounded-pill bg-canvas"
                  aria-hidden="true"
                >
                  {row.critical > 0 && (
                    <div className="h-full bg-critical" style={{ width: `${pct(row.critical)}%` }} />
                  )}
                  {row.high > 0 && (
                    <div className="h-full bg-high" style={{ width: `${pct(row.high)}%` }} />
                  )}
                  {row.watch > 0 && (
                    <div className="h-full bg-watch" style={{ width: `${pct(row.watch)}%` }} />
                  )}
                  {row.safe > 0 && (
                    <div className="h-full bg-safe" style={{ width: `${pct(row.safe)}%` }} />
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 text-minimum tabular-nums">
                  {row.critical > 0 && (
                    <span className="rounded-pill bg-critical-bg px-2.5 py-0.5 font-medium text-critical">
                      {row.critical} critical
                    </span>
                  )}
                  {row.high > 0 && (
                    <span className="rounded-pill bg-high-bg px-2.5 py-0.5 font-medium text-high">
                      {row.high} high
                    </span>
                  )}
                  {row.watch > 0 && (
                    <span className="rounded-pill bg-watch-bg px-2.5 py-0.5 font-medium text-watch">
                      {row.watch} watch
                    </span>
                  )}
                  <span className="rounded-pill bg-safe-bg px-2.5 py-0.5 font-medium text-safe">
                    {row.safe} safe
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </Surface>

      {/* 3. 4 StatCards in soft mint panel */}
      <Surface variant="mint-soft" radius="hero" padding="md">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label={COPY.stats.linesAtRisk}
            value={formatNumber(data.linesAtRisk)}
            detail={`${formatNumber(data.criticalCount)} critical below lead time`}
            tooltip={COPY.tooltips.linesAtRisk}
            icon={AlertTriangle}
            tone="CRITICAL"
          />
          <StatCard
            label={COPY.stats.valueExpiringSoon}
            value={formatCurrency(summary.expiring_value_total, prefs.currencySymbol)}
            detail="Projected unused before expiry"
            tooltip={COPY.tooltips.valueExpiringSoon}
            icon={CalendarClock}
            tone="HIGH"
          />
          <StatCard
            label={COPY.stats.transfersWaiting}
            value={formatNumber(data.pendingTransfersCount)}
            detail={`${formatNumber(summary.proposed_transfers_count)} total proposals`}
            tooltip={COPY.tooltips.transfersWaiting}
            icon={ArrowRightLeft}
            tone="TRANSFER"
          />
          <StatCard
            label={COPY.stats.wasteAvoided}
            value={wasteAvoidedText}
            detail={`${formatNumber(summary.projected_waste_avoided_units)} expiring units saved`}
            tooltip={COPY.tooltips.wasteAvoided}
            icon={ShieldCheck}
            tone="SAFE"
          />
        </div>
      </Surface>

      {/* 4. Browse by category */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-display text-section text-ink">Browse by category</h2>
            <p className="mt-1 text-secondary text-muted">
              Jump directly to Inventory filtered by therapeutic group.
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onNavigateTab("detail")}
          >
            View all {formatNumber(summary.medicines.length)} medicines
          </Button>
        </div>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {data.categories.map((cat) => (
            <CategoryCard
              key={cat.category}
              category={cat.category}
              lineCount={cat.lineCount}
              atRiskCount={cat.atRiskCount}
              onClick={() =>
                onNavigateTab("detail", undefined, undefined, undefined, cat.category)
              }
            />
          ))}
        </div>
      </section>

      {/* 5. Needs attention (max 5) */}
      <section className="space-y-4">
        <h2 className="font-display text-section text-ink">Needs attention</h2>

        {needsAttention.length === 0 ? (
          <EmptyState
            illustration={<EmptyNoShortages />}
            title="All stocked facilities are healthy"
            message="No immediate stockout or transfer action is needed right now."
          />
        ) : (
          <Surface padding="none" className="divide-y divide-line overflow-hidden">
            {needsAttention.map((row) => (
              <div
                key={row.id}
                className="flex flex-col gap-3 px-6 py-4 lg:flex-row lg:items-center lg:justify-between"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <MedicineName
                      name={row.medicineName}
                      medicine={medMap.get(row.medicineId)}
                    />
                    <StatusBadge status={row.status} />
                  </div>
                  <div className="text-secondary text-muted">
                    <span className="font-medium text-ink">{row.facilityName}</span>
                    <span> — {row.reason}</span>
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button variant="text" size="sm" onClick={() => onExplain(row.id)}>
                    {COPY.actions.seeWhy}
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      onNavigateTab(row.reviewTab, row.facilityId, row.medicineId)
                    }
                  >
                    {COPY.actions.reviewTransfer}
                  </Button>
                </div>
              </div>
            ))}
          </Surface>
        )}
      </section>

      {/* 6. Expiring soon (max 5) */}
      <section className="space-y-4">
        <h2 className="font-display text-section text-ink">Expiring soon</h2>

        {expiryRows.length === 0 ? (
          <EmptyState
            illustration={<EmptyNoShortages />}
            message="No expiring batches at risk."
          />
        ) : (
          <Surface padding="none" className="divide-y divide-line overflow-hidden">
            {expiryRows.map((row) => (
              <div
                key={row.alert_id}
                className="flex flex-col gap-3 px-6 py-4 lg:flex-row lg:items-center lg:justify-between"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <MedicineName
                      name={row.medicine_name}
                      medicine={medMap.get(row.medicine_id)}
                    />
                    <StatusBadge status={row.recommended_action} />
                  </div>
                  <div className="text-secondary text-muted tabular-nums">
                    <span className="font-medium text-ink">{row.facility_name}</span>
                    <span>
                      {" "}
                      — Lot {row.batch_id}, {formatNumber(row.at_risk_qty)} units (
                      {formatCurrency(row.at_risk_value, prefs.currencySymbol)}) expiring in{" "}
                      {row.days_to_expiry} days
                    </span>
                  </div>
                </div>

                <div className="flex shrink-0 items-center">
                  <Button variant="text" size="sm" onClick={() => onExplain(row.alert_id)}>
                    {COPY.actions.seeWhy}
                  </Button>
                </div>
              </div>
            ))}
          </Surface>
        )}
      </section>

      {/* 7. Deep-green bottom banner */}
      <section className="bg-banner-forest rounded-hero p-8 text-on-forest sm:p-10">
        <div className="flex flex-col items-start justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-[58ch] space-y-2">
            <h2 className="font-display text-page-title text-on-forest">
              Ready to rebalance {formatNumber(data.pendingTransfersCount)} pending transfers?
            </h2>
            <p className="text-body text-on-forest/85">
              Approve recommended inter-facility routes to prevent {wasteAvoidedText} in expiry
              waste across the network.
            </p>
          </div>
          <Button
            variant="highlight"
            size="md"
            arrow
            onClick={() => onNavigateTab("redistribution")}
          >
            {COPY.actions.reviewTransfers}
          </Button>
        </div>
      </section>
    </div>
  );
}
