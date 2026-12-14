import type { NextConfig } from "next";
import { fileURLToPath } from "node:url";

/** The only other addresses the pages may talk to: the API and the sign-in service. */
const services = [process.env.NEXT_PUBLIC_API_BASE_URL, process.env.NEXT_PUBLIC_SUPABASE_URL]
  .filter((value): value is string => Boolean(value?.trim()))
  .map((value) => new URL(value.trim()).origin);

const contentSecurityPolicy = [
  "default-src 'self'",
  // Next.js starts each page with inline scripts.
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: https://*.googleusercontent.com",
  "font-src 'self'",
  `connect-src ${["'self'", ...services].join(" ")}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // The test suite builds into its own folder so it never replaces the files of a running app.
  distDir: process.env.SWANEETI_DIST_DIR || ".next",
  outputFileTracingRoot: fileURLToPath(new URL(".", import.meta.url)),
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        // The development server needs eval and a websocket, so the policy covers built pages only.
        ...(process.env.NODE_ENV === "production" ? [{ key: "Content-Security-Policy", value: contentSecurityPolicy }] : []),
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    }];
  },
};
export default nextConfig;
