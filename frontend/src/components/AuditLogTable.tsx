import { useQuery } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { AuditLogOut } from "../types/domain";
import { Table, type TableColumn } from "./ui";

export function AuditLogTable() {
  const query = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => api.getAuditLogs(100),
  });

  const cols: TableColumn<AuditLogOut>[] = [
    {
      key: "time",
      header: "Timestamp",
      render: (r) => (
        <span className="tabular-nums text-muted">
          {r.created_at.replace("T", " ").slice(0, 19)}
        </span>
      ),
    },
    {
      key: "actor",
      header: "Actor",
      render: (r) => (
        <div>
          <div className="font-semibold text-ink">{r.actor}</div>
          <div className="text-caption text-muted">{r.actor_role}</div>
        </div>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (r) => (
        <span className="font-semibold text-ink">
          {r.entity_type} · {r.action}
        </span>
      ),
    },
    {
      key: "entity",
      header: "Target",
      render: (r) => <span className="tabular-nums text-muted">{r.entity_id}</span>,
    },
  ];

  return (
    <Table
      columns={cols}
      rows={query.data ?? []}
      rowKey={(r) => String(r.id)}
      isLoading={query.isLoading}
      error={query.error}
      onRetry={() => void query.refetch()}
      emptyMessage="No audit log entries recorded yet."
    />
  );
}
