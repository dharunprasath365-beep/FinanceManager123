"use client";

import { useTranslations } from "next-intl";
import { useQuery } from "@tanstack/react-query";

import { HealthStatus } from "@/components/dashboard/health-status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { dashboardApi } from "@/services/api";

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const common = useTranslations("common");
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => dashboardApi.get() });

  const d = q.data;
  const money = (s?: string) => s ?? "0.00";

  const cards: { key: string; value: string }[] = d
    ? [
        { key: "totalCustomers", value: String(d.customers.total) },
        { key: "activeLoans", value: String(d.loans.active) },
        { key: "totalCollected", value: money(d.collections.total_collected) },
        { key: "outstanding", value: money(d.loans.outstanding) },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      {q.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {q.isError && <p className="text-sm text-destructive">{common("error")}</p>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((c) => (
          <Card key={c.key}>
            <CardHeader className="pb-2"><CardTitle>{t(c.key)}</CardTitle></CardHeader>
            <CardContent className="tabular text-2xl font-semibold">{c.value}</CardContent>
          </Card>
        ))}
        {!d && cards.length === 0 && ["totalCustomers", "activeLoans", "totalCollected", "outstanding"].map((k) => (
          <Card key={k}><CardHeader className="pb-2"><CardTitle>{t(k)}</CardTitle></CardHeader><CardContent className="tabular text-2xl font-semibold">—</CardContent></Card>
        ))}
      </div>

      {d && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          <Card>
            <CardHeader><CardTitle>{t("loansSection")}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <Row label={t("closedLoans")} value={String(d.loans.closed)} />
              <Row label={t("totalPrincipal")} value={d.loans.total_principal} />
              <Row label={t("totalInterest")} value={d.loans.total_interest} />
              <Row label={t("amountPaid")} value={d.loans.amount_paid} />
              <Row label={t("advanceBalance")} value={d.loans.advance_balance} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>{t("collectionsSection")}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <Row label={t("paymentCount")} value={String(d.collections.payment_count)} />
              <Row label={t("transactionCount")} value={String(d.collections.transaction_count)} />
              <Row label={t("totalAdvances")} value={d.collections.total_advances} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>{t("overdueSection")}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <Row label={t("overdueCount")} value={String(d.overdue.count)} />
              <Row label={t("overdueAmount")} value={d.overdue.amount} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>{t("customersSection")}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <Row label={t("activeCustomers")} value={String(d.customers.active)} />
              <Row label={t("archivedCustomers")} value={String(d.customers.archived)} />
              <Row label={t("kycVerified")} value={String(d.customers.kyc_verified)} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>{t("groupsSection")}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              <Row label={t("totalGroups")} value={String(d.groups.total)} />
              <Row label={t("activeMembers")} value={String(d.groups.active_members)} />
            </CardContent>
          </Card>
        </div>
      )}

      <HealthStatus />
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="flex justify-between gap-4 border-b py-1.5 last:border-0"><span className="text-muted-foreground">{label}</span><span className="tabular font-medium">{value}</span></div>;
}
