import { Mail, MapPin, Phone } from "lucide-react";

import type { AppTab } from "./DemoWalkthrough";
import { MediSyncLogo } from "./ui";

interface FooterProps {
  onNavigateTab: (tab: AppTab) => void;
}

const NAV_LINKS: { id: AppTab; label: string }[] = [
  { id: "dashboard", label: "Overview" },
  { id: "detail", label: "Inventory" },
  { id: "redistribution", label: "Transfers" },
  { id: "procurement", label: "Orders" },
  { id: "simulator", label: "Predict" },
  { id: "settings", label: "Settings" },
];

export function Footer({ onNavigateTab }: FooterProps) {
  return (
    <footer className="mt-12 border-t border-line bg-surface">
      <div className="mx-auto max-w-[1240px] px-4 py-8 sm:px-6">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-[1.2fr_1fr_1fr]">
          <div className="space-y-2.5">
            <div className="flex items-center gap-2.5">
              <MediSyncLogo size="sm" />
              <span className="font-display text-card-title text-ink">MediSync</span>
            </div>
            <p className="max-w-[32ch] text-minimum text-muted">
              Hospital-network medicine supply intelligence. Spot shortages early and move
              expiring stock in time.
            </p>
          </div>

          <div className="space-y-2.5">
            <h2 className="font-display text-minimum font-semibold text-ink">Navigate</h2>
            <nav aria-label="Footer navigation" className="grid grid-cols-2 gap-x-4 gap-y-1.5">
              {NAV_LINKS.map((link) => (
                <button
                  key={link.id}
                  type="button"
                  onClick={() => {
                    onNavigateTab(link.id);
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                  className="w-fit rounded-control py-0.5 text-left text-minimum text-muted transition hover:text-forest-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                >
                  {link.label}
                </button>
              ))}
            </nav>
          </div>

          <div className="space-y-2.5">
            <h2 className="font-display text-minimum font-semibold text-ink">
              Contact (Simulated)
            </h2>
            <ul className="space-y-1.5 text-minimum text-muted">
              <li className="flex items-center gap-2">
                <MapPin className="h-3.5 w-3.5 shrink-0 text-forest-text" aria-hidden="true" />
                <span>Central District Hub, Bengaluru</span>
              </li>
              <li className="flex items-center gap-2">
                <Mail className="h-3.5 w-3.5 shrink-0 text-forest-text" aria-hidden="true" />
                <span>ops@medisync.demo</span>
              </li>
              <li className="flex items-center gap-2">
                <Phone className="h-3.5 w-3.5 shrink-0 text-forest-text" aria-hidden="true" />
                <span className="tabular-nums">+91 11 4000 0199 · 24/7 Dispatch</span>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-7 flex flex-col items-start justify-between gap-2 border-t border-line pt-4 text-minimum text-muted sm:flex-row sm:items-center">
          <span>© 2026 MediSync · Simulated demo</span>
          <span>Not for clinical use</span>
        </div>
      </div>
    </footer>
  );
}
