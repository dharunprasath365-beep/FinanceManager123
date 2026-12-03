"use client";

import {useQuery} from "@tanstack/react-query";
import {useTranslations} from "next-intl";

import {Button} from "@/components/ui/button";
import {systemApi} from "@/services/api";

export function HealthStatus() {
  const t = useTranslations("dashboard");
  const {data, isPending, isError, isFetching, refetch} = useQuery({
    queryKey: ["system-health"],
    queryFn: systemApi.health,
    refetchInterval: 30_000,
  });

  if (isPending) {
    return <p className="rounded-lg border border-border bg-card p-5 text-sm text-muted-foreground">{t("statusLoading")}</p>;
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-destructive/40 bg-card p-5">
        <p className="font-medium text-destructive">{t("errorTitle")}</p>
        <p className="mt-1 text-sm text-muted-foreground">{t("errorHint")}</p>
        <Button className="mt-4" variant="outline" size="sm" disabled={isFetching} onClick={() => void refetch()}>
          {t("retry")}
        </Button>
      </div>
    );
  }

  const rows = [
    {label: t("backend"), value: t("statusOk")},
    {label: t("database"), value: data?.database === "ok" ? t("statusOk") : t("statusError")},
    {label: t("version"), value: data?.version ?? "—"},
    {label: t("environment"), value: data?.environment ?? "—"},
    {label: t("checkedAt"), value: data ? new Date(data.timestamp).toLocaleString() : "—"},
  ];

  return (
    <section className="rounded-lg border border-border bg-card p-5" aria-label={t("backend")}>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-base font-semibold">{t("backend")}</h2>
        <span className="inline-flex items-center rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary">
          {t("statusOk")}
        </span>
      </div>
      <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {rows.map((row) => (
          <div key={row.label} className="flex justify-between gap-4 border-b border-border/60 pb-2 text-sm">
            <dt className="text-muted-foreground">{row.label}</dt>
            <dd className="font-medium tabular-nums">{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
