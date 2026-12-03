"use client";

import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

const STYLES: Record<string, string> = {
  verified: "bg-green-100 text-green-800",
  rejected: "bg-red-100 text-red-800",
  manual_review_required: "bg-amber-100 text-amber-800",
  processing: "bg-blue-100 text-blue-800",
};

export function KycStatusBadge({ status }: { status: string }) {
  const t = useTranslations("kyc");
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-1 text-xs font-medium",
        STYLES[status] ?? "bg-muted text-muted-foreground",
      )}
    >
      {t(`status.${status}`)}
    </span>
  );
}
