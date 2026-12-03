"use client";

import { LogOut } from "lucide-react";
import { useTranslations } from "next-intl";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";

export function LogoutButton() {
  const t = useTranslations("common");
  const { logout } = useAuth();
  return (
    <Button variant="ghost" size="sm" onClick={() => void logout()}>
      <LogOut className="h-4 w-4" />
      {t("logout")}
    </Button>
  );
}
