import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function money(amount: number, currency: string) {
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
    }).format(amount / 100);
  } catch {
    return `${currency} ${(amount / 100).toFixed(2)}`;
  }
}

export const percent = (n: number) =>
  new Intl.NumberFormat("en-US", {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(n);

export function parseCents(value: string) {
  if (!/^\d{1,10}(\.\d{1,2})?$/.test(value.trim()))
    throw new Error("Enter USD in dollars with up to two decimal places.");
  const [dollars, cents = ""] = value.trim().split(".");
  const result = Number(dollars) * 100 + Number(cents.padEnd(2, "0"));
  if (result <= 0 || result > 1_000_000_000_000)
    throw new Error("Amount is outside the supported range.");
  return result;
}
