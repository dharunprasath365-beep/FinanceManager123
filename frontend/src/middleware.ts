import { NextResponse, type NextRequest } from "next/server";

/**
 * Coarse client-side gate: unauthenticated visitors are sent to the login page.
 * Real validation (token hash, expiry, revocation) happens on every API request
 * in FastAPI, so this is only a navigation convenience.
 */
export function middleware(request: NextRequest) {
  const hasSession = request.cookies.has("fm_session");
  if (!hasSession) {
    const loginUrl = new URL("/login", request.url);
    return NextResponse.redirect(loginUrl);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/customers/:path*",
    "/kyc/:path*",
    "/groups/:path*",
    "/loan-schemes/:path*",
    "/loans/:path*",
    "/collections/:path*",
    "/transactions/:path*",
    "/ledger/:path*",
    "/reports/:path*",
    "/settings/:path*",
  ],
};
