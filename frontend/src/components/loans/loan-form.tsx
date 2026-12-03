"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import type { Customer } from "@/types/customers";
import type { Group } from "@/types/groups";
import type { LoanCreate, LoanScheme } from "@/types/loans";

const numeric = z.string().regex(/^\d+(\.\d{1,2})?$/, "must be a positive number with up to 2 decimals");

const schema = z.object({
  customer_id: z.string().min(1, "required"),
  scheme_id: z.string().min(1, "required"),
  principal_amount: numeric,
  group_id: z.string().optional().or(z.literal("")),
  duration_weeks: z.string().optional().or(z.literal("")),
  disbursement_date: z.string().min(1, "required"),
  notes: z.string().optional(),
});

type Values = z.infer<typeof schema>;

export function LoanForm({
  customers,
  schemes,
  groups,
  onSubmit,
  submitting = false,
}: {
  customers: Customer[];
  schemes: LoanScheme[];
  groups: Group[];
  onSubmit: (values: LoanCreate) => void;
  submitting?: boolean;
}) {
  const t = useTranslations("loans.form");
  const common = useTranslations("common");
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { customer_id: "", scheme_id: "", principal_amount: "", group_id: "", duration_weeks: "", disbursement_date: "", notes: "" },
  });

  return (
    <form
      className="space-y-3"
      onSubmit={handleSubmit((v) =>
        onSubmit({
          customer_id: v.customer_id,
          scheme_id: v.scheme_id,
          principal_amount: v.principal_amount,
          group_id: v.group_id || null,
          duration_weeks: v.duration_weeks ? Number(v.duration_weeks) : null,
          disbursement_date: v.disbursement_date,
          notes: v.notes || null,
        })
      )}
    >
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="customer_id">{t("customer")}</label>
        <select id="customer_id" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("customer_id")}>
          <option value="">{t("selectCustomer")}</option>
          {customers.filter((c) => c.status === "active").map((c) => <option key={c.id} value={c.id}>{c.customer_id} — {c.full_name}</option>)}
        </select>
        {errors.customer_id && <p className="text-xs text-destructive">{errors.customer_id.message}</p>}
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="scheme_id">{t("scheme")}</label>
        <select id="scheme_id" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("scheme_id")}>
          <option value="">{t("selectScheme")}</option>
          {schemes.filter((s) => s.status === "active").map((s) => <option key={s.id} value={s.id}>{s.scheme_id} — {s.name}</option>)}
        </select>
        {errors.scheme_id && <p className="text-xs text-destructive">{errors.scheme_id.message}</p>}
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="principal_amount">{t("principal")}</label>
        <input id="principal_amount" inputMode="decimal" placeholder="1000.00" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("principal_amount")} />
        {errors.principal_amount && <p className="text-xs text-destructive">{errors.principal_amount.message}</p>}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="disbursement_date">{t("disbursementDate")}</label>
          <input id="disbursement_date" type="date" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("disbursement_date")} />
        </div>
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="duration_weeks">{t("durationWeeks")}</label>
          <input id="duration_weeks" type="number" min={1} placeholder={t("schemeDefault")} className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("duration_weeks")} />
        </div>
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="group_id">{t("group")}</label>
        <select id="group_id" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("group_id")}>
          <option value="">{t("noGroup")}</option>
          {groups.map((g) => <option key={g.id} value={g.id}>{g.group_id} — {g.name}</option>)}
        </select>
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="notes">{t("notes")}</label>
        <input id="notes" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("notes")} />
      </div>
      <Button type="submit" disabled={submitting} className="w-full">{submitting ? common("loading") : common("save")}</Button>
    </form>
  );
}
