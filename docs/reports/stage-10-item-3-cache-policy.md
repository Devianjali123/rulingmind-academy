# Stage 10 Item 3: cache policy

Built and tested on 2026-12-25, as the owner decided (C1–C5). **Accepted by the owner on 2026-12-25.**

- No database change and no migration. Forms stay off, the CMS switch stays off, and nothing was published.
- The CSP is still report-only (`REPORT_ONLY = True` in both files). HSTS, Nginx and the CDN are not configured. The Nginx and CDN rules are documented only (architecture §4.13b).
- The Phase 2D Option B layouts are untouched: no page or style file changed.

## 1. What changed

| File | Change |
|---|---|
| `frontend/src/lib/cache-policy.ts` (new) | `STATIC_PUBLIC_PAGE_CACHE = "public, max-age=0, must-revalidate"`, used in production builds only (`NODE_ENV === "production"`). |
| `frontend/src/proxy.ts` | When the switch is OFF, the 27 public pages get that header (C1). The not-found page is left alone. |
| `backend/apps/core/security_headers.py` | Adds `Cache-Control: no-store` **only when an answer has no `Cache-Control`**. An existing policy is never replaced (C2). |
| `backend/apps/core/tests/test_security_headers.py` | 5 new tests (9 test cases): a missing header becomes no-store; existing policies are kept (parametrized); unknown `/api/` address; slash redirect; views keep their own policy. |
| `backend/apps/cms/importer.py`, `tools/content-export/export.mjs` | `cache-policy.ts` added to the "not website content" skip lists (C5). Both exports were regenerated and are byte-identical to before. |
| `docs/architecture.md` | New §4.13b: the cache table, the Nginx/CDN rules (C3) and rollback. |

The Admin image files keep `no-store, private`; nothing changed there (C4).
Backups of every edited file are in the session scratchpad (`item3/before/`).

## 2. Headers now sent (production build)

| Answer | Before Item 3 | Now |
|---|---|---|
| 27 public pages, switch OFF | `s-maxage=31536000` (a shared cache could keep them a year) | `public, max-age=0, must-revalidate`; ETag kept, repeat gives 304 |
| 27 public pages, switch ON | `private, no-cache, no-store, max-age=0, must-revalidate` | unchanged |
| Not-found page (switch ON; `/custom-pages/*` both modes) | same as ON pages | unchanged |
| Not-found page, switch OFF | Next.js's own | unchanged: checked not `public` and no `s-maxage` |
| 503 page | `no-store` | unchanged |
| Admin pages, preview frame | `no-store, must-revalidate` | unchanged |
| `/_next/static` JS, CSS, fonts | `public, max-age=31536000, immutable` | unchanged |
| Admin API (images and CSV included) | `no-store, private` | unchanged |
| Public data, form/enquiry, health APIs | `no-store` | unchanged |
| Unknown `/api/` address, slash redirect, Django errors | **none** | `no-store` (safety net) |
| Development server (`npm run dev`) | `no-store` on `/` and `/admin/login` | unchanged (compared with the Item 2 recording) |

## 3. Test results

All checks ran on temporary ports (8010, 3010, 934x/935x), one at a time. Ports 3000 and 8000 were not touched.

| Check | Switch ON | Switch OFF |
|---|---|---|
| `npm run check` (types, lint) | pass | — |
| Production builds | pass | pass |
| Header checks, backend running | 268 passed, **3 failed** (see §4) | 270 passed, **1 failed** (see §4) |
| Header checks, backend stopped | 190 passed, **2 failed** (see §4) | 248 passed, **1 failed** (see §4) |
| Revalidation (ETag → 304, same header) on 7 pages | n/a: ON pages are no-store, with no ETag (correct) | 14/14 and 14/14 (two test sites) |
| Unknown image with an ETag → 404 no-store, never 304 | 1/1 and 1/1 | — |
| C3 browser checks, main | 189/0, accessibility 2/0 | 156/0, accessibility 1/0 |
| C3 browser checks, backend stopped (503) | 14/0, accessibility 1/0 | 9/0 |
| C6 extra checks | 254/0, 13 known warnings | 228/0, 13 known warnings |
| All 27 pages (2D driver) | 230/0; axe 27 passed, 3 failed (known) | 304/0; axe 25 passed, 3 failed (known) |
| Edge and Chrome audits | done | done |
| 5-5 (Admin, after the 35-second MFA wait) | — | 60/0, accessibility 7/0 |
| 5-6 (print, A4 landscape PDF) | — | 55/0, accessibility 5/0 |
| CSP/Permissions-Policy report summary | 82 passed, 26 failed: **no new failures**; all are the same test-tool reports as in Item 2 (Item 2: 76/32) | |
| Backend: complete suite | **1,879 passed** (was 1,870; +9 new) | |
| Ruff check and format | clean (241 files) | |

The 3 known axe failures are the faint decorative numbers on `/`, `/admissions` and `/subjects/mathematics`. They are the same as in Item 1 and Item 2, accepted as decorative exemptions (Option A).

Unpublishing and withdrawing take effect at once. This is covered by the C3 and 2D checks (withdrawn photo 404, expired licence, unpublished custom page) and by the backend public-image tests (304 only while visible).

## 4. Failed checks: test expectations, not the website

**`/custom-pages/x`, `/faq` 404 and the not-found page (6 of the 7 failures: `/custom-pages/x` in all four runs, `/faq` and the not-found page with switch ON).**
- My new check expected exactly `no-store`.
- The real answer is `private, no-cache, no-store, max-age=0, must-revalidate`. That still forbids storing, and is not shared, so it is at least as strict.
- These pages are not touched by Item 3.
- I did not change the website. I corrected the architecture table to show the real value.

**"static file found" with switch ON and the backend stopped (1 failure).** Every page is then the 503 page, which links no `/_next/static` file, so the check had nothing to test. The static-file headers passed in the backend-running run.

No security setting was weakened, and no code was changed to make a check pass.

## 5. Final state

- Development database (read-only count): 43 tables, 489 rows, 27 pages, 0 published. Unchanged.
- The normal build is restored (switch OFF, backend `127.0.0.1:8000`). `tsconfig.tsbuildinfo` removed.
- No temporary servers or ports remain.

## 6. Not tested

- A real Nginx or CDN in front of the site. Neither exists yet; the rules are in architecture §4.13b.
- Public image ETag/304 in a production build. The test databases have no published picture on the checked pages; the backend tests cover it.
- Browser back/forward cache behaviour.
- Anything needing the owner's personal sign-in.
