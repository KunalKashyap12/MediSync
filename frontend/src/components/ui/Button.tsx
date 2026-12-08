import { ArrowUpRight } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "highlight" | "secondary" | "text" | "ghost" | "danger";
type Size = "sm" | "md";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-forest text-on-forest border border-forest hover:bg-forest-hover",
  highlight: "bg-lime text-ink border border-lime hover:bg-lime-hover",
  secondary: "bg-surface text-ink border border-line hover:bg-canvas",
  text: "bg-transparent text-forest-text border border-transparent hover:bg-mint-soft",
  ghost: "bg-transparent text-forest-text border border-transparent hover:bg-mint-soft",
  danger: "bg-critical-bg text-critical border border-transparent hover:opacity-90",
};

const SIZES: Record<Size, string> = {
  sm: "min-h-[2.5rem] px-4 py-2 text-minimum",
  md: "min-h-[2.75rem] px-5 py-2.5 text-secondary",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  arrow?: boolean;
  children: ReactNode;
}

export function Button({
  variant = "secondary",
  size = "sm",
  arrow = false,
  className = "",
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-pill font-medium transition duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-45 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...rest}
    >
      <span className="inline-flex items-center gap-2 whitespace-nowrap">{children}</span>
      {arrow && (
        <span
          aria-hidden="true"
          className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-pill ${
            variant === "primary"
              ? "bg-on-forest text-forest"
              : variant === "highlight"
                ? "bg-forest text-on-forest"
                : "bg-mint-soft text-forest-text"
          }`}
        >
          <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
        </span>
      )}
    </button>
  );
}
