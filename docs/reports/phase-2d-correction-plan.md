# Phase 2D: remaining issues and correction plan (for approval, NOT implemented)

Prepared 2026-12-24 after the owner accepted the verification results as evidence but not Phase 2D as complete.
Planning and read-only checks only: no code, CMS draft, development-database record or migration was changed; no
production build, deployment or push. Each step below needs the owner's approval before it starts.

## C1. The four form pages (fixes the 4 failed “one h1” browser checks)

**Cause of the 4 failures.** The CMS drafts of `/enquiry/student`, `/enquiry/course`, `/enquiry/class` and
`/callback-request` hold only the form section. On the website the main heading (h1) is the title of the banner
(`CmsPageHero`), and the banner does not exist in the drafts, so the CMS pages have no h1. Adding the banner gives
each page exactly one h1; nothing else on the page is an h1 (the form heading is an h2, the side panel heading an h2).

**Proposed section order for every page:** 1. banner `hero` (new, layout “artwork”) → 2. the existing form section
(four empty fields filled) → 3. closing band `cta_band` (new, copied from `/enquiry`). SEO title and description,
breadcrumb (already in each draft), path, kind and every other field of the form section stay unchanged. Saved as a
new version of each draft (earlier versions kept and restorable; audit records field names only); the pages stay
unpublished. All wording is the present website wording (`frontend/src/content/pages/forms.ts`, `enquiry.ts`), marked
*draft* as everywhere else. No uploaded image; the illustrations are built in and allowed by the CMS.

| Page | Main heading (h1, the banner title) | Banner eyebrow, introduction, highlights | Illustration | Form-section eyebrow |
|---|---|---|---|---|
| `/enquiry/student` | “Send a student enquiry” | “Enquiry”; “Ask about any class from 6 to 12. The form asks for the contact details of a parent or guardian, not the student's own.”; “Classes 6–12”, “Parent or guardian contact”, “No place reserved” | `admissions` | “Enquiry” |
| `/enquiry/course` | “Ask about a course” | “Enquiry”; “If you are not sure which course, choose “Not sure yet”.”; “Classes 6–12”, “No place reserved” | `programmes` | “Enquiry” |
| `/enquiry/class` | “Ask about a class” | “Enquiry”; “Any class from 6 to 12: Foundation, Excel and Aspire.”; “Classes 6–12”, “No place reserved” | `teaching` | “Enquiry” |
| `/callback-request` | “Callback request” | “Contact”; “Leave a name, a mobile number and the time of day you prefer for a call.”; “Classes 6–12”, “No place reserved” | `contact` | “Contact” |

Banner buttons on every page: “Go to the form” → `#<form>-form` (the form section's own anchor) and “See the
programmes” → `/programmes`. Pattern “waves”.

**Side panel (the same on all four):** heading “Before you start”; points “Every class, 6 to 12” — “Choose the
student's class; the programme is set automatically.” (icon book); “No place is reserved” — “An enquiry does not
guarantee admission or enrolment. Fees and schedules are awaiting approval.” (icon clipboard); “Only what is needed” —
“Do not include Aadhaar numbers, passwords, payment details or school records.” (icon shield); link “Read the privacy
notice (draft)” → `/privacy-policy#form-privacy`. (The `/enquiry` point “For parents and guardians” is left out, as on
the website.)

**Closing band (the same on all four):** eyebrow “Explore. Achieve. Lead.”; heading “Prefer to read first?”; text “See
what is confirmed for admissions, or read the frequently asked questions.”; buttons “Admissions” → `/admissions`, “FAQ”
→ `/faq`, “Contact” → `/contact`; learning-portal line “Already a student? Continue to the learning portal.” (Student
Login → https://learn.rulingmind.com).

The exact section data is in `phase-2d-form-pages-dry-run.md`.

**How it would be applied (needs approval):** a small management command in the style of Stage 4A-4/4A-6:
dry run first (prints the changes and a fingerprint, writes nothing), then `--apply <fingerprint>` after a fresh,
verified MySQL root backup and media backup. It refuses to run if a draft differs from what the dry run expects (for
example if someone edited it), or if a page is in review; it validates the result with the CMS rules; it saves through
the normal versioning and audit. Tested first on the protected test database. **Development-database records changed:**
4 `cms_page` drafts, 4 new `cms_pagerevision` rows, 4 `audit_auditevent` rows (expected +8 rows, no new table).

## C2. CMS form wording on the public site

**Today:** the published form section of each form page already contains the full wording and the public page API
already sends it (allow-listed), but `PublicForm` takes its words from `frontend/src/content/forms.ts`.

**Proposal (frontend only, CMS mode only):**

1. A pure function `formWordingFromCms(content)` in `frontend/src/lib/cms/` maps the published form section to the two
   shapes `PublicForm` already uses: `FormCopy` (intro, under-18 note, part headings, field labels, help, placeholders,
   wording of the fixed choices, class notice, no-place line, button, success texts) and the common texts (required and
   optional marks, error summary, “Sending…”, status, error and validation messages, privacy checkbox label, link and
   error, anti-spam label). The `{min}`, `{max}`, `{class}`, `{programme}`, `{range}`, `{reference}` placeholders are
   filled exactly as today.
2. `PublicForm` and `FormStatus` get an optional `wording` input; `FormBody` passes the CMS wording when the page comes
   from the public API (`page.live`). With the switch OFF nothing changes (the code wording).
3. Unchanged: field names, which fields exist, required fields, lengths and formats (`definitions.ts`), the class and
   role choices (fixed in code and on the server), the server checks, the CMS-managed choice lists, board, subject and
   course choices from the academic records. The CMS cannot add or remove fields.
4. Only the **published** version is shown; form wording goes through the wording approval and two-person publishing
   that already apply. A form section that misses a required text is refused by the CMS when saved, so the public page
   never needs a code fallback (W12).

**Defect found (must be corrected first):** in all six CMS form drafts the length message “invalidMessageRange” reads
“Use no more than {max} characters.” instead of “Write between {min} and {max} characters.”. Cause: the content export
(`tools/content-export/documents.mjs`, line 447) calls `validation.message("{min}", "{max}")`, and that function only
chooses the “between” wording when `min > 0`, which the text `"{min}"` never is. Today this has no public effect (the
site shows the code wording). If CMS wording were shown, `/contact` and `/enquiry/class` (10–2000 characters) would
tell a visitor who wrote too little “Use no more than 2000 characters.” Correction: fix the export call (code) and the
six drafts (a development-database change: 6 drafts, 6 versions, 6 audit rows; same backup and dry-run procedure as C1).

**Tests:** a unit test that every CMS key reaches the form and every placeholder is filled; the existing backend test
that code and CMS wording match; browser (CMS mode, test database): changed synthetic wording appears after publishing
there and not before, error and status messages, all six forms; switch OFF unchanged.

**Owner decisions:** (a) adopt C2; (b) approve correcting the length message (code + 6 drafts); (c) the privacy
checkbox label and privacy link wording (the privacy notice is a draft); (d) the four empty under-18 notes on the newer
forms; (e) whether the code wording stays as the switch-OFF copy until launch (recommended). Claude writes none of the
privacy, consent or guardian wording.

## C3. A genuine HTTP 404 for unknown CMS addresses

**Why 200 today:** with the switch ON the site shell is rendered inside `<Suspense>` (needed for uncached data with
`cacheComponents`); Next.js sends the prerendered shell first, which fixes the status at 200, and `notFound()` runs
later (Next.js documents this: `node_modules/next/dist/docs/app/api-reference/functions/not-found.md`).

**Plan:** decide in `src/proxy.ts` before rendering.

1. Backend: a small public address `GET /api/public/paths/` → `{"paths": [...]}` (the live page paths only; same
   rules as the site API: no sign-in, GET only, `no-store`, `noindex`). Or reuse `pages` from `/api/public/site/`.
2. Proxy matcher widened to page addresses (everything except `/api`, `/_next`, static files, `/admin` keeps its own
   rules). With the switch OFF the proxy returns at once for public pages (no request, no change).
3. With the switch ON, for a page address (including the internal requests Next.js makes when following a link):
   live core route → passes unchanged; live other path → rewritten to `/custom-pages/<path>` (replaces the fallback
   rewrite in `next.config.ts`, which is removed); not live → rewritten to an address no route matches, so Next.js
   answers with `app/not-found.tsx` and status 404 before streaming. If that rewrite does not give a 404 in this
   Next.js version (to be proven by a test first), the proxy answers a small 404 page itself.
4. Backend not reachable → 503 “not available” with `noindex` and `Retry-After` (no hard-coded fallback, W12).
5. The core-route list lives in one module, with a test that it matches the route folders in `app/(site)`.

**Effect:** valid published routes: same pages, same status 200. Switch OFF: no change in behaviour (pages stay static;
one cheap early return). Navigation: unchanged; links to pages that are not live already show as plain words (W10), from
the same list. Performance (switch ON): one more backend request per page view and per link-follow, about 100 ms on
the test machine; no cache (W2). A short cache in the proxy (for example 10 seconds) would remove most of it but delay
unpublishing by that long: owner decision, default none.

**Tests:** unit tests of the decision (live core, live custom, unknown, unpublished, `/custom-pages`, backend down);
browser in both modes: status 404 for unknown and unpublished addresses, 200 for the 27 pages and a custom page, 503
with the backend stopped, link-follow between pages, everything in the current suites; production build in both modes
(with the owner's permission).

## C4. Links to the four form pages (not added)

None of the 27 pages links to them today. Suitable existing places, using only existing wording (the pages' titles and
banner headings), within the CMS limits (4 buttons per banner or band, 14 links per footer column):

| Where | Proposed link label → address | Room |
|---|---|---|
| Footer, column “Academy”, after “Enquiry” | “Student enquiry” → `/enquiry/student`; “Course enquiry” → `/enquiry/course`; “Class enquiry” → `/enquiry/class`; “Callback request” → `/callback-request` | 8 → 12 of 14 |
| Class 6–12 pages, banner buttons (after “See all programmes”) | “Ask about a class” → `/enquiry/class` | 2 → 3 of 4 |
| `/programmes`, banner buttons | “Ask about a course” → `/enquiry/course` | 2 → 3 of 4 |
| `/admissions`, closing band “Questions about admissions?” | “Send a student enquiry” → `/enquiry/student` | 3 → 4 of 4 |
| `/contact`, closing band “Explore RULINGMIND Academy” | “Callback request” → `/callback-request` | 3 → 4 of 4 |

The class-page and `/programmes` closing bands are full (4 of 4), so they are not proposed. Recommended: add the links
only when the forms are switched on (until then they lead to closed forms). Both copies would change: the website code
(the switch-OFF site) and the CMS drafts of the header/footer area and pages (a development-database change, backup and
dry run as in C1). In CMS mode a link to a form page that is not yet published shows as plain words automatically.

## C5. Database counts: 38 tables / 432 rows → 41 tables / 446 rows

**The difference is the owner-approved work of 2026-12-22, recorded table by table in the read-only snapshots**
(`after-4a4.json`, `after-4a6.json`, `after-4b1.json`, `after-4b4.json`, counted again from those files today):

| Snapshot | Tables | Rows | Changes from the previous snapshot |
|---|---|---|---|
| after 4A-4 (form-page drafts) | 38 | 432 | — (the baseline quoted by the owner) |
| after 4A-6 (Class Enquiry help-text correction) | 38 | 434 | `cms_pagerevision` 31 → 32, `audit_auditevent` 69 → 70 |
| after 4B-1 (migrations `enquiries.0004`–`0006`) | 40 | 444 | new tables `enquiries_enquirynote` and `enquiries_enquiryevent` (empty); `django_migrations` 33 → 36, `auth_group_permissions` 32 → 37, `django_content_type` 36 → 38 |
| after 4B-4 (migration `enquiries.0007`) | 41 | 446 | new table `enquiries_privacyrequest` (empty); `django_migrations` 36 → 37, `django_content_type` 38 → 39 |

432 + 2 + 10 + 2 = 446 rows; 38 + 2 + 1 = 41 tables. Each step had a fresh verified backup
(`rulingmind-academy-db-backups/pre-stage4a6-…`, `pre-stage4b1-…`, `pre-stage4b4-…`) and the owner's approval.

**Migration status (as of the last snapshot, 2026-12-22 15:24):** no `testimonials_*` table exists and the media table
`media_mediaasset` has none of the columns added by `media.0003` (`licence_expires`, `credit_line`,
`default_caption`, `source`): **`testimonials.0001`–`0004` and `media.0003` were unapplied**. Since then no migration
or database change was approved or run by Claude (Stages 5 and 2D used the test database only; the development
database was never connected).

**Current counts: not measured by Claude** (owner rule: Claude does not run database commands). Read-only commands for
the owner, from the `backend` folder in PowerShell (they change nothing):

```
.venv\Scripts\python.exe manage.py showmigrations testimonials media_library enquiries
Get-Content "C:\Users\LENOVO\AppData\Local\Temp\claude\s\610368156599\scratchpad\dev_snapshot.py" | .venv\Scripts\python.exe manage.py shell
```

Expected: no `[X]` for `testimonials 0001`–`0004` and `media_library 0003`; 41 tables and 446 rows (the snapshot script
prints each table and its row count, using SELECT only). Any other number would mean a change outside the recorded
steps and should be investigated before C1.

## C6. Final test plan (after the approved corrections, not before)

1. Protected test database only; temporary servers on 8010/3010, stopped afterwards; one heavy job at a time.
2. Backend: the new tests (C1 command, C2 mapping, C3 paths address), then the **full suite** (about 2 hours): report
   passed, failed, skipped, warnings.
3. Ruff; `npm run check` (TypeScript and ESLint).
4. Browser, switch ON (`run2d.sh`): all 27 pages at 390, 820 and 1366 px; expected: the 4 h1 failures gone (one h1 on
   every page); C2 wording; C3 statuses; custom page, images, testimonials, withdrawal, expiry, unpublishing, preview.
5. Browser, switch OFF (`runoff2d.sh`): all 27 pages word for word as before (the baseline is updated only for approved
   changes such as C4 links); real 404s; keyboard, focus, phone menu, reduced motion.
6. The 27-page comparison (expected 27 of 27 identical after C1, if C4 links are added in both copies).
7. Regression suites 5-5 and 5-6 (Admin Console) if C1/C2 touch shared CMS components.
8. Accessibility: axe on every page in both modes; expected: only the existing items (header logo name, decorative
   numbers, the `/about` list) remain; real screen-reader test stays in Stage 10.
9. Production build, switch OFF and ON: **only with the owner's permission**.

## Order of work proposed

C5 owner read-only check → C1 (fixes the 4 failures) → C2 length-message correction, then C2 → C3 → C4 (when forms are
switched on, or earlier if the owner wishes) → C6. Each step: plan approved → test database → owner backup → apply →
review.

## Status of C1 (2026-12-24): command prepared, NOT run on the development database

- Code: `backend/apps/cms/form_page_sections.py` and the command `manage.py complete_form_pages` (dry run unless
  `--apply --fingerprint <value>`). Tests: `backend/apps/cms/tests/test_form_page_sections.py`, 13 passed on the
  protected test database (pages rebuilt there exactly as in development: Stage 4A-4, then the 4A-6 correction).
- The page values are checked by a test against `frontend/src/content/pages/forms.ts`; the side panel and closing band
  are taken from the `/enquiry` page of the content export, without its “users” point.
- The test-database dry run showed the same before/after as C1 above. Its fingerprint belongs to the test database
  only; the development fingerprint comes from the owner's own dry run there (read-only).
- The apply step: needs that fingerprint; refuses if any of the four drafts changed since the dry run (version
  number, checksum, content), if a page is in review, missing, already completed, or no longer has the expected
  shape; writes only the four drafts (new version + audit entry each); never publishes; never reads or changes the
  forms switch.

## C1 applied to the development database (2026-12-24, owner-approved)

- Backup first: `rulingmind-academy-db-backups/pre-phase2d-c1-2026-12-24` (completion marker present, 41 CREATE TABLE,
  SHA-256 re-checked and equal). Before: 41 tables, 446 rows, 27 pages, 0 published, the four drafts one form section
  each, not in review; `testimonials.0001`–`0004` and `media.0003` not applied; forms switch off.
- Development dry run gave the reviewed fingerprint `75d06185…e8ac82` (the drafts are identical to the test rebuild);
  `complete_form_pages --apply` then saved the four drafts. Nothing published.
- After (read-only): 41 tables, 454 rows (+4 `cms_pagerevision`, +4 `audit_auditevent`, no other table changed);
  each page banner → form → closing band; side panels filled; every other form field, the section settings, SEO and
  breadcrumb unchanged; versions /enquiry/student 2, /enquiry/course 2, /enquiry/class 3, /callback-request 2;
  0 of 27 published; forms switch off; 4 audit entries `cms.content_saved`.
- Not yet run: the browser checks of the four pages in CMS mode (they need the C6 test plan).

## C6 reviewed and accepted (2026-12-25, owner decision)

- **C6 final integrated testing: reviewed and accepted by the owner**, on the basis of the completed test report
  `docs/reports/phase-2d-c6-testing.md`. That report is kept unchanged as the record of the tests.
- **Owner decision: Option B (accepted design variation).** On `/enquiry/student`, `/enquiry/course`, `/enquiry/class`
  and `/callback-request`, with the CMS switch on:
  - the “Before you start” panel is drawn under the page heading, before the form, with an h3 heading;
  - this comes from the “Text beside the form” layout (`panel-left`) the drafts were given in Stage 4A-4;
  - the main Enquiry page (`/enquiry`) and the present website draw the panel beside the form, with an h2 heading
    (“Form with a side panel”, `panel-right`).
  The current layouts of the four pages are **accepted as they are**. The words, points and link are the same in
  both, and each page has one main heading.
- **No database change is required** to make these four layouts match `/enquiry`. None was made, and none is planned
  for this. The four drafts stay as C1 left them.
- **What the decision means for later comparisons:** the 27-page comparison of switch OFF and ON is expected to show
  these four pages as different in the side-panel heading level and the order of their words. This is the accepted
  variation, not a failure.
- **Phase 2D status:**
  - C1, C2, C3 and C6 are accepted; C5 was the owner's read-only check;
  - **C4 remains deferred** until the owner approves opening the forms;
  - Phase 2D as a whole is **not yet marked complete**;
  - Stage 10 has not started.
- Nothing else changed with this record: no application code, no database record, no migration, forms and the CMS
  switch OFF, nothing published, deployed or pushed.
