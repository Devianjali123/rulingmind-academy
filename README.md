# RULINGMIND Academy

**Explore. Achieve. Lead.**

The official website and integrated admin panel for RULINGMIND Academy.

| | |
|---|---|
| Website | `academy.rulingmind.com` |
| Admin panel | `academy.rulingmind.com/admin` |
| Learning portal (future) | `learn.rulingmind.com` (Moodle LMS) |

> This project is completely separate from **RULINGMIND Skills** and
> **RULINGMIND Technologies**. It shares no code, databases, credentials or
> deployment with them.

---

## Initial launch scope

- **Class:** Class 10
- **Subjects:** Mathematics, Science
- **Boards:** CBSE, Telangana SSC, AP SSC

All academic content, faculty details, fees and official claims are entered by
authorised staff through the admin panel. Nothing of this kind is hard-coded or
invented in the codebase.

---

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16.5.3 (App Router, Turbopack) + React 19.3.1 + TypeScript 5.9.3 (Node.js v24) |
| Styling | Tailwind CSS 4.3.3 (shared design tokens) |
| Animation | CSS animations only; **no animation library installed**. Motion may be added later only where React animation is genuinely required, with approval |
| Frontend lint | ESLint 10.17.0 (`eslint-config-next` 16.5.3) |
| Backend API | Django 5.2.20 LTS + Django REST Framework 3.18.3 (Python 3.11) |
| Database | MySQL (local: 8.0.44; production target: 8.4 LTS, subject to hosting compatibility) |
| Python MySQL driver | `mysqlclient` 2.2.8 |
| Backend tests and lint | `pytest` 8.4.2, `pytest-django` 4.14.0, `ruff` 0.17.8 |
| Admin panel | Integrated, at `/admin` (Next.js UI backed by staff-only DRF endpoints) |
| LMS (future) | Moodle at `learn.rulingmind.com`, separate platform, connected later |

## Database

| Setting | Value |
|---|---|
| Engine | MySQL (InnoDB) |
| Development database | `rulingmind_academy_dev` |
| Test database | `test_rulingmind_academy_dev` (created and removed automatically by the test runner) |
| Application user | `academy_user@localhost`: privileges only on `rulingmind_academy_dev` and `test_rulingmind_academy_dev`; no global privileges, no `GRANT OPTION` |
| Character set | `utf8mb4` (`utf8mb4_0900_ai_ci`) |
| Schema | Managed by Django migrations; all applied, none waiting (checked 2026-12-21); custom user table `accounts_user`; no `auth_user`. Staff accounts are created only by the project owner |

> **Grant note:** in database-level MySQL grants, `_` is a wildcard. The
> Step 3 test-database grant escapes it (`test\_rulingmind\_academy\_dev`) and
> matches only that exact name. The original Step 2 development grant is
> unescaped and therefore technically slightly wider than intended (very low
> practical risk). It is unchanged; narrowing it is optional, still pending
> the project owner's decision, and done by the owner, not by Claude. All
> future grants must escape `_`. Details:
> [docs/architecture.md §4.4](docs/architecture.md#44-restricted-application-user).

**The Academy never shares a database or credentials with RULINGMIND Skills,
RULINGMIND Technologies or any other project**, even when they run on the same
MySQL server. See [docs/architecture.md](docs/architecture.md) and
[docs/decisions/0001-database-mysql.md](docs/decisions/0001-database-mysql.md).

### Local database setup (run manually as MySQL root)

> **Status: completed by the project owner.** `rulingmind_academy_dev` and
> `academy_user` already exist, and the test-database grant has been applied.
> Do **not** run these scripts again; the steps below are kept for reference
> only.

1. **Pre-check (read-only):** run
   [`database/mysql/00_precheck.sql`](database/mysql/00_precheck.sql).
   Continue **only** if the database does not exist and **no `academy_user`
   account exists on any host** (result: `OK - safe to run ...`).
2. **Create (once):** run
   [`database/mysql/01_create_dev_database_and_user.sql`](database/mysql/01_create_dev_database_and_user.sql).
   MySQL generates the `academy_user` password and shows it **once**.
3. **Test-database grant (Step 3, once):** run
   [`database/mysql/02_grant_test_database.sql`](database/mysql/02_grant_test_database.sql).
   Grants the same privileges on the exact name `test_rulingmind_academy_dev`
   only, so automated tests can create and remove their temporary database.

The pre-check cannot stop the second script by itself, and statements that
complete are not rolled back if a later one fails. Full instructions:
[database/mysql/README.md](database/mysql/README.md).

## Brand colours

| Name | Hex |
|---|---|
| Navy (primary) | `#10264D` |
| Gold (accent) | `#C49A42` |
| White | `#FFFFFF` |

## Design

RULINGMIND Academy is designed as a **premium, modern, animated EdTech brand**,
not a basic template or ordinary coaching-centre website.

- **Public website:** navy-to-blue gradients, gold accent lighting,
  glassmorphism, smooth scroll reveals, interactive cards and elegant
  transitions.
- **Admin panel:** same branding, minimal animation for fast, professional
  operation.
- **Approach:** Tailwind CSS v4 tokens; lightweight CSS animations; mainly
  `transform` and `opacity`. No animation library is installed (Step 4);
  Motion may be added later only where React-based animation is genuinely
  required.
- **Always:** respects `prefers-reduced-motion`, lighter animations on mobile
  and low-powered devices (**4 or fewer logical CPU cores, or 2 GB or less
  memory**), no WebGL / heavy 3D / autoplay video / continuous particles, and
  animations never delay loading or hide content.
- **Images:** abstract on-brand placeholders until approved real Academy
  images are provided.

Full specification: [docs/design-system.md](docs/design-system.md) ·
decision record:
[docs/decisions/0002-animated-design-system.md](docs/decisions/0002-animated-design-system.md).

---

## Repository layout

```
rulingmind-academy/
├── docs/              Architecture, design system and decision records
├── database/mysql/    Local MySQL setup scripts (already run, reference only)
├── backend/           Django + DRF API          (Step 3: implemented)
└── frontend/          Next.js + TypeScript app  (Steps 4–5: foundation, homepage, legal placeholders)
```

See [docs/architecture.md](docs/architecture.md) for the full architecture.

---

## Development status

Development proceeds **one step at a time**; each step is tested before the
next begins.

| Step | Description | Status |
|---|---|---|
| 1 | Basic project foundation (docs, editor and ignore rules) | ✅ Done |
| 1a | Database decision: MySQL (documentation) | ✅ Done |
| 2 | MySQL development database and restricted application user | ✅ Done (run by project owner) |
| 2a | Design system: premium animated EdTech design (documentation) | ✅ Done |
| 3 | Backend skeleton (Django + DRF, custom user, health check, first migration) | ✅ Done: 57 tests passing |
| 4 | Frontend foundation (Next.js + TypeScript, Tailwind CSS v4, design and motion tokens, shared components, CSS animations) | ✅ Done: type-check, lint and build passing |
| 5 | Homepage (static; wording in `frontend/src/content/home.ts`; still `noindex`) | ✅ Done |
| 5 · Batch 1 | Public-site redesign: shared header/footer, illustrations, homepage redesign, `/privacy-policy` and `/terms` placeholders | ✅ Done: type-check, lint, build and browser checks passing; final homepage review pending |
| 5 · Batch 2A | Homepage restructured into 11 sections with compact cards; `/class-10`, `/class-10/cbse`, `/class-10/telangana-ssc`, `/class-10/ap-ssc` | ✅ Done: type-check, lint, build and browser checks passing; **draft wording awaiting review** |
| 5 · Batch 2B | `/about`, `/programmes`, `/subjects/mathematics`, `/subjects/science`, `/teaching-method` (CMS-ready content model) | ✅ Done: type-check, lint, build and browser checks passing; **draft wording awaiting review** |
| 5 · Batch 2C | `/admissions`, `/contact`, `/faq`, `/faculty` (contact details and faculty profiles are labelled placeholders; no forms) | ✅ Done: type-check, lint, build and browser checks passing; **draft wording awaiting review** |
| 5 · Batch 2D | Site-wide review and spacing; programme structure (Classes 6–12) on every relevant page; `/enquiry` form and `/contact` form; draft privacy notice; backend `apps.enquiries` (models, migration, secure API, rate limiting, 52 tests) | ✅ Done: type-check, lint, build, 109 backend tests and browser checks passing; **live submissions OFF pending privacy approval** |
| 5 · Redesign | Modern redesign: Classes 6–12 everywhere (class selector, "Classes" menu, pages `/class-6`…`/class-12`), varied page heroes, tighter spacing, CSS effects, Contact map placeholder, form styling. The "planned class" labels it first used were removed by the owner's decision (December 2026): all seven classes are equally available, with no per-class status | ✅ Done: type-check, lint, build, backend tests and browser checks passing; **draft wording awaiting review** |
| 6 · Admin Phase 1 | Admin Console at `/admin`: sign-in, MFA, five roles, users and roles, audit log, My account | ✅ Accepted 2026-12-19 |
| 6 · Phase 2A | CMS foundation (backend only): pages, revisions, section library, academic tables (empty) | ✅ Accepted 2026-12-19 |
| 6 · Phase 2B, Stages 1–9 | Section library, import of the 23 pages as unpublished drafts, page list, page editor, sections and cards, preview, Media Library, review and publishing, site-wide areas (header, footer, details, contact, search, legal; 5 unpublished drafts) | ✅ Accepted 2026-12-19 to 2026-12-20. **Nothing published** |
| 6 · Phase 3, Part A | Academic records screens (`/admin/academics`): classes, programmes, subjects, boards, courses, academic years, delivery modes, batches, fees | ✅ Accepted 2026-12-20 |
| 6 · Phase 3, history | Version history and restore for academic records (`academics.0002`) | ✅ Accepted 2026-12-20 |
| 6 · Phase 3, Part B | B1 and B3: class setup (`academics.0003`, applied 2026-12-21); B2: board pages for every class and "Update from academic records" | ✅ Accepted 2026-12-21 |
| 6 · Phase 3, B4 | Academic data entry by the owner (checklist provided) | ⏳ Not started: no records entered yet (owner's task, verified facts only) |
| 6 · Security | MFA for all five roles; two-person publishing (decisions D1–D3) | ✅ Accepted 2026-12-21 |
| 6 · Reports R-1 to R-6 | Reports and analytics R1–R7: screens, filters, CSV export, print/PDF, export audit, accessibility and regression checks | ✅ Accepted 2026-12-21 (947 backend tests passing) |
| 6 · Audit | Remaining-project audit (inspection only) and remaining-stage plan | ✅ Plan approved 2026-12-21 |
| S0 | Documentation fixes (this README, `docs/architecture.md`) | 🔍 Done, awaiting owner review |
| 4A | The six forms: General Contact, Student, Parent, Course and Class Enquiry, Callback Request (all six pages exist since Stage 4A-5); forwarded-IP rate-limit fix; forms stay off | 🔍 Decisions D1–D6 approved 2026-12-21. **4A-1** (secure client address, shared form rate limit, hashed cache keys, one-use form tokens; no database change) built and tested. **4A-2** (one submissions table for all six forms; duplicates refused by a database UNIQUE index on the SHA-256 of the form token) built; 1,015 tests passed; migrations `enquiries.0002`/`0003` applied to the development database 2026-12-21 (38 tables). **4A-3** (server side of all six forms; choices from verified academic records) built 2026-12-21 and accepted. **4A-4** (CMS wording for six forms, managed choices, page-preparation command) built 2026-12-21; 1,117 tests passed; four new form-page drafts created and the `/enquiry` and `/contact` drafts corrected in the development database 2026-12-22, all unpublished. **4A-5** (all six public forms and the four new pages, connected to the form API) accepted 2026-12-22. **4A-6** (final checks: accessibility and regression tests, badge contrast and high-contrast focus fixes, the `correct_form_wording` command, which corrected the Class Enquiry draft in the development database 2026-12-22, unpublished) accepted 2026-12-22; open: the new pages' banner wording, the privacy notice for all six forms, and the child and guardian consent decisions. Forms stay off |
| 4B | Enquiry management in the Admin Console (view, search, filter, assign, status, notes, history; no exports, no deletion, no retention clean-up: owner decisions E1–E14, 2026-12-22) | 🔍 **4B-1** (assignment, duplicate link, edit counter, notes and history tables, enquiry permissions for Super Admin and Enquiry Manager: migrations `enquiries.0004`–`0006`) applied to the development database 2026-12-22 (40 tables, 0 enquiries) and accepted. **4B-2** (read-only Admin API: overview, filtered list, search in the request body only, detail with notes and history, audited detail views; no migration) accepted. **4B-3** (actions: status, assignment, add-only notes, manual duplicate links; version check with row locking; history and audit; no migration) accepted. **4B-4** (privacy requests: record, verify by email or mobile on record, second person applies corrections to name, mobile, email, student name only; decline with a reason; retention message; migration `enquiries.0007` applied to the development database 2026-12-22 after a fresh verified backup, 41 tables) accepted 2026-12-22. **4B-5** (frontend enquiry screens: overview counts, list with filters and pagination, search sent in a POST body only, detail; Super Admin and Enquiry Manager only; read-only, no actions yet; no backend or database change) accepted 2026-12-22. **4B-6** (frontend actions on the detail screen: status, assignment, add-only notes, duplicate marks, privacy requests recorded → verified → applied by a second person, or declined; conflicts and errors explained with a reload; no backend or database change) accepted 2026-12-22. **4B-7** (final checks: new 11-test security matrix for every endpoint × role, session expiry, revoked role and CSRF; full suite 1,446 passed; build passed; browser and automated accessibility regressions; no real screen reader available; one fix: a failed security token is now explained correctly) accepted 2026-12-22. ✅ **Stage 4B complete: 4B-1 to 4B-7 accepted by the owner on 2026-12-22.** |
| 5 | Testimonials (consent, source, two-person approval) and media source/licence details | ✅ Accepted 2026-12-23 (5-7 final verification accepted). 5-1 data model, 5-2 Admin API and workflow (with the T8 correction), 5-3 Media Library backend, 5-4 Testimonials screens, 5-5 Media Library screens and 5-6 CMS Testimonials section and R9 report all accepted. Final results (5-7): backend 1,744 passed, 0 failed, 0 skipped, 0 warnings; frontend type check, lint and production build pass; browser suites 5-4 (101/0), 5-5 (60/0), 5-6 (52/0), 5-7 (42/0). **Migrations `testimonials.0001`–`0004` and `media.0003` are prepared and NOT applied to the development database** (each needs a fresh verified MySQL and media backup and separate approval). No testimonial exists on the development database; forms OFF; nothing published. Public testimonial output and public image addresses come in Stage 2D; real screen-reader testing in Stage 10 (docs/architecture.md §4.12g) |
| 2D | Connect the public website to published CMS content | 🔍 Built and verified 2026-12-24, **awaiting the owner's review**. Public read API (`/api/public/site/`, `/api/public/pages/`, `/api/public/media/`: published content only, allow-lists, `noindex`, no data cache), public image addresses checked on every request, CMS rendering of all 27 pages and custom pages behind the master switch `ACADEMY_PUBLIC_CMS`, which **stays OFF**: the public website is unchanged. 23 of 27 pages identical in CMS mode; the 4 form pages need an owner decision (docs/reports/phase-2d-comparison.md). No migration made or applied; nothing published; forms OFF; no real screen-reader test (Stage 10). Final verification 2026-12-24: backend 1,796/0, browser ON 226/4 (form-page headings), OFF 303/0 (docs/reports/phase-2d-verification.md). Details: docs/architecture.md §4.12h |
| 10 | Full checks: accessibility, performance, screen sizes, security headers, production build (with permission). Carried over from Stage 4B: real screen-reader testing (NVDA, JAWS or Windows Narrator) of the enquiry screens; final accessibility verification outside the Next.js development overlay (production build). | ⏳ Pending |
| Launch | Switch forms on, remove `noindex`, deploy | ⏳ Gated: separate owner approval for each |

Public pages so far: `/`, `/about`, `/programmes`, `/class-6`, `/class-7`,
`/class-8`, `/class-9`, `/class-10`, `/class-11`, `/class-12` (all seven
classes equally available), the Class 10 board pages
`/class-10/cbse`, `/class-10/telangana-ssc`, `/class-10/ap-ssc`,
`/subjects/mathematics`, `/subjects/science`, `/teaching-method`,
`/admissions`, `/enquiry`, `/enquiry/student`, `/enquiry/course`,
`/enquiry/class`, `/callback-request`, `/contact`, `/faq`, `/faculty`, `/privacy-policy`
and `/terms` (the last two are **placeholders pending management/legal
review**; `/privacy-policy` also carries a clearly badged **draft** privacy
notice for the forms; no compliance is claimed).

**Public site and Admin Console:** the public pages still read their text
from `frontend/src/content/`. The Admin Console holds the same 23 pages and
five site-wide areas as unpublished drafts, but publishing there does **not**
change the public website: Stage 2D built the connection, and it stays switched
off (`ACADEMY_PUBLIC_CMS`) until the owner decides otherwise.

**Forms (Batch 2D):** the Enquiry and Contact forms post to the Academy's own
Django API and database only (no email, no third-party services, no
analytics, no cookies). Live collection is controlled by
`ACADEMY_FORMS_ENABLED` and is **off by default**: while off, the forms are
shown read-only with a "not open yet" notice and the API answers
`503 {"status": "disabled"}`. Switch it on only after the privacy notice,
retention period and privacy contact are approved. Wording added in Batch 2A is
marked `draft: true` in `frontend/src/content/home.ts` and
`frontend/src/content/class10.ts`, and Batch 2B/2C wording in
`frontend/src/content/pages/`, until approved. Official contact details,
faculty profiles, fees, schedules, eligibility and admission procedures are
**not published**: they appear as clearly labelled "Awaiting approval"
placeholders. The site stays `noindex` until launch is approved.

Git / GitHub will be set up after website development is complete and tested.

---

## Local development

### Backend (Django)

What exists (Step 3):

- Custom user model `accounts.User` (email login, `role` = staff/student,
  emails stored in lowercase and unique).
- `GET /api/health/`: public health check. Returns
  `200 {"status":"ok","application":"ok","database":"ok"}`, or `503` with
  `"database":"unavailable"`. Never exposes credentials, names or errors.
- API secure by default (session authentication, login required, JSON only).
- Split settings: `config.settings.dev` (default for `manage.py`),
  `config.settings.test` (pytest), `config.settings.prod`.

Setup and commands (PowerShell, from `backend/`):

```powershell
cd backend
python -m venv .venv                                # once
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python manage.py check --database default
.venv\Scripts\python -m pytest                      # full test suite
.venv\Scripts\python -m ruff check .                # lint
.venv\Scripts\python manage.py runserver            # http://localhost:8000/api/health/
```

### Frontend (Next.js)

What exists (Step 4): the foundation only (root layout, fonts, design
tokens, shared components, CSS animations, branded 404 page, placeholder
icon). Step 5 adds the homepage (`/`); Batch 1 adds the shared site
header and footer, SVG illustrations and the `/privacy-policy` and `/terms`
placeholders; Batch 2A restructures the homepage into 11 sections and adds
the Class 10 overview and three board pages; Batch 2B adds `/about`,
`/programmes`, the two subject pages and `/teaching-method`. Details: [frontend/README.md](frontend/README.md).

Open the dev site at **<http://localhost:3000>**, not `127.0.0.1`: the
Next.js 16 dev server blocks part of its client script for other origins,
so menus and animations would not work there.

Commands (PowerShell, from `frontend/`):

```powershell
cd frontend
npm install              # once
npm run dev              # http://localhost:3000
npm run typecheck        # route types + TypeScript check
npm run lint             # ESLint
npm run build            # production build
```

`/api/*` is forwarded to Django (`http://127.0.0.1:8000` by default; see
`frontend/.env.example`). Start the Django server too when a page needs the
API. The frontend has no secrets.

### Environment variables (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and fill in the values.
`backend/.env` is local only and excluded from Git. Never commit or share it.

| Variable | Purpose | Secret? |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django signing key (generated locally) | **Yes** |
| `DJANGO_DEBUG` | `True` in development | No |
| `DJANGO_ALLOWED_HOSTS` | e.g. `localhost,127.0.0.1` | No |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | e.g. `http://localhost:3000` | No |
| `DB_NAME` | `rulingmind_academy_dev` | No |
| `DB_USER` | `academy_user` | No |
| `DB_PASSWORD` | `academy_user` password, entered by the project owner | **Yes** |
| `DB_HOST` | `127.0.0.1` | No |
| `DB_PORT` | `3306` | No |
| `DB_CONN_MAX_AGE` | Optional, persistent connection seconds | No |
| `DJANGO_HSTS_SECONDS` | Optional, production only | No |
| `ACADEMY_FORMS_ENABLED` | `False` (default). `True` accepts live Enquiry/Contact submissions: only after privacy approval | No |
| `DJANGO_NUM_PROXIES` | Number of trusted proxies in front of Django that append to `X-Forwarded-For`, used only to find the client for rate limits (default `0`: the header is never read). Never guess it: verify it on the real hosting with the steps in [docs/architecture.md §4.13](docs/architecture.md#413-client-address-and-rate-limits-stage-4a-1) | No |
| `ACADEMY_PRIVACY_NOTICE_VERSION` | Optional; stored with each submission (default `draft-2026-12`) | No |
| `ACADEMY_FORMS_MIN_FILL_SECONDS` / `ACADEMY_FORMS_MAX_TOKEN_AGE` | Optional anti-spam timing (defaults 3 s / 2 h) | No |

- **Custom `.env` loader** (`backend/config/env.py`) instead of
  `django-environ`: values are used exactly as written (no `$` variable
  interpolation, no escapes, no inline comments), so MySQL-generated passwords
  with special characters are never altered. Paste passwords without quotes.
- **Deferred:** `drf-spectacular` (OpenAPI schema) will be added when the
  frontend needs generated API types.

### Tests

**57 tests passing, 0 failed, 0 skipped** (Step 3):

| Group | Tests | Database |
|---|---|---|
| Health endpoint and database check | 12 | none (stubbed) |
| User model configuration | 11 | none |
| `.env` loader | 13 | none |
| Settings safety (MySQL, test-database name guard, secure defaults) | 11 | none |
| User behaviour (create, normalise, case-insensitive uniqueness, superuser, login, inactive users, Telugu `utf8mb4` names, real `SELECT 1`) | 10 | temporary `test_rulingmind_academy_dev` |

Test safety:

- Tests use only `test_rulingmind_academy_dev`, which pytest-django creates
  and removes automatically; the development database is never touched
  (verified with before/after snapshots).
- `config/settings/test.py` refuses any test database name not starting with
  `test_rulingmind_academy_`.
- `backend/conftest.py` checks the live connection (`SELECT DATABASE()`)
  before every database-backed test and aborts the run on any other database.

**Frontend verification (Step 4):** `npm run typecheck`: no errors;
`npm run lint`: no errors or warnings; `npm run build`: compiled
successfully. Smoke test against the production build: `/api/health` through
the Next.js rewrite returned HTTP 200 from Django; `/` returned the branded
404 page; fonts are self-hosted (no requests to Google). Frontend unit tests
(Vitest) will be added with the first pages.

**Batch 1 verification:** type-check, lint and build passing; `/`,
`/privacy-policy` and `/terms` prerendered as static pages. Checked in
headless Microsoft Edge through the DevTools protocol (no extra packages):
desktop 1440 px and phone 360–430 px layouts without horizontal scrolling;
homepage hero 428 px on desktop and 482–560 px on phones; the mobile menu
opens, lists all pages, closes with Escape and returns focus; all scroll
reveals fire; reduced motion hides nothing and stops decorative loops;
`noindex, nofollow` on every page; no cookies, forms or third-party
requests.

**Batch 2A verification:** type-check, lint and build passing; all seven
public routes prerendered as static pages. Headless Edge at 1440, 768 and
390 px: one `h1` per page, no horizontal scrolling, every scroll reveal fires
(homepage 30, `/class-10` 12, each board page 7), phone hero 532 px; FAQ items
open by click, Enter and Space; on board pages the phone menu marks "Class 10"
as current and the breadcrumb marks the board; reduced motion hides nothing
and stops all decorative loops; `noindex, nofollow` everywhere. Internal links
to Batch 2B/2C pages return the branded 404 until those pages exist.

**Batch 2B verification:** type-check, lint and build passing; all twelve
public routes prerendered as static pages. Headless Edge at 1440, 768, 390
and 360 px: one `h1` per page, no horizontal scrolling, every scroll reveal
fires, `noindex, nofollow` everywhere; header and phone menu mark the current
page, the phone menu closes with Escape and returns focus; breadcrumbs on
every page; in-page anchors resolve; reduced motion hides nothing and stops
all decorative loops; no forms, inputs, iframes or cookies. Every internal
link returns 200 except `/contact` (Batch 2C).

**Batch 2C verification:** type-check, lint and build passing; all sixteen
public routes prerendered as static pages. Headless Edge at 1440, 768, 390
and 360 px: one `h1` per page, no horizontal scrolling, every scroll reveal
fires, `noindex, nofollow` everywhere, no duplicate ids. FAQ: 13 questions in
4 topics (5 marked "Awaiting confirmation"); Enter and Space open and close
each question, Tab moves to the next, the focus ring is visible, and topic
links jump to their group. No forms, inputs, iframes, cookies, `mailto:` or
`tel:` links. Header and phone menu unchanged and working (Escape closes,
focus returns). Reduced motion hides nothing and stops all loops. Every
internal link on the site returns 200. Regression check of all earlier pages
at 390 px passed; the homepage FAQ is unchanged.

### Laptop resources

The development laptop has limited RAM (about 4 GB), so the project deliberately
avoids Docker and other heavy local processes, and reuses the MySQL server that
is already installed instead of adding another database service. See the
"Resource constraints" section of the architecture document.
