import {cookies} from "next/headers";
import {getRequestConfig} from "next-intl/server";

import {defaultLocale, isLocale, type Locale} from "./locales";

// Locale is cookie-based: routes stay stable (/dashboard) in both languages.
export default getRequestConfig(async () => {
  const cookieStore = await cookies();
  const requested = cookieStore.get("NEXT_LOCALE")?.value;
  const locale: Locale = isLocale(requested) ? requested : defaultLocale;

  return {
    locale,
    // Business is India-based (INR, Aadhaar). Pin the time zone so server and
    // client render identical dates; next-intl otherwise warns about fallback.
    timeZone: "Asia/Kolkata",
    messages: (await import(`../../messages/${locale}.json`)).default,
  };
});
