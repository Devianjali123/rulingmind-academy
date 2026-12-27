# Stage 10 Item 5 — performance: closing report

Created 2026-12-27 with the owner's approval. Stage 10 Item 5 work (2026-12-25 to 2026-12-27) on the development laptop only. This report brings together the 12 step reports written during the item, reproduced in full in Parts 1–12 below.

## Final status (recorded 2026-12-27)

| Decision | Final status |
|---|---|
| PF1–PF8 | **Completed as approved, including Fix A.** |
| PF3 | **Tested and rolled back**: no lasting performance benefit. PF3 was removed and the build verified identical to the pre-PF3 baseline (Part 5). |
| PF7 | **Measured; no optimisation recommended.** The step 0 backend measurement found the public data fast (Part 1). |
| PF9 | **Deferred, not implemented** (stylesheet split). |
| PF10 | **Pending the owner's real-phone testing.** Not done in this item. |

## Recorded limits of this closing

- **No final re-measurement or closing round.** The approved plan ended with step 7, re-measuring everything from step 0 and comparing. It also listed combined closing checks:
  - `npm run check`;
  - ON/OFF production builds;
  - the 27-page driver, C3, C6, 5-5 and 5-6;
  - header checks;
  - the full backend suite and Ruff;
  - restoring the normal build;
  - a read-only database count.

  **These were not performed as an Item 5 closing round.** Each PF step had its own measurements and checks (Parts 1–12).
- **Later results are not a substitute.** During the Stage 10 Item 6 DRF upgrade (2026-12-27) the full backend suite passed (1,959 passed, 0 failed), and so did that item's browser regressions on the development server (see `docs/reports/stage-10-item-6-dependency-scan.md`). Those runs cover the current code, but they are **not** a substitute for the planned Item 5 closing round.
- **PF8 query-performance findings remain open** (Part 9). For example: the staff users list (3 queries per staff account), the academics offerings and class-use lists, the testimonial photo checks, and the square-photo check. The query-budget tests protect only current behaviour and do not approve these patterns. **Any optimisation needs the owner's separate approval.**

## Acceptance record

| Step | Outcome |
|---|---|
| Step 0 baseline | delivered 2026-12-25 |
| Layout-shift diagnosis | delivered 2026-12-25 |
| Fix A | accepted 2026-12-26 |
| PF6 | accepted 2026-12-26 |
| PF2 | accepted 2026-12-26 |
| PF3 | measured, then undone with approval 2026-12-26 |
| PF4 option 2 | accepted 2026-12-26 |
| PF5 Part A + C | accepted 2026-12-26 |
| PF8 Steps A, B, C, export | Step A accepted; Step B accepted through the approval of Step C; content export regenerated and replaced 2026-12-26 |
| PF8 final result | **1,943 passed** (full backend suite after the export replacement), accepted by the owner 2026-12-27 |

## Notes on this report

- Parts 1–12 are the step reports exactly as written at the time, except that each heading is one level deeper so they fit as parts of this document. Times, figures and statuses inside them are as of when each was written; the final status above takes precedence.
- **Paths:** the files, logs, measurements and backups named in the parts are in the session scratchpad (`C:\Users\LENOVO\AppData\Local\Temp\claude\s\610368156599\scratchpad\item5\`). That is a temporary folder.
- **Backups:** the database backup kept for this item is `rulingmind-academy-db-backups\pre-stage10-item5-2026-12-25\` (SHA-256 `22bb2961…1eb3`). The old content export is in `rulingmind-academy-file-backups\pre-pf8-content-export-2026-12-26\`.
- **Safety:** no migration or database change was made in this item. Forms and the CMS switch stayed off, and the security policy stayed report-only. Nothing was published, deployed or pushed.

## Contents

1. Step 0 baseline (PF1 measurements; PF7 backend measurement) — `step0-baseline-report.md`
2. Switch-ON layout-shift diagnosis — `layout-shift-diagnosis.md`
3. Fix A (switch-ON loading space) — `fixA-report.md`
4. PF2 (reveal watcher starts earlier) — `pf2-report.md`
5. PF3 (conditional CMS/form code loading; later undone) — `pf3-report.md`
6. PF4 option 2 (no headline fade in lite mode) — `pf4-report.md`
7. PF5 (Part A + Part C) — `pf5-report.md`
8. PF6 (image dimensions + banner priority) — `pf6-report.md`
9. PF8 Step A (query measurement) — `pf8-stepA-report.md`
10. PF8 Step B (query-budget tests) — `pf8-stepB-report.md`
11. PF8 Step C (full suite and Ruff) — `pf8-stepC-report.md`
12. PF8 content export diagnosis — `pf8-export-diagnosis.md`

---

# Part 1: Step 0 baseline (PF1 measurements; PF7 backend measurement)

Source: `step0-baseline-report.md` (SHA-256 65d0fbff8f70c97a…)

## Stage 10 Item 5 — Step 0 baseline (measurements only, no project code changed)

Date: 2026-12-25. Laptop measurements only: not a real phone and not Linux staging.

### How it was measured
- Backend: Django test client, in-process, no server. Protected TEST database only (`test_rulingmind_academy_dev`), removed afterwards. 15 timed repeats per request (plus 1 warm-up).
- Browser: production builds (switch OFF, then switch ON) on temporary port 3010. Test backend on 8010 (testserver2d, protected TEST database, synthetic data, removed afterwards). Headless Edge on 9346/9347.
  - Every load cold (cache and cookies cleared).
  - Phone profile: 390×844, CPU slowed 4×, 150 ms latency, 1.6 Mbit/s down.
  - Desktop profile: 1366×900, no slowing.
- LCP = when the largest piece of content is painted. CLS = how much the layout jumps (good ≤ 0.1, poor > 0.25). "Reveal" = when the first hidden section is switched on to fade in.
- A first browser run gave no data, because Git Bash rewrote the page addresses (a bug in my measurement script, not the project). It was fixed with `MSYS_NO_PATHCONV=1` and rerun in full. The empty results are kept in `run-bad/`.

### 1. Backend (PF7: measure only)

| Request | Median | Queries |
|---|---|---|
| site settings | 5–15 ms | 2 |
| page (28 pages, normal data) | 9 ms typical, 31 ms max (banner page) | 6–8 |
| page (55 published pages, scaled data) | 8.5 ms typical, 9.6 ms max | 6–8 |
| live check | 4 ms | 2 |
| image 200 / 304 | 8 ms / 8 ms | 2 |
| worst-case image check (picture named by 27 hidden-only pages, 82 published) | 13.7 ms (p90 27 ms, one outlier 695 ms) | 3 |

Conclusion: the backend is not the bottleneck. **I recommend no backend optimisation and no migration.** The PF8 query-budget tests would lock in these query counts.

### 2. Bytes per page (from the build)
- Scripts: the same 10 files on every page. 670 KB raw / 203 KB gzip-9 (169 KB as actually transferred).
- CSS: 125 KB raw / 21 KB gzip. Fonts: 64 KB. HTML: 11–22 KB transferred with the switch OFF, 19–34 KB with it ON.
- Home HTML: 181 KB raw / 20.9 KB gz OFF; 190 KB / 24.9 KB gz ON.

### 3. Switch OFF (today's real setup)

Phone (all 27 pages ×1; 4 key pages ×3, median):
- LCP: typical 3.0–3.4 s. Home 3.9 s (runs 4.9 / 3.6 / 3.9), contact 3.7 s, class-6 3.2 s, enquiry/student 3.1 s. Board pages and FAQ 1.5–1.9 s.
- First paint (FCP): about 1.3–1.7 s (home 2.0 s).
- Reveal switch-on: about 2.3–3.8 s. On most pages the LCP element is a paragraph inside a revealed section, so **LCP lands about 0.5 s after reveal**. The gap between first paint and LCP (about 1.5 s) is mostly waiting for scripts to start, then the fade (PF2 and PF3).
- Long script tasks: 280–550 ms on content pages; 830–1,200 ms on the form and contact pages.
- CLS: 0.000 on content pages; 0.011–0.032 on form pages (good).

Desktop: LCP 0.26–1.46 s; CLS ≤ 0.009. Good.

(The earlier read-only audit's 9.2 s home figure used a heavier throttle profile, so it is not directly comparable. The numbers above are the new baseline.)

### 4. Switch ON (CMS, test data only)
- Phone LCP: similar to OFF (3.1–3.7 s on content pages). Home 3.3 s in the ×3 runs, but 6.1 s on its first cold load.
- Long script tasks are higher than OFF: 650–2,200 ms.
- Banner page `/synthetic-custom`: LCP is the banner image, 1.5 s. **CLS 0.096–0.101 on every load**, which is consistent with the missing image width/height (PF6).
- **New finding, cause not yet known:** large layout jumps on some ON loads.
  - Phone home 0.912 (first load only).
  - Desktop 0.536–0.537 on `/`, `/contact`, `/faq`, `/programmes` (single runs).
  - The phone ×3 runs of `/` showed 0.000.
  - It happens intermittently, only with the switch ON, and is above the "poor" line. It needs a read-only diagnosis (which element moves) before Step 3 changes anything.

### 5. Safety checks
- Ports 3010, 8010 and 9340–9359 were free at the start, and all my processes were stopped at the end. Ports 3000 and 8000 were never started, stopped or contacted (not in use at the end).
- Test database removed after each run (logged "test database removed"). Scratch media folder removed.
- Normal switch-OFF build restored: the routes-manifest points to 127.0.0.1:8000. `tsconfig.tsbuildinfo` removed.
- Dev database, read-only count: 43 tables, 489 rows, 27 pages, 0 published (unchanged).
- Backup unchanged: SHA-256 22bb2961bc2009db0f8ed65d40579e7f51ef2c31a5881df8b62f3a1905d71eb3.
- No project files, `.env`, secrets or content changed. No publishing, deployment, push or forms activation.

### Files
Raw results are in `item5/run/` (vitals-*.json, sizes-*.txt, logs) and `item5/backend5.json`.

---

# Part 2: Switch-ON layout-shift diagnosis

Source: `layout-shift-diagnosis.md` (SHA-256 44a0d337b571f033…)

## Stage 10 Item 5: switch-ON layout-shift diagnosis (read-only)

Date: 2026-12-25. Switch-ON production build on temporary port 3010. Test backend on 8010 (protected TEST database, synthetic data, removed afterwards). Headless Edge on 9348/9349. No project source, tests, configuration or database changed. No migrations.

### Evidence
41 cold loads in total:
- Desktop: `/`, `/contact`, `/faq`, `/programmes`, `/about`, `/class-6`, ×5 each.
- Desktop again straight after a fresh server start: the first four pages ×1.
- Phone (slowed): `/` ×6, plus ×1 after a fresh server start.

For each layout shift, the browser's own report says which elements moved, from where and to where.

**Desktop: reproduced.**
- 19 of 30 loads, plus 2 of the 4 fresh-server loads, scored **exactly 0.5364**. All other loads scored 0 (one scored 0.0003).
- It happened on all six pages, including `/about` and `/class-6`, which scored 0 in Step 0 only by chance.
- Every time, the shift happened at about 0.5–1.4 s and had the same three sources:
  1. **The footer** (`footer … bg-navy-950`): first painted at y = 74 px, directly under the 74 px header, with height 458 px. It was then pushed below the screen. This is almost all of the 0.5364.
  2. **The header menu** (`nav.hidden.lg:block`): moved 8 px left.
  3. **The header's right-hand button group**: moved 15 px left.
- The page-change record of a bad load shows the order:
  1. header + empty main + footer are shown;
  2. then, a few milliseconds later, the page content arrives as a separate streamed piece (`div#S:2` swapped in by `$RC("B:…")`);
  3. the footer gets pushed down.
- In good loads, the content arrived before the browser's first paint, so nothing moved.
- No console errors or warnings in any load. It is not a React hydration error.

**Phone home 0.912: not reproduced** (0 in all 7 loads, including the fresh-server one). Step 0 saw it once, on the very first switch-ON phone load. The Step 0 script did not record which elements moved, so the cause of that one result is **not proven**. It is most likely the same footer effect: on a phone the footer is taller than the screen, so pushing it away would give a bigger score.

### Likely causes
1. **Main cause: page content streams in after the header and footer.**
   - With the switch ON, the layout wraps the shell in `<Suspense fallback={null}>` (`app/(site)/layout.tsx`).
   - Each page wraps its CMS content in a second `<Suspense fallback={null}>` (`components/cms/CmsRoute.tsx`, `CmsOr`).
   - The two boundaries can finish separately. When the shell arrives first and the browser paints, the page area is empty (the fallback is "nothing"), so the footer sits right under the header. Then the content arrives and pushes it away.
   - It only happens sometimes because it depends on whether the browser paints between the two pieces. That's a matter of milliseconds.
   - With the switch OFF there is no inner boundary, which is why OFF scored 0.
2. **Small extra cause: a scrollbar appears.** The header items move left by half and the full width of a scrollbar (8 / 15 px) when the long content arrives. This is part of the same event and adds very little.

### Recommended fixes (not implemented; your approval needed)
- **Fix A (recommended, smallest):** make the empty waiting state hold space. Either:
  - give the CMS page boundary a fallback at least one screen tall, or
  - give `<main>` in the switch-ON shell a minimum height of one screen.

  The footer can then never appear on screen before the content. This touches the switch-ON code only, not the OFF site or the Option B layouts. Check it by re-running this diagnosis (expect 0 over 30+ loads) plus the frontend checks.
- **Fix B (larger):** load the page content in the same boundary as the header and footer, so they always arrive together. This removes the cause rather than hiding it, but it changes how the switch-ON pages stream and needs more testing. I suggest it only if Fix A turns out not to be enough.
- **Fix C (optional, tiny):** reserve the scrollbar space (`scrollbar-gutter: stable` on the page) so the header can't nudge sideways. It affects every page, including switch OFF, so it should be a separate approval.
- **Phone result:** after Fix A, repeat the phone run more times with the element recorder to confirm the 0.912 doesn't come back. Your real-phone test (PF10) is the final check.
- The banner page's small 0.096 shift was not part of this diagnosis. PF6 (picture sizes) is expected to address it.

### Safety checks
- Ports 3010/8010/9348/9349 were free at the start and all my processes were stopped at the end. Ports 3000/8000 were not touched (not in use).
- The test database was removed ("test database removed" logged).
- The normal switch-OFF build was restored (routes-manifest → 127.0.0.1:8000), and `tsconfig.tsbuildinfo` removed.

Raw data: `item5/diag/shifts-*.json` and logs.

---

# Part 3: Fix A (switch-ON loading space)

Source: `fixA-report.md` (SHA-256 e2319e24d72e6ffe…)

## Stage 10 Item 5: Fix A (switch-ON loading space) report

Date: 2026-12-26. Fix B and Fix C not implemented. No database change, no migrations.

### Change (2 files; backups in `item5/before-fixA/`; diff in `item5/fixA.diff`)
- `frontend/src/components/cms/CmsRoute.tsx`:
  - new `CmsPageLoading`, an empty `<div aria-hidden="true" className="min-h-dvh" />`;
  - `CmsOr` uses it as the loading fallback, instead of `null`.
- `frontend/src/app/(site)/custom-pages/[...path]/page.tsx`: the same fallback for custom pages.
- The placeholder is shown only while switch-ON page content is still loading, and the loaded page replaces it. With the switch OFF, `CmsOr` returns the route's own page as before, so the OFF site and the accepted Option B layouts are unchanged.
- Checks: `npm run check` (typecheck + lint) passed. `tsconfig.tsbuildinfo` removed.

### Before and after (CLS; good ≤ 0.1, poor > 0.25)

| Run | Before Fix A | After Fix A |
|---|---|---|
| Desktop, switch ON: `/`, `/contact`, `/faq`, `/programmes`, `/about`, `/class-6` | 19 of 30 loads at 0.5364 | 36 of 36 loads ≤ 0.0003 |
| Desktop, fresh server, 4 pages | 2 of 4 at 0.5364 | 4 of 4 at 0 |
| Phone home, switch ON | 0.912 once in Step 0; 0 in 7 diagnosis loads | 0 in 9 loads (incl. fresh server) |
| Phone `/about`, `/contact` | 0 (Step 0) | 0 in 6 loads |
| Switch OFF control (desktop 18 loads, phone 6) | 0–0.032 (Step 0) | ≤ 0.0003 |

No console errors and no failed requests in any load.

### Remaining issues
1. **Banner page `/synthetic-custom`, desktop: CLS 0.101–0.104 on all 6 loads**, the same as Step 0 (0.096–0.101).
   - Cause: the banner picture box starts 27 px tall and grows to 296 px when the picture loads, which pushes the heading and the next section down.
   - This is the missing picture width/height plus lazy loading, already planned as **PF6** (not part of Fix A).
   - On the phone it measured 0 in 3 loads this time (Step 0: 0.096).
2. Edge's info note "Images loaded lazily and replaced with placeholders" on the banner page: information only, related to the same PF6 issue.
3. Laptop measurements only. **The real-phone test (PF10) is still pending.**

### Safety checks
- Temporary ports 3010/8010/9348/9349 only; all my processes were stopped. Ports 3000/8000 untouched (not in use).
- The test database was removed afterwards.
- The normal switch-OFF build was restored (routes-manifest → 127.0.0.1:8000).
- Dev DB read-only count: 43 tables / 489 rows / 27 pages / 0 published. Backup SHA-256 unchanged (22bb2961…1eb3).
- No publishing, deployment, push or forms activation.

---

# Part 4: PF2 (reveal watcher starts earlier)

Source: `pf2-report.md` (SHA-256 cc2a41f2e8b5ba40…)

## Stage 10 Item 5: PF2 (reveal watcher starts earlier) report

Date: 2026-12-26. PF3, PF4, PF5 and PF8 not started. No database change, no migrations.

### Change: 2 files (backups in `item5/before-pf2/`, diff in `item5/pf2.diff`)
- `frontend/src/lib/motion-mode.ts`:
  - The head script's original part is byte-for-byte unchanged (checked).
  - A second small part (493 characters) starts the scroll-reveal watcher straight away, and at `DOMContentLoaded` (when the page HTML has been read; it doesn't wait for the async page scripts) watches every reveal section.
  - It uses the same rules as before: the options come from `reveal-observer.ts` (rootMargin −10% at the bottom, threshold 0.12).
- `frontend/src/lib/reveal-observer.ts`:
  - The options are shared as constants.
  - React reuses the head script's watcher, and skips sections already revealed.
  - Fallbacks unchanged: no IntersectionObserver → show at once. If the head part fails, React still starts the watcher as before, and the CSS 2.5 s fail-safe remains.
- `Reveal.tsx`, all CSS, the fade and stagger, page layouts and content: unchanged. The CSP is unchanged (report-only; inline scripts were already allowed).
- `npm run check` (typecheck + lint) passed.

### Method
- Original and PF2 versions, each built and measured in the same session, switch OFF and switch ON.
- Test backend: protected TEST database with synthetic data, removed afterwards.
- The file swap was verified by comparison after each step, and the PF2 files are confirmed in place at the end.
- Laptop simulation only: phone = 390×844, CPU slowed 4×, 1.6 Mbit/s, 150 ms latency.

### Before → after (medians; LCP = main content shown)

| Run | Loads each | LCP | First reveal | FCP | CLS max |
|---|---|---|---|---|---|
| Switch OFF, phone, all 27 pages | 27 | **3.16 → 2.34 s** | 2.67 → 1.72 s | 1.56 → 1.54 s | 0.032 → 0.032 |
| Switch OFF, phone, 4 key pages ×3 | 12 | **3.45 → 2.93 s** | 2.88 → 1.93 s | 1.72 → 1.76 s | 0.030 → 0.030 |
| Switch OFF, desktop, all 27 | 27 | 0.96 → 0.81 s | 0.41 → 0.24 s | 0.34 → 0.32 s | 0.009 → 0.009 |
| Switch ON, phone, 10 pages | 10 | **3.30 → 2.27 s** | 2.73 → 1.37 s | 1.55 → 1.46 s | 0 → 0 |
| Switch ON, phone, 4 key pages ×3 | 12 | **3.23 → 2.25 s** | 2.76 → 1.53 s | 1.56 → 1.54 s | 0 → 0 |
| Switch ON, desktop, 10 pages | 10 | 1.04 → 1.05 s | 0.49 → 0.50 s | 0.37 → 0.34 s | 0.008 → 0.008 |

- Phone examples, switch OFF: `/about` 3.7 → 2.3 s, `/class-7` 3.5 → 2.3 s, `/programmes` 3.1 → 2.2 s, home 3.7 → 3.2 s (×3 median 3.7 → 3.0 s).
- Pages that don't wait on a reveal (board pages, form pages, banner test pages) are unchanged, within ±0.3 s.
- **One single-run outlier:** `/callback-request` (phone, OFF) 3.0 → 3.9 s. The similar form pages were unchanged (`/enquiry/student` ×3: 3.0 → 2.9 s), and this page was measured only once, so this is most likely run-to-run variation, but it's not proven.
- Switch-ON desktop: no gain. On a fast desktop the page scripts start at about the same moment the page has been read, so there is nothing to save there.
- Long script tasks: unchanged (no extra work).

### Reveal behaviour (same before and after, on every page)

| Run | In view at load, revealed | Below the fold at load, revealed | After a full scroll |
|---|---|---|---|
| OFF desktop, 27 pages | 111/112 → 111/112 | 0/130 → 0/130 | 249/249 → 249/249, none still faded |
| OFF phone, 6 pages | 8/9 → 8/9 | 0/58 → 0/58 | 70/70 → 70/70 |
| ON desktop, 10 pages | 35/36 → 35/36 | 0/60 → 0/60 | 99/99 → 99/99 |
| ON phone, 6 pages | 8/9 → 8/9 | 0/57 → 0/57 | 69/69 → 69/69 |

- The one "in view but not yet revealed" section is right at the bottom edge, inside the 10% margin. It's the same in both versions, which is the intended rule.
- No console errors or warnings, including no React hydration warnings, in any load.

### Not tested
- All runs were in "lite" motion mode: this laptop has 4 or fewer processor cores, and the head script then chooses lite mode on desktop too. "Full" and "reduced motion" modes weren't exercised. The watcher logic is the same in every mode, and only the unchanged CSS differs.
- **Real-phone test (PF10): still pending.**

### Safety checks
- Temporary ports 3010/8010/9346–9349 only; all my processes stopped. Ports 3000/8000 untouched (not in use).
- The test database was removed afterwards.
- The normal switch-OFF build was restored (routes-manifest → 127.0.0.1:8000) with the PF2 files; `tsconfig.tsbuildinfo` removed.
- Dev DB read-only count: 43 tables / 489 rows / 27 pages / 0 published. Backup SHA-256 unchanged (22bb2961…1eb3).
- No publishing, deployment, push or forms activation.

---

# Part 5: PF3 (conditional CMS/form code loading; later undone)

Source: `pf3-report.md` (SHA-256 1d1cf8300b4ed72f…)

## Stage 10 Item 5 — PF3 (conditional CMS/form code loading): before-and-after report

Date: 2026-12-26. Laptop measurements on temporary ports (site 3010, test backend 8010, browser 9346–9349) with the protected
TEST database and synthetic data only. Ports 3000/8000 never contacted. PF4, PF5, PF8 not started.

### 1. What PF3 changed (project code)

- NEW `frontend/src/components/cms/OnDemand.tsx` (16 lines, "use client"): `PublicHeader`, `PublicFooter` and
  `PrivacyContact` re-exported through `next/dynamic` (server rendering kept; files requested early).
- `frontend/src/components/cms/PublicSite.tsx`: those three now imported from `./OnDemand` instead of `./PublicChrome`
  and `./SiteChrome` (diff in `pf3-diff.txt`).
- Unchanged: `app/(site)/layout.tsx`, `CmsRoute.tsx` (Fix A version), all admin code, forms code, security code.
- Attempt B (dynamic imports in the server layout / CmsRoute) gave no saving (+1.9 KB) and was reverted.
- Form code was NOT made conditional: it is shared with the Admin Console preview (`PreviewFrame.tsx`), which cannot be
  tested without the owner's sign-in.

### 2. Measurement runs

- Baseline `pf3/before` (valid). First after-run stalled when the laptop slept at 02:33 (kept as
  `pf3/after-stalled-by-sleep`, not used). Recovery: processes stopped by PID, test DB removed via stop file,
  normal build restored. Scratchpad tools gained a 3-minute per-page time limit, a lost-connection check, stop-on-failure
  and a keep-awake helper (no power settings changed); both tested before use. Measurement steps byte-identical.
- Rerun `pf3/after`: 16:28:58–16:54:25, every step DONE, 0 timeout/partial files, 0 sleep events, all expected files
  present with the same counts as the baseline.

### 3. Results

#### Script size from the build (per route, gzip)

| Route group | Before | After | Change |
|---|---|---|---|
| Public pages, 27 routes (incl. 6 form pages) | 10 files, 199.1 KB | 9 files, 191.2 KB | **−8.1 KB (−4.0%)** |
| Admin sign-in | 184.3 KB | 184.3 KB | 0 |
| Other admin routes (33) | — | — | +56 B on most; −391 to +711 B on 5; net +1.2 KB over all 34 |

Same in the switch-ON and switch-OFF builds. Upper bound if all CMS code were absent: −18.5 KB (rest is form code).

#### What the browser actually downloaded (script, per page)

| | Before | After | Change | Script requests (/about) |
|---|---|---|---|---|
| Switch OFF (today's live setting) | 168.6 KB | 159.7 KB | **−9.1 KB on all 27 pages** | 9 → 8 |
| Switch ON (CMS connected) | 168.6 KB | 171.8 KB | **+3.3 KB on all 29 pages** | 9 → 10 |
| Admin sign-in | 153.7 KB | 153.7 KB | 0 | — |

With the switch ON the header/footer code is still needed, so it arrives as extra pieces plus loader code.

#### Timing (median over all pages, one load each)

| | LCP | FCP | Long tasks | CLS max |
|---|---|---|---|---|
| OFF phone | 2260 → 2312 ms | 1476 → 1580 ms | 391 → 456 ms | 0.0321 → 0.0321 |
| OFF desktop | 856 → 860 ms | 336 → 324 ms | 33 → 31 ms | 0.0094 → 0.0091 |
| ON phone | 2128 → 2260 ms | 1356 → 1404 ms | 723 → 818 ms | 0.011 → 0.011 |
| ON desktop | 904 → 908 ms | 312 → 328 ms | 81 → 106 ms | 0.0091 → 0.0091 |

Run-to-run variation on this laptop is about ±100 ms (PF2 run of the same code: OFF 2.34 s, ON 2.27 s phone LCP), so
no timing gain or loss can be claimed. The before run was at night, the after run in the afternoon.

#### Behaviour preserved

- Page statuses identical: OFF 27×200; ON 29×200 + 2 expected 404s.
- Admin signed-out answers identical: /admin/login 200; 16 others 307 → /admin/login.
- Visible text identical on all 92 saved answers (44 OFF, 48 ON).
- Markup identical on all 92 after ignoring React's automatic element IDs (shifted because of one extra component
  level) and the random IDs of the synthetic test images (recreated each run). 313 accessibility references
  (aria-controls/labelledby/describedby) all point to existing elements, before and after.
- Reveal behaviour identical on all pages; console messages identical to the baseline.
- Forms OFF; CSP still report-only; no security or permission code touched.

#### Not tested

- Signed-in Admin Console functionality (needs the owner's sign-in). Admin code is unchanged; only bundle grouping moved.
- Real phone (PF10, owner). Full and reduced motion modes (laptop runs lite mode).

### 4. Verdict

PF3 gives a real but one-sided result: −9.1 KB per page while the CMS switch is OFF, +3.3 KB per page once it is ON,
and no measurable speed change either way. Because the switch is meant to go ON when the CMS goes live, the lasting
effect is a small cost. Recommendation: do not keep PF3 (restore `before-pf3/PublicSite.tsx`, delete `OnDemand.tsx`),
unless the switch will stay OFF for a long time. Owner decision.

### 5. Safety verification

- Dev DB `rulingmind_academy_dev`: 43 tables, 489 rows, 27 pages, 0 published (unchanged).
- Backup SHA-256 `22bb2961bc2009db0f8ed65d40579e7f51ef2c31a5881df8b62f3a1905d71eb3` (unchanged).
- Test DB removed ("test database removed"). Normal switch-OFF build exit 0, routes-manifest → 127.0.0.1:8000.
- tsbuildinfo removed; keep-awake off; no leftover processes; no listeners on 3000/8000 or temporary ports.
- No migrations, publishing, deployment, push, forms activation, `.env` access or account changes.

### 6. PF3 undone (owner approved, 2026-12-26)

- `PublicSite.tsx` restored from `before-pf3/` (byte-identical); `OnDemand.tsx` deleted. PF3 copies kept in
  `after-pf3-removed/`. No other project file changed; Fix A, PF6, PF2 files checksum-identical.
- `npm run check` (typecheck + lint) passed. Switch OFF, switch ON and normal builds exit 0.
- Verification run `pf3/undo` (17:10–17:36): all 64 routes have the same script files and sizes as the original
  baseline in all three builds; statuses, admin redirects, visible text, markup, reveal behaviour and console messages
  identical. Phone timing moved +144–184 ms with identical code: this is the laptop's run-to-run variation.
- Normal switch-OFF build restored (port 8000). Dev DB 43/489/27/0; backup SHA-256 unchanged; nothing left running.

---

# Part 6: PF4 option 2 (no headline fade in lite mode)

Source: `pf4-report.md` (SHA-256 9279bb55a6e11330…)

## Stage 10 Item 5 — PF4 option 2 (no headline fade in lite mode): before-and-after report

Date: 2026-12-26. Laptop measurements on temporary ports (site 3010, test backend 8010, browser 9346–9351) with the
protected TEST database and synthetic data only. Ports 3000/8000 never contacted. PF5 and PF8 not started.

### 1. Change (one project file)

`frontend/src/app/globals.css`, after the lite-mode glass rules (new lines 293–298):

```css
/* Lite mode: page headlines show at once (no entrance fade), so phones can read
   them straight away. Full and reduced motion unchanged. (Stage 10 Item 5 PF4) */
html[data-motion="lite"] h1.animate-entrance,
html[data-motion="lite"] h1 > .animate-entrance {
  animation: none;
}
```

Covers the home headline words (HeroSection.tsx and CMS Hero.tsx), every inner-page heading (PageHero.tsx, also used
by the CMS) and the "page not found" heading. Original SHA-256 `0c47062e…ab22f5` (unchanged since 2026-12-22), backup
`before-pf4/globals.css`; changed version `after-pf4/globals.css` (`836981…502be4`); diff `pf4-diff.txt`.

### 2. Runs

`pf4/before` 17:57–18:34 (today's code), `pf4/after` 18:36–19:13 (with the change). Every step DONE, no time-outs, all
expected files present with identical counts. Laptop sleep 17:39–17:50 was before the runs (no measurement active).
New scratchpad check `headline.mjs`: lite = phone; full = desktop with the browser told it has 8 cores; reduced =
"reduce motion" preference on. Each run verified the page chose the expected mode.

### 3. Headline results (60 page loads per mode: 28 switch OFF, 32 switch ON)

| Mode | Headline animation before → after | Headline fully visible (median, from start) | Other entrance items |
|---|---|---|---|
| Lite, switch OFF | fade-up 0.5 s (+40 ms steps) → **none**, 28/28 | 1060 → **467 ms** | identical 28/28 |
| Lite, switch ON | fade-up 0.5 s → **none**, 32/32 | 1181 → **172 ms** | identical 32/32 |
| Full, OFF / ON | fade-up 0.7 s (+70 ms) → same, 60/60 | 1020 → 1040 / 1058 → 1046 ms | identical 60/60 |
| Reduced, OFF / ON | fade-up 0.001 s → same, 60/60 | 338 → 343 / 378 → 370 ms | identical 60/60 |

In lite mode the headline is now visible in the first painted frame (before: about 0.5 s after it).

### 4. General results

- Script files identical on all 64 routes in all three builds. Stylesheet +102 bytes raw, +21 bytes gzip.
- Statuses, admin signed-out redirects, visible text, markup (ignoring random test-image IDs), reveal behaviour and
  console messages identical on all 92 saved answers.
- CLS max unchanged (OFF phone 0.0321, desktop 0.0091 → 0.0095; ON 0.011 / 0.0091).
- LCP: the headline is now the largest early paint on some pages, so LCP moved earlier on several (phone: contact
  2.64 → 1.87 s, FAQ 2.14 → 1.40 s; desktop: admissions 0.96 → 0.31 s, contact 0.98 → 0.42 s) and slightly later on a
  few (phone ap-ssc 1.51 → 1.71 s). Medians: phone OFF 2268 → 2436 ms, ON 2148 → 2156 ms; desktop (lite on this laptop)
  OFF 840 → 692 ms, ON 916 → 676 ms. Within the laptop's ±100–180 ms run-to-run variation for phone; the desktop drop
  is larger than that but comes from one run each.

### 5. Not tested

Real phone (PF10, owner); signed-in Admin Console (needs owner sign-in; admin pages do not use this animation);
no-JavaScript mode (no mode is set without JavaScript, so the lite rule cannot apply).

### 6. Safety

Only globals.css changed; Fix A, PF6, PF2 files checksum-identical. `npm run check` passed. Normal switch-OFF build
restored (routes-manifest 127.0.0.1:8000); tsbuildinfo removed; no leftover processes or listeners. Dev DB 43 tables,
489 rows, 27 pages, 0 published. Backup SHA-256 22bb2961…1905d71eb3 unchanged. No migrations, publishing,
deployment, push, forms activation or `.env` access.

---

# Part 7: PF5 (Part A + Part C)

Source: `pf5-report.md` (SHA-256 c25f5bbc754463fc…)

## Stage 10 Item 5 – PF5 report (Part A + Part C), 2026-12-26

**Status: ACCEPTED by the owner 2026-12-26.** Implementation kept as built. The owner accepted the full/reduced screenshot differences as timing variation (applied styles and behaviour identical).

### Change
Only file changed: `frontend/src/app/globals.css` (49 lines added, 0 removed, after the PF4 rule). Diff: `pf5-diff.txt`.
- Lite mode only: the round glows (`.rounded-full.blur-3xl` / `.rounded-full.blur-2xl`) use `filter: none` plus a radial fade mask
  (`mask-image` and `-webkit-mask-image`) and a size-up (`scale`), so the fade reaches as far as the blur did.
- Each glow size in use gets its own fade (size-64, size-96, 22/26/28/30/32rem for blur-3xl; size-40 for blur-2xl). Any other size falls back to the 28rem shape.
- Lite mode only: `.animate-gradient-drift { animation: none; }` (the two banner circles stop drifting).
- Rectangular picture glows: not matched, unchanged. Full and reduced: no rule matches.
- Backup `before-pf5/globals.css` (SHA 836981…be4, = PF4 accepted). After copy `after-pf5/globals.css` (SHA a9a5f8…6eb).

### How the fade was chosen
- The planned grid tuning picked scale 1.3 / k 1.5, at the edge of the grid, and it only slightly beat a plain hard circle (5.45 vs 7.21).
- A standalone browser test (one circle, no project servers) showed that winner was a smaller, harder disc, not a match.
- An exact formula (a 2D Gaussian-blurred disc) matched the browser's own blur to within about 0.008 alpha at every distance. That formula is what was used.
- Page preview (lite, 8 pages, mean pixel difference vs today's blur): exact 0.09–0.13 on 6 pages with 0 clearly changed pixels.
  The old grid pick scored 0.42–0.64, plain circles 0.72–1.07 and no glows 2.7–4.0.
- Home/admissions showed differences only in the header strip: a sticky-header timing effect in the reference screenshot, not the glows.

### Results (switch OFF and ON)
- Scripts identical (same files, same bytes). CSS +0.5 KB gzip (20.2 → 20.7 KB).
- Page markup identical. The only ON differences are the random ID of the synthetic test picture, which is new with each test database.
- Statuses, admin answers and redirects identical. Reveal behaviour identical.
- PF4 intact: lite headlines have no animation on 60/60 loads; full/reduced settings identical.
- Browser-applied styles, all page views:
  - lite (59): filter none, drift none;
  - full and reduced (120): blur(64px)/blur(40px) and drift as before;
  - heights identical everywhere; width = screen width; sideways scroll 0 everywhere.
- CLS max unchanged: phone OFF 0.0321 → 0.0321, ON 0.011 → 0.011. Desktop OFF 0.0095 → 0.0091, ON 0.0184 → 0.0091.
- Lite drawing work (phone, DPR 3, CPU 4x, scroll + 3 s idle):
  - OFF: −32% total (50.1 → 34.0 s over 27 pages; median page 1779 → 1161 ms). Lower on 27/27 pages.
  - ON: −30% (51.3 → 36.1 s; median 1669 → 1116 ms). Lower on 31/31 pages.
  - Main saving: layout-tree paint prep (PrePaint) −46 to −49%, GPU work −30%, commit −24 to −30%.
  - Frame timing on this laptop: unchanged (median 16.6 ms, idle slow frames 0 → 0). The headless test was already smooth, so the saving shows as less work per frame, not more frames here. Real phones: owner's PF10 test.
- Full-mode control (5 pages): +11% total. Not caused by PF5: full styles are identical, and home in full mode measured 1994 / 2744 / 2724 ms across three runs with identical full-mode CSS (about ±35% per page between runs).

### Screenshot comparisons
Repeat run = two before runs of identical code (noise). Clearly changed = colour change > 16.

| | repeat run identical / clearly changed | before → after identical / clearly changed |
|---|---|---|
| OFF lite | 3/28, 194,917 px | 0/28, 284,045 px |
| OFF full | 21/28, 128,710 px | 22/28, 102,522 px |
| OFF reduced | 16/28, 63,963 px | 22/28, 0 px |
| ON lite | 14/31, 108,619 px | 0/31, 290,379 px |
| ON full | 24/31, 62,737 px | 26/31, 59,063 px |
| ON reduced | 19/31, 1,455 px | 17/31, 68,010 px |

- Full/reduced are NOT byte-identical in every screenshot. Every remaining difference was inspected and is screenshot timing:
  - the sticky header caught at a different moment (home, contact);
  - the class picture card mid-fade (class-7 full: the same patch, identical pixel count, between the two before runs; class-8 reduced);
  - faint sub-16 shading.
  Combined with identical applied styles on all 120 full/reduced views, full and reduced are unchanged.
- Lite: the glows look the same by eye. Side-by-side pictures are in `pf5/diff/sheets-off`, `pf5/diff/sheets-on` and `pf5/preview/sheets`. Differences found:
  - very faint shading in the glow areas (under 16);
  - the sticky-header timing effect;
  - slightly different text-edge smoothing in sections that held a glow (for example the CTA band and footer), because the live blur no longer puts those sections on a separate drawing layer. Not visible by eye.
- Banner circles in lite now stay still at their resting position.

### Not tested
Real phones (PF10, owner). A real screen-reader test is not needed (decoration only).

### Safety
Dev DB 43 tables / 489 rows / 27 pages / 0 published (read-only count). Backup SHA 22bb2961…1eb3 preserved. Normal OFF build restored (backend 127.0.0.1:8000). Temporary servers stopped. 3000/8000 untouched. Keep-awake off. Test databases removed. No .env, migrations, publishing, forms, deploy or push. PF8 not started.

---

# Part 8: PF6 (image dimensions + banner priority)

Source: `pf6-report.md` (SHA-256 70aaa89a82e94007…)

## Stage 10 Item 5: PF6 (image dimensions + banner priority) report

Date: 2026-12-26. PF2, PF3, PF4, PF5 and PF8 not started. No database change, no migrations.

### Change: 1 file (`frontend/src/components/cms/parts.tsx`; backup in `item5/before-pf6/`, diff in `item5/pf6.diff`)
- `Picture` (every uploaded picture on switch-ON CMS pages) now sends the picture's `width` and `height`, which the public API already provides. The browser keeps the right space for the picture before it arrives. Pictures without both values (e.g. in the Admin Console) are unchanged.
- The size shown on screen is still set by the existing styles:
  - pictures with a fixed shape (`aspect-[3/2]`) are unaffected;
  - "natural" pictures and the banner now reserve their real proportions instead of starting at 0 height.
- `BannerPicture` (the page banner, always the first section) passes `priority`, which gives the picture `fetchPriority="high"`.
- It stays `loading="lazy"`, because both banner layouts hide the picture on narrow screens (below 1024 px on inner pages, below 640 px on the home page), and lazy pictures that are hidden are never downloaded.
- `Hero.tsx` is unchanged: a first version was edited and then restored byte-for-byte from the backup.
- Switch-OFF pages don't use this component, so they are unchanged.

#### Tried and removed: early-fetch hint
- A React `preload()` hint was tried for the banner. The measurement showed that it never reached the page HTML: switch-ON page content streams in after the page head has been sent, so the hint only arrived inside React's data, where it acts too late.
- It was removed instead of being left as code that does nothing.
- True "immediate" (eager) loading would make phones download a banner picture they don't show. It would need a different HTML structure (`<picture>`) and is not done; it needs your decision if wanted.

### Test data (TEST database only, removed afterwards)
- Added in a copy of the test-server script (`testserver5.py`; the original `testserver2d.py` is unchanged):
  - `/synthetic-banner`: a page banner with an uploaded synthetic picture;
  - the TEST copy of the home page, also with a banner picture.
- `/synthetic-custom`: its picture is in a text section with a caption (not in the banner); this was the cause of the 0.10 seen after Fix A.

### Before and after (CLS; good ≤ 0.1). Before = original files, built and measured in the same session.

| Page (switch ON) | Before, desktop ×6 | After, desktop ×6 (+5 vitals) | Before, phone ×4 | After, phone ×4 (+3 vitals) |
|---|---|---|---|---|
| `/synthetic-custom` (text-section picture) | 0.1013 every load | 0 every load | 0, 0, 0.0963, 0 | 0 every load |
| `/synthetic-banner` (banner picture) | 0.0143 every load | 0 every load | 0 | 0 |
| `/` with banner picture | 0 | 0 | 0 | 0 |
| `/about` | 0 | 0 | not run | not run |
| Switch OFF control (desktop 12, phone 6) | | max 0 | | max 0 |

- Final-code confirmation run: the same results, all 0, on 36 switch-ON loads + 24 vitals loads + 18 switch-OFF loads.
- Page HTML: all uploaded pictures carry width/height (banner page 1/1, custom page 2/2, home 1/1); banners have `fetchPriority="high"`.
- **Phones did not download the hidden banner picture:** 0 KB of pictures on `/synthetic-banner` and `/` on the phone, before and after.
- LCP (main content shown):
  - no measurable change: desktop about 1.0 s, phone banner page 1.2 s, phone home 3.2 s;
  - the synthetic pictures are tiny (2–4 KB), so a priority gain can't show up here. A real photo would be larger.
- Only console message: Edge's information note about lazily loaded pictures (not an error). No failed requests; all pages returned 200.

### Remaining
- The benefit of banner priority with real, larger photos is not proven by these synthetic tests.
- Laptop simulation only. **The real-phone test (PF10) is still pending.**
- Prettier reports style differences on the CMS files, but the original files had the same differences, and the project has no Prettier setup or format script, so this was left alone.

### Safety checks
- Temporary ports 3010/8010/9348/9349 only; all my processes stopped. Ports 3000/8000 untouched (not in use).
- The test database was removed after each run.
- The normal switch-OFF build was restored (routes-manifest → 127.0.0.1:8000); `tsconfig.tsbuildinfo` removed. `npm run check` passed on the final code.
- Dev DB read-only count: 43 tables / 489 rows / 27 pages / 0 published. Backup SHA-256 unchanged (22bb2961…1eb3).
- No publishing, deployment, push or forms activation.

---

# Part 9: PF8 Step A (query measurement)

Source: `pf8-stepA-report.md` (SHA-256 3173fe72c59861be…)

## Stage 10 Item 5 – PF8 Step A (measurement only), 2026-12-26

Script `item5/pf8measure.py`: Django test client in-process, no server, no port. Protected test DB `test_rulingmind_academy_dev`, created and removed by the script. Synthetic data only. Forms OFF.
Each request: warm-up, then 2 captured runs (all counts were identical between runs). Raw data `item5/pf8/measure.json`; table `item5/pf8/analysis.txt`.

Data
- Normal: 29 live pages, 5 enquiries, 3 testimonials (1 with photo), 2 images, 3 staff, 2 class-10 revisions, 4 offerings.
- Worst: 99 live pages (70 with 20 images each), 234 images in 20 folders, 63 testimonials (15 with photos on one page), 500 enquiries / 992 notes, 665 audit events, 50 staff, 302 revisions, 172 offerings, 30 courses, 60 batches.

Script fixes during the run (script only, not project problems)
- No offerings existed, so synthetic ones were added.
- Three endpoints are POST: wording was dropped (it is a change, not a read); searches were sent as POST.
- Synthetic images were too similar for the duplicate check, so each got a unique pattern.
- The upload limit was raised in-process only while building data, then restored before measuring.
- Folder detail always answers 404 by design (no read view), so it was left out.

### Results: flat requests (same count with normal and worst data), proposed ceiling = worst + 2
- **Public**
  - site 2 → limit 4
  - content pages 6 → 8; class pages 7 → 9; board pages 8 → 10; picture page 7 → 9
  - page not found 1 → 1 (strict); malformed 0 → 0
  - live 2 → 4; live malformed 1 → 1
  - image 200 / 304: 2 → 4; image not used 1 → 1
  - Never any write; never a session/user/MFA table (checked: none touched).
- **Forms** (OFF): config 0, options 0 → 0. Not measured with forms ON (not allowed).
- **Admin**
  - session 7→9, dashboard 16→18, audit (any page) 7→9, user detail 9→11
  - cms overview 15→17, subject pages 6→8, board pages 7→9, classes 7→9, pages/search 6→8, reviews 7→9
  - page detail 11→13, checks 13→15, preview 16→18, revisions 7→9, site areas 6→8, site header 7→9
  - academics: state 5→7, offers 27→29, simple lists 6→8, courses 7→9, batches 6→8, offering detail 9→11, offering uses 7→9, deleted 6→8
  - media list 14→16, folders 6→8, image detail 14→16
  - reports: list 5→7, academic reports 18/17/17/17 → 20/19/19/19, publishing 10→12, media 11→13, admin activity 13→15
  - enquiries: list/search 7→9, overview 13→15, detail 11→13 (plus exactly 1 audit row written: viewing is logged, decision E11)
  - testimonials: list/search 7→9, overview 10→12, detail 10→12, history 7→9
  - viewer: pages 6→8, dashboard 8→10
  - page detail (testimonials page) 8→10 (+1 audit, +1 revision read; not per row) → 12

### Results: requests that grow with data (N+1)
| Request | Normal → worst | Per-row cost | Cause (code) |
|---|---|---|---|
| admin users | 16 → 157 (162 ms) | 7 + 3 per staff account | `users.py` user_row: role via `user.groups.filter` (skips prefetch), MFA `exists()`, lockout check per user |
| academics offerings list | 18 → 522 (495 ms) | 6 + 3 per offering | `resources.py` row(): `label = str(obj)` loads class, board, subject per row |
| academics class-level uses | 10 → 104 (372 ms) | 10 + 2/board + 2/subject + 3/offering | same `str()` labels |
| public page with testimonials | 10 → 34 (52 ms) | 8 + 2 per testimonial with photo | `testimonials/cms.py` _photo → `testimonial_photo_problem` per testimonial |
| admin section types | 12 → 36 | 10 + 2 per photo testimonial | same |
| report testimonials-consent | 9 → 33 | 7 + 2 per photo testimonial | same (`reports/testimonials.py:71`) |

Testimonial-photo image check (square sizes; `public.image_in_use` → `_testimonial_photo_in_use`): 1 query per published testimonial sharing the same photo, and each matching page is re-read.

| testimonials sharing one photo | not shown (404) | shown (200) |
|---|---|---|
| 1 | 5 q, 26 ms | 5 q, 24 ms |
| 5 | 9 q, 103 ms | 7 q, 64 ms |
| 20 | 24 q, 339 ms | 14 q, 179 ms |
| 50 | 54 q, 865 ms | 28 q, 412 ms |

Impact:
- Normal use (one photo per testimonial): 5 queries, about 25 ms.
- It only grows if one photo is reused on many testimonials.
- The public image limit (600/min per client) still applies.
- Ordinary (non-square) image check: 3 queries flat, even for an image mentioned by 27 pages only in hidden sections.

### Other findings
- Duplicate queries (1 wasted query each): media list / image detail count twice; 4 academic reports read offerings twice.
- Public class/board pages fetch the class and board separately (+1/+2 queries).
- Time grows while query count stays flat (PF8 count tests won't catch this):
  - public image 8 → 42 ms (the database searches the text of every published page for the image ID);
  - media list/detail 140–190 ms even with little data;
  - page checks 38 → 159 ms.

### Proposed limits for Step B
- Flat requests: ceiling = worst + 2, plus a "no growth" check (small data = large data).
- Growing requests: a test caps today's per-row cost (formulas above), so it cannot get worse. It tightens to flat only if an optimisation is separately approved.
- Public: no writes, no auth tables, malformed = 0. Enquiry detail: exactly 1 audit write.

### Not measured
Write actions, sign-in, forms ON, real phones, Linux staging. Laptop timings only.

### Safety
- Dev DB before = after: 43 tables / 489 rows / 27 pages / 0 published; all 43 per-table row counts and CHECKSUM TABLE values identical.
- Test DB removed (none listed). Backup SHA 22bb2961…1eb3 unchanged. 570 project source files unchanged, no new project files.
- No server or port used. No .env, migrations, forms, publishing, deploy or push. Temporary image folder removed.

---

# Part 10: PF8 Step B (query-budget tests)

Source: `pf8-stepB-report.md` (SHA-256 8af982a182160ab8…)

## Stage 10 Item 5 – PF8 Step B report, 2026-12-26

Result: 10/10 new PF8 tests PASSED (58.5 s), only the new tests run, protected test DB. Log: pf8/stepB-pytest-3.log.

Files added (only these 9):
- backend/apps/core/tests/query_budget.py
- backend/apps/cms/tests/test_query_budget_public.py and test_query_budget_admin.py
- backend/apps/{enquiries,adminconsole,academics,media_library,reports,testimonials}/tests/test_query_budget.py

History:
1. First run: 10/10 failed. My helper's response.close() closed the DB connection inside the test transaction. Fixed with approval (helper only).
2. Second run: 8 passed, 2 failed on no-growth checks (all within ceilings).
3. Approved expectation changes:
   - cms "page detail (testimonials)": ceiling 12, no growth check (fixed history step);
   - academics "list courses": ceiling 9, no growth check;
   - academics "offers": growing cap 8 + 3 per class (max 29 with 7 classes).
   Diff: pf8/stepB-expect-diff.txt (10 and 17 changed lines when line endings are ignored).
4. Third run: 10/10 passed.

Note on line endings:
- Three of the new files have Windows line endings (CRLF): academics, cms admin, cms public. My Python edits wrote them that way; the other six new files use LF.
- The project already mixes both (65 existing .py files CRLF, 195 LF). No effect on Python, tests or ruff (all checks pass).
- Can be normalised to LF if wanted (needs approval).

Verification:
- Existing 570 source files unchanged. The only other change: the pre-existing ruff cache file (from the first lint run; later lint runs used --no-cache).
- The 2 Step A .pyc files removed (approved); none created since.
- Dev DB 43 tables / 489 rows / 27 pages / 0 published; per-table rows and CHECKSUM TABLE identical to before Step A. Test DB removed. Backup SHA 22bb2961…1eb3. Ports 3000/8000 not used.
- Full backend suite NOT run (Step C).

---

# Part 11: PF8 Step C (full suite and Ruff)

Source: `pf8-stepC-report.md` (SHA-256 8482033678d77725…)

## Stage 10 Item 5 – PF8 Step C report, 2026-12-26

Full backend suite (protected test DB, no cache, no bytecode): 1941 passed, 2 failed, 0 skipped, 0 expected failures, 0 unexpectedly passed; 683 s. Log: pf8/stepC-full.log.
All 10 PF8 tests passed within the full run.

Failures (both apps/cms/tests/test_import.py):
- test_export_matches_the_current_website_files (line 61)
- test_out_of_date_export_is_noticed (line 212)
Cause: the content export backend/apps/cms/import_data/website-content.json (2026-12-25) records fingerprints of 125 website files. 4 have changed since, through accepted Stage 10 Item 5 frontend work:
- frontend/src/app/(site)/custom-pages/[...path]/page.tsx
- frontend/src/app/globals.css
- frontend/src/lib/motion-mode.ts
- frontend/src/lib/reveal-observer.ts
Not caused by PF8 (backend test files only). Not fixed (needs separate approval).

Ruff: `ruff check --no-cache .` all checks passed; `ruff format --no-cache --check .` 253 files already formatted. Nothing modified.

Verification:
- The 9 PF8 files are the only new source files, unchanged by Step C. 570 existing files unchanged; the only other change is the pre-existing ruff cache file reported earlier.
- No .pyc or .pytest_cache created.
- Dev DB 43/489/27/0; per-table rows and checksums identical. Test DB removed. Backup SHA 22bb2961…1eb3. Ports 3000/8000 not used.

---

# Part 12: PF8 content export diagnosis

Source: `pf8-export-diagnosis.md` (SHA-256 fd37e0f858075ff9…)

## Stage 10 Item 5 – content export diagnosis (scratchpad only), 2026-12-26

Tool: tools/content-export/export.mjs (as documented in docs/architecture.md: remake the export, check pages/records/rendered identical, only fingerprints change, import fingerprint unchanged).
Run as a scratchpad copy (pf8/export/export-scratch.mjs). It differs from the original in 4 lines only: two helper import paths, the project folder, and the output path, which is the scratchpad.
Output: pf8/export/website-content.json ("Exported 23 pages (23 website routes)"). Comparison: pf8/export/compare.txt.

Result: exactly as expected.
- Same top-level parts, same order. format, records, pages, newForms, rendered, leftover: identical, values and order.
- sources: same 125 files (none added or removed); exactly 4 values differ, the expected 4 fingerprints:
  - custom-pages/[...path]/page.tsx 63b5b1… → 245c17…
  - globals.css 0c4706… (original before PF4) → a9a5f8… (= PF5 accepted)
  - motion-mode.ts cd87a1… → 3c9c3d…
  - reveal-observer.ts bc7e61… → eac188…
- File text: 12,137 lines each, only those 4 lines differ; same size (307,855 bytes).
- Import fingerprint (records + pages) unchanged: 4151d75d5f93e7f1…, so the dev DB content still matches it.
- The new export reports nothing out of date against the current website files.

Unchanged: the real export file and all 4 tool files (checksums OK), project source files, PF8 files, dev DB 43/489/27/0 (no test DB), backup 22bb2961…1eb3.
Not done: real file not replaced; tests not rerun (separate approval).
