"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, collectionsApi, loansApi } from "@/services/api";

const inputClass = "w-full rounded-md border bg-background px-3 py-2 text-sm";

export default function CollectionsPage() {
  const t = useTranslations("collections");
  const common = useTranslations("common");
  const queryClient = useQueryClient();
  const [loanId, setLoanId] = useState("");
  const [amount, setAmount] = useState("");
  const [paymentDate, setPaymentDate] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loans = useQuery({ queryKey: ["collection-loans"], queryFn: () => loansApi.list({ limit: 200, status: "active" }) });
  const loan = useQuery({ queryKey: ["collection-loan", loanId], queryFn: () => loansApi.get(loanId), enabled: !!loanId });
  const schedule = useQuery({ queryKey: ["collection-schedule", loanId], queryFn: () => loansApi.schedule(loanId), enabled: !!loanId });
  const ledger = useQuery({ queryKey: ["collection-ledger", loanId], queryFn: () => collectionsApi.loanLedger(loanId), enabled: !!loanId });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["collection-schedule", loanId] });
    queryClient.invalidateQueries({ queryKey: ["collection-ledger", loanId] });
    queryClient.invalidateQueries({ queryKey: ["collection-loan", loanId] });
    queryClient.invalidateQueries({ queryKey: ["loans"] });
  };

  const collect = useMutation({
    mutationFn: () => collectionsApi.collect(loanId, { amount, payment_date: paymentDate, notes: notes || null }),
    onSuccess: () => { invalidate(); setAmount(""); setNotes(""); setError(null); },
    onError: (e) => setError(e instanceof ApiError ? e.message : common("error")),
  });

  const applyAdvance = useMutation({
    mutationFn: () => collectionsApi.applyAdvance(loanId, paymentDate || new Date().toISOString().slice(0, 10)),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof ApiError ? e.message : common("error")),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
      </div>

      <div className="space-y-1 max-w-md">
        <label className="text-sm font-medium" htmlFor="loan">{t("selectLoan")}</label>
        <select id="loan" className={inputClass} value={loanId} onChange={(e) => { setLoanId(e.target.value); setError(null); }}>
          <option value="">{t("selectLoan")}</option>
          {loans.data?.items.map((l) => <option key={l.id} value={l.id}>{l.loan_id} · {l.customer_id} · {l.outstanding_amount}</option>)}
        </select>
      </div>

      {loanId && loan.data && (
        <div className="grid gap-4 md:grid-cols-3">
          <Card><CardHeader><CardTitle>{t("payable")}</CardTitle></CardHeader><CardContent className="text-2xl tabular font-semibold">{loan.data.total_payable}</CardContent></Card>
          <Card><CardHeader><CardTitle>{t("paid")}</CardTitle></CardHeader><CardContent className="text-2xl tabular font-semibold">{loan.data.amount_paid}</CardContent></Card>
          <Card><CardHeader><CardTitle>{t("outstanding")}</CardTitle></CardHeader><CardContent className="text-2xl tabular font-semibold">{loan.data.outstanding_amount}</CardContent></Card>
        </div>
      )}

      {loanId && (
        <Card>
          <CardHeader><CardTitle>{t("recordPayment")}</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="grid gap-3 md:grid-cols-3">
              <div className="space-y-1">
                <label className="text-sm font-medium" htmlFor="amount">{t("amount")}</label>
                <input id="amount" inputMode="decimal" className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="0.00" />
              </div>
              <div className="space-y-1">
                <label className="text-sm font-medium" htmlFor="payment_date">{t("paymentDate")}</label>
                <input id="payment_date" type="date" className={inputClass} value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-sm font-medium" htmlFor="notes">{t("notes")}</label>
                <input id="notes" className={inputClass} value={notes} onChange={(e) => setNotes(e.target.value)} />
              </div>
            </div>
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <div className="flex flex-wrap gap-2">
              <Button disabled={!amount || !paymentDate || collect.isPending} onClick={() => collect.mutate()}>{t("collect")}</Button>
              <Button variant="outline" disabled={applyAdvance.isPending} onClick={() => applyAdvance.mutate()}>{t("applyAdvance")}</Button>
            </div>
            <p className="text-xs text-muted-foreground">
              {t("advanceBalance")}: {loan.data?.advance_balance ?? "0.00"} · {t("allocationPolicy")}: {loan.data?.allocation_policy ?? "oldest_first"}
            </p>
          </CardContent>
        </Card>
      )}

      {schedule.isSuccess && (
        <Card>
          <CardHeader><CardTitle>{t("schedule")}</CardTitle></CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase text-muted-foreground">
                <tr>{["#", "dueDate", "total", "paid", "outstanding", "status"].map((k) => <th key={k} className="px-3 py-2">{t(`scheduleTable.${k}`)}</th>)}</tr>
              </thead>
              <tbody>
                {schedule.data.installments.map((i) => (
                  <tr key={i.installment_number} className="border-t">
                    <td className="px-3 py-2">{i.installment_number}</td>
                    <td className="px-3 py-2">{i.due_date}</td>
                    <td className="px-3 py-2 tabular text-right">{i.total_amount}</td>
                    <td className="px-3 py-2 tabular text-right">{i.paid_amount}</td>
                    <td className="px-3 py-2 tabular text-right">{i.outstanding_amount}</td>
                    <td className="px-3 py-2">{i.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {ledger.isSuccess && ledger.data.items.length > 0 && (
        <Card>
          <CardHeader><CardTitle>{t("ledger")}</CardTitle></CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase text-muted-foreground">
                <tr><th className="px-3 py-2">TXN</th><th className="px-3 py-2">{t("paymentDate")}</th><th className="px-3 py-2">Type</th><th className="px-3 py-2 text-right">{t("amount")}</th></tr>
              </thead>
              <tbody>
                {ledger.data.items.map((x) => (
                  <tr key={x.id} className="border-t">
                    <td className="px-3 py-2 font-mono text-xs">{x.transaction_id}</td>
                    <td className="px-3 py-2">{x.payment_date}</td>
                    <td className="px-3 py-2">{x.type}</td>
                    <td className="px-3 py-2 tabular text-right">{x.amount}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
