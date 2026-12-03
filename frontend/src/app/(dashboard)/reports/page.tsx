"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useQuery } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { reportsApi } from "@/services/api";
import type { ReportTable } from "@/types/reports";

type Kind = "loan-portfolio" | "collections" | "overdue";

export default function ReportsPage() {
  const t = useTranslations("reports");
  const common = useTranslations("common");
  const [kind, setKind] = useState<Kind>("loan-portfolio");
  const [start, setStart] = useState("2026-01-01");
  const [end, setEnd] = useState("2026-12-31");

  const query = useQuery({
    queryKey: ["report", kind, start, end],
    queryFn: () => {
      if (kind === "collections") return reportsApi.collections(start, end);
      if (kind === "overdue") return reportsApi.overdue();
      return reportsApi.loanPortfolio();
    },
  });

  const path = kind === "collections" ? "/reports/collections" : kind === "overdue" ? "/reports/overdue" : "/reports/loan-portfolio";
  const exportParams: Record<string, string> = kind === "collections" ? { start, end } : {};

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      <div className="flex flex-wrap items-end gap-2">
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="kind">{t("reportType")}</label>
          <select id="kind" className="rounded-md border bg-card px-3 py-2 text-sm" value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
            <option value="loan-portfolio">{t("loanPortfolio")}</option>
            <option value="collections">{t("collections")}</option>
            <option value="overdue">{t("overdue")}</option>
          </select>
        </div>
        {kind === "collections" && (
          <>
            <div className="space-y-1"><label className="text-sm font-medium" htmlFor="start">{t("start")}</label><input id="start" type="date" className="rounded-md border bg-card px-3 py-2 text-sm" value={start} onChange={(e) => setStart(e.target.value)} /></div>
            <div className="space-y-1"><label className="text-sm font-medium" htmlFor="end">{t("end")}</label><input id="end" type="date" className="rounded-md border bg-card px-3 py-2 text-sm" value={end} onChange={(e) => setEnd(e.target.value)} /></div>
          </>
        )}
        <div className="flex gap-2">
          <Button asChild variant="outline"><a href={reportsApi.exportUrl(path, "excel", exportParams)}>{t("exportExcel")}</a></Button>
          <Button asChild variant="outline"><a href={reportsApi.exportUrl(path, "pdf", exportParams)}>{t("exportPdf")}</a></Button>
        </div>
      </div>

      <p className="text-xs text-muted-foreground">{t("noFakeData")}</p>

      {query.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {query.isError && <p className="text-sm text-destructive">{common("error")}</p>}
      {query.isSuccess && <ReportTableView table={query.data} empty={t("empty")} />}
    </div>
  );
}

function ReportTableView({ table, empty }: { table: ReportTable; empty: string }) {
  if (!table.rows || table.rows.length === 0) return <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">{empty}</p>;
  return (
    <Card>
      <CardHeader><CardTitle>{table.total}</CardTitle></CardHeader>
      <CardContent className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
            <tr>{table.headers.map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr>
          </thead>
          <tbody>
            {table.rows.map((row, idx) => (
              <tr key={idx} className="border-t">{row.map((cell, c) => <td key={c} className="px-3 py-2 tabular">{String(cell)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}
