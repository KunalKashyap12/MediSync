import { ArrowUpRight } from "lucide-react";

import { getCategoryMeta } from "../../lib/categories";

interface CategoryCardProps {
  category: string;
  lineCount: number;
  atRiskCount: number;
  onClick?: () => void;
}

export function CategoryCard({
  category,
  lineCount,
  atRiskCount,
  onClick,
}: CategoryCardProps) {
  const meta = getCategoryMeta(category);
  const Icon = meta.icon;

  return (
    <button
      type="button"
      onClick={onClick}
      className={`group flex flex-col justify-between gap-4 rounded-card border border-line/80 ${meta.bgClass} p-5 text-left transition duration-150 ease-out hover:-translate-y-0.5 hover:border-forest/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest`}
    >
      <div className="flex items-start justify-between gap-3">
        <span className="inline-flex h-10 w-10 items-center justify-center rounded-pill bg-surface text-forest-text">
          <Icon className="h-5 w-5" strokeWidth={1.6} aria-hidden="true" />
        </span>
        <span
          aria-hidden="true"
          className="inline-flex h-8 w-8 items-center justify-center rounded-pill bg-surface/80 text-ink opacity-70 transition group-hover:bg-forest group-hover:text-on-forest group-hover:opacity-100"
        >
          <ArrowUpRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        </span>
      </div>
      <div>
        <div className="font-display text-card-title text-ink">{meta.shortLabel}</div>
        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-minimum text-muted">
          <span className="tabular-nums">{lineCount} lines</span>
          {atRiskCount > 0 ? (
            <span className="inline-flex items-center gap-1.5 rounded-pill bg-surface px-2.5 py-0.5 font-medium text-critical">
              <span className="h-1.5 w-1.5 rounded-pill bg-critical" aria-hidden="true" />
              <span className="tabular-nums">{atRiskCount} at risk</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-pill bg-surface px-2.5 py-0.5 font-medium text-safe">
              <span className="h-1.5 w-1.5 rounded-pill bg-safe" aria-hidden="true" />
              <span>All safe</span>
            </span>
          )}
        </div>
      </div>
    </button>
  );
}
