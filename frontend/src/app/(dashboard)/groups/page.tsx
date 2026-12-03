"use client";

import { useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { GroupForm } from "@/components/groups/group-form";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ApiError, groupsApi } from "@/services/api";
import type { Group } from "@/types/groups";

export default function GroupsPage() {
  const t = useTranslations("groups");
  const common = useTranslations("common");
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);

  const query = useQuery({
    queryKey: ["groups", search],
    queryFn: () => groupsApi.list(search),
  });

  const create = useMutation({
    mutationFn: (payload: {
      name: string;
      created_date: string;
      capacity_min: number;
      capacity_max: number;
      notes?: string;
    }) => groupsApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["groups"] });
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
            <Button>{t("create")}</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("create")}</DialogTitle>
            </DialogHeader>
            {create.isSuccess && <p className="text-sm text-primary">{t("form.created")}</p>}
            {create.error && (
              <p role="alert" className="text-sm text-destructive">
                {create.error instanceof ApiError ? create.error.message : common("error")}
              </p>
            )}
            <div className="max-h-[70vh] overflow-y-auto pr-1">
              <GroupForm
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
                {["id", "name", "members", "capacity", "status", "created", "actions"].map(
                  (key) => (
                    <th key={key} className="px-4 py-3 font-medium">
                      {t(`table.${key}`)}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((group: Group) => (
                <tr key={group.id} className="border-t">
                  <td className="px-4 py-3 font-mono text-xs">{group.group_id}</td>
                  <td className="px-4 py-3 font-medium">{group.name}</td>
                  <td className="px-4 py-3 text-center">—</td>
                  <td className="px-4 py-3 text-center">
                    {group.capacity_min} – {group.capacity_max}
                  </td>
                  <td className="px-4 py-3">{group.status}</td>
                  <td className="px-4 py-3">{new Date(group.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3">
                    <Button asChild variant="ghost" size="sm">
                      <Link href={`/groups/${group.id}`}>{t("view")}</Link>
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
