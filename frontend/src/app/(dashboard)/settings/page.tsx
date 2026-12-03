"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, authApi } from "@/services/api";

const schema = z
  .object({
    current_password: z.string().min(1),
    new_password: z.string().min(12),
    confirm_password: z.string().min(12),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match",
  });
type FormValues = z.infer<typeof schema>;

export default function SettingsPage() {
  const t = useTranslations("settings");
  const [success, setSuccess] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const mutation = useMutation({
    mutationFn: (values: FormValues) =>
      authApi.changePassword(values.current_password, values.new_password),
    onSuccess: () => {
      setSuccess(true);
      reset();
    },
  });

  return (
    <div className="max-w-xl space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
      <Card>
        <CardHeader>
          <CardTitle>{t("passwordTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={handleSubmit((v) => mutation.mutate(v))}>
            {(
              [
                ["current_password", t("currentPassword")],
                ["new_password", t("newPassword")],
                ["confirm_password", t("confirmPassword")],
              ] as const
            ).map(([name, label]) => (
              <div key={name} className="space-y-1">
                <label htmlFor={name} className="text-sm font-medium">
                  {label}
                </label>
                <input
                  id={name}
                  type="password"
                  autoComplete={name === "current_password" ? "current-password" : "new-password"}
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                  {...register(name)}
                />
                {errors[name] && (
                  <p className="text-xs text-destructive">{errors[name]?.message}</p>
                )}
              </div>
            ))}
            <p className="text-xs text-muted-foreground">{t("passwordHint")}</p>
            {mutation.error && (
              <p role="alert" className="text-sm text-destructive">
                {mutation.error instanceof ApiError
                  ? mutation.error.message
                  : "Password change failed"}
              </p>
            )}
            {success && <p className="text-sm text-primary">{t("success")}</p>}
            <Button type="submit" disabled={mutation.isPending}>
              {t("submit")}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
