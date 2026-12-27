# RULINGMIND Academy: final completion audit

**Date:** 2026-12-28. **Type:** read-only audit. Nothing in the project, database, settings or servers was changed;
this report is the only new file.

**Overall result:**
- **On the development laptop, the work is complete.** Every development stage that was planned and approved is
  built and accepted, apart from the items listed in B–E below.
- **Not ready to go live.** The remaining work is owner decisions and content, real-device and screen-reader
  testing, and setting up a staging server, then the live server.

---

## How this audit was done

**Live checks today (read-only):**
- Git:
  - branch and commit log;
  - working tree;
  - comparison with GitHub.
- The development database: table, row and page counts, and migration status, read through Django's development
  settings.
- Backend checks:
  - Ruff lint;
  - `makemigrations --check --dry-run`, which writes nothing.
- The forms switch value in Django's settings.
- Which ports are listening.
- A search of `docs/` for out-of-date status wording.

**Taken from earlier verified results** (each recorded in the named report):
- the full backend test suite;
- the frontend type check and lint;
- the Admin Console audit;
- the browser and accessibility runs.

They were not repeated today, because nothing in the backend has changed since the last full run, and the only
frontend change since then (D1) was checked when it was made.

**Not opened:** `.env` files and secrets.

---

## Live results (2026-12-28)

| Check | Result |
|---|---|
| Git branch | `main` |
| Commits | `0b9bd95` Initial commit → `fbaf041` class-programme lock → `93719b2` picker accessibility fix → `cfc0e14` status documentation |
| Working tree | **Clean** (no uncommitted or untracked files) |
| GitHub | `origin/main` is at `0b9bd95`; local `main` is **3 commits ahead, not pushed**. Repository: public. |
| Tracked environment files | Only the templates `backend/.env.example` and `frontend/.env.example`. No real `.env` file is tracked. |
| Database (development, MySQL 8.0.44) | 43 tables, 502 rows, 43 migrations applied |
| Unapplied migrations | 0 |
| Model changes without a migration | None ("No changes detected") |
| Backend lint (Ruff) | All checks passed |
| Website pages in the CMS | 27; **0 published** |
| Enquiry submissions | 0 |
| Admin accounts | 1 (Super Admin) |
| Forms switch (`ACADEMY_FORMS_ENABLED`) | **OFF** |
| Public CMS switch (`ACADEMY_PUBLIC_CMS`) | **OFF**. The site turns it on only when the value is exactly `on`; it has never been switched on in development. (Its value in the owner's server environment was not read, because that would mean opening `.env`.) |
| Servers | The owner's servers on ports 3000 and 8000 are running and were not touched; no temporary test servers are running |

---

## A. Completed and verified

**Development stages (all accepted by the owner):**
- Phase 1 and Phase 2B Stages 1–9 (Admin Console, CMS, publishing, history and restore).
- Phase 3 academic records:
  - Part A;
  - Part B steps B1–B3;
  - the Classes 6–12 programme lock: Classes 6–8 Foundation, 9–10 Excel, 11–12 Aspire. Committed as `fbaf041`.
- Security:
  - MFA required for every role;
  - two-person publishing.
- Reports R-1 to R-6.
- Stage S0 (documentation).
- Stage 4A (the six forms, built and kept switched off), including 4A-1 and 4A-2.
- Stage 4B (enquiry and privacy-request handling): 4B-1 to 4B-7.
- Stage 5 (testimonials and Media Library): 5-1 to 5-7.
- Form Field Manager FM-1 to FM-6.
- Phase 2D corrections C1, C2, C3 and C6. C5 was the owner's read-only check.

**Stage 10 (checks and hardening):**
- Item 1, accessibility corrections: accepted.
- Item 2, browser security headers: accepted. The Content Security Policy is deliberately in report-only mode.
- Item 3, cache policy: accepted.
- Item 4, shared rate limits in Redis: accepted **for laptop work only** (see D).
- Item 6, dependency scan and the DRF 3.18.3 upgrade: accepted.
- Item 5, speed work PF1–PF8, including Fix A: done as approved. PF3 was tried and rolled back.

**Accessibility fix D1** (the illustration and icon picker button name):
- fixed, tested and accepted on 2026-12-28;
- committed as `93719b2`;
- recorded in `stage-10-item-7-browser-testing.md` §9.

**Frontend (public website):**
- **Pages:** all 27 pages are built and work with the public CMS switch OFF, using the website's own content files.
- **CMS mode:**
  - the CMS connection is built and tested on the protected test database (C6);
  - it stays off until the owner decides otherwise.
- **Latest checks:**
  - type check and lint pass (2026-12-28, after D1);
  - laptop browser round (Item 7) matched the accepted baselines;
  - Escape closes the phone menu (verified 2026-12-27).

**Admin Console:**
- **Final audit (2026-12-27):** all 15 sections pass.
- **Endpoints and links:**
  - all 101 admin endpoints need a signed-in session with MFA, plus the right permission;
  - all 145 admin links and 69 API calls resolve.
- **Publishing safety:**
  - the two-person check runs immediately before every publish;
  - drafts never reach the public website.

**Tests:**
- Last full backend suite: **2,196 passed, 0 failed** (2026-12-27, after the class-programme lock). No backend code
  has changed since.
- Backend lint and migration checks: clean today.

**Documentation:** status lines corrected and committed in `cfc0e14`:
- `architecture.md`: Stage 4A-1, 4A-2, 5-4 closeout, 5-7, Phase 2D, and Stage 10 Items 2–4;
- the reports for FM, Item 2 and Item 3;
- the blank Academics B4 data-entry checklist was added.

---

## B. Pending owner decisions

1. **GitHub:**
   - whether to make the public repository private;
   - whether to push the 3 local commits.
2. **Content for launch** (only the owner can supply these; nothing may be invented):
   - Privacy Policy, Terms and the legal statement;
   - official contact details;
   - fees, schedules and the logo;
   - approval of the draft page wording.
   - The 27 pages stay unpublished until then.
3. **Academics B4, the real class facts.**
   - The owner fills in `docs/reports/academics-b4-data-entry-checklist.md`.
   - A fresh database backup is made first.
   - The facts are then entered in the Admin Console.
4. **A second approver account** (Publisher or Super Admin). The two-person rule needs one before batches, fees or
   pages can be published.
5. **Opening the forms.**
   - Needs an approved privacy notice and approved arrangements for guardian consent; a tick-box alone is not
     treated as valid consent.
   - Phase 2D C4 (links to the form pages) waits for this.
6. **Smaller decisions:**
   - the Next.js instant-navigation warning (Option A or B);
   - the animation-test threshold;
   - housekeeping: the R3 `.pyc` file and the size of `.next/dev`;
   - whether to run the Item 5 closing round;
   - the PF8 slow-query findings;
   - removing the 3 unused tables (`cms_menu`, `cms_menuitem`, `cms_sitesetting`).
7. **N1, keyboard focus in Windows high-contrast mode.**
   - About 55 controls in 34 Admin Console files, and the public board and subject cards, show focus only as a
     shadow ring, which high-contrast mode hides.
   - Needs a read-only investigation, then a decision on a fix.

---

## C. Pending testing

**Accessibility (real assistive technology, done by a person):**
- **Screen readers:**
  - NVDA with Firefox and Chrome;
  - VoiceOver on iPhone and Mac;
  - TalkBack on Android.
  - These cover the 27 pages and the Admin Console, including the picker fixed in D1.
- **Windows high-contrast mode:** this confirms or rules out N1.
- **200 % zoom.**
- **Keyboard checks of the remaining Admin Console sections.** Done so far: login, dashboard and Academic Years.

**Browsers and devices:**
- Firefox; Safari on macOS and iOS.
- At least one low-cost Android phone and one iPhone.
- The owner's real-phone speed check (PF10).

**Already done manually** (2026-12-27, Chrome with phone emulation):
- the phone menu, including Escape;
- no sideways scrolling, and readable text;
- keyboard focus on login, dashboard and Academic Years;
- keyboard use of the public site.
- Recorded in `stage-10-item-7-browser-testing.md` §8.

**Only when the forms are approved to open:**
- the forms end to end;
- error messages and keyboard use;
- tick-box size (L5);
- the C4 links.

**The Admin Console in a production build while signed in:** needs the owner's sign-in.

---

## D. Blocked until domain and hosting

These need a staging server, and then the live server. None of them can be finished on the laptop.

1. **Server set-up (H1):**
   - Nginx and Gunicorn;
   - HTTPS certificate and HSTS;
   - routing `/api/*` to Django;
   - the 6 MB upload limit;
   - keeping `backend/media` private.
2. **Item 4 Linux staging checks:**
   - Redis on Linux with several Gunicorn workers;
   - measuring the real proxy count (`DJANGO_NUM_PROXIES`, which must never be guessed).
   - The plan is in `stage-10-item-4-linux-staging-setup-plan.md`.
3. **Item 7 Part 3:** browser checks on staging.
4. **Security headers on the real host:**
   - confirm them with an external scanner;
   - then decide when to move the Content Security Policy from report-only to enforced.
5. **Shared caches:** confirm that no CDN or Nginx cache keeps pages longer than intended (M2).
6. **Production database version:** MySQL 8.4 LTS is planned and untested.
7. **Load test, and a backup-and-restore drill** on staging.
8. **Real-device speed measurements** on the staging server.

---

## E. Not required yet

- **Phase 2D C4** (form-page links): deferred until the forms open.
- **PF9** (stylesheet split): deferred.
- **The MFA concurrency fix:** documented; needs separate approval.
- **Item 5 closing round:** optional. Each speed step was measured on its own.
- **Removing the unused tables:** needs its own approval and a migration; nothing depends on it.
- **Low accessibility items:**
  - L3 faint decorative numbers: accepted as a WCAG exemption;
  - L4 very small wordmark text: a design choice;
  - L6 reduced styling in old browsers.
- **Publishing the 27 pages, switching on the public CMS, and enabling the forms:** each needs the owner's explicit
  decision and the content in B.

---

## Documentation accuracy

- **Correct and up to date:**
  - `docs/architecture.md`: no "awaiting review" headings remain;
  - the FM, Item 2, Item 3 and Item 7 reports;
  - `phase-2d-correction-plan.md`.
- **Older reports that still carry their original "awaiting review" wording.** Their acceptance is recorded
  elsewhere, so none of this is wrong today. They were not changed, because this audit changes no existing report.

  | Report | Wording | Where the acceptance is recorded |
  |---|---|---|
  | `phase-2d-c6-testing.md` line 3 | "awaiting owner review" | Kept unchanged on purpose as the test record. Acceptance is in `phase-2d-correction-plan.md` and `architecture.md` (C6 accepted 2026-12-25). |
  | `stage-10-item-4-final-review.md` lines 9 and 275 | "ready for owner acceptance" | Laptop acceptance (2026-12-25) is in `architecture.md` §4.13c and the staging plan. |
  | `stage-10-item-4-redis-rate-limiting.md` line 3 | "Awaiting owner review" | Same as above. |
  | `stage-10-read-only-audit.md` line 3 | "awaiting owner review" | An inspection report; its findings were handled by the later Stage 10 items. |
  | `docs/decisions/0003-admin-console-authentication.md` line 5 | "Phase 1 built; awaiting owner review" | The decision itself is marked Accepted. |

  Updating these is optional and needs the owner's approval.

---

## Recommended next steps, in order

1. **GitHub privacy, then push.** Decide whether to make the repository private, then push the 3 local commits.
2. **N1 investigation, then a manual accessibility round.**
   - A read-only N1 investigation first.
   - Then the owner's high-contrast check and an NVDA run.
   - This closes the largest testing gap that needs no server.
3. **Owner content and accounts.**
   - Create the second approver account.
   - Fill in the B4 checklist, then take a fresh backup and enter the facts.
   - Start on the launch content (B2).
   - In parallel, arrange a domain and a staging server, which unblock everything in D.

**What this audit changed:** this new report only. There were no code, database, setting, server or Git changes.
Forms and the public CMS stayed OFF.

---

## Correction note (added 2026-12-28, after the audit)

The Git details above describe the state at the time of the audit. Since then:

- The three commits listed above as pending (`fbaf041`, `93719b2`, `cfc0e14`) were pushed to the existing public
  GitHub repository, with the owner's explicit approval. This was a normal push, not a force-push.
- GitHub `main` is at `cfc0e147a0295de6b0640fca98c7151b2c44785a`.
- This audit report was then committed locally as `1c23e56`. **That commit has not been pushed.**
- The repository remains public.
- No website deployment occurred.

The audit's findings above are unchanged.
