import type { DonorExclusionReason } from "../types/domain";

export const COPY = {
  brand: {
    name: "MediSync",
    tagline: "Spot shortages early. Move stock in time.",
    simulatedNote: "Simulated data",
  },
  tabs: {
    overview: "Overview",
    inventory: "Inventory",
    transfers: "Transfers",
    orders: "Orders",
    whatIf: "Predict",
    settings: "Settings",
  },
  actions: {
    reviewTransfer: "Review transfer",
    reviewTransfers: "Review transfers",
    seeAllAlerts: "See all alerts",
    seeWhy: "See why",
    createProposal: "Create proposal",
    approve: "Approve",
    reject: "Reject",
    saveChanges: "Save changes",
    reOptimize: "Re-optimize",
  },
  stats: {
    linesAtRisk: "Lines at risk",
    valueExpiringSoon: "Value expiring soon",
    transfersWaiting: "Transfers waiting for approval",
    wasteAvoided: "Waste avoided if approved",
  },
  terms: {
    daysOfStockLeft: "Days of stock left",
    oldestExpiryFirst: "Oldest-expiry-first",
  },
  tooltips: {
    linesAtRisk:
      "Stocked facility-medicine lines with less stock than delivery lead time plus safety buffer.",
    valueExpiringSoon:
      "Estimated value of stock projected to expire before the facility consumes it.",
    transfersWaiting:
      "Inter-facility transfer proposals waiting for coordinator review.",
    wasteAvoided:
      "Estimated value of expiring stock saved if pending transfers are approved.",
    coldChain: "Requires refrigerated 2-8°C storage and cold-chain capable facilities.",
  },
} as const;

export function formatExclusionReason(
  reason: DonorExclusionReason | null | undefined
): string {
  switch (reason) {
    case "NO_SURPLUS":
      return "Would drop below its own safety stock";
    case "COLD_CHAIN_UNSUPPORTED":
      return "Facility lacks required cold-chain storage";
    case "EXPIRY_INFEASIBLE":
      return "Stock would expire before receiver can use it";
    case "BEYOND_MAX_DISTANCE":
      return "Beyond maximum transfer distance";
    case "INSUFFICIENT_CAPACITY":
      return "Exceeds configured vehicle capacity";
    default:
      return "Currently unable to supply";
  }
}
