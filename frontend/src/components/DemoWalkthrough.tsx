import { ChevronLeft, ChevronRight, PlayCircle, X } from "lucide-react";

import { Button } from "./ui";

export type AppTab =
  | "dashboard"
  | "detail"
  | "redistribution"
  | "procurement"
  | "simulator"
  | "settings";

interface DemoStep {
  title: string;
  description: string;
  tab: AppTab;
  focusFacility?: string;
  focusMedicine?: string;
  focusAlertId?: string;
}

const DEMO_STEPS: DemoStep[] = [
  {
    title: "Step 1 of 5: Overview shortage detected",
    description:
      "Overview flags Amoxicillin 500mg (Demo: X) at Metro General with 5 units (4.0 days of stock left) vs 7-day delivery lead time.",
    tab: "dashboard",
  },
  {
    title: "Step 2 of 5: Inspect outlook and oldest-expiry-first lots",
    description:
      "Review Amoxicillin 500mg (Demo: X) at Metro General Hospital: projected stock runs out in 4 days.",
    tab: "detail",
    focusFacility: "FAC-A",
    focusMedicine: "MED-X",
  },
  {
    title: "Step 3 of 5: Spot expiring surplus at Northside Clinic",
    description:
      "Northside Clinic holds 100 units of Amoxicillin 500mg (Demo: X), including batch B-X-B1 (60 units expiring in 25 days).",
    tab: "detail",
    focusFacility: "FAC-B",
    focusMedicine: "MED-X",
  },
  {
    title: "Step 4 of 5: Review nearby sources and approve transfer",
    description:
      "Transfers shows Northside Clinic sending batch B-X-B1 to Metro General. Facility managers and network admins can approve to update simulated stock and write an audit log entry.",
    tab: "redistribution",
    focusAlertId: "STK-FAC-A-MED-X",
  },
  {
    title: "Step 5 of 5: Netted supplier orders",
    description:
      "Orders subtracts the approved or pending transfer so nothing is double-ordered. Open What-if to simulate an outbreak surge.",
    tab: "procurement",
  },
];

interface DemoWalkthroughProps {
  activeStep: number | null;
  onStepChange: (nextStep: number | null) => void;
  onApplyStep: (step: DemoStep) => void;
  onStartDemo?: () => Promise<void>;
}

export function DemoWalkthroughButton({
  activeStep,
  onStepChange,
  onApplyStep,
  onStartDemo,
}: DemoWalkthroughProps) {
  if (activeStep !== null) {
    return (
      <Button
        variant="secondary"
        size="sm"
        className="whitespace-nowrap"
        onClick={() => onStepChange(null)}
      >
        <X className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
        <span>Exit demo</span>
      </Button>
    );
  }

  return (
    <Button
      variant="highlight"
      size="sm"
      className="whitespace-nowrap"
      onClick={() => {
        void (async () => {
          if (onStartDemo) await onStartDemo();
          onStepChange(0);
          onApplyStep(DEMO_STEPS[0]);
        })();
      }}
    >
      <PlayCircle className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
      <span>Demo mode</span>
    </Button>
  );
}

export function DemoWalkthroughBanner({
  activeStep,
  onStepChange,
  onApplyStep,
}: Omit<DemoWalkthroughProps, "onStartDemo">) {
  if (activeStep === null) return null;

  const step = DEMO_STEPS[activeStep];
  const goTo = (idx: number) => {
    const clamped = Math.max(0, Math.min(DEMO_STEPS.length - 1, idx));
    onStepChange(clamped);
    onApplyStep(DEMO_STEPS[clamped]);
  };

  return (
    <div className="border-b border-line bg-mint-soft px-4 py-3">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-3">
        <div className="max-w-[70ch]">
          <div className="flex items-center gap-2 text-minimum font-medium text-forest-text">
            <PlayCircle className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
            <span>{step.title}</span>
          </div>
          <p className="mt-0.5 text-secondary text-ink">{step.description}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={activeStep === 0}
            onClick={() => goTo(activeStep - 1)}
          >
            <ChevronLeft className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
            <span>Back</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={activeStep === DEMO_STEPS.length - 1}
            onClick={() => goTo(activeStep + 1)}
          >
            <span>Next</span>
            <ChevronRight className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </Button>
          <Button
            variant="text"
            size="sm"
            aria-label="Exit demo mode"
            onClick={() => onStepChange(null)}
          >
            <X className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </Button>
        </div>
      </div>
    </div>
  );
}
