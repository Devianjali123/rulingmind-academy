# Phase 2D C6 — final integrated testing: report

Date: 2026-12-25. **Status: awaiting owner review.** Phase 2D is not complete until the owner approves this report.

C6 is testing only. C4 (links to the form pages) is deferred until the forms are opened, as decided; Stage 10 has not
started.

## Summary

- **No product code was changed** during C6, and no C6 defect needed a code fix.
- **All backend tests passed:** 1,860 of 1,860. Ruff, TypeScript and ESLint passed.
- **Production builds, switch ON and OFF:** every check passed, with no failures:
  - backend running: 191 checks ON, 157 OFF;
  - backend stopped: 15 checks ON, 9 OFF;
  - extra C6 checks: 254 ON, 228 OFF.
- **Development-server runs:** 7 failures and 56 failed extra checks. None is a website fault; all are explained
  below:
  - 6 are development-only Next.js behaviour;
  - 1 is a slow answer on this laptop;
  - the 56 failed extra checks came from my new script being too strict.
- **One real finding needs an owner decision (section 3):**
  - the four newer form pages draw their side panel differently with the CMS switched on;
  - fixing it means changing four development-database drafts, which C6 must not do.
- **Not touched:**
  - the development database: 43 tables and 489 rows before and after; 27 pages, 0 published;
  - forms OFF and the CMS switch OFF in the real development environment;
  - nothing published, deployed or pushed.

## 1. What was reviewed

- **The C1, C2 and C3 reports and the C6 test plan** (correction plan, section C6).
- **Files changed since C3:** every project file changed after the C3 code change belongs to C3, as its report lists.
  `next-env.d.ts` is rewritten by each build.
- **The tests reused the accepted C2/C3 test tools.** Every run used the protected test database, temporary ports
  8010/3010/934x, one heavy job at a time. Every temporary server was stopped afterwards, and ports 3000/8000 were
  never used.

## 2. Results

### 2a. Backend and code checks

| Check | Result |
|---|---|
| Ruff check and format (239 files) | **passed** |
| `npm run check` (TypeScript + ESLint) | **passed** |
| C1/C2/C3 tests and related files (8 files, protected test database) | **257 passed, 0 failed** |
| Full backend suite (protected test database, 53 min) | **1,860 passed, 0 failed, 0 skipped**, 23 warnings (below) |
| Website unit tests | **none exist**; the browser runs are the website's tests |

**The 23 warnings** are all `ResourceWarning: unclosed file`. They appear only because this run switched warnings on.
- **Where:** in tests that download small `.webp` test pictures:
  - 10 in `media_library/tests/test_public_media.py`;
  - 5 in `test_library.py`;
  - 2 in `test_pages.py`;
  - 4 in `enquiries/tests/test_concurrency.py`.
- **Cause:** the test client does not close file answers it does not read to the end. A real web server closes them.
- **Effect:** no test result is affected. Not changed: it is test housekeeping, not a C6 defect.

### 2b. The 27-page comparison (switch OFF against switch ON, same test content)

**Identical in every respect: 22 of 27.** The plan expected 27 of 27 after C1, if C4's links were added to both
copies. The 5 differences:

| Page | Difference | Verdict |
|---|---|---|
| `/enquiry/student`, `/enquiry/course`, `/enquiry/class`, `/callback-request` | The “Before you start” panel heading is an **h2** on the present website and an **h3** from the CMS; words 88–89 % alike (same words, different order) | **Finding: owner decision (section 3)** |
| `/contact` | One copy was captured while it still said “Checking form availability…” and the other already said “Online submissions are not open yet” | Timing of the snapshot, not a difference; the same note is in the 2D-4 comparison. The 27-page runs passed `/contact` in both modes. |

C1's own aim is met: each of the four pages now has **one main heading (h1)** with the switch ON (27 of 27 pages pass
“one h1”).

### 2c. The 27 pages in the browser (development server)

| Run | Checks | Accessibility (automated axe) |
|---|---|---|
| Switch ON: 27 pages at 1366/820/390 px | **230 passed, 0 failed** | 29 findings, **exactly the same as the accepted C3 run** |
| Switch OFF: 27 pages, word for word against the baseline | **303 passed, 0 failed** | 28 findings, **exactly the same as the accepted C3 run** |

The existing accessibility items are unchanged from earlier stages and not caused by Phase 2D:
- the header logo name (`label-content-name-mismatch`);
- faint decorative numbers (`color-contrast`);
- the term list on `/` and `/about` (`definition-list`).

What these runs cover:
- **Pages:** 200; one h1; noindex, nofollow; Student Login only to `https://learn.rulingmind.com`; no Admin Console
  address requested; no sideways scrolling at 390 and 820 px (54 checks per mode).
- **Switch ON:**
  - custom pages and images with captions;
  - testimonials: a withdrawn testimonial and its photo disappear at once, an expired licence hides the picture;
  - unpublishing shows at once;
  - previews are not public.
- **Switch OFF:** reduced motion, keyboard and focus rings, the phone menu (opens with every class link, Escape
  closes it), real 404s.

### 2d. Statuses: published, unpublished, missing, unavailable (C3 checks)

| Run | Development server | Production build |
|---|---|---|
| Switch ON, backend running | 186 passed, **5 failed** | **191 passed, 0 failed** |
| Switch ON, backend stopped | 15 passed, 0 failed | **15 passed, 0 failed** |
| Switch OFF, backend running | 155 passed, **2 failed** | **157 passed, 0 failed** |
| Switch OFF, backend stopped | 9 passed, 0 failed | **9 passed, 0 failed** |

The checks cover:
- **Published pages:** 200 with the published words only, never the newer draft, including with
  `?draft=1&preview=1`.
- **Unpublished, unknown, malformed and over-long addresses:** a real 404 with the branded not-found page, noindex,
  nofollow and no-store.
- **A page unpublished while the site is running:** 404 at once; published again, 200 at once.
- **Site-wide header not published, or backend stopped (switch ON):** 503 “not available”, with `Retry-After: 60`,
  noindex and no-store. Switch OFF: the static pages stay 200.
- **Leaks:** no draft words, database names, test addresses or error traces in any answer.
- **Unchanged:** admin pages, the `/api` rule, files and HEAD requests.

**The 7 development-server failures, explained:**
1. **6 × “artificial header”** (2 OFF, 4 ON).
   - This test sends a made-up value for Next.js's internal router header, which normal browsers never do.
   - The *development* server answers with its own debugging details, such as `node_modules` paths and a stack trace.
     That is how Next.js development mode works.
   - The development server is never used for the real site.
   - In the **production builds** the same requests got a plain 21-byte “Internal Server Error”, or the normal
     not-found answer, with no internal details: all passed, as in C3 (section 10d of its report).
2. **1 × HEAD `/no-such-page` (switch ON)** answered 503 after 6.8 seconds instead of 404.
   - This is the known 3-second live-check limit under heavy load on this laptop (C3 risk 2).
   - The same check passed in the production build.

### 2e. New C6 checks: classes 6–12, caching, internal fields, cookies

The existing tools did not check these, so I added a small plain-request script. It changes nothing. Production
results: **switch ON 254 passed, 0 failed; switch OFF 228 passed, 0 failed**; 13 warnings each (below).

- **Classes 6–12:** every page that opens links to **all seven** class pages, in both modes and both build types.
  - The 13 warnings are pages that link their own class group one or two extra times. For example, `/class-6` links
    Classes 6, 7 and 8 once more than the others, and the Class 10 board and subject pages link Class 10 more.
  - This is the page's own context, and it is identical in both modes.
  - The phone menu opens with every class link.
- **Caching:** every public page sends `Cache-Control: no-store` in both modes, so no shared cache can keep an
  unpublished page.
  - The public data addresses send `no-store`, noindex, nofollow and `nosniff`.
  - Pages and data set no cookies.
- **Internal fields:** the public data contains no database numbers, versions, checksums, authors, reviewers,
  addresses, consent proof or people's details.
- **Correction:** the first version of this script (development run: 28 “failures” per mode) wrongly counted two kinds
  of field as internal:
  - content labels named `id` (all 780 are text such as `hero`, none is a number);
  - the Privacy Policy's visible notice version.

  The script was corrected before the production run, which passed.
- **Home page detail:** with the switch ON, the raw server HTML of `/` contains “Class 12” 4 times against 5.
  - The page as drawn in the browser is identical in both modes: 5 times, word for word.
  - The raw HTML is only streamed in a different order.

### 2f. Admin Console regressions

| Run | Result |
|---|---|
| 5-5 | **60 passed, 0 failed**; accessibility 7 passed |
| 5-6 | **52 passed, 0 failed**; accessibility 4 passed, 1 known item: the `region` finding on the skip link, caused by the Next.js development overlay; to be confirmed outside the overlay in Stage 10 |

### 2g. Production builds and the normal build

- **Builds:** switch ON and switch OFF both built with no errors or warnings. Each was served with `next start` on
  3010 against the test backend.
- **Test builds:** they used the test backend address for `/api` (the cause of C3's 2 API failures). All API checks
  passed.
- **Normal build restored afterwards:** switch OFF, static pages, `/api` pointing at the default `127.0.0.1:8000`.

## 3. Finding for the owner: the side panel on the four newer form pages

- **What:** `/enquiry/student`, `/enquiry/course`, `/enquiry/class` and `/callback-request`.
  - **Present website:** the “Before you start” panel sits **beside the form**, with an h2 heading.
  - **CMS (switch ON):** the panel sits **under the page heading, before the form**, with an h3 heading.
  - The words, points and link are the same.
- **Why:** in Stage 4A-4 the four drafts were given the “Text beside the form” layout (`panel-left`); `/enquiry` uses
  “Form with a side panel” (`panel-right`). C1 filled in the side panel but, as approved, kept every other setting.
- **Effect:** with the switch ON these pages would look different from today and from `/enquiry`. Nothing is broken:
  one h1, no accessibility finding, no sideways scrolling.
- **Not fixed in C6:** the layout is stored in the four development-database drafts. Changing the drawing code
  instead would also change every other page that uses this layout.
- **Options (each needs a separate plan, test-database run, fresh verified backup and approval):**
  - **A:** change the four drafts to “Form with a side panel”. Expected result: 26 of 27 pages identical, `/contact`
    being the timing case.
  - **B:** accept the difference before switching the CMS on.
  - **C:** decide later, with C4.

## 4. Not tested, and why

- **Real screen reader** and an accessibility check outside the Next.js development overlay: Stage 10.
- **Real hosting** (Nginx, HTTPS, the real server and its `/api` routing): Stage 10. Only this laptop was tested.
- **Other browsers and real phones:** only headless Microsoft Edge at 390/820/1366 px.
- **Forms switched on** and the C4 links: deferred (C4).
- **The real development drafts drawn with the switch ON:** they were not drawn directly, because the switch stays
  OFF there. The test database was rebuilt from the same content and put live there instead.
- **Signed-in screens on the development environment:** not needed for C6. They were covered with test accounts on
  the test database (5-5, 5-6).

## 5. Database, settings and files

- **Development database:** not changed. 43 tables and 489 rows before and after (read-only count); 27 pages,
  0 published. No migration was created or applied.
- **Test database:** created and removed by each temporary server.
- **Unchanged:** forms OFF, CMS switch OFF, no settings changed, nothing deployed or pushed, the separate RULINGMIND
  Skills project untouched.
- **Files:** this report is the only project file added.
  - Test scripts and logs are in the session scratchpad, not the project.
  - `frontend/.next` holds the normal switch-OFF build; `tsconfig.tsbuildinfo` was removed.
