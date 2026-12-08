import type { LucideIcon } from "lucide-react";
import { Inbox } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "./Button";
import { Surface } from "./Surface";

interface EmptyStateProps {
  illustration?: ReactNode;
  icon?: LucideIcon;
  title?: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  illustration,
  icon: Icon = Inbox,
  title,
  message,
  actionLabel,
  onAction,
}: EmptyStateProps) {
  return (
    <Surface padding="lg" className="flex flex-col items-center justify-center gap-3 text-center">
      {illustration ? (
        <div className="mb-1">{illustration}</div>
      ) : (
        <span
          aria-hidden="true"
          className="inline-flex h-11 w-11 items-center justify-center rounded-pill border border-line bg-canvas text-forest-text"
        >
          <Icon className="h-5 w-5" strokeWidth={1.6} aria-hidden="true" />
        </span>
      )}
      {title && <h3 className="font-display text-card-title text-ink">{title}</h3>}
      <p className="max-w-[46ch] text-secondary text-muted">{message}</p>
      {actionLabel && onAction && (
        <Button variant="secondary" size="sm" onClick={onAction} arrow>
          {actionLabel}
        </Button>
      )}
    </Surface>
  );
}
