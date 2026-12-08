import type { ReactNode } from "react";

interface FieldProps {
  label: string;
  description?: string;
  htmlFor?: string;
  children: ReactNode;
  className?: string;
}

export function Field({
  label,
  description,
  htmlFor,
  children,
  className = "",
}: FieldProps) {
  return (
    <div className={`space-y-1.5 ${className}`}>
      <label
        htmlFor={htmlFor}
        className="block text-minimum font-medium text-muted"
      >
        {label}
      </label>
      {children}
      {description && (
        <p className="text-minimum text-muted">{description}</p>
      )}
    </div>
  );
}
