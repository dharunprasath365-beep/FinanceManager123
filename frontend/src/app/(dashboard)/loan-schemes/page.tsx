"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { LoanSchemeForm } from "@/components/loans/loan-scheme-form";
import { Button } from "@/components/ui/button";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, loanSchemesApi } from "@/services/api";
import type { LoanScheme } from "@/types/loans";

export default function LoanSchemesPage() {
  const t = useTranslations("loanSchemes");
  const common = useTranslations("common");
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<LoanScheme | null>(null);

  const query = useQuery({ queryKey: ["loan-schemes"], queryFn: () => loanSchemesApi.list() });

  const create = useMutation({
    mutationFn: (payload: Parameters<typeof loanSchemesApi.create>[0]) => loanSchemesApi.create(payload),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["loan-schemes"] }); setOpen(false); },
  });

  const update = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<Parameters<typeof loanSchemesApi.create>[0]> & { status?: string } }) =>
      loanSchemesApi.update(id, payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["loan-schemes"] }),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <Dialog open={open} onOpenChange={(o) => { setOpen(o); if (!o) setEditing(null); }}>
          <DialogTrigger asChild><Button>{t("create")}</Button></DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>{editing ? t("edit") : t("create")}</DialogTitle></DialogHeader>
            {create.error && <p role="alert" className="text-sm text-destructive">{create.error instanceof ApiError ? create.error.message : common("error")}</p>}
            <div className="max-h-[70vh] overflow-y-auto pr-1">
              <LoanSchemeForm
                defaultValues={editing}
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
                {["id", "name", "interest", "rate", "weeks", "policy", "status", "actions"].map((k) => (
                  <th key={k} className="px-4 py-3 font-medium">{t(`table.${k}`)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((s) => (
                <tr key={s.id} className="border-t">
                  <td className="px-4 py-3 font-mono text-xs">{s.scheme_id}</td>
                  <td className="px-4 py-3 font-medium">{s.name}</td>
                  <td className="px-4 py-3">{t(`interest.${s.interest_method}`)}</td>
                  <td className="px-4 py-3 tabular">{s.weekly_interest_rate}%</td>
                  <td className="px-4 py-3 tabular">{s.duration_weeks}</td>
                  <td className="px-4 py-3 font-mono text-xs">{s.allocation_policy}</td>
                  <td className="px-4 py-3">{s.status}</td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <Button variant="outline" size="sm" disabled={update.isPending}
                        onClick={() => update.mutate({ id: s.id, payload: { status: s.status === "active" ? "inactive" : "active" } })}>
                        {s.status === "active" ? t("deactivate") : t("activate")}
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
