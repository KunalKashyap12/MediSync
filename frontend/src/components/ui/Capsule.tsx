import { getStatusStyle } from "../../lib/status";
import type { RiskLevel } from "../../types/domain";

export type CapsuleTone = RiskLevel | "SAFE" | "WATCH" | "PETROL" | "FOREST";

interface CapsuleProps {
  tone: CapsuleTone;
  size?: "sm" | "md";
  ariaLabel?: string;
  onClick?: () => void;
  onMouseEnter?: () => void;
  onMouseLeave?: () => void;
  onFocus?: () => void;
  onBlur?: () => void;
  animate?: boolean;
  delayMs?: number;
  className?: string;
}

function getCapsuleToneClass(tone: CapsuleTone): string {
  if (tone === "PETROL" || tone === "FOREST") {
    return "bg-forest";
  }
  return getStatusStyle(tone).capsuleClass;
}

export function Capsule({
  tone,
  size = "md",
  ariaLabel,
  onClick,
  onMouseEnter,
  onMouseLeave,
  onFocus,
  onBlur,
  animate = false,
  delayMs = 0,
  className = "",
}: CapsuleProps) {
  const dims = size === "sm" ? "h-2.5 w-5" : "h-3 w-6";
  const toneClass = getCapsuleToneClass(tone);
  const animClass = animate ? "ms-capsule-animate" : "";
  const style = animate ? { animationDelay: `${delayMs}ms` } : undefined;

  if (!onClick) {
    return (
      <span
        role={ariaLabel ? "img" : undefined}
        aria-hidden={ariaLabel ? undefined : true}
        aria-label={ariaLabel}
        style={style}
        className={`inline-block shrink-0 rounded-capsule ${dims} ${toneClass} ${animClass} ${className}`}
      />
    );
  }

  return (
    <button
      type="button"
      aria-label={ariaLabel}
      onClick={onClick}
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
      onFocus={onFocus}
      onBlur={onBlur}
      style={style}
      className={`inline-block shrink-0 cursor-pointer rounded-capsule transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest focus-visible:ring-offset-2 focus-visible:ring-offset-surface ${dims} ${toneClass} ${animClass} ${className}`}
    />
  );
}

export function CapsuleBrandMark({ inverse = false }: { inverse?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1" aria-hidden="true">
      <Capsule
        tone="SAFE"
        size="sm"
        className={inverse ? "!border-on-forest" : ""}
      />
      <Capsule tone="HIGH" size="sm" />
      <Capsule
        tone="FOREST"
        size="sm"
        className={inverse ? "!bg-on-forest" : ""}
      />
    </span>
  );
}

interface CapsuleGaugeProps {
  riskLevel: RiskLevel;
  label: string;
}

export function CapsuleGauge({ riskLevel, label }: CapsuleGaugeProps) {
  return (
    <span className="inline-flex items-center gap-2 tabular-nums">
      <Capsule tone={riskLevel} size="sm" />
      <span className="text-secondary font-medium text-ink">{label}</span>
    </span>
  );
}
