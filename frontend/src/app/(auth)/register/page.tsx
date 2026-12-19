"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, authApi } from "@/services/api";

export default function RegisterPage() {
  const t = useTranslations("auth");
  const common = useTranslations("common");
  const status = useQuery({
    queryKey: ["auth", "registration-status"],
    queryFn: authApi.registrationStatus,
    retry: false,
  });
  const registration = useMutation({ mutationFn: authApi.registerFirstAdmin });
  const schema = z
    .object({
      username: z
        .string()
        .trim()
        .min(3, t("usernameLength"))
        .max(64, t("usernameLength"))
        .regex(/^[A-Za-z0-9_.-]+$/, t("usernameFormat")),
      email: z.string().trim().email(t("invalidEmail")),
      full_name: z.string().trim().min(1, t("nameRequired")).max(255),
      password: z
        .string()
        .min(12, t("registrationPasswordHint"))
        .max(256)
        .regex(/^(?=.*[A-Za-z])(?=.*\d).+$/, t("registrationPasswordHint")),
      confirmPassword: z.string(),
    })
    .refine((value) => value.password === value.confirmPassword, {
      message: t("passwordMismatch"),
      path: ["confirmPassword"],
    });
  type FormValues = z.infer<typeof schema>;
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const submit = async ({ username, email, full_name, password }: FormValues) => {
    await registration.mutateAsync({ username, email, full_name, password });
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-muted/30 p-4">
      <div className="w-full max-w-sm space-y-4">
        <div className="flex justify-end">
          <LanguageSwitcher />
        </div>
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t("registerTitle")}</CardTitle>
          </CardHeader>
          <CardContent>
            {status.isPending && <p role="status">{common("loading")}</p>}
            {status.isError && (
              <div className="space-y-3">
                <p role="alert" className="text-sm text-destructive">
                  {status.error instanceof ApiError
                    ? status.error.message
                    : t("registrationStatusFailed")}
                </p>
                <Link className="text-sm text-primary underline-offset-4 hover:underline" href="/login">
                  {t("backToSignIn")}
                </Link>
              </div>
            )}
            {status.data?.available === false && (
              <div className="space-y-3">
                <p role="status" className="text-sm">
                  {t("registrationClosed")}
                </p>
                <Link className="text-sm text-primary underline-offset-4 hover:underline" href="/login">
                  {t("backToSignIn")}
                </Link>
              </div>
            )}
            {status.data?.available === true && registration.isSuccess && (
              <div className="space-y-3">
                <p role="status" className="text-sm">
                  {t("registrationSuccess")}
                </p>
                <Link className="text-sm text-primary underline-offset-4 hover:underline" href="/login">
                  {t("backToSignIn")}
                </Link>
              </div>
            )}
            {status.data?.available === true && !registration.isSuccess && (
              <form className="space-y-4" onSubmit={handleSubmit(submit)}>
                <div className="space-y-1">
                  <label htmlFor="username" className="text-sm font-medium">
                    {t("username")}
                  </label>
                  <input
                    id="username"
                    autoComplete="username"
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    {...register("username")}
                  />
                  {errors.username && (
                    <p className="text-xs text-destructive">{errors.username.message}</p>
                  )}
                </div>
                <div className="space-y-1">
                  <label htmlFor="email" className="text-sm font-medium">
                    {t("email")}
                  </label>
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    {...register("email")}
                  />
                  {errors.email && (
                    <p className="text-xs text-destructive">{errors.email.message}</p>
                  )}
                </div>
                <div className="space-y-1">
                  <label htmlFor="full_name" className="text-sm font-medium">
                    {t("fullName")}
                  </label>
                  <input
                    id="full_name"
                    autoComplete="name"
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    {...register("full_name")}
                  />
                  {errors.full_name && (
                    <p className="text-xs text-destructive">{errors.full_name.message}</p>
                  )}
                </div>
                <div className="space-y-1">
                  <label htmlFor="password" className="text-sm font-medium">
                    {t("password")}
                  </label>
                  <input
                    id="password"
                    type="password"
                    autoComplete="new-password"
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    {...register("password")}
                  />
                  {errors.password && (
                    <p className="text-xs text-destructive">{errors.password.message}</p>
                  )}
                </div>
                <div className="space-y-1">
                  <label htmlFor="confirmPassword" className="text-sm font-medium">
                    {t("confirmPassword")}
                  </label>
                  <input
                    id="confirmPassword"
                    type="password"
                    autoComplete="new-password"
                    className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                    {...register("confirmPassword")}
                  />
                  {errors.confirmPassword && (
                    <p className="text-xs text-destructive">{errors.confirmPassword.message}</p>
                  )}
                </div>
                {registration.error && (
                  <p role="alert" className="rounded-md bg-destructive/10 p-2 text-sm text-destructive">
                    {registration.error instanceof ApiError
                      ? registration.error.message
                      : t("registrationFailed")}
                  </p>
                )}
                <Button type="submit" className="w-full" disabled={registration.isPending}>
                  {registration.isPending ? common("loading") : t("register")}
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
