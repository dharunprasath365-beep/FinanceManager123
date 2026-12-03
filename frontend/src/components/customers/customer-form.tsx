"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import type { Customer, CustomerCreatePayload } from "@/types/customers";

const phone = /^(?:\+91)?[6-9]\d{9}$/;

export function useCustomerSchema() {
  const t = useTranslations("customers.form");
  return z.object({
    full_name: z.string().min(2, t("required")),
    phone: z.string().regex(phone, t("invalidPhone")),
    alt_phone: z.string().regex(phone, t("invalidPhone")).optional().or(z.literal("")),
    address: z.string().min(3, t("required")),
    city: z.string().min(1, t("required")),
    state: z.string().min(1, t("required")),
    pin_code: z.string().regex(/^[1-9]\d{5}$/, t("invalidPin")),
    preferred_language: z.enum(["en", "ta"]),
    internal_notes: z.string().optional(),
  });
}

type FormValues = z.infer<ReturnType<typeof useCustomerSchema>>;

export function CustomerForm({
  defaultValues,
  onSubmit,
  submitting = false,
}: {
  defaultValues?: Customer;
  onSubmit: (values: CustomerCreatePayload) => void;
  submitting?: boolean;
}) {
  const t = useTranslations("customers.form");
  const common = useTranslations("common");
  const schema = useCustomerSchema();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: defaultValues
      ? {
          full_name: defaultValues.full_name,
          phone: defaultValues.phone,
          alt_phone: defaultValues.alt_phone ?? "",
          address: defaultValues.address,
          city: defaultValues.city,
          state: defaultValues.state,
          pin_code: defaultValues.pin_code,
          preferred_language: defaultValues.preferred_language,
          internal_notes: defaultValues.internal_notes ?? "",
        }
      : { preferred_language: "en" },
  });

  const fields = [
    ["full_name", t("fullName")],
    ["phone", t("phone")],
    ["alt_phone", t("altPhone")],
    ["address", t("address")],
    ["city", t("city")],
    ["state", t("state")],
    ["pin_code", t("pinCode")],
    ["internal_notes", t("notes")],
  ] as const;

  return (
    <form
      className="space-y-3"
      onSubmit={handleSubmit((values) =>
        onSubmit({
          ...values,
          alt_phone: values.alt_phone || null,
          internal_notes: values.internal_notes || null,
        })
      )}
    >
      {fields.map(([name, label]) => (
        <div key={name} className="space-y-1">
          <label htmlFor={name} className="text-sm font-medium">
            {label}
          </label>
          <input
            id={name}
            className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            {...register(name)}
          />
          {errors[name] && <p className="text-xs text-destructive">{errors[name]?.message}</p>}
        </div>
      ))}
      <div className="space-y-1">
        <label htmlFor="preferred_language" className="text-sm font-medium">
          {t("language")}
        </label>
        <select
          id="preferred_language"
          className="w-full rounded-md border bg-background px-3 py-2 text-sm"
          {...register("preferred_language")}
        >
          <option value="en">English</option>
          <option value="ta">தமிழ்</option>
        </select>
      </div>
      <Button type="submit" disabled={submitting} className="w-full">
        {submitting ? common("loading") : common("save")}
      </Button>
    </form>
  );
}
