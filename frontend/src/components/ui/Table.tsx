import type { ReactNode } from "react";
import { AlertCircle, ArrowUpDown } from "lucide-react";

import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { SkeletonTable } from "./Skeleton";
import { Surface } from "./Surface";

export interface TableColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  sortable?: boolean;
  sortValue?: (row: T) => string | number;
  render: (row: T) => ReactNode;
}

interface TableProps<T> {
  columns: TableColumn<T>[];
  rows: T[];
  rowKey: (row: T, index: number) => string;
  isLoading?: boolean;
  error?: Error | null;
  onRetry?: () => void;
  emptyMessage?: string;
  onRowClick?: (row: T) => void;
  sortKey?: string | null;
  sortDir?: "asc" | "desc";
  onSortChange?: (key: string) => void;
  rowClassName?: (row: T) => string;
}

export function Table<T>({
  columns,
  rows,
  rowKey,
  isLoading = false,
  error = null,
  onRetry,
  emptyMessage = "No records available.",
  onRowClick,
  sortKey,
  sortDir,
  onSortChange,
  rowClassName,
}: TableProps<T>) {
  if (isLoading) {
    return <SkeletonTable rows={6} />;
  }

  if (error) {
    return (
      <Surface padding="md" variant="critical" className="border-line">
        <div className="flex flex-wrap items-center justify-between gap-3 text-secondary text-critical">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
            <span>Failed to load data: {error.message}</span>
          </div>
          {onRetry && (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              Retry
            </Button>
          )}
        </div>
      </Surface>
    );
  }

  if (rows.length === 0) {
    return <EmptyState message={emptyMessage} />;
  }

  return (
    <Surface padding="none" radius="card" className="overflow-hidden">
      <div
        tabIndex={0}
        role="region"
        aria-label="Scrollable data table"
        className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
      >
        <table className="min-w-full divide-y divide-line text-secondary">
          <thead className="bg-canvas">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`px-4 py-3 text-minimum font-medium text-muted ${
                    col.align === "right" ? "text-right" : "text-left"
                  }`}
                >
                  {col.sortable && onSortChange ? (
                    <button
                      type="button"
                      onClick={() => onSortChange(col.key)}
                      className={`inline-flex items-center gap-1.5 rounded-control transition duration-150 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${
                        sortKey === col.key ? "text-ink" : ""
                      }`}
                    >
                      <span>{col.header}</span>
                      <ArrowUpDown
                        className="h-3.5 w-3.5"
                        strokeWidth={1.5}
                        aria-hidden="true"
                      />
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line bg-surface">
            {rows.map((row, idx) => {
              const extra = rowClassName ? rowClassName(row) : "";
              return (
                <tr
                  key={rowKey(row, idx)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  data-sort-dir={sortDir}
                  className={`${
                    onRowClick ? "cursor-pointer hover:bg-canvas" : "hover:bg-canvas"
                  } transition duration-150 ease-out ${extra}`}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={`px-4 py-3 text-ink ${
                        col.align === "right"
                          ? "whitespace-nowrap text-right tabular-nums"
                          : "text-left"
                      }`}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Surface>
  );
}
