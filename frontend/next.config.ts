import type { NextConfig } from "next";

import { SECURITY_HEADERS_ON, SHARED_HEADERS } from "./src/lib/security-headers";

/**
 * Django API used by the Next.js server in local development.
 * In production, Nginx routes /api/* to Django directly (docs/architecture.md §3.3).
 */
const BACKEND_INTERNAL_URL = (process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(
  /\/+$/,
  "",
);

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  reactStrictMode: true,
  images: {
    formats: ["image/avif", "image/webp"],
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    // Stage 10 Item 2: production builds only (D7). Every page and file except /api, whose
    // answers come from Django with its own headers. The CSP, Referrer-Policy and
    // X-Frame-Options are set per page by src/proxy.ts.
    if (!SECURITY_HEADERS_ON) return [];
    return [{ source: "/((?!api/).*)", headers: [...SHARED_HEADERS] }];
  },
  async rewrites() {
    return {
      beforeFiles: [],
      afterFiles: [
        {
          // Django URLs end with "/", so the slash is always added on the way through.
          source: "/api/:path*",
          destination: `${BACKEND_INTERNAL_URL}/api/:path*/`,
        },
      ],
      // Phase 2D C3: published custom pages are sent to /custom-pages by src/proxy.ts,
      // which checks first that a page is published (so that other addresses get a real 404).
      fallback: [],
    };
  },
};

export default nextConfig;
