import { Surface } from "./Surface";
import { Tooltip } from "./Tooltip";

export interface StatStripItem {
  label: string;
  value: string | number;
  detail?: string;
  tooltip?: string;
}

interface StatStripProps {
  items: StatStripItem[];
}

export function StatStrip({ items }: StatStripProps) {
  return (
    <Surface padding="none" radius="card" className="overflow-hidden">
      <div className="grid grid-cols-1 divide-y divide-line sm:grid-cols-2 lg:grid-cols-4 lg:divide-x lg:divide-y-0">
        {items.map((item) => (
          <div key={item.label} className="flex flex-col justify-between gap-2 px-5 py-4">
            <div className="flex items-center gap-1.5">
              <span className="text-minimum font-medium text-muted">{item.label}</span>
              {item.tooltip && <Tooltip text={item.tooltip} />}
            </div>
            <div>
              <div className="font-display text-kpi tabular-nums text-ink">{item.value}</div>
              {item.detail && (
                <p className="mt-1 text-minimum text-muted">{item.detail}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </Surface>
  );
}
