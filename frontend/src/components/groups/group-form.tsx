"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";

const digit = /^\d+$/;

export function useGroupSchema() {
  const t = useTranslations("groups.form");
  return z.object({
    name: z.string().min(2, t("required")),
    created_date: z.string().min(1, t("required")),
    capacity_min: z.string().regex(digit, t("required")),
    capacity_max: z.string().regex(digit, t("required")),
    notes: z.string().optional(),
  });
}

type FormValues = z.infer<ReturnType<typeof useGroupSchema>>;

export function GroupForm({
  defaultValues,
  onSubmit,
  submitting = false,
}: {
  defaultValues?: {
    name: string;
    created_date: string;
    capacity_min: number;
    capacity_max: number;
    notes?: string | null;
  };
  onSubmit: (values: {
    name: string;
    created_date: string;
    capacity_min: number;
    capacity_max: number;
    notes?: string | undefined;
  }) => void;
  submitting?: boolean;
}) {
  const t = useTranslations("groups.form");
  const common = useTranslations("common");
  const schema = useGroupSchema();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: defaultValues
      ? {
          name: defaultValues.name,
          created_date: defaultValues.created_date,
          capacity_min: String(defaultValues.capacity_min),
          capacity_max: String(defaultValues.capacity_max),
          notes: defaultValues.notes ?? "",
        }
      : { created_date: "", capacity_min: "30", capacity_max: "100", notes: "" },
  });

  const fields = [
    ["name", t("name")],
    ["created_date", t("createdDate")],
    ["capacity_min", t("capacityMin")],
    ["capacity_max", t("capacityMax")],
    ["notes", t("notes")],
  ] as const;

  return (
    <form className="space-y-3" onSubmit={handleSubmit((values) =>
      onSubmit({
        ...values,
        capacity_min: Number(values.capacity_min),
        capacity_max: Number(values.capacity_max),
        notes: values.notes ?? undefined,
      })
    )}>
      {fields.map(([name, label]) => (
        <div key={name} className="space-y-1">
          <label htmlFor={name} className="text-sm font-medium">
            {label}
          </label>
          {name === "created_date" ? (
            <input
              id={name}
              type="date"
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              {...register(name)}
            />
          ) : (
            <input
              id={name}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              {...register(name)}
            />
          )}
          {errors[name] && <p className="text-xs text-destructive">{errors[name]?.message}</p>}
        </div>
      ))}
      <Button type="submit" disabled={submitting} className="w-full">
        {submitting ? common("loading") : common("save")}
      </Button>
    </form>
  );
}
