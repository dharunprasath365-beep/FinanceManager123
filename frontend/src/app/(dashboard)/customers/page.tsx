"use client";

import { useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { CustomerForm } from "@/components/customers/customer-form";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, customersApi } from "@/services/api";
import type { CustomerCreatePayload } from "@/types/customers";

export default function CustomersPage() {
  const t = useTranslations("customers");
  const common = useTranslations("common");
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState(false);

  const query = useQuery({
    queryKey: ["customers", search, status],
    queryFn: () => customersApi.list({ search, status, limit: 100 }),
  });

  const create = useMutation({
    mutationFn: (payload: CustomerCreatePayload) => customersApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button>{t("register")}</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("register")}</DialogTitle>
            </DialogHeader>
            {create.isSuccess && <p className="text-sm text-primary">{t("form.created")}</p>}
            {create.error && (
              <p role="alert" className="text-sm text-destructive">
                {create.error instanceof ApiError ? create.error.message : common("error")}
              </p>
            )}
            <div className="max-h-[70vh] overflow-y-auto pr-1">
              <CustomerForm
                onSubmit={(values) => create.mutate(values)}
                submitting={create.isPending}
              />
            </div>
          </DialogContent>
        </Dialog>
      </div>

      <div className="flex flex-wrap gap-2">
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={t("searchPlaceholder")}
          className="min-w-64 flex-1 rounded-md border bg-card px-3 py-2 text-sm"
        />
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="rounded-md border bg-card px-3 py-2 text-sm"
        >
          <option value="">{t("allStatuses")}</option>
          <option value="active">{t("table.status")}: Active</option>
          <option value="archived">{t("table.status")}: Archived</option>
        </select>
      </div>

      {query.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {query.isError && (
        <div className="rounded-lg border border-destructive/40 p-4">
          <p className="text-sm text-destructive">{common("error")}</p>
          <Button variant="outline" size="sm" className="mt-2" onClick={() => query.refetch()}>
            {common("retry")}
          </Button>
        </div>
      )}
      {query.isSuccess && query.data.items.length === 0 && (
        <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
          {t("empty")}
        </p>
      )}

      {query.isSuccess && query.data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr>
                {["id", "name", "phone", "city", "status", "registered", "actions"].map((key) => (
                  <th key={key} className="px-4 py-3 font-medium">
                    {t(`table.${key}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((customer) => (
                <tr key={customer.id} className="border-t">
                  <td className="px-4 py-3 font-mono text-xs">{customer.customer_id}</td>
                  <td className="px-4 py-3 font-medium">{customer.full_name}</td>
                  <td className="px-4 py-3 tabular">{customer.phone}</td>
                  <td className="px-4 py-3">{customer.city}</td>
                  <td className="px-4 py-3">{customer.status}</td>
                  <td className="px-4 py-3">{new Date(customer.registered_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3">
                    <Button asChild variant="ghost" size="sm">
                      <Link href={`/customers/${customer.id}`}>{t("view")}</Link>
                    </Button>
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
