/**
 * Stage 10 Item 3: the website's own Cache-Control rule. Owner decisions C1–C5
 * (2026-12-25); the full cache table is in docs/architecture.md §4.13b.
 *
 * Only one answer is changed: the 27 pre-built public pages while the CMS switch is
 * OFF. Next.js sends them with `s-maxage=31536000`, which lets a shared cache (CDN,
 * Nginx) keep a page for a year: old content and broken pages after a deploy, and the
 * switch-OFF site still shown after the switch is turned on. Instead every browser and
 * cache must check with the server each time (a quick "not modified" while unchanged).
 *
 * Everything else keeps its present header: switch-ON pages (Next.js: private,
 * no-store), the not-found and 503 pages (no-store), the Admin Console (no-store,
 * src/proxy.ts), /_next/static (Next.js, immutable; cannot be overridden) and every
 * Django answer (each view's own header; apps/core/security_headers.py adds no-store
 * only where a view set none).
 *
 * Production builds only: `next dev` sends its own no-store headers, unchanged.
 */

/** True in `next build` / `next start`; false in `next dev`. */
export const CACHE_POLICY_ON = process.env.NODE_ENV === "production";

/** C1: browsers and shared caches may keep a copy but must revalidate before every use. */
export const STATIC_PUBLIC_PAGE_CACHE = "public, max-age=0, must-revalidate";

/** For a pre-built public page with the CMS switch OFF (src/proxy.ts). */
export function setStaticPublicPageCache(headers: Headers): void {
  if (CACHE_POLICY_ON) headers.set("Cache-Control", STATIC_PUBLIC_PAGE_CACHE);
}
