import { Fragment, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";

import { Chart, type ChartSeriesPoint } from "../components/Chart";
import { MedicineName } from "../components/MedicineName";
import {
  Button,
  Capsule,
  CapsuleGauge,
  Chip,
  Drawer,
  EmptyState,
  PageHeader,
  Segmented,
  SkeletonCard,
  StatStrip,
  StatusBadge,
  Surface,
  Table,
  type TableColumn,
} from "../components/ui";
import { EmptyNoSearchResults } from "../illustrations";
import { api } from "../lib/api";
import { getCategoryMeta } from "../lib/categories";
import { COPY } from "../lib/copy";
import { formatCover, formatCurrency, formatDate, formatNumber } from "../lib/format";
import { usePreferences } from "../lib/preferences";
import { getStatusStyle } from "../lib/status";
import type {
  BatchOut,
  FacilityOut,
  HeatmapCell,
  InventoryRowOut,
  MedicineOut,
  RiskLevel,
} from "../types/domain";

const RISK_RANK: Record<RiskLevel, number> = {
  CRITICAL: 0,
  HIGH: 1,
  MEDIUM: 2,
  LOW: 3,
};

function shortFacilityHeader(fac: FacilityOut): string {
  const map: Record<string, string> = {
    "FAC-A": "Metro Gen",
    "FAC-B": "Northside",
    "FAC-C": "Eastgate",
    "FAC-D": "Westview",
    "FAC-E": "Southpoint",
    "FAC-F": "Riverside",
    "FAC-G": "Central Hub",
  };
  return map[fac.id] ?? fac.id;
}

interface StockSummaryRow {
  medicine: MedicineOut;
  totalUnits: number;
  facilitiesStocked: number;
  lowestDaysLeft: number;
  nearestExpiry: string | null;
  worstStatus: RiskLevel;
  firstCriticalFacilityId: string;
}

interface DetailViewProps {
  facilities: FacilityOut[];
  medicines: MedicineOut[];
  heatmap: HeatmapCell[];
  facilityId: string;
  medicineId: string;
  initialSearch?: string;
  initialStatus?: "ALL" | RiskLevel;
  initialCategory?: string;
  openDrawerOnMount?: boolean;
  onChangePair: (facilityId: string, medicineId: string) => void;
}

export function DetailView({
  facilities,
  medicines,
  heatmap,
  facilityId,
  medicineId,
  initialSearch = "",
  initialStatus = "ALL",
  initialCategory = "ALL",
  openDrawerOnMount = false,
  onChangePair,
}: DetailViewProps) {
  const { prefs } = usePreferences();
  const [viewMode, setViewMode] = useState<"table" | "matrix">("table");
  const [search, setSearch] = useState(initialSearch);
  const [categoryFilter, setCategoryFilter] = useState(initialCategory);
  const [statusFilter, setStatusFilter] = useState<"ALL" | RiskLevel>(initialStatus);
  const [sortKey, setSortKey] = useState<string>("lowestDaysLeft");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [drawerOpen, setDrawerOpen] = useState(openDrawerOnMount);

  useEffect(() => {
    setStatusFilter(initialStatus);
    setPage(1);
  }, [initialStatus]);

  useEffect(() => {
    setCategoryFilter(initialCategory);
    setPage(1);
  }, [initialCategory]);

  useEffect(() => {
    if (openDrawerOnMount) {
      setDrawerOpen(true);
    }
  }, [openDrawerOnMount]);

  useEffect(() => {
    if (initialSearch) {
      setSearch(initialSearch);
      setPage(1);
    }
  }, [initialSearch]);

  const inventoryAllQuery = useQuery({
    queryKey: ["inventory-all"],
    queryFn: async () => {
      const p1 = await api.getInventory({ page: 1, page_size: 200 });
      if (p1.total <= 200) return p1.items;
      const p2 = await api.getInventory({ page: 2, page_size: 200 });
      return [...p1.items, ...p2.items];
    },
  });

  const detailQuery = useQuery({
    queryKey: ["forecast", facilityId, medicineId],
    queryFn: () => api.getForecastDetail(facilityId, medicineId),
    enabled: Boolean(drawerOpen && facilityId && medicineId),
  });

  const cellMap = useMemo(() => {
    const m = new Map<string, HeatmapCell>();
    for (const c of heatmap) m.set(`${c.facility_id}::${c.medicine_id}`, c);
    return m;
  }, [heatmap]);

  const nearestExpiryByMed = useMemo(() => {
    const map = new Map<string, string>();
    const items: InventoryRowOut[] = inventoryAllQuery.data ?? [];
    for (const row of items) {
      for (const b of row.batches) {
        if (b.is_expired || b.qty <= 0) continue;
        const prev = map.get(row.medicine_id);
        if (!prev || b.expiry_date < prev) {
          map.set(row.medicine_id, b.expiry_date);
        }
      }
    }
    return map;
  }, [inventoryAllQuery.data]);

  const tableRows: StockSummaryRow[] = useMemo(() => {
    return medicines.map((med) => {
      const stocked = facilities
        .map((f) => cellMap.get(`${f.id}::${med.id}`))
        .filter((c): c is HeatmapCell => Boolean(c && c.stocked));

      const totalUnits = stocked.reduce((sum, c) => sum + c.usable_stock, 0);
      const lowestDays = stocked.length
        ? Math.min(...stocked.map((c) => c.days_of_cover))
        : 999;

      let worst: RiskLevel = "LOW";
      let worstFac = stocked[0]?.facility_id ?? facilities[0]?.id ?? "FAC-A";
      let bestDays = 9999;
      for (const c of stocked) {
        if (RISK_RANK[c.risk_level] < RISK_RANK[worst]) {
          worst = c.risk_level;
        }
        if (c.days_of_cover < bestDays) {
          bestDays = c.days_of_cover;
          worstFac = c.facility_id;
        }
      }

      return {
        medicine: med,
        totalUnits,
        facilitiesStocked: stocked.length,
        lowestDaysLeft: lowestDays,
        nearestExpiry: nearestExpiryByMed.get(med.id) ?? null,
        worstStatus: worst,
        firstCriticalFacilityId: worstFac,
      };
    });
  }, [medicines, facilities, cellMap, nearestExpiryByMed]);

  const categories = useMemo(
    () => Array.from(new Set(medicines.map((m) => m.category))).sort(),
    [medicines]
  );

  const filteredSortedRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = tableRows.filter((r) => {
      if (categoryFilter !== "ALL" && r.medicine.category !== categoryFilter) return false;
      if (statusFilter !== "ALL" && r.worstStatus !== statusFilter) return false;
      if (
        q &&
        !r.medicine.name.toLowerCase().includes(q) &&
        !r.medicine.generic_name.toLowerCase().includes(q) &&
        !r.medicine.id.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });

    filtered.sort((a, b) => {
      let cmp = 0;
      if (sortKey === "medicine") cmp = a.medicine.name.localeCompare(b.medicine.name);
      else if (sortKey === "category") cmp = a.medicine.category.localeCompare(b.medicine.category);
      else if (sortKey === "totalUnits") cmp = a.totalUnits - b.totalUnits;
      else if (sortKey === "facilitiesStocked") cmp = a.facilitiesStocked - b.facilitiesStocked;
      else if (sortKey === "nearestExpiry") {
        cmp = (a.nearestExpiry ?? "9999-12-31").localeCompare(b.nearestExpiry ?? "9999-12-31");
      } else if (sortKey === "status") {
        cmp = RISK_RANK[a.worstStatus] - RISK_RANK[b.worstStatus];
      } else {
        cmp = a.lowestDaysLeft - b.lowestDaysLeft;
      }
      return sortDir === "asc" ? cmp : -cmp;
    });
    return filtered;
  }, [tableRows, categoryFilter, statusFilter, search, sortKey, sortDir]);

  const pageSize = 25;
  const totalPages = Math.max(1, Math.ceil(filteredSortedRows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedRows = filteredSortedRows.slice((safePage - 1) * pageSize, safePage * pageSize);

  const groupedMatrix = useMemo(() => {
    const groups = new Map<string, StockSummaryRow[]>();
    for (const r of filteredSortedRows) {
      const list = groups.get(r.medicine.category) ?? [];
      list.push(r);
      groups.set(r.medicine.category, list);
    }
    return Array.from(groups.entries());
  }, [filteredSortedRows]);

  const handleSort = (key: string) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  };

  const handleStatusChip = (nextStatus: "ALL" | RiskLevel) => {
    setStatusFilter(nextStatus);
    setPage(1);
    const url = new URL(window.location.href);
    url.searchParams.set("tab", "inventory");
    if (nextStatus === "ALL") {
      url.searchParams.delete("status");
    } else {
      url.searchParams.set("status", nextStatus);
    }
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
  };

  const openMedicineDrawer = (fId: string, mId: string) => {
    onChangePair(fId, mId);
    setDrawerOpen(true);
  };

  const stockCols: TableColumn<StockSummaryRow>[] = [
    {
      key: "medicine",
      header: "Medicine",
      sortable: true,
      render: (r) => <MedicineName name={r.medicine.name} medicine={r.medicine} />,
    },
    {
      key: "category",
      header: "Category",
      sortable: true,
      render: (r) => <span className="text-minimum text-muted">{r.medicine.category}</span>,
    },
    {
      key: "totalUnits",
      header: "Total units",
      align: "right",
      sortable: true,
      render: (r) => formatNumber(r.totalUnits),
    },
    {
      key: "facilitiesStocked",
      header: "Facilities stocked",
      align: "right",
      sortable: true,
      render: (r) => `${r.facilitiesStocked} / ${facilities.length}`,
    },
    {
      key: "lowestDaysLeft",
      header: "Lowest days left",
      align: "right",
      sortable: true,
      render: (r) => (
        <CapsuleGauge
          riskLevel={r.worstStatus}
          label={formatCover(r.lowestDaysLeft)}
        />
      ),
    },
    {
      key: "nearestExpiry",
      header: "Nearest expiry",
      sortable: true,
      render: (r) =>
        r.nearestExpiry ? formatDate(r.nearestExpiry, prefs.dateFormat) : "—",
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (r) => <StatusBadge status={r.worstStatus} />,
    },
  ];

  const batchCols: TableColumn<BatchOut>[] = [
    {
      key: "id",
      header: "Batch",
      render: (b) => <span className="font-medium tabular-nums text-ink">{b.batch_id}</span>,
    },
    {
      key: "qty",
      header: "Quantity",
      align: "right",
      render: (b) => `${formatNumber(b.qty)} u`,
    },
    {
      key: "exp",
      header: "Expiry date",
      render: (b) => formatDate(b.expiry_date, prefs.dateFormat),
    },
    {
      key: "days",
      header: "Days left",
      align: "right",
      render: (b) => (b.is_expired ? "Expired" : `${b.days_to_expiry} d`),
    },
    {
      key: "val",
      header: "Lot value",
      align: "right",
      render: (b) => formatCurrency(b.qty * b.unit_cost, prefs.currencySymbol),
    },
  ];

  const detail = detailQuery.data;
  const forecastSeries: ChartSeriesPoint[] = detail
    ? [
        ...detail.history.slice(-30).map((h, idx, arr) => ({
          label: formatDate(h.date, prefs.dateFormat),
          actual: h.qty,
          predicted: idx === arr.length - 1 ? h.qty : undefined,
        })),
        ...detail.forecast.map((f) => ({
          label: formatDate(f.date, prefs.dateFormat),
          predicted: f.predicted,
          lower: f.lower,
          upper: f.upper,
        })),
      ]
    : [];

  const stockSeries: ChartSeriesPoint[] = detail
    ? (() => {
        const pts: ChartSeriesPoint[] = [];
        let running = detail.on_hand_usable;
        for (const f of detail.forecast.slice(0, 21)) {
          running = Math.max(0, running - f.predicted);
          pts.push({
            label: formatDate(f.date, prefs.dateFormat),
            stock: Number(running.toFixed(1)),
          });
        }
        return pts;
      })()
    : [];

  const stockoutLabel = detail?.stockout_date
    ? formatDate(detail.stockout_date, prefs.dateFormat)
    : undefined;

  const drawerMed = medicines.find((m) => m.id === medicineId);
  const drawerFacilityCells = facilities.map((f) => ({
    facility: f,
    cell: cellMap.get(`${f.id}::${medicineId}`),
  }));
  const maxFacStock = Math.max(
    1,
    ...drawerFacilityCells.map((x) => (x.cell?.stocked ? x.cell.usable_stock : 0))
  );

  const statusChips: { value: "ALL" | RiskLevel; label: string }[] = [
    { value: "ALL", label: "All statuses" },
    { value: "CRITICAL", label: "Critical" },
    { value: "HIGH", label: "High" },
    { value: "MEDIUM", label: "Watch" },
    { value: "LOW", label: "Safe" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        pill="Stock & lots"
        title="Inventory"
        subtitle={`${formatNumber(medicines.length)} medicines across ${formatNumber(facilities.length)} facilities. Select any row or capsule to inspect demand outlook and ${COPY.terms.oldestExpiryFirst.toLowerCase()} batches.`}
        actions={
          <Segmented
            value={viewMode}
            onChange={setViewMode}
            ariaLabel="Inventory view mode"
            options={[
              { value: "table", label: "Table" },
              { value: "matrix", label: "Matrix" },
            ]}
          />
        }
      />

      {/* Category pill strip */}
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter by therapeutic category">
        <Chip
          label="All categories"
          active={categoryFilter === "ALL"}
          onClick={() => {
            setCategoryFilter("ALL");
            setPage(1);
          }}
        />
        {categories.map((cat) => {
          const meta = getCategoryMeta(cat);
          const active = categoryFilter === cat;
          return (
            <button
              key={cat}
              type="button"
              onClick={() => {
                setCategoryFilter(active ? "ALL" : cat);
                setPage(1);
              }}
              className={`min-h-[2.375rem] rounded-pill border px-3.5 py-1.5 text-minimum font-medium transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${
                active
                  ? "border-forest bg-forest text-on-forest"
                  : `border-line/80 ${meta.pillClass} hover:border-forest/40`
              }`}
            >
              {meta.shortLabel}
            </button>
          );
        })}
      </div>

      {/* Single-row filter bar with chip filters */}
      <Surface padding="sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {statusChips.map((chip) => (
              <Chip
                key={chip.value}
                label={chip.label}
                active={statusFilter === chip.value}
                onClick={() => handleStatusChip(chip.value)}
              />
            ))}
          </div>

          <div className="flex flex-1 flex-wrap items-center justify-end gap-3">
            <div className="relative min-w-[220px] max-w-xs flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted"
                strokeWidth={1.5}
                aria-hidden="true"
              />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Filter medicines..."
                aria-label="Filter inventory medicines"
                className="w-full rounded-control border border-line bg-surface py-2 pl-9 pr-3 text-secondary text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </div>
          </div>
        </div>
      </Surface>

      {viewMode === "table" ? (
        <div className="space-y-3">
          <Table
            columns={stockCols}
            rows={pagedRows}
            rowKey={(r) => r.medicine.id}
            sortKey={sortKey}
            sortDir={sortDir}
            onSortChange={handleSort}
            onRowClick={(r) =>
              openMedicineDrawer(r.firstCriticalFacilityId, r.medicine.id)
            }
            emptyMessage="No medicines match the selected filters."
          />

          <div className="flex flex-wrap items-center justify-between gap-2 text-minimum text-muted">
            <span>
              Showing {pagedRows.length} of {filteredSortedRows.length} medicines (Page {safePage}{" "}
              of {totalPages})
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      ) : (
        <Surface padding="none" className="overflow-hidden">
          {groupedMatrix.length === 0 ? (
            <EmptyState
              illustration={<EmptyNoSearchResults />}
              message="No medicines match the selected filters."
            />
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-label="Inventory matrix"
              className="max-h-[540px] overflow-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
            >
              <table className="w-full min-w-[820px] table-fixed border-collapse text-minimum">
                <thead className="sticky top-0 z-20 border-b border-line bg-canvas">
                  <tr>
                    <th className="sticky left-0 z-30 w-56 bg-canvas p-3 text-left font-medium text-muted">
                      Medicine
                    </th>
                    {facilities.map((fac) => (
                      <th
                        key={fac.id}
                        title={fac.name}
                        className="p-2 text-center font-medium text-muted"
                      >
                        {shortFacilityHeader(fac)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {groupedMatrix.map(([category, rows]) => (
                    <Fragment key={category}>
                      <tr className="border-t border-line bg-canvas">
                        <td
                          colSpan={facilities.length + 1}
                          className="px-3 py-2 text-minimum font-medium text-muted"
                        >
                          {category}
                        </td>
                      </tr>
                      {rows.map(({ medicine: med }) => (
                        <tr key={med.id} className="border-t border-line bg-surface">
                          <td
                            title={`${med.id}: ${med.name}`}
                            className="sticky left-0 z-10 bg-surface px-3 py-2.5 align-middle"
                          >
                            <MedicineName name={med.name} medicine={med} />
                          </td>
                          {facilities.map((fac) => {
                            const cell = cellMap.get(`${fac.id}::${med.id}`);
                            if (!cell || !cell.stocked) {
                              return (
                                <td
                                  key={fac.id}
                                  className="p-1.5 text-center text-muted"
                                  title={`${fac.name}: Not stocked`}
                                >
                                  —
                                </td>
                              );
                            }
                            return (
                              <td key={fac.id} className="p-1.5 text-center">
                                <button
                                  type="button"
                                  onClick={() => openMedicineDrawer(fac.id, med.id)}
                                  aria-label={`${med.name} at ${fac.name}: ${getStatusStyle(cell.risk_level).label}, ${formatCover(cell.days_of_cover)} left`}
                                  className="inline-flex min-h-[2.5rem] w-full flex-col items-center justify-center gap-1 rounded-control px-1 py-1 text-center transition duration-150 ease-out hover:bg-canvas focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                                >
                                  <Capsule tone={cell.risk_level} size="sm" />
                                  <span className="text-minimum tabular-nums text-ink">
                                    {formatCover(cell.days_of_cover, true)}
                                  </span>
                                </button>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Surface>
      )}

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={drawerMed ? drawerMed.name : medicineId}
        subtitle={
          drawerMed
            ? `${drawerMed.category}, ${drawerMed.form}, lead time ${drawerMed.lead_time_days} days`
            : undefined
        }
      >
        <div className="space-y-6">
          <section className="space-y-2">
            <h3 className="font-display text-section text-ink">
              Stock by facility
            </h3>
            <div className="space-y-2">
              {drawerFacilityCells.map(({ facility, cell }) => {
                const isSelected = facility.id === facilityId;
                const stocked = Boolean(cell && cell.stocked);
                const qty = stocked && cell ? cell.usable_stock : 0;
                const pct = stocked ? Math.max(6, Math.round((qty / maxFacStock) * 100)) : 0;
                const st = cell && stocked ? getStatusStyle(cell.risk_level) : null;

                return (
                  <button
                    key={facility.id}
                    type="button"
                    disabled={!stocked}
                    onClick={() => onChangePair(facility.id, medicineId)}
                    className={`flex min-h-[2.5rem] w-full items-center justify-between gap-3 rounded-control border p-2.5 text-left text-minimum transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${
                      isSelected
                        ? "border-forest bg-mint-soft"
                        : "border-line bg-surface hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-50"
                    }`}
                  >
                    <span className="min-w-[9rem] flex-1 break-words font-medium text-ink">
                      {facility.name}
                    </span>
                    <div className="h-2 w-24 shrink-0 overflow-hidden rounded-capsule border border-line bg-canvas">
                      {stocked && st && (
                        <div className={`h-full ${st.barClass}`} style={{ width: `${pct}%` }} />
                      )}
                    </div>
                    <span className="w-28 shrink-0 text-right tabular-nums text-ink">
                      {stocked && cell
                        ? `${formatNumber(qty)} u, ${formatCover(cell.days_of_cover, true)}`
                        : "Not stocked"}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          {detailQuery.isLoading && <SkeletonCard />}

          {detailQuery.error && (
            <Surface padding="md" variant="critical">
              {detailQuery.error.message}
            </Surface>
          )}

          {detail && (
            <>
              <StatStrip
                items={[
                  {
                    label: "Usable stock",
                    value: `${formatNumber(detail.on_hand_usable)} u`,
                    detail: `Expired excluded: ${detail.expired_qty} u`,
                  },
                  {
                    label: COPY.terms.daysOfStockLeft,
                    value: formatCover(detail.days_of_cover),
                    detail: detail.stockout_date
                      ? `Runs out ${formatDate(detail.stockout_date, prefs.dateFormat)}`
                      : "Safe through window",
                  },
                ]}
              />

              {prefs.advancedMode && (
                <div className="flex flex-wrap gap-2">
                  <StatusBadge status="ROUTINE" label={`30d MAPE: ${detail.mape}%`} />
                  <StatusBadge status="ROUTINE" label={`Model: ${detail.model_used}`} />
                </div>
              )}

              <Surface padding="sm">
                <h4 className="mb-2 text-minimum font-medium text-muted">
                  Daily usage and 30-day outlook
                </h4>
                <Chart variant="forecast" data={forecastSeries} height={220} />
              </Surface>

              <Surface padding="sm">
                <h4 className="mb-2 text-minimum font-medium text-muted">
                  Projected stock vs time
                </h4>
                <Chart
                  variant="stock"
                  data={stockSeries}
                  height={220}
                  referenceLabel={stockoutLabel}
                  referenceText={
                    detail.stockout_date
                      ? `Runs out ${formatDate(detail.stockout_date, prefs.dateFormat)}`
                      : "Zero"
                  }
                />
              </Surface>

              <section className="space-y-2">
                <h4 className="text-minimum font-medium text-muted">
                  {COPY.terms.oldestExpiryFirst} batches
                </h4>
                <Table
                  columns={batchCols}
                  rows={detail.batches}
                  rowKey={(b) => b.batch_id}
                  emptyMessage="No batches currently held."
                />
              </section>
            </>
          )}
        </div>
      </Drawer>
    </div>
  );
}
