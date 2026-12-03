"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { LoanForm } from "@/components/loans/loan-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, customersApi, groupsApi, loanSchemesApi, loansApi } from "@/services/api";

export default function LoansPage() {
  const t = useTranslations("loans");
  const common = useTranslations("common");
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [scheduleFor, setScheduleFor] = useState<string | null>(null);

  const query = useQuery({ queryKey: ["loans"], queryFn: () => loansApi.list({ limit: 100 }) });
  const customers = useQuery({ queryKey: ["loan-customers"], queryFn: () => customersApi.list({ limit: 200 }) });
  const schemes = useQuery({ queryKey: ["loan-schemes"], queryFn: () => loanSchemesApi.list() });
  const groups = useQuery({ queryKey: ["loan-groups"], queryFn: () => groupsApi.list() });

  const schedule = useQuery({
    queryKey: ["loan-schedule", scheduleFor],
    queryFn: () => loansApi.schedule(scheduleFor!),
    enabled: !!scheduleFor,
  });

  const create = useMutation({
    mutationFn: (payload: Parameters<typeof loansApi.create>[0]) => loansApi.create(payload),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["loans"] }); setOpen(false); },
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild><Button>{t("create")}</Button></DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>{t("create")}</DialogTitle></DialogHeader>
            {create.error && <p role="alert" className="text-sm text-destructive">{create.error instanceof ApiError ? create.error.message : common("error")}</p>}
            <div className="max-h-[70vh] overflow-y-auto pr-1">
              <LoanForm
                customers={customers.data?.items ?? []}
                schemes={schemes.data?.items ?? []}
                groups={groups.data?.items ?? []}
                submitting={create.isPending}
                onSubmit={(values) => create.mutate(values)}
              />
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {query.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {query.isError && <p className="text-sm text-destructive">{common("error")}</p>}
      {query.isSuccess && query.data.items.length === 0 && (
        <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">{t("empty")}</p>
      )}
      {query.isSuccess && query.data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr>
                {["id", "customer", "principal", "interest", "payable", "outstanding", "weeks", "status", "actions"].map((k) => (
                  <th key={k} className="px-4 py-3 font-medium">{t(`table.${k}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((loan) => (
                <tr key={loan.id} className="border-t">
                  <td className="px-4 py-3 font-mono text-xs">{loan.loan_id}</td>
                  <td className="px-4 py-3">{loan.customer_id}</td>
                  <td className="px-4 py-3 tabular text-right">{loan.principal_amount}</td>
                  <td className="px-4 py-3 tabular text-right">{loan.total_interest}</td>
                  <td className="px-4 py-3 tabular text-right font-medium">{loan.total_payable}</td>
                  <td className="px-4 py-3 tabular text-right">{loan.outstanding_amount}</td>
                  <td className="px-4 py-3 tabular">{loan.duration_weeks}</td>
                  <td className="px-4 py-3">{loan.status}</td>
                  <td className="px-4 py-3">
                    <Button variant="outline" size="sm" onClick={() => setScheduleFor(loan.id)}>{t("schedule")}</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {scheduleFor && (
        <Dialog open={Boolean(scheduleFor)} onOpenChange={() => setScheduleFor(null)}>
          <DialogContent className="max-w-3xl">
            <DialogHeader><DialogTitle>{t("schedule")}</DialogTitle></DialogHeader>
            {schedule.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
            {schedule.isSuccess && (
              <Card>
                <CardHeader><CardTitle>{schedule.data.loan_id}</CardTitle></CardHeader>
                <CardContent>
                  <p className="mb-3 text-sm text-muted-foreground">{t("totalPayable")}: {schedule.data.total_payable} · {t("weeks")}: {schedule.data.duration_weeks}</p>
                  <div className="max-h-[60vh] overflow-auto">
                    <table className="w-full text-sm">
                      <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground sticky top-0">
                        <tr>{["#", "dueDate", "principal", "interest", "total", "paid", "outstanding", "status"].map((k) => <th key={k} className="px-3 py-2 font-medium">{t(`scheduleTable.${k}`)}</th>)}</tr>
                      </thead>
                      <tbody>
                        {schedule.data.installments.map((i) => (
                          <tr key={i.installment_number} className="border-t">
                            <td className="px-3 py-2 tabular">{i.installment_number}</td>
                            <td className="px-3 py-2">{i.due_date}</td>
                            <td className="px-3 py-2 tabular text-right">{i.principal_amount}</td>
                            <td className="px-3 py-2 tabular text-right">{i.interest_amount}</td>
                            <td className="px-3 py-2 tabular text-right font-medium">{i.total_amount}</td>
                            <td className="px-3 py-2 tabular text-right">{i.paid_amount}</td>
                            <td className="px-3 py-2 tabular text-right">{i.outstanding_amount}</td>
                            <td className="px-3 py-2">{i.status}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>
            )}
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
