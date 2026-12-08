import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { EmptyState } from "./ui";

export type ChartVariant = "forecast" | "stock" | "bar";

export interface ChartSeriesPoint {
  label: string;
  [key: string]: string | number | null | undefined;
}

interface ChartProps {
  variant: ChartVariant;
  data: ChartSeriesPoint[];
  height?: number;
  referenceLabel?: string;
  referenceText?: string;
}

const TOOLTIP_STYLE = {
  backgroundColor: "var(--ms-surface)",
  borderColor: "var(--ms-line)",
  color: "var(--ms-ink)",
  borderRadius: "14px",
  fontSize: "0.875rem",
};

export function Chart({
  variant,
  data,
  height = 260,
  referenceLabel,
  referenceText,
}: ChartProps) {
  if (!data || data.length === 0) {
    return <EmptyState message="No chart points available." />;
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>
        {variant === "forecast" ? (
          <ComposedChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--ms-line)" />
            <XAxis dataKey="label" tick={{ fontSize: 14, fill: "var(--ms-muted)" }} minTickGap={18} />
            <YAxis tick={{ fontSize: 14, fill: "var(--ms-muted)" }} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Area
              type="monotone"
              dataKey="upper"
              stroke="none"
              fill="var(--ms-watch-bg)"
              fillOpacity={0.9}
              isAnimationActive={false}
              name="Upper 90%"
            />
            <Area
              type="monotone"
              dataKey="lower"
              stroke="none"
              fill="var(--ms-surface)"
              fillOpacity={0.9}
              isAnimationActive={false}
              name="Lower 90%"
            />
            <Line
              type="monotone"
              dataKey="actual"
              stroke="var(--ms-ink)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
              name="Historical"
            />
            <Line
              type="monotone"
              dataKey="predicted"
              stroke="var(--ms-forest)"
              strokeWidth={2.5}
              strokeDasharray="5 3"
              dot={false}
              isAnimationActive={false}
              name="Forecast"
            />
          </ComposedChart>
        ) : variant === "stock" ? (
          <ComposedChart data={data} margin={{ top: 28, right: 24, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--ms-line)" />
            <XAxis dataKey="label" tick={{ fontSize: 14, fill: "var(--ms-muted)" }} minTickGap={14} />
            <YAxis tick={{ fontSize: 14, fill: "var(--ms-muted)" }} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            {referenceLabel && (
              <ReferenceLine
                x={referenceLabel}
                stroke="var(--ms-critical-text)"
                strokeDasharray="4 4"
                label={{
                  value: referenceText ?? "Stockout",
                  position: "top",
                  dy: -8,
                  fill: "var(--ms-critical-text)",
                  fontSize: 14,
                  fontWeight: 600,
                }}
              />
            )}
            <Area
              type="monotone"
              dataKey="stock"
              stroke="var(--ms-forest)"
              fill="var(--ms-mint-soft)"
              fillOpacity={0.85}
              isAnimationActive={false}
              name="Projected stock"
            />
          </ComposedChart>
        ) : (
          <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--ms-line)" />
            <XAxis dataKey="label" tick={{ fontSize: 14, fill: "var(--ms-muted)" }} />
            <YAxis tick={{ fontSize: 14, fill: "var(--ms-muted)" }} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Bar
              dataKey="qty"
              fill="var(--ms-forest)"
              radius={[6, 6, 0, 0]}
              isAnimationActive={false}
              name="Batch qty"
            />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
