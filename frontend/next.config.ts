import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const backendUrl = process.env.BACKEND_URL ?? "https://financemanager123-1.onrender.com";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: "standalone",
  // A lockfile exists in the parent home directory; pin the tracing root so
  // Next.js and next-intl resolve config files from this project.
  outputFileTracingRoot: process.cwd(),
  async rewrites() {
    // Browser only calls same-origin /api/v1 paths; Next.js rewrites them to
    // the private backend, keeping cookies same-site.
    return [{ source: "/api/v1/:path*", destination: `${backendUrl}/api/v1/:path*` }];
  },
};

const withNextIntl = createNextIntlPlugin();
export default withNextIntl(nextConfig);
