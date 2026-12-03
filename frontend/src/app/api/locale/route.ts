import {NextResponse} from "next/server";

import {isLocale} from "@/i18n/locales";

export async function POST(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  const requested = (body as {locale?: unknown} | null)?.locale;

  if (!isLocale(requested)) {
    return NextResponse.json({error: "invalid_locale"}, {status: 400});
  }

  const response = NextResponse.json({locale: requested});
  response.cookies.set("NEXT_LOCALE", requested, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 24 * 365,
  });
  return response;
}
