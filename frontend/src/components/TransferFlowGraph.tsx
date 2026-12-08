import { COPY } from "../lib/copy";
import { formatCover } from "../lib/format";
import type { FacilityOut, HeatmapCell, TransferProposalOut } from "../types/domain";
import { EmptyState } from "./ui";

interface TransferFlowGraphProps {
  facilities: FacilityOut[];
  transfers: TransferProposalOut[];
  heatmap: HeatmapCell[];
  medicineId: string;
  selectedTransferId: string | null;
  onSelectTransfer: (trf: TransferProposalOut) => void;
}

interface NodeCard {
  facilityId: string;
  name: string;
  usableStock: number;
  daysLeft: number;
  riskLevel: string;
  y: number;
}

function wrapFacilityName(name: string, maxChars = 22): [string, string | null] {
  if (name.length <= maxChars) return [name, null];
  const words = name.split(" ");
  let line1 = "";
  let line2 = "";
  for (const word of words) {
    if (!line2 && (line1 ? `${line1} ${word}` : word).length <= maxChars) {
      line1 = line1 ? `${line1} ${word}` : word;
    } else {
      line2 = line2 ? `${line2} ${word}` : word;
    }
  }
  if (!line1) {
    return [name.slice(0, maxChars), name.slice(maxChars)];
  }
  return [line1, line2 || null];
}

export function TransferFlowGraph({
  facilities,
  transfers,
  heatmap,
  medicineId,
  selectedTransferId,
  onSelectTransfer,
}: TransferFlowGraphProps) {
  if (transfers.length === 0) {
    return <EmptyState message="No transfer links proposed for this medicine." />;
  }

  const facMap = new Map(facilities.map((f) => [f.id, f]));
  const cellMap = new Map(
    heatmap
      .filter((c) => c.medicine_id === medicineId)
      .map((c) => [c.facility_id, c])
  );

  const donorIds = Array.from(new Set(transfers.map((t) => t.from_facility_id)));
  const receiverIds = Array.from(new Set(transfers.map((t) => t.to_facility_id)));

  const cardWidth = 236;
  const cardHeight = 96;
  const cardGap = 18;
  const topOffset = 46;
  const leftX = 16;
  const rightX = 512;
  const svgWidth = 764;

  const buildNodes = (ids: string[]): NodeCard[] =>
    ids.map((id, idx) => {
      const fac = facMap.get(id);
      const cell = cellMap.get(id);
      return {
        facilityId: id,
        name: fac?.name ?? id,
        usableStock: cell?.usable_stock ?? 0,
        daysLeft: cell?.days_of_cover ?? 0,
        riskLevel: cell?.risk_level ?? "LOW",
        y: topOffset + idx * (cardHeight + cardGap),
      };
    });

  const donors = buildNodes(donorIds);
  const receivers = buildNodes(receiverIds);
  const maxRows = Math.max(donors.length, receivers.length, 1);
  const svgHeight = topOffset + maxRows * (cardHeight + cardGap) + 14;

  const donorPos = new Map(donors.map((d) => [d.facilityId, d]));
  const receiverPos = new Map(receivers.map((r) => [r.facilityId, r]));

  const maxStock = Math.max(
    1,
    ...donors.map((d) => d.usableStock),
    ...receivers.map((r) => r.usableStock)
  );
  const maxQty = Math.max(1, ...transfers.map((t) => t.qty));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-4 text-minimum text-ink">
        <span className="inline-flex items-center gap-2 font-medium text-safe">
          <span className="h-3 w-3 rounded-capsule bg-safe" aria-hidden="true" />
          <span>Has extra stock</span>
        </span>
        <span className="inline-flex items-center gap-2 font-medium text-critical">
          <span className="h-3 w-3 rounded-capsule bg-critical" aria-hidden="true" />
          <span>Running low</span>
        </span>
        <span className="inline-flex items-center gap-2 font-medium text-forest-text">
          <span className="inline-block h-1.5 w-6 rounded-capsule bg-forest" aria-hidden="true" />
          <span>Link width equals quantity</span>
        </span>
      </div>

      <svg
        viewBox={`0 0 ${svgWidth} ${svgHeight}`}
        className="w-full rounded-card border border-line bg-surface"
        role="img"
        aria-label="Two-column medicine transfer flow"
      >
        <text
          x={leftX}
          y={26}
          fontSize={14}
          fontWeight={600}
          fill="var(--ms-safe-text)"
        >
          Has extra stock
        </text>
        <text
          x={rightX}
          y={26}
          fontSize={14}
          fontWeight={600}
          fill="var(--ms-critical-text)"
        >
          Running low
        </text>

        {transfers.map((trf, idx) => {
          const src = donorPos.get(trf.from_facility_id);
          const dst = receiverPos.get(trf.to_facility_id);
          if (!src || !dst) return null;

          const x1 = leftX + cardWidth;
          const y1 = src.y + cardHeight / 2;
          const x2 = rightX;
          const y2 = dst.y + cardHeight / 2;
          const cx1 = x1 + (x2 - x1) * 0.42;
          const cx2 = x1 + (x2 - x1) * 0.58;

          const strokeW = Math.max(2.5, Math.min(10, (trf.qty / maxQty) * 9));
          const isSelected = trf.id === selectedTransferId;
          const strokeColor =
            trf.status === "APPROVED"
              ? "var(--ms-safe-text)"
              : trf.status === "REJECTED"
              ? "var(--ms-muted)"
              : "var(--ms-forest)";

          const stagger = transfers.length > 1 ? ((idx % 3) - 1) * 24 : 0;
          const labelX = (x1 + x2) / 2 + stagger;
          const labelY = (y1 + y2) / 2 + (idx % 2 === 0 ? -14 : 16);

          return (
            <g
              key={trf.id}
              onClick={() => onSelectTransfer(trf)}
              className="cursor-pointer"
            >
              <path
                d={`M ${x1} ${y1} C ${cx1} ${y1}, ${cx2} ${y2}, ${x2} ${y2}`}
                fill="none"
                stroke={strokeColor}
                strokeWidth={isSelected ? strokeW + 2 : strokeW}
                strokeOpacity={trf.status === "REJECTED" ? 0.35 : 0.85}
              />
              <rect
                x={labelX - 54}
                y={labelY - 13}
                width={108}
                height={26}
                rx={13}
                fill="var(--ms-surface)"
                stroke={strokeColor}
                strokeWidth={isSelected ? 1.8 : 1.2}
              />
              <text
                x={labelX}
                y={labelY + 5}
                textAnchor="middle"
                fontSize={14}
                fontWeight={600}
                fill="var(--ms-ink)"
              >
                {trf.qty} u, {Math.round(trf.distance_km)} km
              </text>
            </g>
          );
        })}

        {donors.map((d) => {
          const barW = Math.max(12, Math.round((d.usableStock / maxStock) * (cardWidth - 24)));
          const [l1, l2] = wrapFacilityName(d.name);
          return (
            <g key={`d-${d.facilityId}`}>
              <rect
                x={leftX}
                y={d.y}
                width={cardWidth}
                height={cardHeight}
                rx={12}
                fill="var(--ms-safe-bg)"
                stroke="var(--ms-safe-text)"
                strokeWidth={1.25}
              />
              <text
                x={leftX + 12}
                y={d.y + 24}
                fontSize={14}
                fontWeight={600}
                fill="var(--ms-ink)"
              >
                <tspan x={leftX + 12} dy={0}>{l1}</tspan>
                {l2 && <tspan x={leftX + 12} dy={17}>{l2}</tspan>}
              </text>
              <rect
                x={leftX + 12}
                y={d.y + 52}
                width={cardWidth - 24}
                height={6}
                rx={3}
                fill="var(--ms-line)"
              />
              <rect
                x={leftX + 12}
                y={d.y + 52}
                width={barW}
                height={6}
                rx={3}
                fill="var(--ms-safe-text)"
              />
              <text
                x={leftX + 12}
                y={d.y + 78}
                fontSize={14}
                fontWeight={600}
                fill="var(--ms-safe-text)"
              >
                {d.usableStock} u, {COPY.terms.daysOfStockLeft}: {formatCover(d.daysLeft)}
              </text>
            </g>
          );
        })}

        {receivers.map((r) => {
          const isHigh = r.riskLevel === "HIGH";
          const cardBg = isHigh ? "var(--ms-high-bg)" : "var(--ms-critical-bg)";
          const textColor = isHigh ? "var(--ms-high-text)" : "var(--ms-critical-text)";
          const barW = Math.max(8, Math.round((r.usableStock / maxStock) * (cardWidth - 24)));
          const [l1, l2] = wrapFacilityName(r.name);
          return (
            <g key={`r-${r.facilityId}`}>
              <rect
                x={rightX}
                y={r.y}
                width={cardWidth}
                height={cardHeight}
                rx={12}
                fill={cardBg}
                stroke={textColor}
                strokeWidth={1.25}
              />
              <text
                x={rightX + 12}
                y={r.y + 24}
                fontSize={14}
                fontWeight={600}
                fill="var(--ms-ink)"
              >
                <tspan x={rightX + 12} dy={0}>{l1}</tspan>
                {l2 && <tspan x={rightX + 12} dy={17}>{l2}</tspan>}
              </text>
              <rect
                x={rightX + 12}
                y={r.y + 52}
                width={cardWidth - 24}
                height={6}
                rx={3}
                fill="var(--ms-line)"
              />
              <rect
                x={rightX + 12}
                y={r.y + 52}
                width={barW}
                height={6}
                rx={3}
                fill={textColor}
              />
              <text
                x={rightX + 12}
                y={r.y + 78}
                fontSize={14}
                fontWeight={600}
                fill={textColor}
              >
                {r.usableStock} u, {COPY.terms.daysOfStockLeft}: {formatCover(r.daysLeft)}
              </text>
            </g>
          );
        })}
      </svg>

      <p className="text-minimum text-muted">
        Read left to right: facilities with surplus send units along curved links to facilities running low. Click any link to inspect the rationale.
      </p>
    </div>
  );
}
