import type { LucideIcon } from "lucide-react";

import { getStatusStyle, type StatusKey } from "../../lib/status";
import { Surface } from "./Surface";
import { Tooltip } from "./Tooltip";

export interface StatCardProps {
  label: string;
  value: string | number;
  detail?: string;
  tooltip?: string;
  icon: LucideIcon;
  tone?: StatusKey;
  className?: string;
}

export function StatCard({
  label,
  value,
  detail,
  tooltip,
  icon: Icon,
  tone = "TRANSFER",
  className = "",
}: StatCardProps) {
  const style = getStatusStyle(tone);

  return (
    <Surface padding="md" className={`flex flex-col justify-between gap-4 ${className}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="text-minimum font-medium text-muted">{label}</span>
          {tooltip && <Tooltip text={tooltip} />}
        </div>
        <span
          className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-pill ${style.iconChipClass}`}
        >
          <Icon className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
        </span>
      </div>
      <div>
        <div className="font-display text-kpi tabular-nums text-ink">{value}</div>
        {detail && <p className="mt-1.5 text-minimum text-muted">{detail}</p>}
      </div>
    </Surface>
  );
}
