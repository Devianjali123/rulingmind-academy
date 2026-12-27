import { NextResponse, type NextRequest } from "next/server";

import { setStaticPublicPageCache } from "@/lib/cache-policy";
import { isCorePath, isPagePath } from "@/lib/cms/routes";
import { CSP, CSP_HEADER, SECURITY_HEADERS_ON, setPublicHeaders } from "@/lib/security-headers";

/**
 * Next.js 16 "proxy" (formerly middleware). Three jobs:
 *
 * 1. Admin Console gate, for /admin and /admin/* (unchanged since Phase 2B).
 *    This is a convenience redirect, not the security boundary: it only checks
 *    that a session cookie exists. Django verifies the session, role, MFA and
 *    permissions on every API request, and the admin pages contain no data.
 *
 * 2. The internal /custom-pages route is never opened by its own address: it
 *    gets the website's branded not-found page with a real 404 (Phase 2D C3).
 *
 * 3. Public pages in CMS mode only (Phase 2D C3). With the master switch on,
 *    pages are streamed, which fixes the status at 200 before a page can say
 *    "not found". So the decision is made here, before rendering starts, by
 *    asking the backend's live check (no cache, decision W2):
 *      - no published page at the address  -> the not-found page, real 404
 *      - header, footer or Website details not published, or the backend not
 *        reachable                          -> 503 "not available"
 *      - a published core page              -> passes unchanged
 *      - a published custom page            -> shown through /custom-pages
 *    With the switch off (the default) public pages pass at once, unchanged.
 *
 * Stage 10 Item 2 (production builds only): every page answer made here also gets its
 * report-only Content-Security-Policy (src/lib/security-headers.ts); public pages also get
 * Referrer-Policy and X-Frame-Options. Nothing is blocked; the existing headers are unchanged.
 *
 * Stage 10 Item 3 (production builds only): with the switch OFF, the 27 pre-built pages
 * are sent with `public, max-age=0, must-revalidate` instead of Next.js's one-year
 * `s-maxage` (src/lib/cache-policy.ts). Every other answer keeps its Cache-Control.
 */
const SESSION_COOKIE = "sessionid"; // Django's SESSION_COOKIE_NAME
const OPEN_PATHS = new Set(["/admin/login"]);
/** The inside of the page preview: the one admin page this website may show in a frame. */
const PREVIEW_FRAME = /^\/admin\/preview\/\d{1,9}\/frame$/;

/** Where CMS mode shows custom pages (Phase 2D); never opened by its own address. */
const CUSTOM_PAGES = /^\/custom-pages(\/|$)/;
/** An address no route has: rewriting to it makes Next.js answer with app/not-found.tsx and 404. */
const NO_SUCH_ROUTE = "/__not-found";

const BACKEND = (process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
/** How long the live check may take before the visitor gets "not available". */
const LIVE_CHECK_TIMEOUT_MS = 3000;
const ROBOTS = "noindex, nofollow";

const isAdmin = (pathname: string) => pathname === "/admin" || pathname.startsWith("/admin/");
/** The CMS master switch (the same rule as cmsMode() in src/lib/cms/public.ts). */
const cmsMode = () => process.env.ACADEMY_PUBLIC_CMS === "on";

function adminGate(request: NextRequest) {
  const { pathname } = request.nextUrl;
  let response: NextResponse;
  if (!OPEN_PATHS.has(pathname) && !request.cookies.has(SESSION_COOKIE)) {
    const url = request.nextUrl.clone();
    url.pathname = "/admin/login";
    url.search = "";
    response = NextResponse.redirect(url);
  } else {
    response = NextResponse.next();
  }
  response.headers.set("X-Robots-Tag", "noindex, nofollow");
  response.headers.set("Cache-Control", "no-store, must-revalidate");
  response.headers.set("Referrer-Policy", "same-origin");
  response.headers.set("X-Frame-Options", PREVIEW_FRAME.test(pathname) ? "SAMEORIGIN" : "DENY");
  if (SECURITY_HEADERS_ON) response.headers.set(CSP_HEADER, PREVIEW_FRAME.test(pathname) ? CSP.previewFrame : CSP.admin);
  return response;
}

/** The branded not-found page (app/not-found.tsx), with a real 404. */
function notFound(request: NextRequest) {
  const url = request.nextUrl.clone();
  url.pathname = NO_SUCH_ROUTE;
  url.search = "";
  const response = NextResponse.rewrite(url);
  response.headers.set("X-Robots-Tag", ROBOTS);
  response.headers.set("Cache-Control", "no-store");
  setPublicHeaders(response.headers);
  return response;
}

/* The words are those of the CMS-mode "not available" page (components/cms/PublicSite.tsx);
   it cannot be rendered here, so this is a plain copy in the navy/gold colours. */
const UNAVAILABLE_HTML = `<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>This website is not available</title>
<style>
html,body{margin:0;min-height:100%}
body{min-height:100dvh;display:flex;align-items:center;justify-content:center;text-align:center;padding:1.5rem;
background:linear-gradient(135deg,#0a1833 0%,#10264d 60%);color:#fff;
font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:36rem}
h1{font-size:clamp(2rem,6vw,3rem);font-weight:600;margin:0}
p{font-size:1.125rem;color:rgba(255,255,255,.8);margin:1.5rem 0 0}
span{display:block;width:4rem;height:.25rem;margin:0 auto 1.5rem;border-radius:999px;background:#c49a42}
</style>
</head>
<body>
<main id="main-content">
<span aria-hidden="true"></span>
<h1>This website is not available</h1>
<p>Please try again later.</p>
</main>
</body>
</html>
`;

/** 503 "not available": no reason, no detail, never cached, try again in a minute. */
function unavailable(request: NextRequest) {
  return new NextResponse(request.method === "HEAD" ? null : UNAVAILABLE_HTML, {
    status: 503,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Retry-After": "60",
      "X-Robots-Tag": ROBOTS,
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "same-origin",
      ...(SECURITY_HEADERS_ON ? { [CSP_HEADER]: CSP.unavailable, "X-Frame-Options": "DENY" } : {}),
    },
  });
}

type LiveCheck = { live: boolean; ready: boolean };

/** Ask the backend: is a page published here, and are the site-wide areas published? Null if it cannot say. */
async function liveCheck(path: string): Promise<LiveCheck | null> {
  try {
    const response = await fetch(`${BACKEND}/api/public/live/?path=${encodeURIComponent(path)}`, {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(LIVE_CHECK_TIMEOUT_MS),
    });
    if (!response.ok) return null;
    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null) return null;
    const { live, ready } = body as Record<string, unknown>;
    return typeof live === "boolean" && typeof ready === "boolean" ? { live, ready } : null;
  } catch {
    return null; // not reachable, too slow or not JSON: never shown to the visitor
  }
}

async function publicPage(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (!isPagePath(pathname)) return notFound(request); // no CMS page can have this address
  const check = await liveCheck(pathname);
  if (!check || !check.ready) return unavailable(request);
  if (!check.live) return notFound(request);
  if (isCorePath(pathname)) return passPublic();
  const url = request.nextUrl.clone();
  url.pathname = `/custom-pages${pathname}`;
  const response = NextResponse.rewrite(url);
  setPublicHeaders(response.headers);
  return response;
}

/** A public page passes unchanged; in production builds it gets the public security headers. */
function passPublic() {
  const response = NextResponse.next();
  setPublicHeaders(response.headers);
  return response;
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (isAdmin(pathname)) return adminGate(request);
  if (CUSTOM_PAGES.test(pathname)) return notFound(request);
  if (pathname === "/api") return NextResponse.next();
  if (!cmsMode()) {
    const response = passPublic();
    if (isCorePath(pathname)) setStaticPublicPageCache(response.headers); // not the not-found page
    return response;
  }
  return publicPage(request);
}

export const config = {
  matcher: [
    "/admin",
    "/admin/:path*",
    "/custom-pages",
    "/custom-pages/:path*",
    // Page addresses: everything except the API, Next.js's own files and files with an extension.
    "/((?!api/|_next/|.*\\.).*)",
  ],
};
