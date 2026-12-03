import type { Metadata } from "next";
import { getLocale, getMessages } from "next-intl/server";

import { Providers } from "@/components/providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "FinanceManager",
  description: "Private admin-only loan and weekly collection management system",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html lang={locale} suppressHydrationWarning>
      <body>
        <Providers locale={locale} messages={messages}>
          {children}
        </Providers>
      </body>
    </html>
  );
}
