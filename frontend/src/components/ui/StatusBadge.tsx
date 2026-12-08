import { getStatusStyle, type StatusKey } from "../../lib/status";

interface StatusBadgeProps {
  status: StatusKey;
  label?: string;
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const style = getStatusStyle(status);
  const text = (label ?? style.label).trim() || style.label;

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-capsule px-2.5 py-0.5 text-minimum font-medium ${style.badgeClass}`}
    >
      <span
        className={`h-2 w-2 shrink-0 rounded-capsule ${style.dotClass}`}
        aria-hidden="true"
      />
      <span>{text}</span>
    </span>
  );
}

export const Badge = StatusBadge;
