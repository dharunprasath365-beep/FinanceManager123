"use client";

import { useTranslations } from "next-intl";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

/** Honest Stage-1 placeholder: no fake data, no non-functional buttons. */
export function ModulePlaceholder({ stage }: { stage: number }) {
  const t = useTranslations("common");
  return (
    <Card className="border-dashed">
      <CardHeader>
        <CardTitle>{t("comingSoon", { stage: String(stage) })}</CardTitle>
      </CardHeader>
      <CardContent className="text-sm text-muted-foreground">
        {t("noData")}
      </CardContent>
    </Card>
  );
}
