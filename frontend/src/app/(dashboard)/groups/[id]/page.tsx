"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, customersApi, groupsApi } from "@/services/api";
import type { Customer } from "@/types/customers";

export default function GroupDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const t = useTranslations("groups.detail");
  const tGroups = useTranslations("groups");
  const common = useTranslations("common");
  const queryClient = useQueryClient();

  const group = useQuery({ queryKey: ["group", id], queryFn: () => groupsApi.get(id) });
  const summary = useQuery({ queryKey: ["group-summary", id], queryFn: () => groupsApi.summary(id) });
  const [showHistorical, setShowHistorical] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [removeCustomerId, setRemoveCustomerId] = useState<string | null>(null);

  const members = useQuery({
    queryKey: ["group-members", id, showHistorical],
    queryFn: () => groupsApi.members(id, !showHistorical),
    enabled: !!group.data,
  });

  const customers = useQuery({
    queryKey: ["group-add-customers"],
    queryFn: () => customersApi.list({ limit: 200 }),
  });

  const alreadyMemberIds = new Set(
    members.isSuccess ? members.data.items.map((m) => m.customer_id) : [],
  );

  const addMember = useMutation({
    mutationFn: (customer_id: string) => groupsApi.addMember(id, customer_id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["group-members", id, showHistorical] });
      queryClient.invalidateQueries({ queryKey: ["group-summary", id] });
      setAddOpen(false);
    },
  });

  const removeMember = useMutation({
    mutationFn: (customer_id: string) => groupsApi.removeMember(id, customer_id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["group-members", id, showHistorical] });
      queryClient.invalidateQueries({ queryKey: ["group-summary", id] });
      setRemoveCustomerId(null);
    },
  });

  if (group.isPending) return <p className="text-sm">{common("loading")}</p>;
  if (group.isError || !group.data)
    return <p className="text-sm text-destructive">{common("error")}</p>;

  const g = group.data;
  const s = summary.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">{g.name}</h1>
          <p className="font-mono text-sm text-muted-foreground">{g.group_id}</p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link href="/groups">{tGroups("title")}</Link>
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>{t("title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("groupId")}</span>
              <span className="text-right font-mono text-xs">{g.group_id}</span>
            </div>
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("status")}</span>
              <span className="text-right font-medium">{g.status}</span>
            </div>
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("created")}</span>
              <span className="text-right font-mono text-xs">
                {new Date(g.created_at).toLocaleDateString()}
              </span>
            </div>
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("capacity")}</span>
              <span className="text-right font-medium">
                {g.capacity_min} – {g.capacity_max}
              </span>
            </div>
            {g.notes && (
              <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
                <span className="text-muted-foreground">{t("notes")}</span>
                <span className="text-right text-sm">{g.notes}</span>
              </div>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("summary")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("activeMembers")}</span>
              <span className="text-right font-medium">
                {s?.active_members ?? "—"}
              </span>
            </div>
            <div className="flex justify-between gap-4 border-b py-1.5 last:border-0">
              <span className="text-muted-foreground">{t("historicalMembers")}</span>
              <span className="text-right font-medium">
                {s?.historical_members ?? "—"}
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{t("membersTitle")}</h2>
          <p className="text-sm text-muted-foreground">
            {members.isSuccess ? members.data.total : 0} {showHistorical ? t("historical") : t("activeMembers")}
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowHistorical((prev) => !prev)}
          >
            {showHistorical ? t("activeMembers") : t("historical")}
          </Button>
          <Dialog open={addOpen} onOpenChange={setAddOpen}>
            <DialogTrigger asChild>
              <Button disabled={members.isSuccess && members.data.total >= (g.capacity_max ?? 0)}>
                {t("addMember")}
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{t("addMember")}</DialogTitle>
              </DialogHeader>
              {addMember.isSuccess && <p className="text-sm text-primary">{common("save")}</p>}
              {addMember.error && (
                <p role="alert" className="text-sm text-destructive">
                  {addMember.error instanceof ApiError ? addMember.error.message : common("error")}
                </p>
              )}
              {customers.isSuccess && customers.data.items.length > 0 && (
                <div className="space-y-2">
                  <label className="text-sm font-medium">{t("selectCustomer")}</label>
                  <select
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    onChange={(event) => {
                      const customerId = event.target.value;
                      if (customerId && !alreadyMemberIds.has(customerId)) {
                        setRemoveCustomerId(null);
                        addMember.mutate(customerId);
                      }
                    }}
                  >
                    <option value="">{t("selectCustomer")}</option>
                    {customers.data.items
                      .filter((c: Customer) => c.status === "active" && !alreadyMemberIds.has(c.id))
                      .map((c: Customer) => (
                        <option key={c.id} value={c.id}>
                          {c.customer_id} — {c.full_name}
                        </option>
                      ))}
                  </select>
                </div>
              )}
              {customers.isSuccess && customers.data.items.length === 0 && (
                <p className="text-sm text-muted-foreground">{common("noData")}</p>
              )}
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {members.isPending && <p className="text-sm text-muted-foreground">{common("loading")}</p>}
      {members.isError && (
        <div className="rounded-lg border border-destructive/40 p-4">
          <p className="text-sm text-destructive">{common("error")}</p>
        </div>
      )}
      {members.isSuccess && members.data.items.length === 0 && (
        <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
          {t("noMembers")}
        </p>
      )}
      {members.isSuccess && members.data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr>
                {["id", "name", "joined", "left", "status", "actions"].map((key) => (
                  <th key={key} className="px-4 py-3 font-medium">
                    {tGroups(`membersTable.${key}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {members.data.items.map((member) => {
                const customer = members.data.customers[member.customer_id];
                return (
                  <tr key={member.id} className="border-t">
                    <td className="px-4 py-3 font-mono text-xs">
                      {customer?.customer_id ?? member.customer_id}
                    </td>
                    <td className="px-4 py-3 font-medium">
                      {customer?.full_name ?? t("unknownCustomer")}
                    </td>
                    <td className="px-4 py-3 text-sm">
                      {new Date(member.joined_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-sm">
                      {member.left_at ? new Date(member.left_at).toLocaleDateString() : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded px-2 py-0.5 text-xs font-medium ${
                        member.is_active ? "bg-green-100 text-green-800" : "bg-muted text-muted-foreground"
                      }`}>
                        {member.is_active ? t("active") : t("inactive")}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {member.is_active && (
                        <Button
                          variant="destructive"
                          size="sm"
                          onClick={() => setRemoveCustomerId(member.customer_id)}
                        >
                          {t("remove")}
                        </Button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {removeCustomerId && (
        <Dialog open={Boolean(removeCustomerId)} onOpenChange={() => setRemoveCustomerId(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("remove")}</DialogTitle>
            </DialogHeader>
            <p className="text-sm text-muted-foreground">{t("removeConfirm")}</p>
            <div className="flex justify-end gap-2 mt-4">
              <Button variant="outline" onClick={() => setRemoveCustomerId(null)}>
                {common("cancel")}
              </Button>
              <Button
                variant="destructive"
                disabled={removeMember.isPending}
                onClick={() => removeMember.mutate(removeCustomerId!)}
              >
                {t("remove")}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
