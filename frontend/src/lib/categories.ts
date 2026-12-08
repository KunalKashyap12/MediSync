import {
  Baby,
  Droplet,
  Droplets,
  HeartPulse,
  Pill,
  Siren,
  Stethoscope,
  Syringe,
  Wind,
  type LucideIcon,
} from "lucide-react";

export type PastelTint = "mint-soft" | "sky-soft" | "peach-soft" | "lime-soft";

export interface CategoryMeta {
  name: string;
  shortLabel: string;
  tint: PastelTint;
  bgClass: string;
  pillClass: string;
  icon: LucideIcon;
  tiltClass: string;
}

const TINT_BG: Record<PastelTint, string> = {
  "mint-soft": "bg-mint-soft",
  "sky-soft": "bg-sky-soft",
  "peach-soft": "bg-peach-soft",
  "lime-soft": "bg-lime-soft",
};

const TINT_PILL: Record<PastelTint, string> = {
  "mint-soft": "bg-mint-soft text-ink",
  "sky-soft": "bg-sky-soft text-ink",
  "peach-soft": "bg-peach-soft text-ink",
  "lime-soft": "bg-lime-soft text-ink",
};

export const CATEGORY_MAP: Record<string, CategoryMeta> = {
  Antibiotics: {
    name: "Antibiotics",
    shortLabel: "Antibiotics",
    tint: "mint-soft",
    bgClass: TINT_BG["mint-soft"],
    pillClass: TINT_PILL["mint-soft"],
    icon: Pill,
    tiltClass: "-rotate-1",
  },
  "Analgesics & Antipyretics": {
    name: "Analgesics & Antipyretics",
    shortLabel: "Analgesics",
    tint: "sky-soft",
    bgClass: TINT_BG["sky-soft"],
    pillClass: TINT_PILL["sky-soft"],
    icon: Stethoscope,
    tiltClass: "rotate-1",
  },
  Cardiac: {
    name: "Cardiac",
    shortLabel: "Cardiac",
    tint: "peach-soft",
    bgClass: TINT_BG["peach-soft"],
    pillClass: TINT_PILL["peach-soft"],
    icon: HeartPulse,
    tiltClass: "-rotate-1",
  },
  Diabetes: {
    name: "Diabetes",
    shortLabel: "Diabetes",
    tint: "lime-soft",
    bgClass: TINT_BG["lime-soft"],
    pillClass: TINT_PILL["lime-soft"],
    icon: Droplet,
    tiltClass: "rotate-1",
  },
  "Maternal & Neonatal": {
    name: "Maternal & Neonatal",
    shortLabel: "Maternal",
    tint: "peach-soft",
    bgClass: TINT_BG["peach-soft"],
    pillClass: TINT_PILL["peach-soft"],
    icon: Baby,
    tiltClass: "-rotate-1",
  },
  Respiratory: {
    name: "Respiratory",
    shortLabel: "Respiratory",
    tint: "sky-soft",
    bgClass: TINT_BG["sky-soft"],
    pillClass: TINT_PILL["sky-soft"],
    icon: Wind,
    tiltClass: "rotate-1",
  },
  "Fluids & ORS": {
    name: "Fluids & ORS",
    shortLabel: "Fluids & ORS",
    tint: "mint-soft",
    bgClass: TINT_BG["mint-soft"],
    pillClass: TINT_PILL["mint-soft"],
    icon: Droplets,
    tiltClass: "-rotate-1",
  },
  "Vaccines & Biologicals": {
    name: "Vaccines & Biologicals",
    shortLabel: "Vaccines",
    tint: "sky-soft",
    bgClass: TINT_BG["sky-soft"],
    pillClass: TINT_PILL["sky-soft"],
    icon: Syringe,
    tiltClass: "rotate-1",
  },
  Gastro: {
    name: "Gastro",
    shortLabel: "Gastro",
    tint: "lime-soft",
    bgClass: TINT_BG["lime-soft"],
    pillClass: TINT_PILL["lime-soft"],
    icon: Pill,
    tiltClass: "-rotate-1",
  },
  Emergency: {
    name: "Emergency",
    shortLabel: "Emergency",
    tint: "peach-soft",
    bgClass: TINT_BG["peach-soft"],
    pillClass: TINT_PILL["peach-soft"],
    icon: Siren,
    tiltClass: "rotate-1",
  },
};

const FALLBACK_CATEGORY: CategoryMeta = {
  name: "General",
  shortLabel: "General",
  tint: "mint-soft",
  bgClass: TINT_BG["mint-soft"],
  pillClass: TINT_PILL["mint-soft"],
  icon: Pill,
  tiltClass: "rotate-0",
};

export function getCategoryMeta(category: string): CategoryMeta {
  return CATEGORY_MAP[category] ?? { ...FALLBACK_CATEGORY, name: category, shortLabel: category };
}
