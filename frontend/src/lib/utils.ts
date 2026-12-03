import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Format an integer paise amount as Indian Rupees. Never pass floats here. */
export function formatCurrency(paise: number | string, locale = "en-IN") {
  const amount = typeof paise === "string" ? Number(paise) : paise;
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number.isFinite(amount) ? amount : 0);
}
