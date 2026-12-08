import type { ReactNode } from "react";

interface ChipProps {
  label: string;
  active?: boolean;
  onClick?: () => void;
  icon?: ReactNode;
  suffix?: string;
}

export function Chip({
  label,
  active = false,
  onClick,
  icon,
  suffix,
}: ChipProps) {
  const baseClass = active
    ? "bg-forest text-on-forest border-forest"
    : "bg-surface text-ink border-line hover:bg-canvas";

  if (!onClick) {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-capsule border px-3 py-1 text-minimum font-medium ${baseClass}`}
      >
        {icon}
        <span>{label}</span>
        {suffix && <span className="text-muted">{suffix}</span>}
      </span>
    );
  }

  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex min-h-[2.5rem] items-center gap-1.5 rounded-capsule border px-3.5 py-1.5 text-minimum font-medium transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest ${baseClass}`}
    >
      {icon}
      <span>{label}</span>
      {suffix && <span className={active ? "text-on-forest/90" : "text-muted"}>{suffix}</span>}
    </button>
  );
}
