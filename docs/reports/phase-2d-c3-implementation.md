# Phase 2D C3 — real HTTP 404 and 503 for public pages: implementation report

Date: 2026-12-24 (built and tested), 2026-12-25 (export record refreshed, link-follow test corrected and rerun,
production-build verification, report).
Status: **accepted by the owner on 2026-12-25.** The production-build verification (section 10) was approved the same
day and is awaiting the owner's review. Phase 2D is not complete until the owner approves the final report.

Owner approval (2026-12-24): build C3 as planned, with
- a new lightweight backend live check;
- 503 when the site-wide areas are not published;
- the branded 404 for `/custom-pages`;
- no proxy cache.

The CMS switch and the forms stay **OFF**. Testing used temporary servers and the protected test database only.
Production builds were tested on 2026-12-25 with the owner's approval, for verification only (section 10). Nothing was
deployed.

## 1. What changed and why

With the CMS switch ON, the public site is streamed. Next.js fixes the status at 200 before a page can say "not
found", so unknown and unpublished addresses gave a "soft 404". The decision is now made in `src/proxy.ts`, before
rendering starts.

| Address (switch ON) | Before | Now |
|---|---|---|
| Published core page | 200 | 200 (unchanged) |
| Published custom page | 200 | 200 |
| Unknown, unpublished, draft-only, malformed (e.g. `/About`, `/a%20b`, 300 characters) | 200 + not-found page | **404** + not-found page |
| `/custom-pages/...` opened directly | 404, plain text | **404**, branded not-found page |
| Header, footer or Website details not published | 200 + "not available" | **503** + "not available" |
| Backend not reachable or slower than 3 seconds | unbranded error | **503** + "not available" |

With the switch **OFF** (today's setting), public pages pass through the proxy unchanged. The only visible
difference is `/custom-pages/...`: it now shows the branded not-found page instead of plain text, still with a 404.

## 2. Files changed

| File | Change |
|---|---|
| `backend/apps/cms/public.py` | `is_live(path)`: one indexed lookup; `site_ready()`: the same rule as `site()["ready"]` |
| `backend/apps/cms/public_views.py` | `LiveView`: `GET /api/public/live/?path=` → `{"live": bool, "ready": bool}` only; docstring |
| `backend/apps/cms/public_urls.py` | route `live/` |
| `backend/apps/cms/models.py` | `"/custom-pages"` added to `RESERVED_PREFIXES` (code only, no migration) |
| `backend/apps/cms/tests/test_public_live.py` (new) | 10 tests, 13 cases with parameters (see 4) |
| `frontend/src/proxy.ts` | public-page decision; the `/admin` code moved into `adminGate`, otherwise unchanged |
| `frontend/src/lib/cms/routes.ts` (new) | the 27 core addresses and the CMS address rule |
| `frontend/next.config.ts` | fallback rewrite to `/custom-pages` removed (the proxy does this after the live check) |
| `frontend/src/app/(site)/custom-pages/[...path]/page.tsx` | comment only |
| `backend/apps/cms/import_data/website-content.json` | regenerated: **only** the stored fingerprint of the file above changed (see 5) |
| `docs/architecture.md` | §4.12h item 9 (C3); notes on the custom-page route, the proxy and the not-found status updated |
| `docs/reports/phase-2d-c3-implementation.md` | this report |

Not changed:
- `app/not-found.tsx` (design and words);
- sign-in, MFA, roles and permissions;
- form settings, publishing and all page wording;
- the development database;
- migrations: none added, none applied.

The development server rewrote its own generated file `frontend/next-env.d.ts`, as it always does.

## 3. How it works

**Backend live check** (`/api/public/live/?path=`):
- **Rules:** the same as the other public addresses:
  - no sign-in, and no session or CSRF cookie;
  - GET and HEAD only (others get 405);
  - `Cache-Control: no-store`, `X-Robots-Tag: noindex, nofollow`, `nosniff`;
  - nothing is written to the database or audit log.
- **Answer:** two yes/no values only, never a page, an ID or a reason. A malformed path is simply "not live".
- **`ready`:**
  - true only when the header, the footer and valid Website details are published;
  - the details must have a site name, a portal label, and a Student Login address on `learn.rulingmind.com` only;
  - this is the same rule the site API uses.

**Proxy** (`src/proxy.ts`):
- **Matcher:**
  - `/admin`, `/admin/*`, `/custom-pages` and `/custom-pages/*`;
  - every page address, except `/api/`, `/_next/` and files with an extension.
- **`/admin` and `/admin/*`:** exactly as before:
  - a sign-in redirect when there is no session cookie;
  - `noindex`, `no-store, must-revalidate`, `same-origin`;
  - `X-Frame-Options: DENY`, or `SAMEORIGIN` for the preview frame only.
- **`/custom-pages...`:** the branded 404 in both modes.
- **Switch OFF:** passes at once.
- **Switch ON:** checked in this order:
  1. An address no CMS page can have → 404.
  2. Live check (3-second limit, no cache) fails or times out → 503.
  3. Not ready → 503.
  4. Not live → 404.
  5. Live core page → passes.
  6. Live custom page → shown through `/custom-pages/<path>`.
- **404:** an internal rewrite to an address no route has, so Next.js answers with the existing navy/gold
  `app/not-found.tsx` and a real 404. It carries `X-Robots-Tag: noindex, nofollow` and `no-store`, and the page itself
  has `<meta name="robots" content="noindex">`.
- **503:**
  - a small page in the navy/gold colours with the existing words "This website is not available / Please try again
    later." (no new wording);
  - headers: `Retry-After: 60`, `noindex, nofollow`, `no-store`, `nosniff`;
  - it never says why.

## 4. Test results

| Test | Result |
|---|---|
| `npm run check` (types and ESLint) | **passed**, no errors |
| Ruff check and format (`apps/cms`, 61 files) | **passed** |
| New tests `test_public_live.py` + `test_public_api.py` + `test_pages_api.py` | **83 passed** |
| Full backend suite (protected test database) | 1,858 passed, **2 failed** (both in `test_import.py`, see 5) |
| The 2 failed tests, rerun after the export refresh | **2 passed** |
| C3 status and browser checks, switch OFF (full run, 2026-12-24) | 144 passed, 1 failed: a test-script mistake (see 4a) |
| C3 status and browser checks, switch ON (full run, 2026-12-24) | 164 passed, 2 failed: the same test-script mistake (see 4a) |
| Link-follow checks only, corrected test, switch OFF (2026-12-25) | **10 passed, 0 failed** |
| Link-follow checks only, corrected test, switch ON (2026-12-25) | **20 passed, 0 failed** |
| C3 checks with the backend stopped, switch ON | 14 passed, 0 failed |
| C3 checks with the backend stopped, switch OFF | 9 passed, 0 failed |
| 27-page regression, switch ON | 230 passed, 0 failed |
| 27-page regression, switch OFF | 303 passed, 0 failed |
| Admin Console regression 5-5 | 60 passed, 0 failed |
| Admin Console regression 5-6 | 52 passed, 0 failed |
| Production builds, both modes (2026-12-25) | see section 10 |

**What was not rerun, and why:**
- **The full backend suite:** not run again after the export refresh. Only the export file changed, and both tests that
  check it now pass.
- **The full C3 browser run:** not repeated after the link-follow correction. Only the link-follow part was rerun,
  because only that part of the script changed. Every other C3 check passed in the full run and is unchanged.
- **No check was skipped.** The production results are in section 10.

**What the C3 status checks cover (both modes, unless noted):**
- **The 27 core pages:** 200. With the switch ON, `/faq` was left unpublished and gives a real 404.
- **Published custom pages** `/summer-revision` and `/events/open-day` (ON):
  - 200 with the published words;
  - never the newer draft, including with `?draft=1&preview=1`.
- **Real 404 with the branded page and noindex** for:
  - unknown, nested and deep addresses;
  - uppercase addresses;
  - encoded, malformed and over-long addresses;
  - `../` attempts;
  - draft-only pages;
  - `/custom-pages...`, `/__not-found`, `/administrator` and `/apix`.
- **No leaks:** in every response, no draft words, database names, backend address or stack traces.
- **Redirects and parameters:**
  - `/about/` → 308 to `/about`;
  - `/class-10//cbse` → 308 to `/class-10/cbse` (Next.js itself, unchanged);
  - extra parameters change nothing.
- **HEAD requests:** the same statuses as GET.
- **Link-follow requests (as the browser makes them when a link is clicked):**
  - valid pages give 200, after Next.js's own cache-key redirect (4a);
  - unknown and unpublished pages give a genuine 404 straight away. With the switch ON this covers `/no-such-page`,
    `/draft-only-c3` and the unpublished core page `/faq`, all with the noindex header.
- **Unpublishing and republishing (ON):** `/about` gives 404 and 200 again at once.
- **Header area unpublished (ON):** 503 with `Retry-After`, noindex and no details. `/admin/login` still gives 200.
  Publishing the header again gives 200 at once.
- **Backend stopped:**
  - ON: 503 everywhere, no details;
  - OFF: static pages still 200, and unknown addresses 404.
- **Admin, API and files untouched:**
  - `/admin` redirect and headers, `/admin/login`, and the preview frame's `SAMEORIGIN` header are unchanged;
  - `/api/public/site` works and `/api/public/live` gives two answers only;
  - `/icon.svg` and `/_next/static` files load.
- **Browser:**
  - the not-found page at 1366, 820 and 390 px, with no sideways scrolling;
  - title and robots meta;
  - Tab reaches "Go to the homepage" and Enter goes home;
  - clicking a link opens `/about` without reloading;
  - Back works;
  - the 503 page on a phone and on desktop;
  - no script errors.

### 4a. The 3 link-follow failures: a test-script mistake, corrected (2026-12-25)

**What happened.** When a link is clicked, the browser asks the server for the page's data (an "RSC" request). For a
page that exists, Next.js first answers **307** to the same address with only its cache key added (`/about?_rsc`).
Following that once gives the page data with status **200**.

This was traced with a probe on temporary servers, with the protected test database. It behaves identically with the
switch OFF, where the proxy passes requests through unchanged, and with the switch ON. So it is expected Next.js
behaviour, not a C3 defect.

| Request | Switch OFF | Switch ON |
|---|---|---|
| `/about` | 307 → `/about?_rsc`, then 200 page data | the same |
| `/summer-revision` (published custom page) | not tested (no CMS pages with the switch off) | 307 → `/summer-revision?_rsc`, then 200 |
| `/no-such-page`, `/draft-only-c3` | 404 straight away, no redirect | 404 straight away, with `noindex, nofollow` |
| `/faq` (core page left unpublished) | not tested (built-in page with the switch off) | 404 straight away, with `noindex, nofollow` |

**The mistake.** The test followed the redirect only when the address contained `_rsc=`. Next.js sends `_rsc` without
`=`, so the test stopped at the 307 and reported it as the final answer.

**The correction** (test script only; no website code was changed):
- **The redirect:** exactly one is allowed, and it is checked itself. It must go to the same address and add nothing
  but the `_rsc` key. Any other address, extra parameters or a second redirect still fails.
- **The final answer:** the test checks:
  - the expected status;
  - that it is page data (`text/x-component`);
  - that it contains no draft words or internal details;
  - for 404s with the switch ON, the noindex header.
- **Result:** the checks are stricter than before. The full results are in the table above.

**Side observation (an artificial test, not normal browser behaviour).** In the probe I also sent a request with a
**made-up** value for a header Next.js uses internally for link-following (`Next-Router-State-Tree`). Next.js answered
it with a **500** error page in both modes, for both existing and unknown pages:
- browsers send a valid value, and real browser navigation worked in both modes;
- the 500 comes from Next.js handling my invented header, not from C3;
- it is not part of the tests and not counted as a result.

This was seen on the development server only. The planned production check should confirm that such an error page
shows no internal details.

**Earlier check failures in the first C3 run:** these were all my own test-script mistakes:
- synthetic custom pages that the website cannot fully display;
- the header area left unpublished before the browser part;
- API addresses written with a trailing slash;
- one HEAD request that got 503.

All except the HEAD request were fixed in the scripts and passed in the rerun. The HEAD 503 lined up with a live check
answered after the 3-second limit while the laptop was busy. It did not happen in the rerun (see risk 2).

## 5. Export refresh (owner-approved Option A, 2026-12-25)

The comment edit in `custom-pages/[...path]/page.tsx` changed one of the source files whose fingerprint the export
records, so 2 `test_import.py` tests failed. The export was regenerated (`node tools/content-export/export.mjs`,
exit 0, 23 pages). Compared with the previous copy, there is exactly **1 difference**:
`sources["frontend/src/app/(site)/custom-pages/[...path]/page.tsx"]`.

These parts are identical: `pages`, `records`, `newForms`, `rendered`, `leftover`, `format` and every other source.
No website wording, content or metadata changed. Both tests then passed.

## 6. Accessibility (automated axe checks only; no real screen-reader test)

- **Not-found page:**
  - switch OFF: 1 passed, 0 findings;
  - switch ON: the not-found page and the 503 page both passed, 0 findings;
  - backend stopped (ON): the 503 page passed, 0 findings.
- **27-page regression:** the same findings as before C3, with nothing new:
  - switch ON: 29 failing checks;
  - switch OFF: 28 failing checks;
  - they cover the header-logo `label-content-name-mismatch`, 3 colour-contrast items and the definition list on
    `/about`.
- **5-6:** the one `region` finding on the skip link in the page editor. It comes from the Next.js development
  overlay, as traced in C2, and is to be confirmed outside the overlay in Stage 10.

## 7. Database and settings

- **Development database:** not touched. No migration was created or applied.
- **Test database:** created and removed by each temporary server.
- **Unchanged:** forms OFF, CMS switch OFF, nothing published, no production setting changed.
- **Nothing deployed or pushed.**

## 8. Remaining risks

1. **Tested on this laptop only, not on the real hosting.**
   - Production builds were tested with `next start` (section 10). Nginx, HTTPS and the real server were not part of
     the test; they belong to Stage 10.
   - In particular, the real hosting must send `/api` to Django directly, as `docs/architecture.md` §3.3 says. The
     website's own `/api` rule points to whatever `BACKEND_INTERNAL_URL` was when the site was built (10c).
2. **3-second live-check limit.** On a heavily loaded server a slow answer gives visitors a 503. This was seen once on
   this laptop under test load. The limit is one constant (`LIVE_CHECK_TIMEOUT_MS`).
3. **One extra backend request per page view and link-follow with the switch ON**, about 100 ms here, with no cache
   (owner decision).
4. **Tiny race:** a page unpublished in the instant between the live check and the render still gets the old
   streamed not-found page (status 200, noindex).
5. **Switch OFF:** the proxy now runs for every public page and returns at once. All regressions passed, but every
   request now passes through one more step.
6. **The not-found page** uses the site name and tagline from code, not the CMS (unchanged, existing behaviour).
7. **Malformed internal router header:** with the switch ON, Next.js answers 500, with the plain text "Internal Server
   Error" and no details (10d). This is Next.js behaviour and has no effect on normal browsers.

## 9. Decisions for the owner

1. ~~Review and accept C3~~: accepted 2026-12-25.
2. ~~Permission for a production build in both modes~~: approved and run 2026-12-25 (section 10); review its results.
3. Whether 3 seconds is the right live-check limit (default: keep).
4. Still open from earlier stages:
   - the privacy tick-box text, link text and message;
   - the privacy notice;
   - the under-18 notes;
   - wording approval before publishing.

C4 and Stage 10 have not been started.

## 10. Production-build verification (owner-approved 2026-12-25, verification only)

**How it was run:**
- `next build` and then `next start` on port 3010. The test backend ran on 8010 with the protected test database and
  forms OFF.
- The same C3 checks as section 4 were used, plus the artificial-header case (10d).
- Order: switch ON first, then switch OFF, then the API check build (10c), then the normal build last.
- Nothing was deployed or published. Ports 3000 and 8000 were not served by anything during the tests. The temporary
  servers and the test database were removed after every run.

### 10a. Builds

| Build | Result |
|---|---|
| Switch ON | exit 0, "Compiled successfully", no warnings. Pages are partly prerendered (◐) and the proxy is included. |
| Switch OFF | exit 0, "Compiled successfully", no warnings. Pages are fully static (○), as before C3. |
| Switch OFF, test backend address (10c) | exit 0 |
| Switch OFF, normal (restored, last) | exit 0, no warnings. Pages static (○). `/api` rule → `http://127.0.0.1:8000` (the normal default). No fallback rule. |

### 10b. Results

| Run | Checks | Accessibility (automated axe) |
|---|---|---|
| Switch ON, backend running | 187 passed, **2 failed** (10c) | 2 passed, 0 findings (404 page, 503 page) |
| Switch ON, backend stopped | 14 passed, 0 failed | 1 passed, 0 findings (503 page) |
| Switch OFF, backend running | 154 passed, **2 failed** (10c) | 1 passed, 0 findings (404 page) |
| Switch OFF, backend stopped | 9 passed, 0 failed | not run (there is no 503 page with the switch OFF) |
| The 2 API checks again, on a build with the test backend address (10c) | **6 passed, 0 failed** | not applicable |

**Passed in production, in both modes unless noted:**
- **200 for published pages:**
  - all 27 core pages, except `/faq` with the switch ON, which was left unpublished on purpose;
  - with the switch ON, the published custom pages, showing the published words and never the newer draft.
- **Real 404 with the branded page:**
  - unknown, nested, uppercase, encoded, malformed, over-long and `../` addresses;
  - draft-only pages and `/custom-pages...`;
  - with the switch ON, `/faq`, and `/about` as soon as it is unpublished (200 again at once when republished).
- **Real 503 (switch ON):**
  - when the header area is unpublished, and when the backend is stopped;
  - each with `Retry-After: 60`, noindex, `no-store` and no details;
  - `/admin/login` still gives 200.
- **Backend stopped, switch OFF:** static pages still 200, unknown addresses 404.
- **Noindex:**
  - every 404 and 503 with the switch ON carries `X-Robots-Tag: noindex, nofollow`;
  - with the switch OFF, the 404 page carries the noindex meta tag;
  - `/custom-pages` carries the header in both modes;
  - admin headers are unchanged.
- **No leaks:** no response contained draft words, IDs, database names, the backend address or stack traces.
- **Link-following:**
  - for valid pages, Next.js's cache-key 307 and then 200 page data;
  - real 404s for unknown and unpublished pages.
- **Other checks:**
  - redirects (`/about/`, `/class-10//cbse`), parameters and HEAD requests;
  - the `/admin` sign-in redirect and the preview frame header;
  - `/icon.svg` and `/_next/static`;
  - in the browser: keyboard, Back, phone/tablet/desktop layout, and no script errors.

### 10c. The 2 failures in each mode: the test build's `/api` address, then verified

**The failures:** `/api/public/site` and `/api/public/live`, requested through the website, gave 500 in both modes.

**Cause:**
- The website's `/api` rule (`frontend/next.config.ts`, `rewrites`) takes its destination from the environment variable
  `BACKEND_INTERNAL_URL`, which defaults to `http://127.0.0.1:8000`.
- Next.js fixes it **when the site is built**, in `.next/routes-manifest.json`.
- The test builds were made without that variable, so they pointed to `127.0.0.1:8000`. The server log shows
  "connect ECONNREFUSED 127.0.0.1:8000". Nothing was listening there, so no other server was reached.
- This is a test-setup mistake, not a C3 fault: the `/api` rule is unchanged by C3.
- The proxy's own live check reads the variable when it runs, and it used the test backend correctly. That is why
  every page status passed.

**Verification (owner-approved):**
- A switch-OFF build was made with `BACKEND_INTERNAL_URL=http://127.0.0.1:8010`. The built rule was checked first:
  `/api/:path*` → `http://127.0.0.1:8010/api/:path*/`.
- Results:
  - `/api/public/site`: 200, JSON with `ready: true` and the published pages (`/about` listed; `/faq` and the
    draft-only page not listed), `noindex, nofollow`, `no-store`;
  - `/api/public/live?path=/about`: 200, exactly `{"live":true,"ready":true}`, `noindex, nofollow`, `no-store`.
- **6 of 6 passed.**
- The test backend's log shows both requests arriving: `GET /api/public/site/` and
  `GET /api/public/live/?path=%2Fabout`, both 200. The website server logged no connection errors.
- Afterwards the normal build was restored (10a).

### 10d. Artificial header (a made-up internal router header; not normal browser behaviour)

A link-follow request was sent with a **made-up** value for Next.js's internal `Next-Router-State-Tree` header. The
status is recorded, not required; the check is that nothing internal is shown.

| Address | Switch ON | Switch OFF |
|---|---|---|
| `/about` | 307, then **500** | 307, then 200 |
| `/summer-revision` | 307, then **500** | not tested (no CMS pages with the switch off) |
| `/no-such-page` | 404 | 404 |
| `/faq` | 404 | not tested (built-in page with the switch off) |

**What the 500 shows:** only the 21 characters "Internal Server Error", in plain text. All 6 no-leak checks passed:
no stack trace, file path, ID, database detail or draft words. The server's own log says "The router state header was
sent but could not be parsed", which is Next.js rejecting the invented header.

**Limitations:**
- Only one invented header value was tried.
- It was tested on `next start` on this laptop, not behind Nginx.
- The browser makes no such request, so this says nothing about normal visitors.

### 10e. Final state

- **`.next`:** holds the normal switch-OFF build. It was built last, without the test address:
  - the `/api` rule → `http://127.0.0.1:8000` (default);
  - no fallback rule;
  - pages static.
- **Settings:** CMS switch OFF, forms OFF. No production setting changed.
- **Content and database:** nothing published. No migration. The development database was not touched.
- **Code:** no application code changed in this verification. Only the test scripts in the scratchpad changed: the
  artificial-header case, and the API check script.
- **Not tested:** the real hosting (Nginx, HTTPS, the real domain) and a real screen reader; both belong to Stage 10.

