"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import type { InterestMethod, AllocationPolicy, LoanScheme, LoanSchemeCreate } from "@/types/loans";

const numeric = z.string().regex(/^\d+(\.\d+)?$/, "must be a non-negative number");

const schema = z.object({
  name: z.string().min(2, "required"),
  description: z.string().optional(),
  interest_method: z.enum(["flat", "reducing_balance"]),
  weekly_interest_rate: numeric,
  duration_weeks: z.string().regex(/^\d+$/, "min 1 week"),
  min_amount: z.string().optional().or(z.literal("")),
  max_amount: z.string().optional().or(z.literal("")),
  allocation_policy: z.enum(["oldest_first", "current_first", "future_allocate", "manual"]),
  late_fee_enabled: z.boolean(),
  late_fee_amount: z.string().optional().or(z.literal("")),
  grace_period_days: z.string().regex(/^\d+$/, "min 0"),
});

type Values = z.infer<typeof schema>;

export function LoanSchemeForm({
  defaultValues,
  onSubmit,
  submitting = false,
}: {
  defaultValues?: LoanScheme | null;
  onSubmit: (values: LoanSchemeCreate) => void;
  submitting?: boolean;
}) {
  const t = useTranslations("loanSchemes");
  const common = useTranslations("common");
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: defaultValues?.name ?? "",
      description: defaultValues?.description ?? "",
      interest_method: (defaultValues?.interest_method ?? "flat") as InterestMethod,
      weekly_interest_rate: defaultValues?.weekly_interest_rate ?? "1",
      duration_weeks: String(defaultValues?.duration_weeks ?? 12),
      min_amount: defaultValues?.min_amount ?? "",
      max_amount: defaultValues?.max_amount ?? "",
      allocation_policy: (defaultValues?.allocation_policy ?? "oldest_first") as AllocationPolicy,
      late_fee_enabled: defaultValues?.late_fee_enabled ?? false,
      late_fee_amount: defaultValues?.late_fee_amount ?? "",
      grace_period_days: String(defaultValues?.grace_period_days ?? 0),
    },
  });

  return (
    <form
      className="space-y-3"
      onSubmit={handleSubmit((v) =>
        onSubmit({
          name: v.name,
          description: v.description || null,
          interest_method: v.interest_method,
          weekly_interest_rate: v.weekly_interest_rate,
          duration_weeks: Number(v.duration_weeks),
          min_amount: v.min_amount || null,
          max_amount: v.max_amount || null,
          allocation_policy: v.allocation_policy,
          late_fee_enabled: v.late_fee_enabled,
          late_fee_amount: v.late_fee_amount || null,
          grace_period_days: Number(v.grace_period_days),
        })
      )}
    >
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="name">{t("form.name")}</label>
        <input id="name" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("name")} />
        {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
      </div>
      <div className="space-y-1">
        <label className="text-sm font-medium" htmlFor="description">{t("form.description")}</label>
        <input id="description" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("description")} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="interest_method">{t("form.interestMethod")}</label>
          <select id="interest_method" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("interest_method")}>
            <option value="flat">{t("interest.flat")}</option>
            <option value="reducing_balance">{t("interest.reducing_balance")}</option>
          </select>
        </div>
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="weekly_interest_rate">{t("form.weeklyRate")}</label>
          <input id="weekly_interest_rate" inputMode="decimal" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("weekly_interest_rate")} />
          {errors.weekly_interest_rate && <p className="text-xs text-destructive">{errors.weekly_interest_rate.message}</p>}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="duration_weeks">{t("form.durationWeeks")}</label>
          <input id="duration_weeks" type="number" min={1} className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("duration_weeks")} />
        </div>
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="allocation_policy">{t("form.allocationPolicy")}</label>
          <select id="allocation_policy" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("allocation_policy")}>
            <option value="oldest_first">oldest_first</option>
            <option value="current_first">current_first</option>
            <option value="future_allocate">future_allocate</option>
            <option value="manual">manual</option>
          </select>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="min_amount">{t("form.minAmount")}</label>
          <input id="min_amount" inputMode="decimal" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("min_amount")} />
        </div>
        <div className="space-y-1">
          <label className="text-sm font-medium" htmlFor="max_amount">{t("form.maxAmount")}</label>
          <input id="max_amount" inputMode="decimal" className="w-full rounded-md border bg-background px-3 py-2 text-sm" {...register("max_amount")} />
        </div>
      </div>
      <div className="flex items-center gap-2">
        <input id="late_fee_enabled" type="checkbox" {...register("late_fee_enabled")} />
        <label className="text-sm font-medium" htmlFor="late_fee_enabled">{t("form.lateFeeEnabled")}</label>
      </div>
      <Button type="submit" disabled={submitting} className="w-full">
        {submitting ? common("loading") : common("save")}
      </Button>
    </form>
  );
}
