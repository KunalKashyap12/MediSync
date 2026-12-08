import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck, Sparkles } from "lucide-react";

import { api } from "../lib/api";
import { formatCurrency } from "../lib/format";
import { usePreferences } from "../lib/preferences";
import { Badge, Button, Card, EmptyState, SkeletonCard, Surface } from "./ui";

interface ExplainPanelProps {
  alertId: string | null;
}

export function ExplainPanel({ alertId }: ExplainPanelProps) {
  const [showRawFacts, setShowRawFacts] = useState(false);
  const { prefs } = usePreferences();

  const query = useQuery({
    queryKey: ["explain", alertId],
    queryFn: () => api.getExplanation(alertId!),
    enabled: Boolean(alertId),
  });

  if (!alertId) {
    return (
      <EmptyState message="Select a transfer or click Why? on any item to inspect its verified explanation." />
    );
  }

  if (query.isLoading) {
    return <SkeletonCard />;
  }

  if (query.error || !query.data) {
    return (
      <Card padding="md" className="border-critical-border bg-critical-bg text-secondary text-critical">
        Unable to load explanation: {query.error?.message ?? "Unknown error"}
      </Card>
    );
  }

  const { facts, explanation_text, source, validated } = query.data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-accent" strokeWidth={1.5} aria-hidden="true" />
          <h3 className="text-h3 text-ink">Verified Decision Rationale</h3>
        </div>
        <Badge
          status={validated ? "SAFE" : "HIGH"}
          label={
            prefs.advancedMode
              ? `${validated ? "Verified" : "Unverified"} (${source})`
              : validated
              ? "Facts verified"
              : "Unverified"
          }
        />
      </div>

      <Card padding="sm" className="bg-bg">
        <p className="text-body leading-relaxed text-ink">{explanation_text}</p>
      </Card>

      {facts.alert_type === "TRANSFER" && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Card padding="sm">
            <div className="text-caption text-muted">Distance</div>
            <div className="mt-0.5 text-secondary font-semibold tabular-nums text-ink">
              {String(facts.metrics.distance_km ?? "—")} km
            </div>
          </Card>
          <Card padding="sm">
            <div className="text-caption text-muted">Est. Cost</div>
            <div className="mt-0.5 text-secondary font-semibold tabular-nums text-ink">
              {formatCurrency(Number(facts.metrics.est_cost ?? 0), prefs.currencySymbol)}
            </div>
          </Card>
          <Card padding="sm">
            <div className="text-caption text-muted">Expiry Check</div>
            <div className="mt-0.5 text-caption font-semibold text-safe">
              {String(facts.metrics.expiry_check ?? "Consumed before expiry")}
            </div>
          </Card>
          <Card padding="sm">
            <div className="text-caption text-muted">Confidence</div>
            <div className="mt-0.5 text-secondary font-semibold tabular-nums text-ink">
              {Math.round(Number(facts.metrics.confidence ?? 0) * 100)}%
            </div>
          </Card>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <Surface padding="sm" className="bg-canvas">
          <h4 className="text-minimum font-medium text-muted">
            Cause drivers
          </h4>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-minimum text-ink">
            {facts.cause_drivers.map((d, i) => (
              <li key={i}>{d}</li>
            ))}
          </ul>
        </Surface>
        <Surface padding="sm">
          <h4 className="text-minimum font-medium text-muted">
            Expected impact & alternatives
          </h4>
          <p className="mt-2 flex items-center gap-1.5 text-caption font-semibold text-safe">
            <ShieldCheck className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
            <span>{facts.expected_impact}</span>
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-minimum text-muted">
            {facts.alternatives.map((alt, i) => (
              <li key={i}>{alt}</li>
            ))}
          </ul>
        </Surface>
      </div>

      {prefs.advancedMode && (
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowRawFacts((v) => !v)}
          >
            {showRawFacts ? "Hide" : "Show"} Grounded Facts JSON
          </Button>
          {showRawFacts && (
            <pre className="mt-2 max-h-60 overflow-auto rounded-control border border-line bg-canvas p-3 font-sans text-minimum tabular-nums text-ink">
              {JSON.stringify(facts, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
