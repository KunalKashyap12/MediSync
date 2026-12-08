import type { ReactNode } from "react";

import { Pill } from "./Pill";

interface PageHeaderProps {
  pill?: string;
  title?: string;
  subtitle?: string;
  actions?: ReactNode;
}

export function PageHeader({ pill, title, subtitle, actions }: PageHeaderProps) {
  if (!pill && !title && !subtitle && !actions) return null;

  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-[70ch]">
        {pill && <Pill className="mb-3">{pill}</Pill>}
        {title && <h1 className="font-display text-page-title text-ink">{title}</h1>}
        {subtitle && <p className="mt-2 text-secondary text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
