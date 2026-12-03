import { describe, expect, it } from "vitest";

import { cn, formatCurrency } from "@/lib/utils";

describe("formatCurrency", () => {
  it("formats integer paise-free rupee amounts in Indian locale", () => {
    expect(formatCurrency(1000)).toContain("1,000");
  });

  it("never renders NaN", () => {
    expect(formatCurrency(Number.NaN)).toContain("0");
  });
});

describe("cn", () => {
  it("merges Tailwind classes without duplicates", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });
});
