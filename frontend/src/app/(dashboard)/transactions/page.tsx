"use client";

import { useTranslations } from "next-intl";
import { useQuery } from "@tanstack/react-query";

import { loansApi } from "@/services/api";

export default function TransactionsPage() {
  const t = useTranslations("transactions");
  const common = useTranslations("common");

  // customer-level ledgers require a customer; show loan-level across active loans
  const loans = useQuery({ queryKey: ["txn-loans"], queryFn: () => loansApi.list({ limit: 100 }) });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>
      <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
        {t("immutableNote")}
      </p>
      {loans.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {loans.isSuccess && loans.data.items.length === 0 && <p className="text-sm text-muted-foreground">{t("empty")}</p>}
      {loans.isSuccess && loans.data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr><th className="px-4 py-3">Loan</th><th className="px-4 py-3">Paid</th><th className="px-4 py-3">Outstanding</th><th className="px-4 py-3">Advance</th><th className="px-4 py-3">Status</th></tr>
            </thead>
            <tbody>
              {loans.data.items.map((l) => (
                <tr key={l.id} className="border-t">
                  <td className="px-4 py-3 font-mono text-xs">{l.loan_id}</td>
                  <td className="px-4 py-3 tabular text-right">{l.amount_paid}</td>
                  <td className="px-4 py-3 tabular text-right">{l.outstanding_amount}</td>
                  <td className="px-4 py-3 tabular text-right">{l.advance_balance}</td>
                  <td className="px-4 py-3">{l.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
