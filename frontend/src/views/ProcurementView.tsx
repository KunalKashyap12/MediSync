import { useQuery } from "@tanstack/react-query";

import { MedicineName } from "../components/MedicineName";
import { PageHeader, StatusBadge, Table, type TableColumn } from "../components/ui";
import { api } from "../lib/api";
import { formatCurrency, formatNumber } from "../lib/format";
import { usePreferences } from "../lib/preferences";
import type { MedicineOut, ProcurementRecommendationOut } from "../types/domain";

interface ProcurementViewProps {
  medicines?: MedicineOut[];
}

export function ProcurementView({ medicines = [] }: ProcurementViewProps) {
  const { prefs } = usePreferences();
  const medMap = new Map(medicines.map((m) => [m.id, m]));
  const query = useQuery({
    queryKey: ["procurement"],
    queryFn: () => api.getProcurement({ page_size: 200 }),
  });

  const cols: TableColumn<ProcurementRecommendationOut>[] = [
    {
      key: "item",
      header: "Facility and medicine",
      render: (r) => (
        <div>
          <MedicineName name={r.medicine_name} medicine={medMap.get(r.medicine_id)} />
          <div className="text-minimum text-muted">{r.facility_name}</div>
        </div>
      ),
    },
    {
      key: "stock",
      header: "On hand / transit",
      align: "right",
      render: (r) =>
        `${formatNumber(r.on_hand_usable)} / ${formatNumber(r.in_transit_qty)} u`,
    },
    {
      key: "inflow",
      header: "Transfer inflow",
      align: "right",
      render: (r) => (
        <span className={r.redistribution_inflow_qty > 0 ? "font-medium text-forest-text" : "text-muted"}>
          {formatNumber(r.redistribution_inflow_qty)} u
        </span>
      ),
    },
    {
      key: "demand",
      header: "Window + safety",
      align: "right",
      render: (r) =>
        `${formatNumber(Math.round(r.forecast_demand_window + r.safety_stock_units))} u`,
    },
    {
      key: "order",
      header: "Order qty (pack)",
      align: "right",
      render: (r) =>
        r.covered_by_redistribution ? (
          <StatusBadge status="COVERED" />
        ) : (
          <span className="font-medium text-ink">
            {formatNumber(r.recommended_qty)} u{" "}
            <span className="text-minimum font-normal text-muted">
              (pack {r.pack_size})
            </span>
          </span>
        ),
    },
    {
      key: "cost",
      header: "Est. cost",
      align: "right",
      render: (r) => formatCurrency(r.estimated_cost, prefs.currencySymbol),
    },
    {
      key: "urgency",
      header: "Urgency",
      render: (r) => <StatusBadge status={r.urgency} />,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        pill="Netted ordering"
        title="Orders"
        subtitle="Order quantities subtract stock on hand, in-transit shipments, and pending transfer inflows, rounded to supplier pack sizes."
        actions={<StatusBadge status="SIMULATED" label="Simulated plan" />}
      />

      <Table
        columns={cols}
        rows={query.data?.items ?? []}
        rowKey={(r) => `${r.facility_id}-${r.medicine_id}`}
        isLoading={query.isLoading}
        error={query.error}
        onRetry={() => void query.refetch()}
        emptyMessage="All facilities are sufficiently stocked; no purchase orders needed."
      />
    </div>
  );
}
