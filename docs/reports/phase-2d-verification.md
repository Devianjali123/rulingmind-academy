# Phase 2D: final verification and correction review

Made 2026-12-24 at the owner's request, before final acceptance of Phase 2D. Verification and read-only review
only: **the development database was not opened, no migration was applied, no CMS draft was changed, nothing was
published, no form was switched on, the CMS master switch stayed OFF**. Tests ran on the protected test database
and on temporary servers (ports 8010 and 3010) that were stopped afterwards.

## 1. Test results

**Backend, full suite** (one complete run, protected test database): **1,796 passed, 0 failed, 0 skipped, 0 warnings,
0 errors** (1 h 57 min). The content export is current: both tests that failed in the previous full run
(`test_export_matches_the_current_website_files`, `test_out_of_date_export_is_noticed`) pass, first on their own and
then inside this full run.

**Frontend:** `npm run check` (route types, TypeScript, ESLint): passes. **Production build** (normal, switch OFF): passes;
all 27 pages are static, as before Phase 2D. (The switch-ON production build and `next start` check of earlier the
same day also passed: every page 200 with its title and `noindex, nofollow`, no admin addresses, no draft text.)

**Browser, switch ON** (development server on 3010 with `ACADEMY_PUBLIC_CMS=on`, test backend on 8010, all 27 pages):
**226 passed, 4 failed.** The 4 failures are real and not test faults: the four form pages have no main heading,
because their CMS drafts lack the banner (section 3 of `phase-2d-form-pages-dry-run.md`). Covered: status, `noindex,
nofollow`, Student Login only to the learning portal, no Admin Console request, one main heading, no sideways
scrolling at 390 (phone), 820 (tablet) and 1366 px (desktop) on every page; header home-link name; keyboard order,
skip link, focus rings, names; phone menu and Escape; reduced motion; no cookies or local storage; custom page at its
own address with image, public image address, caption and credit, alt text; link to an unpublished page shown as
words; both testimonials and nothing private; no `TST-` code in the API or page; not-found pages with `noindex`;
`/custom-pages` refused (404); draft and preview parameters ignored; admin preview needs sign-in and its API refuses
visitors; withdrawal, expired licence, unpublishing and an unpublished header take effect at once; no script errors.

**Browser, switch OFF** (the same, without the switch): **303 passed, 0 failed.** Every one of the 27 pages has the
same title, description, robots tag, main heading and every line of text as the snapshot taken before Phase 2D
(only the form-status line may differ, because that snapshot had no backend; every form now shows “Online submissions
are not open yet”); Student Login only to the learning portal; no request to the CMS public API or the Admin Console;
images load; no sideways scrolling at 390, 820 and 1366 px; the same header and footer on every page, with the
“current section” marker exactly where it was before; keyboard, skip link, focus rings, phone menu, reduced motion; no
cookies; unknown addresses and the CMS custom page give a **real 404** with the not-found page; `/custom-pages`
404; admin preview needs sign-in; no script errors.

**Test-script faults corrected in this verification** (all in the temporary test scripts, none in the website):
the `/faq` Student Login check counted an in-page question link (now ignores links within the same page); the
three withdrawal checks used a sign-in that had expired after 30 minutes (now signs in fresh); the keyboard check
started its Tab walk inside the main content (now from a fresh page); the new switch-off header check did not allow
for the “current section” marker (now compared without it, and the marker compared with the earlier snapshot).

**27-page comparison** (switch ON against switch OFF, both from this verification): **23 of 27 identical** in title,
description, robots, main heading, every line of text, headings and their order, illustrations and images, header,
footer and navigation. The 4 form pages: the form is identical and closed; the banner, main heading, side panel and
closing band are missing (details in `phase-2d-comparison.md` and the dry run). The 27 imported pages contain no
uploaded photographs (only built-in illustrations), so image delivery was tested on the synthetic custom page.

## 2. Form wording: hard-coded or CMS-managed

**Where the words shown to visitors come from today (switch OFF and switch ON alike):**

| Text | Where it lives | Shown on the public website from |
|---|---|---|
| Field labels, help lines, placeholders, part headings (legends) | `frontend/src/content/forms.ts` **and** the CMS form section (`fieldText`, `groups`) | the code |
| Intro line above a form, the under-18 note (`minorNote`) | `forms.ts` and CMS (`formIntro`, `minorNote`) | the code |
| Status messages (“Checking form availability…”, “Online submissions are not open yet”, “The form is temporarily unavailable”), error and validation messages, “Required”/“optional”, “Sending…” | `forms.ts` (`formCommon`) and CMS (`messages`) | the code |
| Privacy checkbox label, its link and its error message | `forms.ts` and CMS (`messages.privacyLabel` …, `privacyLink`) | the code |
| Send button, success title and text, “Send another request”, class notice, “no place reserved” line | `forms.ts` and CMS (`submitLabel`, `success*`, `classNotice`, `noGuarantee`) | the code |
| Class choices (“Class 6 · Foundation” …) and “I am” choices | fixed in code by design (matched to the server); the CMS refuses changes (test `test_class_and_role_wording_is_fixed`) | the code |
| Topic and callback-time lists | CMS-managed lists (published form page), starting lists in `forms.ts` | the starting lists while the forms are off; the published CMS lists once forms are on (`/api/forms/options/`) |
| Board, subject and course choices | the academic records | the academic records (once forms are on) |
| Field rules (required, lengths, mobile format) | `frontend/src/components/forms/definitions.ts` and the Django API | the code; the server checks again |
| The banner, side panel and band around the four newer forms | `frontend/src/content/pages/forms.ts`; **not** in their CMS drafts | the code (see `phase-2d-form-pages-dry-run.md`) |

The form components themselves contain no wording (checked: no literal sentence in `PublicForm.tsx`, `fields.tsx`,
`FormStatus.tsx`, `useFormSubmission.ts`, `choices.ts`). The code copy and the CMS copy are kept identical by the
backend test `test_the_website_forms_use_the_wording_of_the_cms_drafts`.

**What this means:** an editor can already change form wording in the Admin Console (it is saved, versioned and goes
through two-person publishing), but the public website would not show the change: in CMS mode the page shows the
CMS sections around the form, and the form itself (`PublicForm`) still takes its words from the code.

**What can safely become CMS-managed (not built; needs the owner's decision):** the display text of the form —
labels, help lines, placeholders, legends, intro line, status, error and validation messages, button and success
text — could be read from the *published* form section in CMS mode, with the code copy kept for switch OFF. This
changes only words on screen. The field rules, field names, the class and role choices and everything the server
checks stay in code. The privacy checkbox label and the under-18 note are consent-related wording: they should stay
exactly as they are until the owner approves the privacy notice and consent wording; no wording is proposed here.

**Owner decisions:** (1) whether form wording should be CMS-managed on the public site before launch (a code change in
a later stage); (2) the consent and guardian wording (`minorNote` is empty on the four newer forms; the privacy
notice is a draft) — not written by Claude.

## 3. Not-found pages in CMS mode: why HTTP 200

**Current implementation.** With the switch ON, `app/(site)/layout.tsx` renders the site inside
`<Suspense><CmsShell>`: the shell needs the published header and footer, which are uncached data, and with
`cacheComponents` such data must be inside a Suspense boundary. Next.js therefore sends the prerendered shell first —
which **starts the response with status 200** — and only then the page, which calls `notFound()` for a path that is
not published (core routes through `CmsOr`, other paths through the fallback rewrite to
`app/(site)/custom-pages/[...path]`). After streaming has started the status cannot change; Next.js renders the
not-found page and adds `<meta name="robots" content="noindex">`. This is documented Next.js behaviour
(`frontend/node_modules/next/dist/docs/app/api-reference/functions/not-found.md`: “The response starts streaming from the `<Suspense>`
boundary before `notFound()` runs, so it keeps its `200` status. Next.js adds a `noindex` tag.”). Search engines may
call this a “soft 404”; the noindex keeps the page out of results. With the switch OFF nothing changes: unknown
addresses give a real 404 (checked in the switch-off browser run).

**Is a safe correction possible?** Yes, by deciding before rendering starts, in `src/proxy.ts`:

1. In CMS mode only, the proxy asks the backend for the list of live page addresses (the `pages` list the site API
   already sends, or a smaller address made for it).
2. A live core route passes through unchanged; a live custom page is rewritten to `/custom-pages/...` (this replaces
   the fallback rewrite in `next.config.ts`); any other address is rewritten to an address that matches no route,
   so Next.js answers with its not-found page and a **real 404** before any streaming.
3. If the backend cannot be reached, the proxy answers 503 “not available” (no hard-coded fallback, W12).

**Effect on existing routes:** none with the switch OFF (the proxy does nothing extra when the switch is off). With the
switch ON: one more request to the backend for each page view (about 100 ms on the test machine, no cache, W2), and
the not-found page would become Next.js's normal 404 page instead of the streamed one. Admin, API and image
addresses are not affected (outside the proxy's page matcher).

**Recommendation:** implement this proxy check as a small, separate step before the switch is ever turned on, with its
own tests (status 404 for unknown and unpublished addresses, 200 for live ones, 503 without backend, unchanged
switch-off behaviour). Not built now: it changes how every CMS-mode page request is routed and adds a request per
page, so it needs the owner's approval. Until then, CMS mode answers unknown pages with the not-found page, `noindex`
and status 200.

## 4. Security verification

| Requirement | Result | Evidence |
|---|---|---|
| Public API sends published content only | ✅ | tests `test_a_published_page_sends_its_published_version_never_the_draft`, `test_the_published_version_not_the_draft_of_an_area`, `test_missing_unpublished_and_malformed_paths_give_the_same_not_found`; browser: `/about` shows the published title, not the newer draft; draft and preview parameters ignored |
| No `TST-…` codes | ✅ | neutral labels `t1`, `t2` …; test asserts no reference in the answer; browser: none in the API answer or page HTML |
| No consent details, notes or staff information | ✅ | allow-lists; tests `test_no_internal_details_leave`, `test_only_testimonials_that_may_be_shown_now_with_nothing_private`, `test_a_signed_in_administrator_gets_exactly_what_a_visitor_gets` |
| Image eligibility checked on every request | ✅ | 18 media test functions, 28 test cases (draft-only, hidden, unpublished, old version, binned, expired, withdrawn, under-18, 304 only after the check); browser: withdrawal and expiry take effect at once |
| Expired-licence images hidden, not deleted | ✅ | `test_an_expired_licence_hides_the_image_without_binning_or_deleting_it` |
| Original uploads private | ✅ | no address for the original or `full` size; `test_the_private_media_folder_is_not_reachable_from_the_web`, `test_other_sizes_and_malformed_addresses_are_not_found`; Django serves no media folder (`config/urls.py`) |
| All six forms OFF | ✅ | `ACADEMY_FORMS_ENABLED` defaults to off (`config/settings/base.py`); every form page shows “Online submissions are not open yet” in both browser runs. `.env` was not read (owner rule), so its value there was not checked by Claude |
| CMS master switch OFF | ✅ | on only with `ACADEMY_PUBLIC_CMS=on`, set by no project file; the build in place was made without it; switch-off run: no request to the CMS API |
| Public pages unpublished, no testimonial published | ✅ | no publish action run outside the test database; development database not opened (section 5) |
| Private preview not public | ✅ | browser (both modes): preview without sign-in goes to the sign-in page; preview API 401/403; test `test_private_admin_apis_stay_closed_to_visitors` |
| `noindex, nofollow` forced | ✅ | every API answer has `X-Robots-Tag: noindex, nofollow`; every page has the robots meta tag in both modes; not-found pages `noindex` |
| No tracking or analytics | ✅ | no analytics, tag manager or third-party script in `frontend/src`, `next.config.ts` or `package.json`; no cookies, nothing in local storage (browser) |

## 5. Database and migrations

- **Development database:** not opened during Phase 2D or this verification (no connection, no query, no command;
  the owner's rule: Claude does not run database commands). Its counts can therefore not be re-checked by Claude; the
  last counts verified by the owner are **41 tables, 446 rows**. Nothing in Phase 2D writes to it: every test and
  browser run used the protected test database `test_rulingmind_academy_dev`, which the test servers remove at the
  end (“test database removed” in every run log).
- **Migration files:** no migration file was created during Phase 2D (no file in any `migrations` folder is newer
  than the start of Phase 2D). `testimonials.0001`–`0004` and `media_library.0003` exist as prepared files.
- **Applied or not:** whether a migration is applied is recorded in the development database itself, which Claude
  did not open. No `migrate` command was run against it. The owner can confirm read-only with
  `python manage.py showmigrations testimonials media_library` (lists, changes nothing); expected: the four
  testimonial migrations and `media_library.0003` without `[X]`.
- **Pages and testimonials:** nothing was published by Claude (no publish action was run outside the test database);
  the testimonial tables do not exist on the development database until their migration is applied, so no
  testimonial can exist there.

## 6. Accessibility

- **Automated checks (axe, WCAG 2.2 AA rules and best practice):** switch OFF: the same findings as before Phase 2D —
  `label-content-name-mismatch` on the header logo link (its name “RULINGMIND Academy: home” does not contain the
  visible text “R RULINGMIND Academy”), `color-contrast` on faint decorative numbers on `/`, `/admissions` and
  `/subjects/mathematics`, `definition-list`/`dlitem` on `/about`. Switch ON: the same, plus **`page-has-heading-one`
  on the four form pages** (fixed by the dry-run proposal). No other new finding.
- **Missing headings:** only the four CMS form pages (no h1). Every other page has exactly one main heading in both
  modes.
- **Keyboard:** the first Tab reaches a visible skip link, which moves focus to the main content; Tab then reaches the
  header logo, the menu and Student Login (both modes).
- **Focus visibility:** every focused control on the walk showed a focus ring and had a name (both modes).
- **Contrast:** only the decorative numbers above (existing; Stage 10).
- **Responsive text and layout:** no sideways scrolling on any of the 27 pages at 390, 820 and 1366 px (both modes);
  the phone menu opens with all seven class links and closes with Escape.
- **Reduced motion:** honoured (the site switches to its reduced-motion mode when the browser asks for it).
- **Screen readers: not tested.** No real screen-reader test (NVDA, JAWS, Narrator, VoiceOver) was done; this
  remains in Stage 10, with the accessibility check outside the development overlay.

## 7. The six forms, form by form

All wording below is in `frontend/src/content/forms.ts` (marked *draft*) and, with the same words, in the form
section of each form page's CMS draft. **On the public website it is shown from the code** (point 2). Common to all six
(`formCommon` in code, `messages` in the CMS): “Required”, “optional”, the error summary, “Sending…”, the three
status messages, eight server error messages, five validation messages (name, mobile, email, choice, message length),
the privacy checkbox label, its link and its error, and the hidden anti-spam field label.

| Form (page) | Labels | Instructions | Help and placeholders | Choices |
|---|---|---|---|---|
| Parent Enquiry (`/enquiry`) | Parent/Guardian name, Mobile number, Email address, Student's name, Class, Programme, Board, Subject, Message; parts “Parent/Guardian details”, “Student and programme details” | intro “For parents and guardians. Fields marked Required must be completed.”; under-18 note (existing wording); class notice; “Sending an enquiry does not reserve a place …” | mobile “10-digit Indian mobile number.”, “98765 43210”; programme “Set automatically from the class.”; message “Up to 1000 characters.”; “Select a class/board/subject” | classes fixed in code; board and subject from the academic records |
| General Contact (`/contact`) | Your name, I am contacting as, Email address, Mobile number, Subject, Message; parts “Your details”, “Your message” | intro “Fields marked Required must be completed.”; under-18 note “Students under 18: please ask a parent or guardian to contact the Academy.” | mobile help; message “Between 10 and 2000 characters.”; “Select a subject” | role fixed in code; **topics CMS-managed** (`contactTopics`) |
| Student Enquiry (`/enquiry/student`) | Student's name, Class, Programme, Board, Subject, Message, Parent/Guardian name, Parent/Guardian mobile number, Parent/Guardian email address; parts “Student details”, “Parent/Guardian contact details” | no intro; **under-18 note empty** (awaiting the owner); class notice; no-place line | as above | classes fixed; board and subject from the academic records |
| Course Enquiry (`/enquiry/course`) | Your name, I am, Mobile number, Email address, Course, Class, Programme, Message; parts “Your details”, “Course details” | no intro; **under-18 note empty**; class notice; no-place line | as above | role and classes fixed; courses from the academic records (“Not sure yet” included) |
| Class Enquiry (`/enquiry/class`) | Your name, I am, Mobile number, Email address, Class, Programme, Board, Message; parts “Your details”, “Class details” | no intro; **under-18 note empty**; class notice; no-place line | message “Between 10 and 2000 characters.” | role and classes fixed; board from the academic records |
| Callback Request (`/callback-request`) | Your name, Mobile number, Preferred time for a call, Class, Programme, Topic; parts “Your details”, “About the call” | no intro; **under-18 note empty**; class notice; no-place line | mobile help | classes fixed; **callback times and topics CMS-managed** (`callbackTimes`, `callbackTopics`) |

Send buttons: “Send enquiry” (four forms), “Send message” (contact), “Request a callback”. Success messages: a title
per form, the reference sentence and “Send another …”. Field rules (required fields, lengths, mobile format) are in
`frontend/src/components/forms/definitions.ts` and are checked again by the Django API.

**Hard-coded (code only on the public site):** every label, instruction, help line, placeholder, status, error and
validation message above. **CMS-managed today and used on the public site:** the three managed choice lists (once
forms are on; until then the starting lists in code), and board, subject and course choices from the academic
records. **Stored in the CMS but not yet shown publicly:** the same wording in each form section (kept identical by a
test). **Can safely become CMS-managed:** all display text, except the consent-related items below. **Owner
decisions:** whether to show the CMS copy publicly; the privacy checkbox label and privacy link wording (privacy
notice still draft); the four empty under-18 notes (no wording written by Claude).

## 8. All 27 pages

Publication status: **all 27 are unpublished drafts** in the development database according to the owner's last
verified record (2026-12-22: 27 pages, 0 published); Claude did not open the database and published nothing.
Routing: each page has its own route file in `frontend/src/app/(site)/`; with the switch OFF it shows the code
page, with the switch ON the published CMS page at the same address. Uploaded images: **none** on any of the 27 pages
(the drawings are built-in illustrations, listed below; class, board and home pages draw their own artwork).
“In header/footer”: linked from the site header (H) or footer (F) today.

| Page | CMS draft (kind, sections) | Comparison (switch ON vs OFF) | Missing in the CMS page | Illustration | In H / F |
|---|---|---|---|---|---|
| `/` | home: 11 sections | identical | nothing | own artwork | H / – |
| `/about` | standard: 7 sections | identical | nothing | about | H / F |
| `/admissions` | standard: 6 sections | identical | nothing | admissions | – / F |
| `/callback-request` | form (4A-4 draft): 1 section | different (form identical) | banner (with breadcrumb and main heading), eyebrow, side panel, closing band: see dry run | none (proposed: see dry run) | – / – |
| `/class-6` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-7` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-8` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-9` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-10` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-10/ap-ssc` | board: 5 sections | identical | nothing | own artwork | – / F |
| `/class-10/cbse` | board: 5 sections | identical | nothing | own artwork | – / F |
| `/class-10/telangana-ssc` | board: 5 sections | identical | nothing | own artwork | – / F |
| `/class-11` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/class-12` | class: 4 sections | identical | nothing | own artwork | H / F |
| `/contact` | form: 8 sections | identical | nothing | contact | H / F |
| `/enquiry` | form: 3 sections | identical | nothing | admissions | – / F |
| `/enquiry/class` | form (4A-4 draft): 1 section | different (form identical) | banner (with breadcrumb and main heading), eyebrow, side panel, closing band: see dry run | none (proposed: see dry run) | – / – |
| `/enquiry/course` | form (4A-4 draft): 1 section | different (form identical) | banner (with breadcrumb and main heading), eyebrow, side panel, closing band: see dry run | none (proposed: see dry run) | – / – |
| `/enquiry/student` | form (4A-4 draft): 1 section | different (form identical) | banner (with breadcrumb and main heading), eyebrow, side panel, closing band: see dry run | none (proposed: see dry run) | – / – |
| `/faculty` | standard: 5 sections | identical | nothing | faculty | – / F |
| `/faq` | standard: 4 sections | identical | nothing | faq | – / F |
| `/privacy-policy` | legal: 4 sections | identical | nothing | own artwork | – / F |
| `/programmes` | standard: 5 sections | identical | nothing | programmes | H / F |
| `/subjects/mathematics` | subject: 6 sections | identical | nothing | mathematics | H / F |
| `/subjects/science` | subject: 6 sections | identical | nothing | science | H / F |
| `/teaching-method` | standard: 5 sections | identical | nothing | teaching | H / F |
| `/terms` | legal: 3 sections | identical | nothing | own artwork | – / F |

The four form pages are **not linked from any of the 27 pages** (checked in the switch-off snapshot: no link to
them anywhere); they are reached only by their address. This is how the present website already works (Stage
4A-5), not a Phase 2D change; linking them is an owner decision, best taken when the forms are switched on.

## 9. Commands and tests run in this verification (2026-12-24)

All with `backend/.venv/Scripts/python.exe` and `PYTHONUTF8=1`; browser tests in headless Microsoft Edge.

| What | Command | Result |
|---|---|---|
| Export current | `pytest apps/cms/tests/test_import.py::test_export_matches_the_current_website_files ::test_out_of_date_export_is_noticed` | 2 passed (run twice) |
| Full backend suite | `python -m pytest -q -p no:cacheprovider -rfEsw` (10:42–12:39) | 1,796 passed, 0 failed, 0 skipped, 0 warnings |
| Ruff | `ruff check .` and `ruff format --check .` | all checks passed; 232 files formatted |
| TypeScript and ESLint | `npm run check` (`next typegen && tsc --noEmit`, then `eslint`) | passed: 0 TypeScript errors, 0 ESLint errors or warnings (run again after this request) |
| Browser, switch ON | `run2d.sh` → test backend `testserver2d.py` on 8010, `next dev -p 3010` with `ACADEMY_PUBLIC_CMS=on`, `drive2d.mjs` | 226 passed, 4 failed |
| Browser, switch OFF | `runoff2d.sh` → the same without the switch, `driveoff2d.mjs` (run twice; first run 301/1 from the header-check fault, then fixed) | 303 passed, 0 failed |
| 27-page comparison | `compare2d.py off-full.json cms.json` | 23 of 27 identical |
| Dry run | `formpages_dryrun.py` (reads repository files only) | 4 proposals; all wording found in `forms.ts` |
| Static checks | searches of the source for tracking code, the switch and forms defaults, media serving, migration files | see sections 4 and 5 |

The test scripts are kept in the session's temporary folder (not in the project).

## 10. Not run, and why

- **Production build in this round: NOT RUN.** The owner asked for permission before any resource-heavy build. The
  last production build (normal, switch OFF) ran earlier on 2026-12-24 during this verification, before that
  instruction, and passed (all 27 pages static); no code has changed since (last code change 08:43).
- **Real screen-reader test: NOT RUN** (Stage 10).
- **Development database checks: NOT RUN by Claude** (owner rule; read-only command for the owner in section 5).
- **Browser regression suites 5-5 and 5-6: not run again** in this verification; they passed earlier the same day
  (60/0 and 52/0) and the Admin Console code has not changed since.
- **The full suites were not repeated** after this request: the code has not changed since they ran (only
  documentation), so a repeat would test the same code.
