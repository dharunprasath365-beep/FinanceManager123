"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { Languages } from "lucide-react";

export function LanguageSwitcher() {
  const router = useRouter();
  const locale = useLocale();
  const t = useTranslations("common");
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState(false);

  function switchLanguage() {
    const next = locale === "en" ? "ta" : "en";
    setError(false);
    startTransition(async () => {
      try {
        const response = await fetch("/api/locale", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ locale: next }),
        });
        if (!response.ok) throw new Error("locale update failed");
        router.refresh();
      } catch {
        setError(true);
      }
    });
  }

  return (
    <button
      type="button"
      onClick={switchLanguage}
      disabled={pending}
      className="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm hover:bg-accent disabled:opacity-50"
      aria-label={t("language")}
      title={error ? t("error") : undefined}
    >
      <Languages className="h-4 w-4" />
      <span>{locale === "en" ? "English" : "தமிழ்"}</span>
    </button>
  );
}
