import type { ReactNode } from "react";

type PillTone = "default" | "mint" | "sky" | "peach" | "lime" | "forest";

const TONE_CLASSES: Record<PillTone, string> = {
  default: "border-line bg-surface text-ink",
  mint: "border-transparent bg-mint-soft text-forest-text",
  sky: "border-transparent bg-sky-soft text-watch",
  peach: "border-transparent bg-peach-soft text-high",
  lime: "border-transparent bg-lime text-ink",
  forest: "border-transparent bg-forest text-on-forest",
};

interface PillProps {
  tone?: PillTone;
  className?: string;
  children: ReactNode;
}

export function Pill({ tone = "default", className = "", children }: PillProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1 text-minimum font-medium ${TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
