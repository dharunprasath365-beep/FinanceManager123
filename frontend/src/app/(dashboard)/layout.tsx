import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { MobileNav, Sidebar } from "@/components/layout/sidebar";
import { AuthGuard } from "@/components/auth/auth-guard";
import { LogoutButton } from "@/components/auth/logout-button";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthGuard>
      <div className="flex min-h-screen">
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-16 items-center justify-between border-b bg-card px-4 md:px-6">
            <div className="md:hidden font-semibold">FinanceManager</div>
            <div className="ml-auto flex items-center gap-3">
              <LanguageSwitcher />
              <LogoutButton />
            </div>
          </header>
          <MobileNav />
          <main className="flex-1 p-4 md:p-6">{children}</main>
        </div>
      </div>
    </AuthGuard>
  );
}
