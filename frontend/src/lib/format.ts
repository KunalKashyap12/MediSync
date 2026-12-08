import type { DateFormatOption } from "./preferences";

const DEFAULT_CURRENCY =
  (import.meta.env.VITE_CURRENCY_SYMBOL as string | undefined) || "₹";

export function formatCurrency(
  amount: number,
  symbol: string = DEFAULT_CURRENCY
): string {
  return `${symbol}${amount.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatNumber(value: number, decimals = 0): string {
  return value.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatDate(isoDate: string, fmt: DateFormatOption = "YYYY-MM-DD"): string {
  if (fmt === "DD/MM/YYYY" && /^\d{4}-\d{2}-\d{2}/.test(isoDate)) {
    const [y, m, d] = isoDate.slice(0, 10).split("-");
    return `${d}/${m}/${y}`;
  }
  return isoDate.slice(0, 10);
}

export function formatCover(days: number, compact = false): string {
  if (days > 60) {
    return "Safe";
  }
  return compact ? `${days.toFixed(0)}d` : `${days.toFixed(1)} d`;
}
