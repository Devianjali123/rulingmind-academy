/**
 * Stage 10 Item 2: browser security headers and the Content Security Policy (CSP),
 * in one place. Owner decisions D1–D9 (2026-12-25), see docs/architecture.md.
 *
 * - Production builds only (D7): `next dev` sends none of these, so the development
 *   overlay and hot reload are unchanged.
 * - REPORT-ONLY (D9): every CSP is sent as `Content-Security-Policy-Report-Only`. The
 *   browser reports what the policy would block but blocks nothing. Enforcement needs a
 *   separate owner approval and a code change here (REPORT_ONLY); there is deliberately no build setting for it.
 * - No report address (D4, R1): violations are found by the test browsers.
 *
 * Why `script-src 'unsafe-inline'` (D1): every page, the Admin Console shells included, is
 * pre-built (cacheComponents). Next.js puts its page data in ~10–36 inline scripts per page
 * that differ per page and per build, and a nonce needs every page to be rendered on each
 * request. Never `'unsafe-eval'`. The site's own only inline script is the fixed motion
 * script in app/layout.tsx; React escapes all CMS text.
 */

/** True in `next build` / `next start`; false in `next dev`. */
export const SECURITY_HEADERS_ON = process.env.NODE_ENV === "production";

/** Report-only (D9). Changing this to false is CSP enforcement: owner approval first. */
const REPORT_ONLY: boolean = true;

/** The header every CSP below is sent under. Report-only: nothing is blocked. */
export const CSP_HEADER = REPORT_ONLY ? "Content-Security-Policy-Report-Only" : "Content-Security-Policy";

type Policy = Record<string, string>;

/**
 * The directive text. `frame-ancestors` is kept in the policies (it is part of the approved
 * policy for later enforcement), but browsers ignore it in a report-only policy and warn
 * about it, so it is left out of what is sent now; X-Frame-Options gives that protection today.
 */
function serialise(policy: Policy): string {
  return Object.entries(policy)
    .filter(([name]) => !REPORT_ONLY || name !== "frame-ancestors")
    .map(([name, value]) => (value ? `${name} ${value}` : name))
    .join("; ");
}

/** C1: every public page, CMS switch on and off, and the not-found page. */
const PUBLIC: Policy = {
  "default-src": "'self'",
  "script-src": "'self' 'unsafe-inline'",
  // D3: split style policy. Style attributes (animation timings) are allowed; <style> elements are not.
  "style-src": "'self'",
  "style-src-elem": "'self'",
  "style-src-attr": "'unsafe-inline'",
  "img-src": "'self'",
  "font-src": "'self'",
  "connect-src": "'self'",
  // The /contact map embed is not approved yet (no address); its exact address is added only when it is.
  "frame-src": "'none'",
  "media-src": "'none'",
  "worker-src": "'none'",
  "manifest-src": "'self'",
  "object-src": "'none'",
  "base-uri": "'none'",
  "form-action": "'self'",
  "frame-ancestors": "'none'",
};

/** C2: the Admin Console. The MFA QR code is a data: image; the upload preview uses blob: and data:. */
const ADMIN: Policy = {
  ...PUBLIC,
  "img-src": "'self' data: blob:",
  "frame-src": "'self'", // the page preview frame
};

/** C2: the inside of the page preview, the one Admin page shown in a frame (by the Admin Console only). */
const PREVIEW_FRAME: Policy = { ...ADMIN, "frame-ancestors": "'self'" };

/**
 * C3: the switch-ON "not available" page (503). No scripts; one fixed inline <style> block.
 * img-src 'self': the browser's own same-origin request for /favicon.ico.
 */
const UNAVAILABLE: Policy = {
  "default-src": "'none'",
  "style-src": "'unsafe-inline'",
  "img-src": "'self'",
  "base-uri": "'none'",
  "form-action": "'none'",
  "frame-ancestors": "'none'",
};

export const CSP = {
  public: serialise(PUBLIC),
  admin: serialise(ADMIN),
  previewFrame: serialise(PREVIEW_FRAME),
  unavailable: serialise(UNAVAILABLE),
} as const;

/**
 * The same features are switched off on Django's answers (apps/core/security_headers.py).
 * Only features Edge and Chrome recognise: an unknown name protects nothing and is logged
 * as an error on every page ("browsing-topics" was removed for that reason, 2026-12-25).
 */
export const PERMISSIONS_POLICY = [
  "camera=()",
  "microphone=()",
  "geolocation=()",
  "payment=()",
  "usb=()",
  "serial=()",
  "hid=()",
  "bluetooth=()",
  "midi=()",
  "display-capture=()",
  "publickey-credentials-get=()",
  "publickey-credentials-create=()",
  "xr-spatial-tracking=()",
  "accelerometer=()",
  "gyroscope=()",
  "magnetometer=()",
  "autoplay=()",
  "fullscreen=(self)",
].join(", ");

/**
 * Sent by next.config.ts headers() on every page and file except /api (Django sends its own).
 * Not set here: Referrer-Policy and X-Frame-Options (src/proxy.ts sets them per page, as it
 * already did for the Admin Console) and Strict-Transport-Security (Nginx, on HTTPS only:
 * deferred to the production server set-up, D5).
 */
export const SHARED_HEADERS: ReadonlyArray<{ key: string; value: string }> = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Permissions-Policy", value: PERMISSIONS_POLICY },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  { key: "Cross-Origin-Resource-Policy", value: "same-origin" },
  { key: "X-Permitted-Cross-Domain-Policies", value: "none" },
];

/** Public pages (D6: same-origin, as the Admin Console and Django already send). */
export function setPublicHeaders(headers: Headers): void {
  if (!SECURITY_HEADERS_ON) return;
  headers.set(CSP_HEADER, CSP.public);
  headers.set("Referrer-Policy", "same-origin");
  headers.set("X-Frame-Options", "DENY");
}
