import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

import { Button } from "./Button";

interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: ReactNode;
}

export function Drawer({ open, onClose, title, subtitle, children }: DrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-backdrop transition duration-150 ease-out"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
    >
      <div
        className="flex h-full w-full max-w-2xl flex-col border-l border-line bg-surface shadow-float transition duration-150 ease-out"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-6 py-4">
          <div>
            <h2 className="font-display text-section text-ink">{title}</h2>
            {subtitle && <p className="mt-1 text-minimum text-muted">{subtitle}</p>}
          </div>
          <Button
            variant="text"
            size="sm"
            onClick={onClose}
            aria-label="Close panel"
          >
            <X className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </Button>
        </div>
        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
}
