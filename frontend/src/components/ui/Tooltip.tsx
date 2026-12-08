import { HelpCircle } from "lucide-react";

interface TooltipProps {
  text: string;
}

export function Tooltip({ text }: TooltipProps) {
  return (
    <button
      type="button"
      title={text}
      aria-label={text}
      className="inline-flex cursor-help items-center rounded-control p-0.5 text-muted transition duration-150 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
    >
      <HelpCircle className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
    </button>
  );
}
