import type { ReactNode } from "react";

type SurfaceVariant =
  | "surface"
  | "paper"
  | "canvas"
  | "forest"
  | "petrol"
  | "mint-soft"
  | "petrol-soft"
  | "sky-soft"
  | "peach-soft"
  | "lime-soft"
  | "critical";

type Padding = "none" | "sm" | "md" | "lg";
type Radius = "card" | "hero" | "control" | "float";

interface SurfaceProps {
  variant?: SurfaceVariant;
  padding?: Padding;
  radius?: Radius;
  bordered?: boolean;
  floating?: boolean;
  className?: string;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<SurfaceVariant, string> = {
  surface: "bg-surface text-ink",
  paper: "bg-surface text-ink",
  canvas: "bg-canvas text-ink",
  forest: "bg-forest text-on-forest",
  petrol: "bg-forest text-on-forest",
  "mint-soft": "bg-mint-soft text-ink",
  "petrol-soft": "bg-mint-soft text-ink",
  "sky-soft": "bg-sky-soft text-ink",
  "peach-soft": "bg-peach-soft text-ink",
  "lime-soft": "bg-lime-soft text-ink",
  critical: "bg-critical-bg text-ink",
};

const PADDING_CLASSES: Record<Padding, string> = {
  none: "",
  sm: "p-4",
  md: "p-6",
  lg: "p-8",
};

const RADIUS_CLASSES: Record<Radius, string> = {
  card: "rounded-card",
  hero: "rounded-hero",
  control: "rounded-control",
  float: "rounded-float",
};

export function Surface({
  variant = "surface",
  padding = "md",
  radius = "card",
  bordered = true,
  floating = false,
  className = "",
  children,
}: SurfaceProps) {
  const borderClass = bordered
    ? variant === "forest" || variant === "petrol"
      ? "border border-forest"
      : variant === "critical"
        ? "border border-critical/25"
        : "border border-line"
    : "";

  const shadowClass = floating ? "shadow-float" : "";

  return (
    <div
      className={`${RADIUS_CLASSES[radius]} ${VARIANT_CLASSES[variant]} ${PADDING_CLASSES[padding]} ${borderClass} ${shadowClass} ${className}`}
    >
      {children}
    </div>
  );
}

export function Card({
  padding = "md",
  bordered = true,
  className = "",
  children,
}: {
  padding?: Padding;
  bordered?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Surface variant="surface" padding={padding} bordered={bordered} className={className}>
      {children}
    </Surface>
  );
}

export function CardHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 className="font-display text-card-title text-ink">{title}</h3>
        {subtitle && <p className="mt-1 text-minimum text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
