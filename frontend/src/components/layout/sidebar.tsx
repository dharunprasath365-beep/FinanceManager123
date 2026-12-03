"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  BarChart3,
  BadgeIndianRupee,
  FileBarChart,
  Users,
  UserCheck,
  UsersRound,
  Wallet,
  Landmark,
  ReceiptText,
  BookOpen,
  Settings,
  LayoutDashboard,
} from "lucide-react";

import { cn } from "@/lib/utils";

const items = [
  { href: "/dashboard", key: "dashboard", icon: LayoutDashboard },
  { href: "/customers", key: "customers", icon: Users },
  { href: "/kyc", key: "kyc", icon: UserCheck },
  { href: "/groups", key: "groups", icon: UsersRound },
  { href: "/loan-schemes", key: "schemes", icon: Landmark },
  { href: "/loans", key: "loans", icon: Wallet },
  { href: "/collections", key: "collections", icon: BadgeIndianRupee },
  { href: "/transactions", key: "transactions", icon: ReceiptText },
  { href: "/ledger", key: "ledger", icon: BookOpen },
  { href: "/reports", key: "reports", icon: FileBarChart },
  { href: "/settings", key: "settings", icon: Settings },
] as const;

export function MobileNav() {
  const pathname = usePathname();
  const t = useTranslations("nav");

  return (
    <nav className="flex gap-1 overflow-x-auto border-b bg-card px-3 py-2 md:hidden" aria-label="Main navigation">
      {items.map(({ href, key }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            className={cn(
              "whitespace-nowrap rounded px-2 py-1 text-xs",
              active ? "bg-primary text-primary-foreground" : "text-muted-foreground",
            )}
          >
            {t(key)}
          </Link>
        );
      })}
    </nav>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const t = useTranslations("nav");
  const common = useTranslations("common");

  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r bg-card md:flex">
      <div className="flex h-16 items-center gap-2 border-b px-5">
        <BarChart3 className="h-6 w-6 text-primary" />
        <div>
          <p className="text-sm font-semibold leading-tight">{common("appName")}</p>
          <p className="text-[11px] text-muted-foreground leading-tight">{common("tagline")}</p>
        </div>
      </div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto p-3" aria-label="Main navigation">
        {items.map(({ href, key, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              <Icon className="h-4 w-4" />
              {t(key)}
            </Link>
          );
        })}
      </nav>
      <div className="border-t p-4 text-xs text-muted-foreground">{common("admin")}</div>
    </aside>
  );
}
