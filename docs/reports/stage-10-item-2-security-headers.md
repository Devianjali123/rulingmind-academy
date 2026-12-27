# Stage 10 Item 2: browser security headers and Content Security Policy (report-only)

Built and tested on 2026-12-25, as the owner decided (D1–D9). **Accepted by the owner on 2026-12-25.**

- **The CSP is report-only.** Browsers report what it would block, and block nothing.
- **Enforcement stays off** until the owner approves it separately.
- **HSTS for the Next.js pages is deferred** to the production server set-up (D5).
- **Caching is unchanged** (Item 3).
- **The databases** were not changed: no migration, no content change and nothing published.

Design and policy texts: `docs/architecture.md` §4.13a.

## 1. Files

| File | Change |
|---|---|
| `frontend/src/lib/security-headers.ts` | **New.** All policy texts and `REPORT_ONLY = true` |
| `frontend/next.config.ts` | `headers()`: the shared headers on every page and file except `/api`; production builds only |
| `frontend/src/proxy.ts` | Report-only CSP on every page answer it makes. Public pages also get `Referrer-Policy` and `X-Frame-Options`. The 503 page gets its own policy. The Admin Console's existing headers are unchanged |
| `backend/apps/core/security_headers.py` | **New.** Django middleware: report-only API CSP, `Permissions-Policy`, CORP |
| `backend/config/settings/base.py` | One line: the middleware, straight after `SecurityMiddleware` |
| `backend/apps/core/tests/test_security_headers.py` | **New.** 11 tests (one added with the corrections in §9) |
| `backend/apps/cms/importer.py`, `tools/content-export/export.mjs` | Fix B (owner-approved): `frontend/src/lib/security-headers.ts` added to the not-website-content lists, as `proxy.ts` already is |
| `frontend/src/components/admin/reports/print-page.css` | **New** (§9). The print view's A4 landscape page rule, as a named page |
| `frontend/src/components/admin/reports/ExportTools.tsx` | §9: the inline `<style>` element is removed; the wrapper gets `report-print-page`; imports `print-page.css` |
| `docs/architecture.md` | New §4.13a (updated for §9) |
| `docs/reports/stage-10-item-2-security-headers.md` | This report |

- The content exports were not regenerated. `proxy.ts` and `next.config.ts` are not counted as website text, and `app/layout.tsx` was not touched.
- **Correction:** the content export first counted the new `frontend/src/lib/security-headers.ts` as a website source file. With Fix B it no longer does; see §6.
- The original files were backed up before editing, in the session scratchpad (`item2/before/`).

## 2. Headers as sent (production build)

### Content Security Policy

All CSP headers are sent as `Content-Security-Policy-Report-Only`. No answer has an enforced `Content-Security-Policy`, except the Media Library and public image answers, which already had one.

`frame-ancestors` is in each approved policy but is not sent, because browsers ignore it in a report-only policy. Framing is still refused today by `X-Frame-Options`.

**Public pages** (all 27, switch ON and OFF, and the not-found pages):

```
default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self'; style-src-elem 'self'; style-src-attr 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'none'; media-src 'none'; worker-src 'none'; manifest-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
```

**Admin Console:** the same policy with two changes, `img-src 'self' data: blob:` and `frame-src 'self'`. The preview frame gets the same text.

**503 "not available" page** (switch ON):

```
default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'
```

`img-src 'self'` was added in §9.

**Django answers without a CSP of their own:**

```
default-src 'none'; base-uri 'none'; form-action 'none'
```

### Other headers

**Next.js pages and files** (not `/api`):
- `X-Content-Type-Options: nosniff`
- `Permissions-Policy` (the list in §4.13a; `browsing-topics` removed in §9)
- `Cross-Origin-Opener-Policy: same-origin`
- `Cross-Origin-Resource-Policy: same-origin`
- `X-Permitted-Cross-Domain-Policies: none`

**Public pages also get:**
- `Referrer-Policy: same-origin`
- `X-Frame-Options: DENY`

**Django answers also get:**
- `Permissions-Policy`
- `Cross-Origin-Resource-Policy: same-origin`

**Unchanged:**
- **Admin Console:** `X-Frame-Options` (`DENY`, or `SAMEORIGIN` for the preview frame), `Referrer-Policy`, `X-Robots-Tag` and `Cache-Control`.
- **Django:** its existing headers.
- **Caching:** switch OFF pages still send `s-maxage=31536000`; switch ON pages send `private, no-cache, no-store, max-age=0, must-revalidate`.

**Development server** (`next dev`): none of the new headers (D7, checked).

## 3. How it was tested

**Set-up**
- Production builds, with the switch ON and then OFF.
- The protected test databases only, through temporary test backends.
- Temporary ports 3010/8010/934x/935x. Ports 3000 and 8000 were not touched.

**How CSP reports were found**
- Every test browser was watched through its debugging port: DevTools issues and console messages, for CSP and Permissions-Policy.
- A deliberate-violation probe, in Edge and Chrome, in both modes, proved that reports are seen. It injected a `<style>` element, outside, `data:` and `blob:` images, an outside fetch and a frame.
- **Public page:** all six were reported.
- **Admin page:** the `<style>` element, the outside image and the outside fetch were reported. `data:`, `blob:` and the same-site frame were not, as intended.
- **Allowed in both:** inline scripts and style attributes were not reported, and the motion script ran.
- The probe's watcher labelled the first (public) page `about:blank`. That was a fault in the test tool, not in the policy; the address list confirms it was the public page.

## 4. Results

| Test | Switch ON | Switch OFF |
|---|---|---|
| Exact headers, test backend running | 199 passed, 0 failed | 199 passed, 0 failed |
| Exact headers, test backend stopped | 129 passed, 0 failed | 186 passed, 0 failed |
| C3 status checks, main | 189/0, accessibility 2/0 | 156/0, accessibility 1/0 |
| C3 checks, test backend stopped | 14/0, accessibility 1/0 | 9/0 |
| C6 extra checks (includes caching) | 254/0, 13 warnings | 228/0, 13 warnings |
| 27-page checks | 230/0, accessibility 27/3 | 304/0, accessibility 25/3 |
| Edge and Chrome audits, 27 pages | only the Option A decorative numbers | the same |

**Admin Console, against the switch-OFF production build**
- **5-5:**
  - First run: 9 passed, 8 failed. The editor's sign-in code was rejected ("That code is not correct"), and every later step depended on that sign-in.
  - The report-only policy blocks nothing, and the watcher saw 0 CSP reports.
  - Rerun on its own: **60 passed, 0 failed; accessibility 7/0; 0 CSP reports.**
  - So this was a code-timing flake, not a regression.
- **5-6:** 52 passed, 0 failed; accessibility 5/0.

**Warnings and failures explained**
- **The 13 C6 warnings** are the same ones the C6 testing recorded, about the class pages being linked unequally.
- **The accessibility failures** are the faint decorative numbers, accepted under Option A.

**Code checks**
- `npm run check` passed.
- Full backend suite: 1,868 passed, 2 failed. The two failures were the content-export fingerprint; Fix B resolved them (§6).
- `ruff`: passed.

## 4a. State at the end

- **Report-only:** `REPORT_ONLY` is `true` in both `security-headers.ts` and `security_headers.py`; there is no enforced CSP.
- **Normal build** in `.next`: switch OFF, backend address `127.0.0.1:8000`.
- **Servers:** none running on 3000, 8000, 3010, 8010, 934x or 935x.
- **Development database:** read only; 43 tables, 489 rows, 27 pages, 0 published.
- **Not done:** no migration, nothing published, no deployment, no push.

## 5. Compatibility findings (all three resolved in §9)

1. **`browsing-topics` in `Permissions-Policy` is unrecognized** by Edge and Chrome 159. Every page logs "Unrecognized feature: 'browsing-topics'."
   - The feature no longer exists in these browsers, so the entry protects nothing.
   - **Resolved (§9):** removed from both lists.
2. **The Admin print page** (`/admin/print/<report>`, `ExportTools.tsx:147`) uses a `<style>` element for `@page { size: A4 landscape; margin: 12mm; }`.
   - When enforced, `style-src-elem 'self'` would block it, and printed reports would lose the A4 landscape layout.
   - **Resolved (§9):** moved to a stylesheet; the policy is unchanged.
3. **The 503 page:** the browser's automatic `/favicon.ico` request is reported under `default-src 'none'`.
   - It is harmless; at most there is no tab icon on that page.
   - **Resolved (§9):** `img-src 'self'` added to the 503 policy.
4. **Test-tool reports, not the website:**
   - the audit's text-spacing test injects a `<style>` element on `/`;
   - the test scripts inject axe as an inline script, which is reported only on the 503 page, because that page allows no scripts.

## 6. Backend tests

- 10 new tests in `apps/core/tests/test_security_headers.py` (11 after §9); `apps/core` 44 passed (45 after §9).
- `ruff check .` and `ruff format --check .`: passed (241 files).

### Full suite (1,870 tests, protected test database)

- **How it ran:**
  - The first run stopped when the session ended. At that point 1,623 tests had run and all had passed.
  - The remaining 247 tests were then run on their own, in the same order, starting with the test that may have been interrupted (`apps/media_library/tests/test_library.py::test_permanent_deletion_removes_the_files`).
  - Each test was run once, in two parts.
- **Result: 1,868 passed, 2 failed.**
- **Failures:**
  - `apps/cms/tests/test_import.py::test_export_matches_the_current_website_files`
  - `apps/cms/tests/test_import.py::test_out_of_date_export_is_noticed`
- **Cause (both):** `importer.changed_sources()` names one changed file, `frontend/src/lib/security-headers.ts`.
  - The content export (`backend/apps/cms/import_data/website-content.json`) fingerprints every `frontend/src` file, except those listed as not website content, such as `proxy.ts`.
  - The new policy file is not in that list and not in the export.
  - No website text changed.
- **Not fixed:** as instructed, no code or data file was changed to make the tests pass. Two possible fixes, needing owner approval:
  - **A.** Regenerate `website-content.json`. This adds the new file's fingerprint and is the routine step after a source change. Every later edit to the policy file, including the future enforcement switch, would need another regeneration.
  - **B. (recommended)** Add `frontend/src/lib/security-headers.ts` to the not-website-content lists, `NOT_WEBSITE_CONTENT` in `backend/apps/cms/importer.py` and in `tools/content-export/export.mjs`.
    - It holds no website text, like `proxy.ts`.
    - Then rerun `test_import.py`, `test_site_import.py` and `test_site_areas.py`.

### Fix B applied (owner-approved, 2026-12-25)

- **What changed:** `"frontend/src/lib/security-headers.ts"` was added to `NOT_WEBSITE_CONTENT` in `backend/apps/cms/importer.py` (with a comment) and in `tools/content-export/export.mjs`. Both files were backed up first.
- **Exports:** both were regenerated as a check, with `node tools/content-export/export.mjs` and `node tools/content-export/site-areas.mjs`.
  - `website-content.json` and `site-areas.json` are **byte for byte identical** to before.
  - No website content or generated export changed, and the new file is not in either export.
- **Tests:**
  - `test_import.py`, `test_site_import.py` and `test_site_areas.py`: **127 passed, 0 failed.**
  - Both earlier failures now pass: `test_export_matches_the_current_website_files` and `test_out_of_date_export_is_noticed` (2 passed).
  - `ruff check` and `ruff format --check` on `apps/cms`: passed.
- **Full suite total:** the 1,868 tests that passed before, plus the 2 that now pass, make 1,870 of 1,870 passed.
  - The full suite was not run again in one piece after Fix B.
  - Fix B changes only which files the export fingerprint skips, and the three test files that use it were rerun.

## 7. Not tested

- **HSTS and an outside header scanner:** these need HTTPS on a staging server. HSTS is deferred.
- **The owner's own sign-in with MFA:** this needs the owner. On staging, sign in and confirm the browser console shows no CSP or Permissions-Policy messages.
- **The real MFA set-up screen with the QR code:** no existing test script covers it outside port 3000. What the QR code depends on was proven instead: `data:` images are not reported in the Admin Console.
- **A real map embed:** none is approved.

## 8. Rollback

1. Restore `next.config.ts`, `proxy.ts`, `base.py`, `importer.py`, `export.mjs` and `ExportTools.tsx` from the backups.
2. Delete the new files (`security-headers.ts`, `security_headers.py`, `print-page.css`) and the new test.
   - Restoring `ExportTools.tsx` alone brings back its inline `<style>` element.
3. Rebuild. This is a build and restart, which needs the owner's permission.

There is no database part.

## 9. Compatibility corrections (owner-approved, 2026-12-25)

Every file was backed up before editing, in the session scratchpad (`item2/before-fix3/`). The CSP is still report-only; nothing about HSTS or the production server set-up changed.

### What changed

1. **`browsing-topics` removed from both `Permissions-Policy` lists**
   - Where: `frontend/src/lib/security-headers.ts` and `backend/apps/core/security_headers.py`.
   - The existing backend test still proves both lists are identical.
   - A new test, `test_permissions_policy_has_no_unrecognised_feature`, guards against it coming back.
2. **Print page rule moved to a stylesheet**
   - The A4 landscape, 12 mm rule moved from the inline `<style>` element in `ExportTools.tsx` to the new `frontend/src/components/admin/reports/print-page.css`.
   - It is written as a named page: `@page report-print { size: A4 landscape; margin: 12mm; }` on the print wrapper, `.report-print-page { page: report-print; }`.
   - **Why a named page:** the old `<style>` element applied only while the print view was open. A stylesheet stays loaded after in-app navigation, so an unnamed `@page` would have turned later printouts landscape too.
   - The file is under `components/admin/`, which the content export skips, so the exports did not change.
3. **`img-src 'self'` added to the 503 page policy**
   - Where: `frontend/src/lib/security-headers.ts`.
   - This allows the browser's own same-origin `/favicon.ico` request.

### Results

These are fresh production builds of the corrected code, switch ON then OFF, using the protected test databases and temporary ports only.

| Test | Switch ON | Switch OFF |
|---|---|---|
| `npm run check` | passed | |
| Exact headers, test backend running (new expected values) | 199/0 | 199/0 |
| Exact headers, test backend stopped (503 policy with `img-src 'self'`) | 129/0 | 186/0 |
| Deliberate-violation probe, Edge and Chrome | same 12 expected reports each; nothing allowed was reported | the same |
| C3 main / backend stopped | 189/0 (accessibility 2/0) / 14/0 (1/0) | 156/0 (1/0) / 9/0 |
| C6 extra checks | 254/0, 13 warnings | 228/0, 13 warnings |
| 27-page checks | 230/0, accessibility 27/3 | 304/0, accessibility 25/3 |
| Edge and Chrome audits, 27 pages | only the Option A decorative numbers | the same |
| **Permissions-Policy reports**, every watched browser run | **0** (before: on every page) | **0** |
| Development server (`next dev`) | none of the new headers | |
| Backend: `apps/core` + the three content-export test files | 172 passed, 0 failed | |

**Admin Console** (switch-OFF production build):
- **5-6, with three added print checks: 55 passed, 0 failed; accessibility 5/0; 0 CSP and 0 Permissions-Policy reports.** The print checks:
  - the print wrapper uses the named page;
  - the `@page report-print` rule (`size: a4 landscape; margin: 12mm`) comes from the stylesheet;
  - no `<style>` element contains `@page`;
  - the page saved as a PDF is **A4 landscape (842 × 595 pt)**;
  - after going back to the report inside the app, a printout is **portrait**, so the rule does not leak.
- **5-5: 60 passed, 0 failed; accessibility 7/0; 0 CSP and 0 Permissions-Policy reports.**

**Test-tool faults found and fixed (in the test scripts only)**
- In the first full run, 5-6 had 2 failures, both caused by my new print-check code:
  - the browser writes `a4` in lower case;
  - Next.js 16 keeps the previous page's markup hidden in the page after in-app navigation, so a "print wrapper gone" wait could never succeed.
- The corrected checks passed. The real outcomes (PDF size, no leak) passed in both runs.

**5-5 sign-in failures explained**
- In three earlier runs, 5-5 stopped at the editor's sign-in with "That code is not correct".
- **Cause:** the 5-5 test server signs the editor in with an MFA code while preparing its data. django-otp correctly refuses the same code a second time. When the browser signed in within the same 30-second code window, here 18 seconds after the server was ready, the code was refused.
- **Fix:** the final run waited 35 seconds first, in the test run only, and passed.
- This is test timing, not a website or security-header fault. The application was not changed for it.

### The three findings

1. **`browsing-topics`:** resolved. 0 "Unrecognized feature" messages in any browser run.
2. **Print page:** resolved. 0 CSP reports on `/admin/print/testimonials-consent`; the A4 landscape print layout is kept and verified by PDF.
3. **503 favicon:** resolved. No `img-src` report on the 503 page.

### CSP reports still seen, all from the test tools

- the inline axe script the test scripts inject on the 503 page, which allows no scripts;
- the audit's text-spacing `<style>` on `/`;
- the deliberate-violation probe.

**No report comes from the website itself.**

### State at the end

- **CSP:** report-only. `REPORT_ONLY` is `true` in both files; no enforced CSP.
- **HSTS:** unchanged and deferred.
- **Normal build:** restored (switch OFF, `127.0.0.1:8000`).
- **Servers:** no temporary servers running.
- **Development database:** not opened since its last read-only check (43 tables, 489 rows, 27 pages, 0 published).
- **Not done:** no migration, forms or CMS switch, publishing, deployment or push.
