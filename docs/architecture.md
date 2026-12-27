# RULINGMIND Academy — Architecture

*Explore. Achieve. Lead.*

Status: **Approved foundation plan (Phase 1).** Items marked *Pending decision*
are not yet confirmed and must be resolved before the step that needs them.

---

## 1. Purpose and scope

RULINGMIND Academy is a standalone website with an integrated admin panel.
The initial launch covers **Class 10 Mathematics and Science** for the
**CBSE, Telangana SSC and AP SSC** boards. A separate Moodle learning portal
will be connected later.

### Separation from other RULINGMIND projects

This project is **completely independent** of RULINGMIND Skills and RULINGMIND
Technologies:

- separate codebase and (later) separate Git repository;
- **separate MySQL databases and a separate MySQL user**: the Academy never
  shares a database, schema, database user or password with any other project
  (see [section 4](#4-database--mysql));
- separate secrets, environment files and admin accounts;
- separate deployment.

### Content rule

Academic content, faculty details, fees and official claims are **never
invented or hard-coded**. They are stored in the database and entered by
authorised staff through the admin panel. Any temporary placeholder text in the
UI must be clearly labelled as a placeholder.

---

## 2. Domains

| Domain / path | Serves |
|---|---|
| `academy.rulingmind.com` | Public website (Next.js) |
| `academy.rulingmind.com/admin` | Integrated admin panel (Next.js UI) |
| `academy.rulingmind.com/api/` | REST API (Django REST Framework) |
| `learn.rulingmind.com` | Moodle LMS (future, separate platform and server) |
| `staging.academy.rulingmind.com` | Staging / pre-production (future) |

---

## 3. High-level architecture

```
                       academy.rulingmind.com
                                │
                         ┌──────▼──────┐
                         │    Nginx    │   reverse proxy, HTTPS (production)
                         └──┬───────┬──┘
           / and /admin/*   │       │   /api/*              
                    ┌───────▼──┐ ┌──▼───────────────────┐
                    │ Next.js  │ │ Django REST Framework │
                    │ (Node)   │ │ (Gunicorn)            │
                    └────┬─────┘ └──────────┬────────────┘
                         │  server-side     │  Django ORM (mysqlclient)
                         └──── /api ───────►│
                                     ┌──────▼──────┐
                                     │   MySQL     │  rulingmind_academy_* databases
                                     └─────────────┘

   learn.rulingmind.com ── Moodle LMS (own server, own database) — future
```

### 3.1 Frontend — Next.js + TypeScript

- App Router, TypeScript in strict mode.
- Renders the public website and the admin panel UI.
- Never connects to the database directly; all data comes from the API.
- Server components call the API server-side; client components call
  `/api/...` on the same origin.
- Styling with **Tailwind CSS v4**; animation uses **CSS only**. No animation
  library is installed; **Motion** may be added later only where React-based
  animation is genuinely required, with approval. See
  [section 7](#7-brand-and-design-system) and
  [design-system.md](design-system.md).

#### 3.1.1 Implemented: frontend foundation (Step 4)

Created with `create-next-app@16.5.3` (`--ts --tailwind --eslint --app
--src-dir --empty --disable-git`, telemetry disabled) inside the existing
project as `frontend/`; no nested project and no Git repository.

| Package | Version |
|---|---|
| `next` | 16.5.3 (App Router, Turbopack; Cache Components and Partial Prefetching enabled by the template) |
| `react`, `react-dom` | 19.3.1 |
| `typescript` | 5.9.3 (strict mode, `@/*` → `src/*`) |
| `tailwindcss`, `@tailwindcss/turbopack` | 4.3.3 |
| `eslint`, `eslint-config-next` | 10.17.0, 16.5.3 |
| Node.js / npm | v24.14.1 / 11.11.0 (`engines`: Node ≥ 20.9) |

No other runtime dependencies: no animation, UI-kit or icon library.

**npm scripts** (`frontend/package.json`, name `rulingmind-academy-frontend`):

| Script | Command |
|---|---|
| `dev` | `next dev` (http://localhost:3000) |
| `build` | `next build` |
| `start` | `next start` |
| `lint` | `eslint` |
| `typecheck` | `next typegen && tsc --noEmit` |
| `check` | `npm run typecheck && npm run lint` |

**What exists:**

- Root layout (`src/app/layout.tsx`): self-hosted fonts through `next/font`
  (Plus Jakarta Sans for text, Fraunces for headings), `lang="en-IN"`, title
  template `%s | RULINGMIND Academy`, theme colour navy, **`noindex,
  nofollow`** until launch, a skip link, and an inline script that sets the
  motion mode before first paint.
- Design system (`src/app/globals.css`): Tailwind v4 `@theme` tokens (colour,
  font, radius, shadow, easing, keyframes), motion-timing variables, glass,
  gradient and hover utilities, scroll-reveal styles with a no-JavaScript
  fail-safe, lite and reduced-motion rules.
- Motion mode (`src/lib/motion-mode.ts`): lighter animations (`lite`) for
  4 or fewer logical CPU cores, 2 GB or less memory, small screens and touch
  devices; `prefers-reduced-motion` takes priority (`reduced`); otherwise
  `full`.
- Shared components: `ui/` (`Container`, `Section`, `Button`, `GlassCard`,
  `Eyebrow`, `SkipLink`), `motion/Reveal`, `decor/` (`BackgroundOrbs`,
  `PlaceholderVisual`).
- `src/app/not-found.tsx`: branded 404 page; `src/app/icon.svg`: placeholder
  icon until the official logo is provided.
- `next.config.ts`: `/api/*` rewrite to Django (see
  [section 3.3](#33-same-origin-communication)), `X-Powered-By` header
  removed, AVIF/WebP images.
- `frontend/.env.example`: `BACKEND_INTERNAL_URL`, `NEXT_TELEMETRY_DISABLED`.
  No secrets in the frontend.

**Public pages (built in Step 5 and Batches 1–2D and the redesign; table
updated 2026-12-21 to the current pages).** All seven classes (6–12) are
equally available and presented the same way; Class 10 is so far the only
class with published subjects and boards, so only it has board pages.

| Public route | Page | Content source |
|---|---|---|
| `/` | Homepage, 11 sections in this order: Hero, About, Learning at RULINGMIND Academy, Our Academic Programmes (three programmes, seven classes), Class 10 Curriculum Options, Subjects We Focus On, Our Teaching Approach, How to Get Started, Information for Parents, FAQ Preview, Final CTA | `src/content/home.ts` |
| `/class-6`, `/class-7`, `/class-8`, `/class-9`, `/class-10`, `/class-11`, `/class-12` | One shared class-page template for all seven classes: overview, boards and subjects where published (Class 10 so far; other classes say details follow after approval), undecided details (batches, faculty, fees) shown as "Awaiting approval", the programme band (Foundation 6–8, Excel 9–10, Aspire 11–12), CTA | `src/content/classes.ts`, `src/content/academics.ts` (`components/site/ClassPage`) |
| `/class-10/cbse`, `/class-10/telangana-ssc`, `/class-10/ap-ssc` | Class 10 board pages (the boards published so far): breadcrumbs, subjects for the board, examining-board facts with independence disclaimer, pending notice, other boards, CTA | `src/content/class10.ts` (`boardPages`), `src/content/academics.ts` |
| `/about` | Who we are (approved statement + facts), values with large initials, bento of what is offered now, independence band, "Our story and team" placeholder, CTA | `src/content/pages/about.ts` |
| `/programmes` | "From Class 6 to Class 12" roadmap split into Foundation / Excel / Aspire, every class shown alike and linked to its page; "Every class includes" (online academic support, Andhra Pradesh and Telangana, learning portal); "Programme details" placeholder; CTA | `src/content/pages/programmes.ts`, `src/content/academics.ts` |
| `/subjects/mathematics` | Graph-paper fact tiles, board comparison list, syllabus placeholder, Science companion card, CTA | `src/content/pages/subjects.ts` |
| `/subjects/science` | Dark "lab" fact constellation around an orbit, periodic-table style board tiles headed by the full board names, syllabus placeholder, Mathematics companion card, CTA | `src/content/pages/subjects.ts` |
| `/teaching-method` | Values journey timeline, delivery cards (online, learning portal, Classes 6 to 12), "Teaching method details" placeholder, CTA | `src/content/pages/teaching-method.ts` |
| `/admissions` | Status board "What is confirmed so far": classes 6–12, Class 10 subjects and boards, format, programmes (all equally available) beside a dashed "Awaiting approval" column (fees, schedules, eligibility, procedure); "Choose a class" section; three linked exploration steps; procedure placeholder noting there is no application form and an enquiry is not an application; CTA | `src/content/pages/admissions.ts` |
| `/contact` | 2×2 channel cards for phone, email, address and social media, each "Awaiting approval" (a card shows the value once `status: "published"`); "Academy location" placeholder (no map service); "Send a message" contact form (switched off; shown read-only); quick links to FAQ, Admissions, Programmes; dark Student Login band; privacy note; CTA | `src/content/pages/contact.ts` |
| `/enquiry` | "Send an enquiry": the enquiry form for every class, 6 to 12 (switched off; shown read-only), points for parents and guardians ("no place is reserved", "only what is needed"), links to read first | `src/content/pages/enquiry.ts`, `src/content/forms.ts` |
| `/enquiry/student`, `/enquiry/course`, `/enquiry/class`, `/callback-request` | One form each (switched off; shown read-only) beside a "Before you start" panel; not linked from any menu yet (Stage 4A-5) | `src/content/pages/forms.ts`, `src/content/forms.ts` |
| `/faq` | Topic list (sticky on desktop, chips on phones) beside four accordion groups; unconfirmed answers carry an "Awaiting confirmation" badge; deep links `/faq#q-<id>`; "Question not answered here?" card; CTA | `src/content/pages/faq.ts` |
| `/faculty` | Two subject panels (Mathematics, Science) with "Profiles awaiting approval" slots, no names or photos; dark values band; "Official faculty profiles" placeholder; CTA | `src/content/pages/faculty.ts` |
| `/privacy-policy` | **Placeholder** pending management/legal review | `src/content/legal.ts` |
| `/terms` | **Placeholder** pending management/legal review | `src/content/legal.ts` |
| any other URL | Branded 404 with a link to the homepage | `src/app/not-found.tsx` |

Shared components added for every public page:

| Component | Purpose |
|---|---|
| `site/SiteHeader`, `site/NavLinks`, `site/MobileMenu` | Sticky navy glass header: Home, About, Programmes, Subjects (dropdown: Mathematics, Science), Class 10, Teaching Method, Contact (current page marked with `aria-current`; Subjects is highlighted on `/subjects/*`, Class 10 on `/class-10` and board pages) and Student Login. The dropdown opens on click, Enter/Space or hover and closes on Escape (focus returns), outside click, focus leaving or navigation. The phone menu lists Subjects as a labelled group and closes on Escape, link click, route change and resize. Menu groups are data (`NavGroup` in `content/navigation.ts`) |
| `site/SiteFooter` | Multi-column footer: wordmark, tagline, link columns, Student Login, Privacy Policy, Terms, copyright |
| `site/PageHero` | Compact gradient hero for inner pages, optional illustration slot |
| `site/PendingContent` | Clearly labelled "Awaiting approval" block for unapproved information |
| `site/LegalPlaceholderPage` | Layout of the two legal placeholders |
| `site/SectionHeading`, `site/Wordmark` | Section titles; text wordmark until the official logo exists |
| `illustrations/HeroArtwork`, `SubjectArt`, `BoardMotif`, `Icons` | Abstract SVG artwork and line icons drawn for this site (no stock photos, no board logos) |
| `motion/PauseOffscreen` | Pauses decorative loops while off-screen |
| `decor/FloatingSymbols` | Floating maths/science symbols (hidden on phones, in lite and reduced modes) |
| `site/cards/BoardCard`, `SubjectCard`, `ProgrammeCard` | Compact stretched-link cards: board and subject cards on the homepage and Class 10 board pages; programme cards on `/programmes`, where all three programmes are shown alike |
| `site/Breadcrumbs` | Breadcrumb trail on inner pages (`aria-current="page"` on the last item) |
| `site/FaqList` | FAQ accordion on native `<details>`/`<summary>` (keyboard accessible, no JavaScript) |
| `site/CtaBand` | Navy/gold call-to-action band with internal links and optional Student Login panel |
| `site/BoardPage` | Shared layout of the three board pages |
| `illustrations/ClassTenArtwork`, `BoardHeroVisual` | SVG artwork for the Class 10 and board page heroes |
| `illustrations/AboutArtwork`, `ProgrammesArtwork`, `MathematicsArtwork`, `ScienceArtwork`, `TeachingArtwork` | Batch 2B hero artwork (decorative SVG; loops pause off-screen and stop in lite/reduced modes) |
| `illustrations/registry` (`CmsIllustration`) | Renders an illustration chosen **by name** from content |
| `site/CmsBlocks` | `CmsPageHero`, `CmsCtaBand`, `CmsButton`, `CmsTextLink`, `OrderedSections`: adapters from CMS-shaped content to the shared components |
| `site/SubjectCompanion` | "Also for Class 10" card linking the other subject |
| `illustrations/AdmissionsArtwork`, `ContactArtwork`, `FaqArtwork`, `FacultyArtwork` | Batch 2C hero artwork (checklist, contact channels, Q&A bubbles, lectern; no people or photos) |
| `site/FaqList` (extended) | Optional per-item `id` (deep link) and `status: "awaiting"` badge; the homepage FAQ is unaffected |

**Shared academic data.** `src/content/academics.ts` holds the boards,
subjects, programme bands (Foundation 6–8, Excel 9–10, Aspire 11–12; all
seven classes equally available, with no per-class status) and
the approved independence disclaimer. The three board routes are explicit
folders rather than a dynamic `[board]` segment because `cacheComponents`
(enabled) does not allow `dynamicParams`.

**Draft wording.** Every homepage section in `home.ts` and the Class 10
content in `class10.ts` carry a `draft` flag; Batch 2A wording stays
`draft: true` until approved.

**CMS-ready content model (Batch 2B).** `src/content/types.ts` defines the
shapes the future Admin Dashboard will manage: a page (`CmsPage`) has
`meta`, `breadcrumbs`, a `hero` (eyebrow, title, intro, illustration by
name + alt text, links), `sections` and a `cta`. Every section has `order`,
`published` and `draft`; every card, fact and link inside it has `order`
and `published`; icons and illustrations are referenced by name; links are
`label` + `href` (+ `external`). `sectionOrder()` / `OrderedSections`
render published sections in order, `visible()` does the same for items.
Layouts stay in code; wording, links, icons, artwork, visibility and order
are data, so moving them into the Django database later needs no page
changes. No admin dashboard or database tables are built yet.

**CMS-ready content.** Navigation and footer links
(`src/content/navigation.ts`) and homepage sections (`home.sections`) carry
`order` and `published` fields, mirroring what the future Admin CMS will
manage. The Student Login link always points to
`https://learn.rulingmind.com`; there is no login or sign-up form.

No forms, cookies, analytics or third-party embeds; still `noindex`. All
public pages of the redesign are built; the admin panel UI is not. The footer
"Academy" column links About, Programmes, Teaching Method, Admissions,
Faculty, FAQ and Contact.

**Batch 2C verification:** type-check, lint and build passing (all routes
static). Headless Edge at 1440, 768, 390 and 360 px: one `h1` per page, no
horizontal scrolling, all reveals fire, `noindex, nofollow`, no duplicate ids,
no forms, cookies, `mailto:` or `tel:` links. FAQ accordion: Enter and Space
toggle, Tab order correct, visible focus ring, topic links jump to groups.
Reduced motion hides nothing and stops loops. All internal links return 200.

**Batch 2B verification:** type-check, lint and build passing (all routes
static). Headless Edge at 1440, 768, 390 and 360 px: one `h1` per page, no
horizontal scrolling, all reveals fire, current page marked in the header and
phone menu, breadcrumbs present, in-page anchors resolve, reduced motion hides
nothing and stops loops, `noindex, nofollow`, no forms or cookies.

**Batch 2A verification:** type-check, lint and build passing (all routes
static). Headless Edge at 1440, 768 and 390 px: one `h1` per page, no
horizontal scrolling, all reveals fire (homepage 30, `/class-10` 12, board
pages 7 each), phone hero 532 px, FAQ opens by click, Enter and Space,
reduced motion hides nothing and stops loops, `noindex, nofollow` on every
page.

**Batch 1 verification:** type-check, lint and build passing. Headless
Microsoft Edge driven through the DevTools protocol with Node's built-in
WebSocket (no packages added): layouts at 360–1440 px without horizontal
scrolling; homepage hero 428 px at 1440 px and 482–560 px on phones (decorative
artwork hidden below 640 px); mobile menu, Escape and focus return; all 16
scroll reveals fire; reduced motion hides nothing; `noindex, nofollow`; no
cookies. The dev server must be opened at `http://localhost:3000`; from
`127.0.0.1` Next.js 16 blocks part of the dev client script.

**Verification (Step 4):**

| Check | Result |
|---|---|
| `npm run typecheck` | Passed: no errors |
| `npm run lint` | Passed: no errors or warnings |
| `npm run build` | Compiled successfully; `/_not-found` and `/icon.svg` prerendered as static content |
| Smoke test (`next start` + Django `runserver`, both stopped afterwards) | `/api/health` through the rewrite → HTTP 200 `{"status":"ok","application":"ok","database":"ok"}`; `/` → branded 404 with correct title and `noindex`; fonts self-hosted (0 requests to Google); `/icon.svg` → HTTP 200 |

Backend, database and credentials were not changed in Step 4.

### 3.2 Backend — Django 5.2 LTS + Django REST Framework

- Owns all business logic, validation, permissions and data access.
- Every endpoint lives under `/api/`.
- Public endpoints: `/api/...` (read-only content, enquiry submission, etc.).
- Staff-only endpoints: `/api/admin/...`, protected by server-side permission
  checks (never by the frontend alone).
- OpenAPI schema generated by `drf-spectacular`; TypeScript types for the
  frontend are generated from it with `openapi-typescript`, keeping both sides
  in sync. *Deferred:* `drf-spectacular` is not installed yet; it will be
  added when the frontend needs generated API types (a later step; not
  needed for Step 4).
- **Implemented (Step 3):** API is secure by default (session authentication,
  `IsAuthenticated`, JSON only); public endpoint `GET /api/health/` (see
  [section 4.10](#410-health-check)).
- **Implemented (Batch 2D):** public form endpoints in `apps.enquiries`
  (see [section 4.12](#412-batch-2d-enquiry-and-contact-forms)).

### 3.3 Same-origin communication

Frontend and API are served from the **same domain**:

- **Development:** a Next.js rewrite forwards `localhost:3000/api/*` to
  Django at `localhost:8000/api/*` (*implemented*, Step 4). The rewrite
  always adds Django's trailing slash. Next.js redirects URLs that end in
  `/` to the version without it, so frontend code calls `/api/...`
  **without** a trailing slash (for example `/api/health`) to avoid an extra
  redirect.
- **Production:** Nginx routes `/api/*` to Django and everything else to
  Next.js.

Benefits: no CORS configuration, and authentication can use secure
**httpOnly session cookies with CSRF protection** instead of storing tokens in
browser storage.

---

## 4. Database — MySQL

Decision record: [0001 — Use MySQL as the Academy database](decisions/0001-database-mysql.md).

### 4.1 Versions and driver

| Item | Value |
|---|---|
| Local development server | MySQL Community Server **8.0.44** (already installed, Windows service `MySQL80`, port 3306) |
| Production target | **MySQL 8.4 LTS**, subject to hosting compatibility |
| Storage engine | InnoDB |
| Character set | `utf8mb4` (full Unicode, including Telugu and other Indian scripts) |
| Collation | Server default for `utf8mb4` (`utf8mb4_0900_ai_ci`) |
| Django | 5.2 LTS, `django.db.backends.mysql` |
| Python driver | `mysqlclient` |

MySQL 8.0 has reached end of life and no longer receives security updates. It
is acceptable **for local development only**. Production must run a supported
release (8.4 LTS). Code must not rely on behaviour that differs between 8.0
and 8.4.

### 4.2 Access rule

- Only Django accesses the database, through its ORM.
- Next.js, the browser and Moodle never connect to the Academy database.

### 4.3 Dedicated Academy databases

| Environment | Database | Notes |
|---|---|---|
| Development | `rulingmind_academy_dev` | On the local MySQL 8.0.44 server |
| Automated tests | `test_rulingmind_academy_dev` | Created and destroyed automatically by the test runner |
| Production | `rulingmind_academy_prod` (proposed) | On the production MySQL 8.4 LTS server |

- Every Academy database name starts with `rulingmind_academy_` so it cannot
  be confused with another project's database.
- Databases are created with `CREATE DATABASE` **without** `IF NOT EXISTS`, so
  that creation fails loudly if the name is already taken, rather than
  silently reusing an existing database.
- All databases use `utf8mb4`.

### 4.4 Restricted application user

- The Django application connects as **`academy_user`**, never as `root` or any
  other administrative account.
- `academy_user` is granted privileges **only** on:
  - `rulingmind_academy_dev.*`
  - `test_rulingmind_academy_dev.*` (needed so tests can create and drop their
    own temporary database). **Granted in Step 3** with
    [`database/mysql/02_grant_test_database.sql`](../database/mysql/02_grant_test_database.sql),
    written as `` `test\_rulingmind\_academy\_dev`.* `` so it matches only
    that exact name.
- `academy_user` has **no** global privileges and **no** access to any other
  database on the server.
- `academy_user` connects from `localhost` only in development.
- Production uses its own user and password, distinct from development.
- The MySQL `root` password is used only by the project owner to create the
  database and user. It is never stored in project files.

**Verified grants (Step 3, after `02_grant_test_database.sql`):**

```
GRANT USAGE ON *.* TO `academy_user`@`localhost`
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES, INDEX, ALTER ON `rulingmind_academy_dev`.* TO `academy_user`@`localhost`
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES, INDEX, ALTER ON `test\_rulingmind\_academy\_dev`.* TO `academy_user`@`localhost`
```

No global privileges, no `GRANT OPTION`. `@@GLOBAL.partial_revokes = 0`.

#### Note: `_` is a wildcard in database-level grants

In database-level `GRANT` statements MySQL treats `_` as a single-character
wildcard (and `%` as a multi-character wildcard), unless the character is
escaped as `\_` or `partial_revokes` is enabled.

- The **test** grant is escaped (`test\_rulingmind\_academy\_dev`) and matches
  only that exact name.
- The original **development** grant from Step 2 was written unescaped
  (`rulingmind_academy_dev`). Technically it also matches names such as
  `rulingmindXacademyXdev`. No such database exists and the practical risk is
  very small, but the grant is slightly wider than intended, and MySQL 8.0.35+
  deprecates wildcard matching in grants.
- **Status: unchanged; narrowing it is optional and awaits the project
  owner's decision.** It can be narrowed later with a separately reviewed
  script (revoke the unescaped grant, grant the escaped name).
- **Rule for all future grants** (including production): always escape `_` in
  database names (`` `rulingmind\_academy\_prod`.* ``).

### 4.4.1 Local setup procedure (two steps)

> **Status: completed.** The project owner has run both scripts successfully;
> `rulingmind_academy_dev` and `academy_user` exist. The scripts must **not**
> be run again. This section is kept as a record of how they were created.

The development database and user are created manually by the project owner,
as MySQL `root`, using two scripts in [`database/mysql/`](../database/mysql/):

1. **`00_precheck.sql` (read-only).** Shows whether `rulingmind_academy_dev`
   exists, how many `academy_user` accounts exist **on any host**, their exact
   host values, and an overall `OK` / `STOP` result. Continue only if the
   database does not exist and no `academy_user` account exists on any host.
2. **`01_create_dev_database_and_user.sql` (run once).** Executes
   `CREATE DATABASE` (utf8mb4), `CREATE USER 'academy_user'@'localhost'
   IDENTIFIED BY RANDOM PASSWORD`, and one `GRANT` on
   `rulingmind_academy_dev.*` only, followed by read-only verification
   queries.

Important behaviour:

- The pre-check only **displays** results; it cannot stop or control the
  creation script.
- **SQL commands vs privilege names:** the creation script executes no
  `DROP`, `DELETE`, `TRUNCATE`, `ALTER` or `RENAME` command. `DROP`, `DELETE`
  and `ALTER` appear only as privilege names in the `GRANT`.
- The creation script stops at the first error only when run in batch mode
  (`mysql ... < file`) or in Workbench with "Continue on SQL Script Error"
  off.
- **No rollback:** `CREATE DATABASE`, `CREATE USER` and `GRANT` are permanent
  as soon as each completes; earlier statements are not undone if a later one
  fails.
- No password or password placeholder is stored in any file. MySQL generates
  the password and displays it once.
- The test-database grant was later applied separately in Step 3 with
  `02_grant_test_database.sql` (reviewed, approved and run by the project
  owner as `root`).

Full instructions: [`database/mysql/README.md`](../database/mysql/README.md).

### 4.5 Never share databases or credentials

RULINGMIND Academy and RULINGMIND Skills (and RULINGMIND Technologies) **must
never share databases or credentials**:

- no shared database or schema;
- no shared MySQL user or password;
- no cross-database queries, joins, foreign keys or views;
- no copying of `.env` files or secrets between projects;
- backups, exports and restores cover only `rulingmind_academy_*` databases;
- tooling for this project never connects to another project's database.

The local MySQL 8.0 server may also host other projects' databases. Being on
the same **server** is acceptable in development **only** because each project
has its own database and its own restricted user. In production the Academy
should use its own MySQL server or managed instance.

### 4.6 Connection configuration

Connection details come from environment variables, never from code. Locally
they are read from `backend/.env` (excluded from Git); the committed template
is `backend/.env.example`.

**Environment variables** (names only; values are never documented):

| Variable | Purpose | Secret? |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django signing key (generated locally) | **Yes** |
| `DJANGO_DEBUG` | `True` in development, off in production | No |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated host names | No |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Comma-separated origins (e.g. the Next.js dev server) | No |
| `DB_NAME` | `rulingmind_academy_dev` locally | No |
| `DB_USER` | `academy_user` locally | No |
| `DB_PASSWORD` | `academy_user` password, entered by the project owner | **Yes** |
| `DB_HOST` | `127.0.0.1` locally | No |
| `DB_PORT` | `3306` locally | No |
| `DB_CONN_MAX_AGE` | Optional; persistent connection seconds (dev 0, prod 60) | No |
| `DJANGO_HSTS_SECONDS` | Optional, production only | No |

The database engine is fixed in code (`django.db.backends.mysql`); there is
no `DB_ENGINE` variable. Real environment variables override values in
`backend/.env`.

**Custom `.env` loader instead of `django-environ`.** `backend/config/env.py`
is a small, dependency-free loader. `django-environ` treats a value starting
with `$` as a reference to another variable, which could silently corrupt a
MySQL-generated password containing `$`, `#` or quotes. The custom loader
keeps every value exactly as written: no interpolation, no escape sequences,
no inline comments; only matching outer quotes are removed. This is covered by
automated tests.

Django `OPTIONS` set `charset: utf8mb4` and `connect_timeout: 5`. Strict SQL
mode (`STRICT_TRANS_TABLES`) is required; it is already enabled on the local
server (`django check --database default` passes).

### 4.7 Migration precautions

MySQL **cannot roll back schema changes** (DDL) inside a transaction. If a
migration fails part-way, the changes it already made stay in place and must be
fixed by hand. Precautions:

1. **Keep migrations small**: one logical change per migration; do not mix
   schema changes and data changes in the same migration.
2. **Review before applying**: inspect the SQL with `sqlmigrate` and check for
   missing migrations with `makemigrations --check --dry-run`.
3. **Test first**: the automated test suite builds a fresh test database from
   all migrations before every run, so a broken migration fails there first.
4. **Back up before migrating** any database that holds real data (always in
   production): `mysqldump` of the Academy database only.
5. **Never edit an applied migration**; write a new one instead.
6. **Write reversible data migrations** (provide a reverse function where
   practical).
7. **Production migrations** are applied only after they have passed on
   staging, during a planned window, with a fresh backup.

### 4.8 MySQL behaviour to keep in mind

- **Case-insensitive text comparison** (default collation): values that differ
  only in letter case are treated as equal, including in unique constraints.
  Suitable for emails. For slugs, codes and similar fields, store a normalised
  lowercase value.
- **Index length limit**: indexed `utf8mb4` text columns must stay within
  MySQL's key-length limit. Use `max_length=255` or less for unique or indexed
  `CharField`s.
- **No PostgreSQL-only features**: no `ArrayField`, no PostgreSQL full-text
  search, no conditional (partial) unique constraints. Use portable Django
  fields and features only.
- **`lower_case_table_names`** is `1` on the local Windows server and normally
  `0` on Linux. Django uses lowercase table names, so this is harmless, but it
  is noted for production server setup.

### 4.9 Testing precautions

- Tests run against **MySQL** (not SQLite), so they match production behaviour.
- `pytest-django` creates `test_rulingmind_academy_dev`, applies every
  migration and drops it at the end. Tests **never** touch
  `rulingmind_academy_dev` data or any other project's database.
- The test settings refuse to run unless the target database name starts with
  `test_rulingmind_academy_`.
- **Runtime tripwire:** `backend/conftest.py` asks MySQL which database is
  connected (`SELECT DATABASE()`) before every database-backed test and aborts
  the whole run if it is not a `test_rulingmind_academy_*` database.
- Each step's tests must pass before the next step begins.

**Step 3 result:** 57 tests passed, 0 failed, 0 skipped (47 tests without
database access + 10 database-backed tests). Before/after row-count snapshots
of `rulingmind_academy_dev` were identical, and the temporary test database
was removed after the run.

### 4.10 Health check

`GET /api/health/` (public, GET only, `Cache-Control: no-store`) runs
`SELECT 1`:

| Situation | Response |
|---|---|
| Healthy | `200 {"status":"ok","application":"ok","database":"ok"}` |
| Database unavailable | `503 {"status":"error","application":"ok","database":"unavailable"}` |

It never returns database names, users, hosts, versions or error messages;
server logs record only the exception type.

### 4.11 Current schema (after the first migration)

Applied in Step 3 to `rulingmind_academy_dev` (16 migrations, none pending):
`accounts_user`, `accounts_user_groups`, `accounts_user_user_permissions`,
`auth_group`, `auth_group_permissions`, `auth_permission`,
`django_content_type`, `django_migrations`, `django_session`. There is no
`auth_user` table: the custom user model `accounts.User` replaces it. No user
accounts exist yet.

### 4.12 Batch 2D: enquiry and contact forms

**Database change** (`apps/enquiries/migrations/0001_initial.py`, applied to
`rulingmind_academy_dev`; no other database was created):

| Table | Columns |
|---|---|
| `enquiries_enquiry` | `id`, `reference` (unique, `ENQ-` + 8 random characters), `parent_name`, `mobile` (normalised `+91XXXXXXXXXX`), `email` (may be blank), `student_name` (may be blank), `student_class` (6–12), `programme` (derived on the server: foundation / excel / aspire), `board` (cbse / telangana-ssc / ap-ssc / not-applicable), `subject` (mathematics / science / both / other), `message`, `privacy_acknowledged_at`, `privacy_notice_version`, `status` (new / in_progress / closed), `created_at` (indexed) |
| `enquiries_contactmessage` | `id`, `reference` (unique, `MSG-` + 8), `name`, `role` (parent_guardian / student_adult / other), `email`, `mobile` (may be blank), `category` (general / admissions / programmes / learning_portal / privacy / other), `message`, `privacy_acknowledged_at`, `privacy_notice_version`, `status`, `created_at` (indexed) |

**Stage 4A-2 (applied to `rulingmind_academy_dev` 2026-12-21, owner-approved;
the database now has 38 tables):** migrations `enquiries.0002_submission` and
`enquiries.0003_remove_old_tables` replace the two empty tables above with one
table, `enquiries_submission`, for all six forms: `reference` (unique; prefix
by form: `MSG` General Contact, `STU` Student, `PAR` Parent, `CRS` Course,
`CLS` Class Enquiry, `CBK` Callback Request), `form`, `status`, `name`, and
the optional `role`, `mobile`, `email`, `student_name`, `student_class`,
`programme`, `board`, `subject`, `course`, `topic`, `preferred_time`,
`message`, `choice_labels`, `guardian_confirmed` (a tick-box answer, NOT
verified parental consent), `form_version`, `privacy_acknowledged_at`,
`privacy_notice_version`, `form_token_hash`, `created_at`. The existing two
forms keep their addresses; Parent Enquiry references become `PAR-` (they
were `ENQ-`). `form_token_hash` is the plain SHA-256 of the complete signed
form token: 64 lower-case hex characters, ASCII, NOT NULL, with a database
UNIQUE index (`enquiries_submission_token_uniq`) and a CHECK on the format
(`enquiries_submission_token_hex64`). Guards: 0002 and 0003 stop before
changing anything if either old table holds a row; undoing 0002 stops before
dropping `enquiries_submission` if it holds a row.

No Aadhaar, passwords, payment details, school records, IP addresses or
user-agent strings are stored. Rows are not registered in Django admin yet;
viewing them belongs to the future Admin Dashboard.

**API** (all responses `Cache-Control: no-store`; frontend calls them through
the same-origin `/api` rewrite without the trailing slash):

| Method and path | Response |
|---|---|
| `GET /api/forms/config/` | `{"enabled": bool, "token": str, "privacyNoticeVersion": str}` |
| `GET /api/forms/options/` | `{"enabled": false}` while the forms are off; when on, every choice of the six forms (Stage 4A-3) |
| `POST /api/forms/contact/` | General Contact: `201 {"status": "received", "reference": "MSG-…"}` |
| `POST /api/forms/student-enquiry/` | Student Enquiry: `STU-…` (Stage 4A-3) |
| `POST /api/forms/enquiry/` | Parent Enquiry: `PAR-…` (`ENQ-…` before Stage 4A-2) |
| `POST /api/forms/course-enquiry/` | Course Enquiry: `CRS-…` (Stage 4A-3) |
| `POST /api/forms/class-enquiry/` | Class Enquiry: `CLS-…` (Stage 4A-3) |
| `POST /api/forms/callback-request/` | Callback Request: `CBK-…` (Stage 4A-3) |

**Fields of the six forms (Stage 4A-3; ★ required; every form also needs the
privacy tick-box ★):** General Contact: name★, role★, email★, mobile, topic★
(`category`), message★ (10–2,000 characters). Student Enquiry: student_name★,
student_class★, board, subject, message, guardian_name★, guardian_mobile★,
guardian_email: the student's own phone or email is never collected. Parent
Enquiry: parent_name★, mobile★, email, student_name, student_class★, board★,
subject★, message. Course Enquiry: name★, role★, mobile★, email, course★,
student_class, message. Class Enquiry: name★, role★, mobile★, email,
student_class★, board, message★ (10–2,000). Callback Request: name★, mobile★,
preferred_time★, student_class, topic; no email. Optional messages: at most
1,000 characters. Choices (`apps/enquiries/choices.py`): class and role fixed
in code; board, subject and course only from academic records that are active
and "available" (with every record they depend on), for the chosen class,
plus "Not sure yet" (`not_sure`); contact topic, callback time and callback
topic from starting lists in code until Stage 4A-4 makes them CMS-managed.
The label shown is stored in `choice_labels`. The programme is always worked
out on the server from the class.

**CMS wording and managed choices (Stage 4A-4, built 2026-12-21;
pages prepared 2026-12-22):** the "Form" section knows all six forms (`apps/cms/form_wording.py`).
Editors change labels, help text, examples, part titles and the wording of
the fixed choices (class, "I am"). Three managed lists, each used by one
form only ("Contact topics" on General Contact, "Callback times" and
"Callback topics" on Callback Request), let editors add, rename, reorder and
hide choices through the usual draft, two-person review, preview and publish
workflow. A saved value (lowercase letters, numbers, `_`) can never
be removed or changed once published, only hidden; saving, restoring or
publishing a draft without it is refused. The contact topic `privacy` must
stay shown. The server accepts only the visible choices of the PUBLISHED form
page, and uses the starting lists in code until one is published. Board,
subject and course are never CMS wording: they come from the academic
records. The command `manage.py prepare_form_pages` (dry run unless
`--apply --fingerprint …`) creates the four new form pages as unpublished
drafts (`/enquiry/student`, `/enquiry/course`, `/enquiry/class`,
`/callback-request`) and corrects the `/enquiry` and `/contact` drafts (old
board and subject choices removed; contact topics moved into the
"Contact topics" list), each as a new draft version with an audit entry. It was
applied to the development database on 2026-12-22 (six drafts, nothing
published). The new pages leave the note for
students under 18 empty: no consent wording is written until the owner
approves the child and guardian consent arrangements.

**Public form pages (Stage 4A-5, accepted 2026-12-22; forms switched off):** all six forms are one component,
`components/forms/PublicForm.tsx`. `definitions.ts` lists the fields (the CMS
preview draws from the same list), `content/forms.ts` holds the words (with the
CMS switch on, the published words of the page's form section instead, through
`lib/cms/formWording.ts`; see Phase 2D C2 below),
`choices.ts` decides where choices come from and `useFormSubmission.ts` talks
to the API. The page first asks `/api/forms/config/`; while the forms are off
every field and the button are locked, the choices are not requested and
nothing can be sent. When they are on it loads `/api/forms/options/`: board and
subject open once a class is chosen, courses are limited to that class, and a
choice that does not fit a newly chosen class is cleared and marked. Contact
topics, callback times and callback topics come from the published CMS lists.
If the choices cannot be read the form stays closed. The old fixed board and
subject choices are gone from the website. A second click is ignored while a
form is being sent, and resending after a lost answer shows the first
reference (409).

| Page | Form | API |
|---|---|---|
| `/contact` | General Contact | `contact` |
| `/enquiry` | Parent Enquiry | `enquiry` |
| `/enquiry/student` | Student Enquiry | `student-enquiry` |
| `/enquiry/course` | Course Enquiry | `course-enquiry` |
| `/enquiry/class` | Class Enquiry | `class-enquiry` |
| `/callback-request` | Callback Request | `callback-request` |

The four new pages (`components/site/FormPage.tsx`,
`content/pages/forms.ts`) are noindex/nofollow and no menu links to them yet.
Until Phase 2D the website's words come from its own files, not from the CMS;
`test_form_pages.py` checks that they equal the CMS drafts of the four new
forms, using the wording that `tools/content-export/export.mjs` writes. Their
hero wording exists only on the website: the CMS drafts hold just the form
section. The draft privacy notice still describes only the enquiry and contact
forms. **Before launch:** the browser calls `/api/forms/…` without a final
slash; Next.js adds it in development, so the production Nginx rule must add
it too.

**Final forms checks and corrections (Stage 4A-6, 2026-12-22, accepted):**

- *Class Enquiry draft:* the CMS draft of `/enquiry/class` in the development
  database says "Up to 1000 characters." under the message; the server
  requires 10 to 2,000. `manage.py correct_form_wording`
  (`apps/cms/form_corrections.py`; a dry run unless
  `--apply --fingerprint …`) replaces exactly that text as a new unpublished
  draft version with an audit entry (`cms.content_saved`, reason
  `form_wording_command`), and refuses if the page is in review, was edited
  since, or is already corrected. Applied to the development database on
  2026-12-22 with the owner's approval, after a fresh verified backup
  (`pre-stage4a6-class-enquiry-correction-2026-12-22`): one new draft version
  and one audit entry; nothing published. `prepare_form_pages` now writes the right text for new
  databases.
- *Contrast:* small text badges on a gold tint ("Awaiting approval",
  "Draft", "Awaiting confirmation") use `--color-gold-deep` (#7a5d1e): 5.4:1
  on white and 5.1:1 on the light grey, instead of 4.4:1 and 4.2:1. Same
  pill, same colours otherwise; gold on white elsewhere is unchanged.
- *Focus in Windows high-contrast mode:* text boxes and drop-downs hid their
  outline on focus (`outline-none`) and drew a shadow ring, which
  high-contrast mode removes, so the focus was invisible there. They now use
  `outline-hidden`: no visible change normally, a real outline in high
  contrast.
- *Checked in Edge (automated, not a screen reader):* every control reached
  by Tab once in reading order, the anti-spam field never; a visible focus
  indicator on every control, also with forced colours; radio buttons with
  Space and arrows, the tick-box with Space, Enter submits; names, required
  and invalid states in the browser's accessibility tree; the error summary
  is a live alert, each message is linked to its field and the first wrong
  field gets the focus; the class notice and the success message are status
  messages; no sideways scrolling or cut-off text at 320, 360, 390, 820,
  1024 and 1366 px, nor with 200% text and wide text spacing; axe-core
  (WCAG 2.2 AA and best practice) on the closed, wrong, unavailable, failed
  and successful states. Not done: a real screen reader, other browsers,
  real phones, a production build.

Errors: `400 invalid` (+ per-field `errors`, generic wording, never echoing
input), `400 rejected` (spam checks), `403 forbidden` (origin/header),
`405`, `409 duplicate` (this form token was already used; nothing new is
saved; from Stage 4A-2 the reference of the copy saved first is always
returned), `413
too_large` (body over 8 KB), `415 unsupported` (not JSON),
`429 rate_limited`, `500 error` (database failure: nothing is reported as
saved), `503 disabled` (live collection off: the default).

**Protections:** `ACADEMY_FORMS_ENABLED` off by default; Origin must be in
`DJANGO_CSRF_TRUSTED_ORIGINS` plus a required `X-Academy-Form: 1` header and
JSON-only bodies (cross-site requests are refused; no cookies are used, so
there is no session to forge); signed timing token (`django.core.signing`,
at least 3 s and at most 2 h old, with a random part so every page load gets
its own); **one use per token** (Stage 4A-2, prepared: the database is the
authority. `apps/enquiries/storage.py` inserts the row in its own transaction;
MySQL's UNIQUE index on `form_token_hash` makes a second insert of the same
token wait for the first and then fail, so exactly one row exists however many
requests, processes or restarts are involved, and the cache plays no part. The
duplicate is answered 409 with the first copy's reference. A clash between two
random references is told apart from a duplicate and simply retried. An
invalid or refused attempt does not use the token up, and a database failure
saves nothing, so the same form can be sent again. Stage 4A-1's cache-only
claim, which did not hold across processes, cache eviction or restarts, is
removed); honeypot field `website`;
8 KB body cap; **one shared budget of 3/minute and 10/hour per client across
all the public forms** on POST (every POST counts, also while the forms are
switched off; the client is identified as described in "Client address and
rate limits" below, and only a keyed hash reaches the cache); server-side validation
of every field (Unicode names, Indian mobile numbers, email, choice lists,
message length, at most 2 links, control characters stripped); ORM only (no
raw SQL); React escapes all output. Nothing from a request body is logged:
the log line is only, for example, "Form parent_enquiry received."

**Production notes:** the rate limits are counted in a dedicated Redis
shared by every server process (Stage 10 Item 4, section 4.13c); production
refuses to start without it. `DJANGO_NUM_PROXIES` must be verified against the
real hosting set-up (see below). No email notification is configured (it
needs approved official email details and credentials).

**Enquiry handling: database (Stage 4B-1, 2026-12-22, accepted).**
Owner decisions E1–E14 (2026-12-22): only Super Admin and Enquiry Manager see
enquiries; statuses stay New, In progress, Closed; add-only notes; possible
duplicates by exact mobile/email, never merged automatically; no retention
period, so nothing is deleted automatically; permanent deletion not
implemented (needs a second-person policy and further approval); no exports;
contact details hidden in the list; each detail view audited; no email
notifications; enquiry report R8 later; search terms never in addresses.
Three migrations, tested on the protected test database, then **applied to
the development database on 2026-12-22** with the owner's approval, after a
fresh verified backup (`pre-stage4b1-2026-12-22`). Result: 40 tables, 444
rows; existing records unchanged; added only 3 migration records, 5 group
permissions and 2 content types (Django's automatic registration of the new
tables); 0 enquiries, forms off, nothing published:

| Migration | Change | Guards |
|---|---|---|
| `enquiries.0004_staff_handling` | `enquiries_submission` gains `assigned_to_id` (staff account, nullable, cleared if the account is removed), `duplicate_of_id` (another enquiry, nullable, set by hand), `lock_version` (database default 1) and indexes `enquiries_sub_mobile_idx`, `enquiries_sub_email_idx` | forward: stops if the table holds any row; backward: stops if any enquiry is assigned, marked as a duplicate or changed by staff |
| `enquiries.0005_notes_and_history` | new tables `enquiries_enquirynote` (staff note: author, author email, text, time; blank text refused by a CHECK) and `enquiries_enquiryevent` (history: who, kind, from/to value, changed field names, time; kind limited by a CHECK); both deleted only with their enquiry; no Django permissions of their own | backward: stops if either table holds a row |
| `enquiries.0006_role_permissions` | Django's own `view_submission` and `change_submission` to Super Admin and Enquiry Manager; `delete_submission` to Super Admin only (unused: no deletion exists); no new permission | reversible: removes exactly these |

The application refuses to change or delete a note or history entry. History
values hold only a status, a staff email or a reference, never what the
enquirer wrote.

**Enquiry handling: read-only Admin API (Stage 4B-2, 2026-12-22, accepted).** No migration, no database change. Code:
`apps/enquiries/admin_api.py` (queries and responses), `admin_views.py`,
`admin_urls.py`; mounted at `/api/admin/enquiries/`.

| Endpoint | What it returns |
|---|---|
| `GET overview/` | total; counts by status, by form (all six, zeros included); unassigned; assigned to me; the staff who may be assigned (active accounts whose role may view enquiries) |
| `GET ?form=&status=&assigned=me\|none\|<id>&duplicates=possible\|marked&from=&to=&sort=newest\|oldest&page=` | the list, 25 a page; filters only. A search term in the address (`q`) is refused (400 `search_not_allowed_in_address`) |
| `POST search/` | the same list with the same filters plus `q`, all in the JSON body (CSRF needed). `q` (2–100 characters) matches the reference or part of the name, a whole mobile number in any usual way of writing it, or a whole email address |
| `GET <reference>/` | one enquiry: its form's fields in the form's order (with the wording shown when it was sent), privacy notice version and acceptance time, the guardian tick (Student Enquiry only, labelled as not verified consent), assignee, duplicate information (marked link, enquiries marked as its duplicates, up to 20 possible duplicates with the field that matched, never the value), notes and history. Each view is audited as `enquiries.viewed` with the reference only |

Rules: every endpoint needs a full sign-in with MFA and
`enquiries.view_submission` (Super Admin, Enquiry Manager); others get 403,
audited as access denied. Unknown or malformed filters, dates, sort orders and
page numbers are refused with 400 (values never echoed). List rows carry no
mobile number, email address, message, student name, notes or history.
Possible duplicates: same mobile or same email (blank never matches).
Overview, list and search write nothing to the audit log, so search terms are
never stored. Responses are `no-store`; nothing is logged. The session gives
two display flags, `viewEnquiries` and `changeEnquiries`.

**Enquiry handling: actions (Stage 4B-3, 2026-12-22, accepted).** No
migration, no database change. Code: `apps/enquiries/admin_actions.py`; JSON
body and CSRF; `enquiries.change_submission` and `view_submission` (Super
Admin, Enquiry Manager). Each returns the updated enquiry like the detail.

| Endpoint | Body | Rules |
|---|---|---|
| `POST <reference>/status/` | `status`, `lockVersion` | New, In progress, Closed, any to any; the same status is refused (`no_change`) |
| `POST <reference>/assignee/` | `assignee` (staff id or `null`), `lockVersion` | only an active account with exactly one role that may view enquiries; assign, reassign, unassign |
| `POST <reference>/notes/` | `body` | add-only (201); cleaned like form messages; 1 to 2,000 characters (the longest public message); no version needed, the version is unchanged |
| `POST <reference>/duplicate/` | `duplicateOf` (reference or `null`), `lockVersion` | mark, correct or clear; one level only: the target must be an original (not itself marked), an enquiry others are marked against cannot be marked, never itself; so no circle is possible |

Every change runs in one transaction with the enquiry row locked (both rows
for a duplicate link, in a fixed order). A `lockVersion` other than the
current one gives 409 `edit_conflict` with the current number; each change
adds one to it. Each change writes one history entry (status keys, staff
emails or references only; changed field names) and one audit entry:
`enquiries.status_changed` (reason e.g. `new_to_closed`),
`enquiries.assignment_changed` (`assigned`, `reassigned`, `unassigned`),
`enquiries.note_added`, `enquiries.duplicate_marked` (`marked`,
`corrected`), `enquiries.duplicate_cleared`; target = the enquiry, label =
its reference; never names, contact details, messages or note text. No
endpoint edits or deletes a note, a history entry or an enquiry; nothing is
merged, exported or emailed.

Overview counts (owner decision 2026-12-22): `unassigned` and `assignedToMe`
include closed enquiries and are each given as `{total, active, closed}`
(active = New and In progress). The overview also carries `retention`:
"No retention period approved. Nothing is deleted automatically."

**Privacy requests (Stage 4B-4, 2026-12-22, accepted).** Owner
decisions P1–P10 (2026-12-22). Code: `apps/enquiries/admin_privacy.py`;
migration `enquiries.0007_privacy_requests` (one new table,
`enquiries_privacyrequest`, and three more history kinds), tested on the
protected test database, then **applied to the development database on
2026-12-22** with the owner's approval, after a fresh verified backup
(`pre-stage4b4-2026-12-22`). Result: 41 tables, 446 rows; existing records
unchanged; added only 1 migration record and 1 content type; the new table
is empty; 0 enquiries, forms off, nothing published.

- *Correctable (P1, P2):* name, mobile number, email address and student
  name, only where the form collects them (Callback Request has no email;
  only Student and Parent Enquiry have a student name). Each value is checked
  with the public form's own rule, and whether it is required is read from
  the public form: a required field can be corrected but never emptied, an
  optional one may be emptied. Everything else never changes, including the
  message (P3), class, board, subject, course, topic, preferred time, role,
  wording, privacy notice record and guardian tick.
- *Workflow:* record (unverified) → verify → apply (completed); or decline
  (from unverified or verified). At most one open request per enquiry; a new
  one may follow a completed or declined one (P9).
- *Recording (P6, P7):* who asked (the person themselves, parent or
  guardian, other), how it arrived (a General Contact enquiry, by reference,
  or another channel), a reason (incorrect details, details changed, entered
  in error, other) and an optional staff note of up to 500 characters. No
  name or contact details of the requester are taken.
- *Verification (P5):* "Reply received from the email address on the
  enquiry" or "Confirmed through the mobile number on the enquiry", offered
  only when that detail is on the enquiry. A newly supplied address or number
  is never accepted as proof. Neither method proves legal identity or
  parental authority.
- *Two people (P4):* Super Admin and Enquiry Manager may record, verify,
  decline and apply, but the person who verified a request cannot apply it
  (403 `second_person_required`, audited as denied). No new permission.
- *Decline (P8):* with a reason: could not be verified, request withdrawn
  by the person, no change needed, other.
- *Old values (P10):* overwritten; kept nowhere in the application (not in
  the request, history, audit log or logs), and no archive is made. Database
  backups taken earlier may still contain them; they are not changed.
- *Endpoints:* `POST <reference>/privacy-requests/` (record, 201),
  `…/<id>/verify/` (`method`), `…/<id>/decline/` (`reason`),
  `…/<id>/apply/` (`changes`, `lockVersion`). Each runs in one transaction
  with the enquiry and request rows locked; applying needs the enquiry's
  current `lockVersion` (409 `edit_conflict` otherwise). The enquiry detail
  has a `privacy` part: the requests (with the staff note), the correctable
  fields, the verification methods available, the choices and the retention
  message.
- *History:* privacy request recorded (the reason code), verified (the
  method code), declined (the reason code), details corrected (field names
  only). *Audit:* `enquiries.privacy_request_recorded`, `…_verified`,
  `…_declined`, `enquiries.details_corrected` (field names),
  `enquiries.correction_refused`; never values or note text.
- *Retention:* none approved; nothing is deleted, cleaned up, expired or
  merged.

**Enquiry screens (Stage 4B-5, 2026-12-22, accepted).** Frontend
only: no backend change, no migration, nothing in the development database.
They use the 4B-2 read API; the actions were added in Stage 4B-6 (below).

- *Code:* `frontend/src/lib/admin/enquiries.ts` (types and calls),
  `components/admin/enquiries/` (`EnquiriesModule.tsx` overview and list,
  `EnquiryDetailModule.tsx` detail, `parts.tsx` shared pieces), routes
  `app/admin/(console)/enquiries/page.tsx` and `enquiries/[reference]/page.tsx`.
  The session type gained `viewEnquiries` and `changeEnquiries`.
- *Access:* an "Enquiries" menu group, shown only when `viewEnquiries` is
  true (Super Admin, Enquiry Manager). For other roles the console shell
  shows "Your role cannot open this screen" on every enquiry address, and
  Django still refuses each request (403, audited).
- *Overview (`/admin/enquiries`):* total, New, In progress, Closed,
  Unassigned and Assigned to me (each with active and closed counts shown
  separately; both include closed enquiries), the six form counts and the
  retention message. Each count is a link that filters the list.
- *List:* 25 per page with Previous/Next. Columns: reference, form,
  received, name, class, status, assigned to, and flags (duplicate of,
  possible duplicate, privacy request). No mobile number, email address,
  message, student name or notes.
- *Filters:* form, status, assigned (me, unassigned, a staff member),
  duplicates (possible, marked), received from/to, order. They are kept in
  the page address (they hold no personal details), so they survive a
  reload. A filter the server refuses is explained in words.
- *Search (E14):* reference, part of a name, a whole mobile number or a
  whole email address, 2–100 characters. The term is kept only in the
  screen's memory and sent in the body of `POST /api/admin/enquiries/search/`;
  it never enters the address, the browser history, browser storage or the
  audit log. Search and filters combine.
- *Detail (`/admin/enquiries/<reference>`):* opening it is audited
  (`enquiries.viewed`, reference only). Submitted details in the form's own
  order and wording ("Not given" for blanks); form record (form version,
  privacy notice version and acknowledgement time; on Student Enquiry the
  parent or guardian tick-box, labelled as a recorded tick and not verified
  consent); status and assignee; duplicates with links (marked, marked as
  duplicates of this one, possible with the matching detail); add-only notes;
  activity history in plain words; privacy requests read-only, with the
  correctable fields and the retention message. Full contact details appear
  only here.
- *States:* loading, empty ("No enquiries yet" / "No enquiries match"),
  error, server refusal (403: "Your role cannot open …") and not found
  (unknown or malformed reference, which is not sent to the server).

**Enquiry actions and privacy screens (Stage 4B-6, 2026-12-22,
accepted).** Frontend only, on the detail screen, using the approved 4B-3 and
4B-4 API; no backend change, no migration, nothing in the development
database. Code: `components/admin/enquiries/EnquiryActions.tsx` and the
action calls in `lib/admin/enquiries.ts`. The controls appear only when the
session has `changeEnquiries` (Super Admin, Enquiry Manager); Django checks
the role, MFA, version and two-person rule on every request.

- *Status:* New, In progress, Closed ("Save status" only when it differs).
- *Assignment:* assign, reassign, "Assign to me", remove the assignment.
  Only active Super Admin and Enquiry Manager accounts are offered (the
  overview's staff list).
- *Notes:* add-only, up to 2,000 characters with a counter; a confirmation
  says a note cannot be edited or removed. There is no edit or delete
  control.
- *Duplicates:* mark with the original's reference (format checked first),
  change the original, or clear the mark (confirmed). Possible duplicates
  are offered as quick choices. An enquiry that others point to explains why
  it cannot be marked. Nothing is merged or removed.
- *Privacy requests:* record (who asked, how it arrived, a General Contact
  reference when it came that way, reason, optional staff note of up to 500
  characters); step 1 verify, with only the methods that use a detail on
  record and a confirmation that this proves neither legal identity nor
  parental authority; step 2 apply, shown only to someone other than the
  verifier (the verifier sees the two-person rule instead); or decline
  with a reason (confirmed). Apply shows the correctable fields with their
  current values and sends only the changed ones; required fields cannot be
  emptied; the server checks each value with the public form's own rules
  (the browser's own email check is switched off so the server's message
  shows). The confirmation lists the fields and says the old values are
  overwritten and kept nowhere in the Admin Console. One open request at a
  time; a new one can follow a completed or declined one.
- *Messages:* each success is announced by a toast and stays visible as
  "Last change" at the top. Errors are explained in words: field errors on
  the field; 409 conflicts (`edit_conflict`, `request_state`,
  `not_verified`, `open_request_exists`) and failures offer "Reload the
  enquiry", which fetches the latest version and keeps nothing stale;
  `second_person_required`, `no_change`, 401, 403, 404 and 429 have their
  own wording.
- *Privacy:* nothing typed is put in browser storage or the page address.
  After a correction the form (with what was typed) is removed. History and
  audit hold field names and codes only (4B-3/4B-4 rules).
- *Security token:* if the request is refused with `csrf_failed` (for
  example after the browser cleared its cookies), the server's own message
  is shown with "Reload the page" (fixed in 4B-7; it was wrongly shown as a
  role refusal).

**Final checks (Stage 4B-7, 2026-12-22, accepted; Stage 4B complete, 4B-1 to 4B-7 accepted by the owner on 2026-12-22).** No migration,
no development-database access; protected test database and temporary
servers (8010, 3010) only.

- *Added test:* `apps/enquiries/tests/test_security_matrix.py` (11 tests):
  every enquiry endpoint (overview, list, search, detail, status, assignee,
  notes, duplicate, privacy record/verify/decline/apply) for all five roles
  (Super Admin and Enquiry Manager succeed; Publisher, Editor and Viewer get
  403 and nothing changes), signed-out visitors (401), idle and absolute
  session expiry (401), a role removed mid-session (403), every change
  without the CSRF token (403), and no personal detail in any log line.
- *Results:* full backend suite 1,446 passed; Ruff clean; type check, lint
  and production build passed; browser tests 4B-5 93/93, 4B-6 74/74,
  4B-7 17/17; automated accessibility (axe) 4B-5 8/8, 4B-7 9/9, 4B-6 7/7 on
  one run and 5/7 on the final rerun (see below).
- *Browser checks added in 4B-7:* accessibility tree (every control named,
  choice lists named by their labels, search landmark and table exposed);
  Tab order reaches every usable control with a visible focus ring; the skip
  link comes first; focus moves into a dialog and returns to its button;
  Tab never reaches the page behind an open dialog; busy button during a
  slow save; a session ended on the server returns to sign-in and saves
  nothing; a role removed mid-session is refused with a plain message and the
  screens close after reload; no personal detail in any request address,
  local or session storage, cookies (session and CSRF only), the audit log,
  or the temporary servers' logs.
- *Greyed-out buttons (clarification, 2026-12-22):* every action button
  that needs something first stays disabled, and a hint next to it says what
  is missing (for example "Still needed: Request from, Reason."). The hint
  is linked to the button with `aria-describedby`, so screen readers read it
  as the button's description, and it disappears once the button can be
  used. Business rules unchanged.
- *axe `region` on the skip link (explained):* it appears only while the
  Next.js development overlay (`nextjs-portal`, `next dev` only) shows its
  "instant navigation" notice, whose "Learn more" links sit in the
  overlay's shadow DOM. With those links present axe stops treating
  "Skip to main content" as a skip link; with the overlay removed the rule
  found 0 problems every time (20 of 20). The rule is tagged best-practice
  only (no WCAG tag); the skip link is the first Tab stop, visible on focus,
  and moves focus to the main content. Not an application issue; nothing
  changed.
- *Other note:* Next.js development mode prints the "instant navigation"
  notice on admin routes (pre-existing, dev only).
- *Not tested:* no real screen reader (NVDA, JAWS, Narrator) could be run
  in this headless environment; the checks are automated (axe and the
  browser's accessibility tree).
- *Outstanding for the Stage 10 audit (owner, 2026-12-22):* real
  screen-reader testing with NVDA, JAWS or Windows Narrator; final
  accessibility verification outside the Next.js development overlay
  (production build).

### 4.12a Stage 5-1: testimonial data model (accepted 2026-12-22)

New app `apps.testimonials` (owner decisions T1–T9, M5). Data model only: no
API, no screens, nothing on the public website. Migrations
`testimonials.0001_initial` (two tables) and `testimonials.0002_role_permissions`
are prepared and tested on the protected test database; **not applied to the
development database**. Both tables start empty; nothing is seeded.

- *`Testimonial`:* reference `TST-XXXXXXXX`; person's name; name display
  (full name, first name + last initial, initials, anonymous label; the label
  is required for anonymous) (T4); role (student, parent or guardian, other);
  optional class 6–12 and programme (deleting a programme in use is refused);
  verbatim text, at most 600 characters (T5, T9); optional photo as a Media
  Library uid + version; status (Draft, In review, Published, Unpublished,
  Archived); `lock_version`; created/updated/published by and when.
- *Consent record (on the same row, T2, T3, T6, T7):* minor flag; who gave
  consent (the person or a parent/guardian) and their name; date; method;
  proof reference (where the proof is kept, not the proof); scope; optional
  review date (reminder only: nothing expires or unpublishes automatically);
  withdrawal time, who recorded it, and a note. Kept on the testimonial row so
  MySQL itself can enforce the rules below.
- *Rules MySQL enforces (CHECK constraints):* allowed values for every
  choice; name and text not blank; anonymous needs a label; class 6–12;
  photo uid and version both set or both empty, uid in the Media Library
  format; **no photo of a minor**; **a minor's consent cannot be "self"**;
  **Published needs all consent details and no withdrawal**, plus a
  publication time; **withdrawn consent means Archived**; text longer than
  600 characters is refused (strict mode).
- *`TestimonialRevision` (append-only):* number (unique per testimonial),
  action, snapshot of the fields, note, the person's approval for a wording
  correction, author and author's name (kept if the account is removed).
  Entries cannot be changed or deleted; a wording correction is refused by
  MySQL unless the person's approval and a note are recorded (T5).
- *No deletion:* testimonials cannot be deleted through the model, and
  MySQL refuses to delete one that has history. No retention period, no
  automatic expiry, no scheduled tasks.
- *Permissions (T1, migration 0002):* Super Admin and Publisher: view, edit,
  publish/unpublish, record consent withdrawal. Editor: view, edit, record
  consent withdrawal. Viewer: view. Enquiry Manager: none. Django's default
  add/change/delete permissions are not created. The two-person rule
  (preparer cannot publish) is enforced by the Stage 5-2 services.
- *Left for later sub-stages:* status transitions, two-person approval,
  audit events and the marks/ranks check (T8) in 5-2; media source/licence
  and square crop (M1–M3, M5) in 5-3; screens in 5-4/5-5; section type, R9
  report and public API contract in 5-6.

### 4.12b Stage 5-2: testimonial Admin API and workflow (accepted 2026-12-22)

**Owner decisions on acceptance (2026-12-22):**
1. Typing may be corrected freely before the first review request; after it,
   a wording change needs the person's approval and an audit note.
2. Consent withdrawal is irreversible: nobody, including Super Admin, may
   reverse it or republish that testimonial. Fresh consent needs a new
   testimonial.
3. Withdrawal is never blocked by an edit conflict or a version number.
4. The cautious T8 check is accepted, **with a clarification**: wording that
   may be a claim must be *flagged for review*; a keyword match alone is not
   proof of a false claim; and staff must not be able to get round the rule
   just by rewording a claim to avoid a keyword. *Follow-up needed (not yet
   built):* today a match blocks saving outright, and nothing makes the
   reviewer confirm that the wording has no claims. Matching the
   clarification needs a small change (save with a flag; the publishing
   reviewer confirms, for every testimonial, that it makes no mark, rank or
   achievement claim, and records why a flagged word is not a claim).
   **Built as the T8 correction below.**
5. A review date within 30 days is "due soon": a reminder only, with no
   automatic expiry, unpublishing or scheduled action.
6. A Viewer sees whether consent is complete, never the consent giver's
   name, the proof reference or the withdrawal note.
7. Opening a testimonial needs no audit event.
8. Photos are handled in Stage 5-3.

Migrations `testimonials.0001`–`0003` stay prepared and **unapplied** to the
development database.


Admin-only API under `/api/admin/testimonials/` (`apps/testimonials/admin_views.py`,
`admin_api.py`, `workflow.py`, `claims.py`, `display.py`). Nothing public: no
public endpoint exists (the public read API is Stage 2D). One more migration,
`testimonials.0003_history_actions` (two history actions: "restored from the
archive" and "earlier version restored"; changes one CHECK constraint on an
empty table), prepared and tested forward and back on the protected test
database; **not applied to the development database**.

- *Endpoints:* overview (counts, choices, the user's permissions); list with
  filters (status, role, class, programme, consent complete/incomplete/
  withdrawn, under 18, review reminder due, sort, page; 25 a page); search
  (POST only, 2–100 characters, matches reference, name, label and wording);
  create; preview (nothing saved; reports length and claims); detail;
  history; edit; submit; return to draft; publish; unpublish; archive;
  restore; withdraw consent; restore an earlier version.
- *Workflow:* Draft → In review → Published → Unpublished. Changes happen in
  Draft or Unpublished; in review it must go back to Draft first; a published
  one must be unpublished first. The consent review date (a reminder only)
  can be changed in any state except Archived. Archived from any state except
  Published; restoring from the archive gives a Draft.
- *Two-person rule (T1):* the authors are everyone who created, edited,
  corrected wording, recorded consent, sent for review or restored it since
  the last publish (from the add-only history). None of them may publish it;
  the refusal is 403 `own_changes` and audited as denied. Returning to draft
  does not make the reviewer an author. Unpublishing is one person.
- *Consent (T2, T3):* publishing needs all consent details and no
  withdrawal (409 `consent_incomplete`, naming what is missing); under 18
  needs parent or guardian consent (checked when saving and publishing, and
  by MySQL). The consent date cannot be in the future.
- *Withdrawal (T6, owner confirmation 2026-12-22):* Super Admin, Publisher
  and Editor can record it. It unpublishes and archives at once, records who
  and when, adds a history entry and an audit entry (reason `was_<status>`),
  and deletes nothing. It needs no `lockVersion`, so someone else's edit can
  never block it. **Nobody can reverse it in the Admin Console** (restore is
  refused with `consent_withdrawn`), so it can never be republished: new
  consent needs a new testimonial.
- *Wording (T5):* the wording can be typed and fixed freely until the first
  review request. After that, any change (including restoring an older
  version) needs `personApprovedWording: true` and a `wordingNote`; it is
  recorded as "wording corrected" (MySQL refuses one without both). The
  detail shows the original wording (as first sent for review).
- *No marks, ranks or achievements (T8):* checked on the server when saving,
  sending for review and publishing, in the wording and the anonymous label.
  It refuses words such as marks, scored, rank, topper, CGPA, percentage,
  distinction, medal, merit, "all India", "AIR" (capitals), "district first",
  "first rank", and numbers such as 95%, 98/100 or "590 out of 600". The
  message names what was found and never rewrites the text. It is cautious:
  an ordinary use of a listed word (for example "mark") is also refused, and
  staff then ask the person.
- *Restoring an earlier version:* brings back the content fields only, never
  the consent record or the under-18 flag. Allowed in Draft or Unpublished,
  if the old version still passes today's checks.
- *Concurrency:* every change locks the row and needs the `lockVersion` that
  was seen (409 `edit_conflict` with the current number).
- *Privacy:* the list carries no consent details or wording. The consent
  giver's name, proof reference and withdrawal note are shown only to people
  who can edit or publish; a Viewer sees whether consent is complete. Audit
  entries carry the reference, field names and a reason code only. Search
  terms never go in an address. Detail views are not audited (unlike
  enquiries), to keep the audit log free of needless entries.
- *Access:* every endpoint needs a full sign-in with MFA and
  `view_testimonial`; changes need edit, publish or withdrawal as above. The
  Enquiry Manager gets 403 everywhere.
- *Tests:* `apps/testimonials/tests/test_admin_api.py` (workflow, validation,
  claims, wording, withdrawal, history, privacy) and
  `test_security_matrix.py` (every endpoint × five roles, signed out, idle
  and absolute expiry, role removed mid-session, CSRF, no personal detail in
  logs or audit, no public endpoint), plus the 5-1 model tests and a 0003
  rollback test.
- *Left for later:* photos (5-3), screens (5-4), CMS section and R9 (5-6).

#### Stage 5-2 T8 correction (accepted 2026-12-23)

- *Flag, not block:* possible claims no longer stop saving or sending for
  review. Flagged wording is saved, and the detail, the preview and the list
  show "Possible marks, ranks or achievement claim — review required."
  (`claimsWarning`, `possibleClaim`). The 600-character limit and every other
  check are unchanged.
- *Phrase rules added (Stage 5-4 follow-up, 2026-12-23):* positions,
  "top of", exam selections, prizes and grades written without the original
  keywords (for example "came first in class") are now flagged too; see
  §4.12d. Flag, not block, as above.
- *Confirmation, every time:* publishing needs `confirmNoClaims: true`
  (exactly true) from the second person, even when nothing was flagged, so
  rewording a claim to avoid a keyword never skips the review. If anything was
  flagged, `claimReviewReason` (1–500 characters, not blank) is required too.
  Missing either: 400, nothing changes. The author rule is checked first, so
  someone who prepared or changed it gets 403 `own_changes` and cannot give
  the confirmation; roles without publish permission get 403.
- *Recorded:* the "published" history entry keeps `claims_confirmed`,
  `claims_flagged`, the reason, and the flagged words in its note. The audit
  entry records codes only, `approved-by-second-person;no-claims-confirmed` or
  `…;flag-explained`, with the field names `claimsConfirmed` (and
  `claimReviewReason`); the reason text itself stays in the history, because
  the audit log never holds free text (its reason field is a 64-character
  code).
- *MySQL enforces it:* migration `testimonials.0004_claims_review` adds the
  three history columns and two CHECK constraints: a "published" entry must
  have the confirmation; a flagged entry must have a reason. Prepared and
  tested forward and back on the protected test database; **not applied to
  the development database**.
- *Tests added:* an innocent word ("mark") saved with a warning and published
  only with a reason; flagged wording without a reason (empty, blank,
  missing); confirmation missing or not exactly true; a claim with no keyword
  still needs the confirmation; the author and unauthorised roles cannot
  confirm; the database refuses a publish entry without confirmation or a
  flagged one without a reason.
- *Results:* full backend suite 1,589 passed, 0 failed; Ruff lint and format
  clean; testimonial tests 143 passed.

### 4.12c Stage 5-3: Media Library backend additions (accepted 2026-12-23)

**Owner decisions on acceptance (2026-12-23):**
1. *Source:* Stage 5-5 makes choosing a source required for every new
   upload. Licensed stock always needs licence details and an evidence
   reference. Existing images without a source stay unchanged and show
   "Source not recorded". Missing licence details are never invented or
   filled in automatically.
2. *Withdrawn testimonial photos:* the protection stays. A photo attached to
   a withdrawn or archived testimonial remains protected; it is never
   released, binned or deleted automatically. Usage keeps the testimonial
   reference without the person's name. A future manual release, if ever
   built, must be a separate audited Super Admin action, allowed only after
   checking that no other testimonial, page or saved version uses the image.
   **Not to be built now.**
3. *Cropping:* centred square crops are accepted; a focus point is a possible
   future enhancement. Stage 5-5 completes the testimonial usage indicators in
   the Media Library screens.


Owner decisions M1-M5. Backend only (screens are Stage 5-5). Migration
`media.0003_source_licence_kinds` prepared and tested forward and back on the
protected test database; **not applied to the development database**. No
testimonial migration was needed (the photo columns came with
`testimonials.0001`). Existing images, versions and files are not changed.

- *M1 source and licence:* new image details `source` (own photo, staff,
  licensed stock, other; empty = "not recorded", which is what every image
  uploaded before Stage 5-3 shows), `licenceDetails`, `licenceEvidence`
  (where the evidence is kept), `creditLine`, `licenceExpires` (optional, a
  reminder only: shown as expiring within 30 days; nothing expires, hides or
  is deleted). "Licensed stock" needs the licence details and the evidence
  (refused with 400, and by a MySQL CHECK); the API reports `licensed: true`
  only then. "Whether people appear" stays per version (`showsPeople`, which
  needs the consent confirmation at upload). The source is optional in the
  API for now, so the current upload screen keeps working; Stage 5-5 adds the
  fields to the screens.
- *M2 captions:* `defaultCaption` on the image. A page can give its own
  caption for one place, stored on that image reference
  (`{"id", "version", "caption"}`, one line, at most 300 characters); the
  default is never changed by it. Replacing an image or choosing another
  version keeps that caption. `references.caption_for()` gives the caption to
  show (the place's own, else the default). Existing page content is
  unchanged (the caption key appears only when someone sets one).
- *M3 kinds:* Image, Logo, Banner, Illustration (`kind` widened to 16
  characters; MySQL CHECK on the four values). Illustrations, like logos, are
  kept lossless where small enough. JPEG, PNG and WebP only, re-encoded as
  WebP; SVG, disguised, damaged and oversized files are still refused for
  every kind.
- *M4 protection:* testimonial photos count as uses: an image chosen by any
  testimonial (draft, in review, published, unpublished, archived or
  withdrawn) cannot go to the recycle bin (409 `in_use`), and an image named
  in any testimonial history entry cannot be deleted permanently (409
  `in_history`), exactly like saved page versions. The recycle bin, restore
  and Super Admin-only permanent deletion are unchanged. "Where it is used"
  lists a testimonial by its reference and status only (never the person);
  the list has `testimonialUses` and the filter `use=testimonial`.
- *M5 testimonial photos:* a testimonial can now have a photo
  (`photo: {"id", "version"}` or null, in create, edit and restoring an older
  version). It must be an Image (not a logo, banner or illustration), not in
  the recycle bin, marked as showing people (so consent was confirmed at
  upload), and at least 400 × 400 pixels; never for anyone under 18 (refused
  when saving, when the under-18 flag is set later, and by MySQL). The image
  is locked while it is attached, so it cannot be binned at the same moment.
  Square crops (centred; `square` up to 800 px and `squaresm` 320 px) are
  made once from the stored full-size copy and kept next to the other copies
  of that version; the original copies are never changed (checked by hash and
  by `media_check`). They are served only to signed-in administrators who may
  view website content, like every other image file.
- *Other filters:* `source=` (a value or `none`) and `licence=expiring`.
- *Rollback guard:* rolling `media.0003` back is refused while any image is a
  banner or an illustration or has any of the new details, because the
  rollback would lose them; it then changes nothing.
- *Known limitations:* the square crop is centred (no choice of focus yet);
  the current Media Library screen does not know the new "testimonial" use
  type yet (Stage 5-5), which cannot matter before the testimonial migrations
  are applied.
- *Results:* full backend suite 1,631 passed, 0 failed, no warnings (42 new
  tests in `apps/media_library/tests/test_stage53.py`); Ruff lint and format clean.

### 4.12d Stage 5-4: Testimonials Admin Console screens (accepted 2026-12-23, with the closeout and T8 follow-up)

Screens only, on top of the accepted 5-2/5-3 API. **No migration**; nothing
was applied to the development database. The only backend change is four new
session permission flags (`viewTestimonials`, `editTestimonials`,
`publishTestimonials`, `withdrawTestimonialConsent` in
`apps/adminconsole/session.py`), which only report the existing T1
permissions to the screens. Django still checks every request.

- *Where:* "Testimonials" in the Website group of the navigation (shown only
  with `viewTestimonials`). Routes `/admin/testimonials`,
  `/admin/testimonials/new`, `/admin/testimonials/<reference>` and
  `/admin/testimonials/<reference>/edit`; code in
  `frontend/src/components/admin/testimonials/` and
  `frontend/src/lib/admin/testimonials.ts`.
- *Dashboard and list:* count cards (all, each status, consent incomplete,
  consent withdrawn, review reminders) that open the filtered list; filters
  (status, role, class, programme, consent, under 18, review reminder,
  order) kept in the page address; search (reference, name, label or words)
  sent in a POST body, never in the address or history; 25 rows a page;
  flags per row (consent, under 18, possible claim, review reminder, photo).
  The list never shows the wording or consent details. Empty states never
  show example testimonials.
- *Create and edit:* the person's name and chosen way of naming (T4; the
  anonymous label appears when chosen), role, class, programme, wording with a
  600-character counter (T9), optional photo, consent. A live preview (sent
  to the preview API 0.4 s after typing stops; nothing saved) shows the name,
  caption, wording and photo, and the T8 flag. After the first review
  request a wording change needs the person's approval and a note, and the
  original wording is shown (T5). A form is never kept in browser storage
  and starts fresh on every visit.
- *Under 18 (T3):* a banner; "the person themselves" is not offered as the
  consent giver; the photo button is disabled with the reason.
- *Photos (M5):* chosen from the Media Library. The screen refuses anything
  that is not an Image, not marked as showing people, or under 400 × 400,
  with the reason; Django checks again. The centred square crop is shown.
- *Detail:* status and consent badges, the "Last change" notice, details,
  consent (a Viewer sees "Hidden for your role" for the giver's name and
  proof reference, and no withdrawal note), what is still missing before
  publication, the preview and "What you can do".
- *Review and publishing (T1, T8):* "Send for review"; then "Waiting for
  another person" for everyone who cannot approve it (with "You prepared or
  changed this testimonial" for its own authors, whose "Approve and publish"
  button is disabled with that reason). The publish dialog shows the wording
  and any flag, needs the box "I reviewed the wording and it contains no
  marks, ranks or achievement claims." every time, and a reason when words
  were flagged; the button stays disabled, saying what is still needed.
  Return to draft, unpublish (one person) and archive ask for an optional
  note; restore from the archive; the review date can be changed in any
  state except archived (a reminder only, T7).
- *Consent withdrawal (T6):* a danger dialog that says it cannot be reversed
  by anyone and needs "I understand this cannot be reversed."; afterwards the
  testimonial shows as archived for good, with no restore or publish.
- *History:* every entry, newest first, with who and when, notes, "No
  claims confirmed", "Person approved the wording" and the flag reason; each
  entry can be compared with the one before (field, before, after); older
  versions can be restored (with approval and a note when the wording is
  locked).
- *States:* no access (the Console's own "Your role cannot open this
  screen" for the Enquiry Manager; the editor's own message for a Viewer),
  not found (including a malformed reference, with no request sent),
  loading, success notices and toasts, error messages, and a stale-version
  refusal with "Reload the testimonial".

*Results (2026-12-23):*
- Frontend type check and lint clean.
- Backend: full suite 1,631 passed, 0 failed, no warnings (the flag test now covers the four new flags); Ruff lint and format clean.
- Browser, first full run (headless Edge, temporary servers on 8010/3010,
  protected test database, synthetic records only): 100 checks passed, 1
  failed. The failure was in the test script (it waited for testimonial rows
  before the deliberately failed list); see the closeout below for the
  corrected rerun.
- Accessibility (reported separately): axe 8 of 11 page checks passed, plus 4
  of 4 accessibility-tree checks. The 3 failures are outside the testimonial
  content: the shared Console "no access" screen has no level-one heading
  (existing, shared), and axe's `region` rule flags the shared skip link on
  the editor pages, as in Stage 4B with the Next dev overlay present (it
  passed on the list in this run and failed there in an earlier run). Both
  are to be rechecked in Stage 10 outside the dev overlay. **No real
  screen-reader test was done** (Stage 10).
- *Known limitations:* the Media Library screens do not show testimonial uses
  yet (Stage 5-5).

**Closeout and T8 follow-up (2026-12-23, owner request; accepted with Stage 5-4 on 2026-12-23).**
The owner accepted the main 5-4 implementation subject to two items:

1. *Browser test fix:* the error-state step now opens the list and waits only
   for the page title, then for the error message, never for testimonial
   rows (the list request is made to fail on purpose). Rerun of the whole
   Stage 5-4 browser suite: **101 checks passed, 0 failed**. Accessibility,
   reported separately: 12 passed, 3 failed (8 of 11 axe page checks and 4 of
   4 accessibility-tree checks). The 3 failures are the same shared items as
   above (the Console "no access" screen has no level-one heading; the `region`
   rule on the shared skip link, twice, on the editor). They are for Stage 10.
2. *T8 checker tightened* (`apps/testimonials/claims.py`): new phrase rules,
   each needing a specific context so ordinary wording is not flagged:
   - a position *in* a class, section, batch, school, college, district,
     mandal, state, country, India, exam, board, olympiad or competition
     ("came first in class", "1st in my school", "second in the district",
     "number one in my class", "highest in the state", "top in…");
   - "top of my/the class/school/…"; "top 10" (and three, five, ten…);
   - exam selections: cracked, cleared, qualified, selected, got (a) seat,
     got into or admitted, with JEE, NEET, EAMCET, EAPCET, NTSE, KVPY, NMMS,
     olympiad, IIT, NIT, AIIMS or entrance within three words;
   - prizes and awards: won, received, got, secured or awarded with a prize,
     award, trophy, scholarship, olympiad, competition or contest;
   - grades and results: "A1/A2/A+/O grade", "grade A1/A+", "first division",
     "centum", "cent per cent", "full marks", and "got 98 in maths".

   As before, a match is a warning for human review, not a finding that the
   claim is false. The wording can still be saved. Every publish still needs
   the second person's confirmation, and flagged wording still needs their
   reason. The author still cannot confirm, and only Publishers and Super
   Admins can. The confirmation, reason and wording are kept in the history,
   and the audit log keeps only short codes. No approval, consent or
   publishing rule changed.

   New backend tests (35): 18 claim phrasings are flagged; 15 near-misses are
   not ("first time", "the first in my family", "my first class", "first in
   line", "cleared my doubts", "won my confidence", "top floor", "top tips",
   "got into the habit", "selected to read in assembly", "olympiad preparation
   classes", "best-in-class explanations" and others). End to end, "came first
   in class" is saved and sent for review with the warning, cannot be
   published on the confirmation alone, is published with a reviewer reason
   that is kept in the history and not in the audit log, and cannot be
   confirmed by its own author. The earlier test that a claim no pattern finds
   still needs the confirmation now uses "Nobody in my school did better than
   me." (the old example is now flagged). The browser test checks that the
   editor names "first in class" in the warning.
   *Results:* testimonial tests 178 passed (143 before); full backend suite
   1,666 passed, 0 failed, no warnings (1,631 + 35 new); Ruff lint and format
   clean; no frontend file changed in the follow-up (type check and lint clean
   after the last frontend change).

### 4.12e Stage 5-5: Media Library admin screens (accepted 2026-12-23)

Screens for the accepted 5-3 backend. **No migration**; nothing was applied
to the development database. Backend changes are view and usage changes only:

1. *Source required on new uploads* (owner decision on 5-3): the upload API
   refuses a new image without `source` (400, nothing stored). Editing an
   existing image does not need one, so images uploaded earlier keep an empty
   source and show "Source not recorded"; nothing is filled in for them.
   Licensed stock still needs the licence details and the evidence reference.
2. *Testimonial uses* now say `withdrawn` (withdrawn testimonials are
   archived), still with the reference and status only.
3. *Image details* add `olderTestimonialVersions`: how many testimonial
   history entries name the image (already part of `olderPageVersions`, which
   blocks permanent deletion).

Screens (`frontend/src/components/admin/media/`, `lib/admin/media.ts`):

- *Upload:* a "Where these images come from" panel, required before
  uploading: Source (Own photo, Staff, Licensed stock, Other); for Licensed
  stock, licence details and where the evidence is kept; optional credit line
  and licence end date (a reminder only). Type offers Image, Logo, Banner and
  Illustration. Each picture can have a default caption. The rights and
  consent confirmations, file checks (JPEG, PNG, WebP only; SVG, disguised,
  damaged and oversized files refused by Django) are unchanged.
- *Library:* filters for type (four kinds), use (including "Used by a
  testimonial"), source (including "Source not recorded") and licence ending;
  cards show the kind, "Testimonial photo", "Source not recorded" and
  "Licence ending".
- *Image details:* name, description, alternative text, default caption,
  folder, type, source and licence fields (only what changed is sent). An
  image without a source keeps "Source not recorded" until someone who knows
  chooses one. Notices for "Source not recorded" and for a licence end date
  within 30 days (reminder only: never hidden, expired or removed). Read-only
  roles see a summary.
- *Where it is used:* "Pages and site areas" and "Testimonials" are listed
  apart. A testimonial shows its reference, status and "Consent withdrawn" when
  so, never the person; "Open testimonial" only for roles that can view
  testimonials. Delete stays disabled while anything uses the image, with the
  reason (testimonial photos stay protected, including archived and withdrawn
  ones); permanent deletion explains testimonial history entries. **No release
  feature for withdrawn testimonial media.**
- *Captions per place:* the page editor shows "Caption in this place
  (optional)" under each chosen page image (not logos or sharing images). It is
  stored on that image reference only; empty means the image's default
  caption. Choosing the current version or another image keeps the caption
  typed; replacing the picture in the library keeps page captions (5-3).
- *Testimonial photo chooser:* shows the rules, lists images only, and marks
  every image that cannot be used with "Cannot be chosen: …" (not showing
  people, under 400 × 400, wrong kind). Such cards stay focusable with the
  reason linked, and do nothing when pressed. The editor and Django check
  again. The centred square crop comes from the admin-only file address;
  the original is never changed; never for anyone under 18.
- *Testimonials dashboard:* count cards in two columns on phones.

Permissions unchanged: Super Admin, Publisher and Editor manage media;
Super Admin and Publisher can move to the recycle bin; Super Admin alone
deletes permanently; Viewer reads; Enquiry Manager has no Media access.

*Results (2026-12-23):*
- Backend: 19 new tests (`apps/media_library/tests/test_stage55.py`); three 5-3 tests
  adjusted for the source rule (the upload test helper now sends a source; tests of
  older images clear it in the test database). Related suites (5-5, 5-3, page
  release, testimonials): 266 passed. Full suite 1,685 passed, 0 failed, no warnings (1,666 + 19 new). Ruff lint and format clean.
- Frontend type check and lint clean.
- Browser (headless Edge, temporary servers on 8010/3010, protected test
  database, synthetic records only): **60 passed, 0 failed** on the final run.
  The first run had 54 passed, 1 failed: the test expected an Editor to see a
  disabled Delete button, but Editors cannot bin media (as approved). The check
  now confirms Editors see none, and a Publisher sees the disabled button with
  its reason and gets 409 `in_use` from the API.
- Accessibility (reported separately): 7 of 7 (axe on the library, image sheet
  with testimonial uses, upload with a missing source, page editor with a
  caption, the photo chooser; accessibility tree on the library and sheet).
  **No real screen-reader test** (Stage 10).
- *Left for later:* the shared Console "no access" screen heading and the
  skip-link `region` warning (Stage 10, from 5-4).

### 4.12f Stage 5-6: CMS Testimonials section and R9 report (accepted 2026-12-23)

**No migration** (page content is JSON; R9 has no table). Nothing was applied
to the development database; `testimonials.0001`–`0004` and `media.0003` are
still prepared and not applied. No public API (Stage 2D).

**1. The "Testimonials" section** (`apps/cms/library.py`, key `testimonials`)

- *Content:* small label, heading, introduction and a list of 1–12
  testimonials. Each item is `{id, visible, testimonial: "TST-XXXXXXXX"}`: a
  reference only. List order is display order; each item has its own
  visibility switch and the section has the usual visibility, layout,
  background, spacing, anchor and "join" settings, like every section.
- *Layouts:* "Quote cards" (`cards`, 1/2/3 columns) and "Large quotes"
  (`quotes`, one per row). Allowed on home, standard, class, board, subject
  and custom pages; not on legal or form pages.
- *The words, the name and the photo always come from the testimonial
  record* when the page is shown (`apps/testimonials/cms.py`). The page cannot
  change the verbatim wording (T5) or the chosen name (T4). Shown per
  testimonial: the display name as chosen (full name, first name and initial,
  initials or anonymous label), the caption (role, class, programme), the
  words and the photo (Media Library id, version and alternative text; the
  square crop, by its Admin Console address until Stage 2D). Never the full
  name when the person chose otherwise, the consent record, the proof
  reference, scope, notes, withdrawal details, history or who changed what.
- *Eligible* = status Published, all six consent details present, no
  withdrawal. Draft, In review, Unpublished, Archived and consent-withdrawn
  testimonials are never shown. A photo is shown only while it is still an
  acceptable testimonial photo (M5) and never for anyone under 18.
- *Choosing (server-enforced):* the editor's list
  (`/api/admin/cms/section-types/` → `references.testimonial`) holds only
  eligible testimonials, labelled "shown name · caption — start of the words".
  Saving a draft refuses any testimonial that is not eligible, unknown or
  malformed (400 with the field path), the same testimonial twice in one
  section, an empty list and more than 12. A testimonial that was already on
  the saved draft before it stopped being eligible may stay while the rest of
  the page is saved (so a withdrawal never blocks anyone), but:
  - the page record lists it as a problem ("Consent for this testimonial was
    withdrawn…" or "This testimonial is unpublished…");
  - **publishing the page is refused** until it is removed, also when the
    item or the whole section is hidden;
  - **restoring an old page version** that would bring back such a
    testimonial is refused.
- *Unpublishing or withdrawal takes effect at once, everywhere,* including
  pages that are already live: the page content is unchanged, but the
  testimonial is no longer sent (`page_payloads`), so it disappears. Nothing
  is deleted; the withdrawal itself is never blocked by a page (T6).
- *Who:* adding or changing the section needs "edit content" (Super Admin,
  Publisher, Editor). Viewers see it in the page record and preview; the
  Enquiry Manager has no access to pages. Testimonial names and preview data
  are sent only to accounts that may view testimonials (checked on the
  server, even though every role with page access has that today).
- *Two-person publishing of pages is unchanged:* the person who changed the
  page cannot publish it; a second Publisher or Super Admin does, after the
  wording of the section (label, heading, introduction) is approved. The
  testimonial words are not page wording: they were approved with the
  testimonial (T8 confirmation by its second person).
- *Audit and history:* page saves, publishing and restores are recorded as
  before, with field names only; no testimonial words or names in the audit
  log. Page versions keep the references, so history is complete.
- *Preview:* `/api/admin/cms/pages/<id>/preview/` and the version preview
  add `shared.testimonials` (eligible testimonials of that content only).
  The website renderer (`components/cms/Testimonials.tsx`) shows figure,
  blockquote and caption; anything not sent is left out.

**2. R9 "Testimonials and consent"** (`apps/reports/testimonials.py`, key
`testimonials-consent`)

- *Access:* needs "view testimonials": Super Admin, Publisher, Editor and
  Viewer open it; the Enquiry Manager cannot (403, recorded as denied). CSV
  and print: Super Admin and Publisher only, as for every report; exports are
  recorded with the filter names and row count only.
- *Counts:* total and by status; consent complete / incomplete / withdrawn;
  consent review due within 30 days (and how many are past the date; a
  reminder only, T7); possible claims (T8 flag); photos shown / not shown /
  protected (archived or withdrawn) / left out (no longer acceptable);
  testimonials not yet published, how many have everything a second person
  needs, and how many miss each requirement (each of the six consent details,
  parent or guardian consent for under-18s, explanation of a possible claim at
  publishing); testimonials on website pages, on live pages, and on pages but
  not shown now.
- *Rows:* one per testimonial (newest first, first 200 on screen, all in an
  export): reference, status, checks, photo state, missing requirements,
  pages, live pages, shown now, last changed. **No names, shown names, words,
  consent giver, proof reference, scope, notes or history**, on screen, in the
  CSV file or in the print view. Filter: a status or one of the checks.

**3. Public API contract (G2: documented now, built in Stage 2D)**

`GET /api/public/pages/<path>` will send, for a Testimonials section, only the
testimonials that are eligible at the moment of the request, in the page's
order, each as `{displayName, caption, text, photo: {url, width, height,
alt} | null}`, with public image addresses made in Stage 2D. Hidden items and
hidden sections are not sent. Nothing else about a testimonial is public.
Withdrawal or unpublishing removes it from the next response; cached copies
must expire quickly enough for that (cache rule to be decided in 2D).

*As built in Stage 2D (§4.12h):* the address is `GET
/api/public/pages/?path=<path>`; the testimonials travel once per page in
`shared.testimonials`, keyed by a neutral label (`t1`, `t2` ... in page order;
the Admin Console reference `TST-…` is never sent), each `{displayName, caption, text,
photo: {id, version, altText, src} | null}`. `src` is the public image address
without its size (the website adds `/square` or `/squaresm`); the width and
height come from the fixed square size. Nothing is cached (`no-store`), so a
withdrawal or unpublishing takes effect on the very next request.

**Tests** (synthetic data, protected test database only):
`apps/testimonials/tests/test_stage56.py` (section: roles, eligibility,
withdrawal and unpublishing, restore, two-person publishing, privacy, audit)
and `apps/reports/tests/test_r9.py` (R9: roles, counts, filters, privacy,
exports). Results are in the Stage 5-6 report.

### 4.12g Stage 5-7: final Stage 5 verification (done 2026-12-23; completed and accepted 2026-12-23)

No code change was needed: every suite passed, so nothing was fixed or
altered. No migration; nothing applied to the development database.

**Stage 5 status:** 5-1 data model, 5-2 Admin API and workflow (with the T8
"flag for review" correction), 5-3 Media Library backend, 5-4 Testimonials
screens, 5-5 Media Library screens and 5-6 CMS Testimonials section and R9
report are accepted. 5-7 (this verification) was completed and accepted by
the owner on 2026-12-23. **Stage 5 is complete.**

**Final results** (protected test database `test_rulingmind_academy_dev` and
temporary servers on ports 8010/3010 only):

| Check | Result |
|---|---|
| Backend, complete suite (`python -m pytest -q -p no:cacheprovider -rfEs`) | 1,744 passed, 0 failed, 0 skipped, 0 warnings (1 h 15 min) |
| Ruff lint and format | clean (226 files) |
| Frontend `npm run check` (type check and lint) | pass |
| Frontend `npm run build` (production) | compiled, 64/64 pages, no warnings |
| Browser 5-4 Testimonials screens | 101 passed, 0 failed; accessibility 14 passed, 1 failed (known, below) |
| Browser 5-5 Media Library screens | 60 passed, 0 failed; accessibility 7 passed, 0 failed |
| Browser 5-6 CMS section and R9 | 52 passed, 0 failed; accessibility 5 passed, 0 failed |
| Browser 5-7 keyboard, focus, headings, errors, sizes, privacy | 42 passed, 0 failed; accessibility 22 passed, 0 failed |

**Security verified** (backend tests, browser suites, all five roles):

- *Roles:* every testimonial endpoint for every role
  (`test_security_matrix.py`); signed-out, expired-session, role-removed and
  missing-CSRF requests refused; Enquiry Manager has no testimonial, media,
  page or R9 access (screens and API).
- *Two-person rules:* a testimonial author cannot publish or give the T8
  confirmation; a page author cannot publish the page.
- *Consent:* publishing needs all consent details; under-18 needs parent or
  guardian consent; withdrawal unpublishes and archives at once, is never
  blocked, cannot be reversed or republished, and removes the testimonial
  from every page at once; pages naming it cannot be published or restored.
- *T8:* the reviewer's confirmation is always needed; flagged wording also
  needs a reason, kept in history only.
- *Photos and media:* no photo of anyone under 18 (database rule and API);
  photos in use, archived, withdrawn or in history cannot be binned or purged;
  new uploads need a source; licensed stock needs details and evidence.
- *Privacy:* Viewers never receive the consent giver's name or proof
  reference (record, API, history); R9 holds references and flags only, on
  screen, in CSV and in print; exports are Super Admin and Publisher only. No
  names, wording or consent details in any requested address, in browser
  storage, in cookies or in the audit log; no IP addresses in the audit log.

**Accessibility and layout verified** (automated; not a screen-reader test):
on the testimonials list, new testimonial form, testimonial record, media
library, R9 and page editor: every control in the content is reached by Tab,
shows a focus ring and scrolls into view; one h1 and no skipped heading
levels; no unnamed controls; required-field errors are marked invalid and
read with their label and message; no sideways scrolling at 390, 820 and
1366 pixels wide. The skip link is the first Tab stop, is visible when
focused, and moves focus to the main content.

**Known issues (Stage 10):**

1. The shared "Your role cannot open this screen" message has no h1 heading
   (axe `page-has-heading-one`; seen on testimonials, media and pages for the
   Enquiry Manager). The message itself is correct and shows nothing else.
2. The skip link sits outside a landmark (axe best-practice `region`). It
   was reported in some earlier runs and not in the 5-7 runs; keep it on the
   Stage 10 list.
3. No real screen-reader test has been done. Stage 10 must include one, and
   an accessibility check outside the Next.js development overlay.
4. Next.js development-only "instant navigation" console notices appear on
   the temporary dev server; they are not application errors.

**Migrations, prepared versus applied (development database):**

| Migration | State |
|---|---|
| `testimonials.0001_initial`, `0002_role_permissions`, `0003_history_actions`, `0004_claims_review` | prepared, **not applied** |
| `media.0003_source_licence_kinds` | prepared, **not applied** |

Applying them needs, first, a fresh verified MySQL root backup and a media
backup made by the owner, and then a separate approval for each migration.
Until then the development database has no testimonial tables and the
Testimonials and Media Library additions run only on the test database.

**Remaining work:**

- *Stage 2D:* the public read API (contract in §4.12f): eligible
  testimonials only, public image addresses, cache rule so that a withdrawal
  takes effect quickly; connecting the public website to published CMS
  content.
- *Stage 10:* real screen-reader test; the two known accessibility items
  above; accessibility check outside the development overlay.
- *Still off:* the six public forms; no page or testimonial is published;
  no retention period approved (nothing is deleted automatically).

### 4.12h Phase 2D: public website connected to published CMS content (built 2026-12-24; C1, C2, C3 and C6 accepted; C4 deferred; Phase 2D not yet complete)

Decisions W1–W14 (approved 2026-12-23). **The connection is built but switched
OFF**: the public website still shows the pages from `frontend/src/content/`,
exactly as before. **No migration** was made or applied; nothing was
published; the development database was not opened. `testimonials.0001`–`0004`
and `media.0003` stay prepared and not applied (W13).

**1. The master switch (W4, W12)**

- `ACADEMY_PUBLIC_CMS=on` on the Next.js server turns CMS mode on; any other
  value or none means OFF. It is read when the site is built and started, so
  switching needs a new build and restart. In this phase it stays OFF.
- *OFF:* every route renders its own code, unchanged (only the wrapper
  `CmsOr` and `metadataFor` were added to the 27 pages); the catch-all route
  answers "not found"; `proxy.ts` lets public pages pass at once (C3).
- *ON:* header, footer, pages and titles come only from the published CMS
  content. There is **no hardcoded fallback** (W12): if the published header,
  footer or site details are missing, every page shows "This website is not
  available. Please try again later." (draft system text; the owner may change
  it). A core route whose CMS page is not live shows "not found".

**2. Public API** (`apps/cms/public.py`, `public_views.py`, `public_urls.py`;
mounted at `/api/public/`)

| Address | Sends |
|---|---|
| `GET /api/public/site/` | `{ready, missing, pages, header, footer, details, contact, legal, search}`: only the published version of each site-wide area; `pages` is the list of live page paths |
| `GET /api/public/pages/?path=/x` | `{path, kind, classLevel, board, content: {seo: {title, description}, breadcrumbs, sections}, shared}` of the **published version** only; the same 404 `{"status": "not_found"}` for a draft-only, unpublished or unknown page and for a bad path |
| `GET /api/public/media/<uid>/<version>/<size>/` | one private image copy, when it may be shown now (point 3) |

- *Allow-lists (W1):* every field is copied on purpose; nothing is passed
  through. Sections keep only `id, type, visible, settings, content`; hidden
  sections and hidden list items are removed; wording-approval data, notes,
  authors, history, ids of people and draft content are never sent. Contacts:
  only visible, confirmed items with a value; the privacy contact only when
  confirmed. Branding: only the logo for dark backgrounds, site name and
  label. A site area or page that has no published version does not exist for
  the public.
- *Links (W10):* a link to an internal page that is not live is sent with an
  empty address (in menus and lists it is left out); the website shows its
  words as plain text, never a link. External links and the Student Login
  address are checked as in Stage 9.
- *Testimonials:* only those eligible at the moment of the request (published,
  consent complete, not withdrawn), in `shared.testimonials` (§4.12f). The
  testimonial's Admin Console reference is replaced in the public copy by a
  neutral label (`t1`, `t2` ...), so no internal record identifier leaves;
  image ids are the random public image codes already in the address, and
  section and item ids are labels inside the page content, not database ids.
- *Security:* no sign-in, no session or CSRF cookie read or set, GET and HEAD
  only (others 405). Every answer has `X-Robots-Tag: noindex, nofollow` (W6),
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`. Data
  answers: `Cache-Control: no-store` (W2: no data cache). Preview and draft
  parameters are ignored; preview stays in the Admin Console only (W5).
- *A missing table* (for example the testimonial tables before their
  migration) is treated as "nothing there", not as an error.

**3. Public images (W3, W7, W8, W9)**

- Address: `/api/public/media/<32-hex uid>/<version>/<size>`. Sizes `thumb`,
  `medium` and `large` for pages; `square` and `squaresm` only for a
  testimonial photo. No original upload and no `full` address is offered; if
  a page size was not made (small image), the next larger copy up to `full`
  is sent. Square copies are never generated on request.
- *Checked on every request:* the image is not in the bin, its licence has not
  expired (W8: an expired image is hidden, never deleted or binned), that
  version is the one in use, and it appears in a visible part of a live page
  or the published logo (squares: on an eligible testimonial with that photo,
  not a minor, on a visible item of a live page). Otherwise the same 404 as
  for an unknown image.
- *Answer:* `Cache-Control: public, max-age=0, must-revalidate` and an ETag;
  a matching ETag gives 304 **after** the checks, so a hidden image is never
  served from a revalidated cache. `Content-Security-Policy: default-src
  'none'; sandbox`, `Cross-Origin-Resource-Policy: same-origin`, nosniff,
  noindex. Rate limit 600 per minute per visitor, counted by a keyed hash of
  the address (never the address itself; §4.13).
- Pages show the caption and credit line under the image when they exist
  (W9). No Next.js image optimiser (the plain `<picture>` of Stage 9 is used);
  no Open Graph image (W7).

**4. Next.js integration**

- `src/lib/cms/public.ts` (server only) fetches the two data addresses with
  `no-store` from `BACKEND_INTERNAL_URL`, once per request (`react` `cache`).
  CMS-mode rendering is dynamic (`connection()` inside `<Suspense>`), as
  `cacheComponents` requires.
- `app/(site)/layout.tsx`: in CMS mode the site shell (`CmsShell`) builds the
  header and footer from the published areas; otherwise the original markup.
- The 27 page files keep their own component; `CmsOr` shows the CMS page
  instead when the switch is on, and `metadataFor` gives the CMS title and
  description with robots forced to `noindex, nofollow` (W6).
- Custom pages (W11): `app/(site)/custom-pages/[...path]`, reached only through
  `proxy.ts` once the backend confirms that a custom page is published at the
  address (C3; the earlier fallback rewrite in `next.config.ts` is removed). The
  internal `/custom-pages/...` address itself gets the branded not-found page
  with a real 404 and noindex.
- `PublishedPages` gives every link the list of live pages, so `SiteLink`
  shows plain words for an unpublished page (W10). Forms on the four form
  pages are the real form components; they stay closed (forms OFF).
- *Content export tool* (`tools/content-export/`): because the page files now
  give their metadata through `generateMetadata` and import the CMS code, the
  loader gained stand-ins for `server-only`, `next/server` and `notFound`,
  always runs with the switch off, and the custom-pages route is skipped.
  The export was made again: pages, records, form wording and the rendered
  output of every page are **identical** to the previous export; only the
  file fingerprints changed (28 changed files, 1 new). The import fingerprint
  is unchanged, so the development database content still matches it.

**5. Results** (protected test database only; content imported there exactly
as in the development database and put live there)

- *Backend:* 52 new tests (`apps/cms/tests/test_public_api.py` 24,
  `apps/media_library/tests/test_public_media.py` 28), all passing, also after
  the change to neutral testimonial labels (run again: 52 passed); full suite
  1,796 tests: the full run gave 1,794 passed and 2 failed (the content
  export was out of date after the page-file changes; fixed below), then the
  11 test files that read the export were run again: 234 passed, 0 failed. Ruff: all checks passed, 232 files formatted.
- *Frontend:* type check and lint pass. Production build with the switch OFF
  passes and all 27 pages stay static, as before; production build with the
  switch ON passes.
- *Switch OFF equals the present website:* 26 of 27 pages identical to the
  snapshot taken before Phase 2D; on `/enquiry/student` only the form
  availability message differed (checked at a different moment).
- *CMS mode against the present website* (`docs/reports/phase-2d-comparison.md`):
  23 of 27 pages identical in title, description, headings, words, images,
  header and footer, with the same accessibility results. The 4 form pages
  miss the part around the form (point 6).
- *Browser checks, CMS mode (development server):* full run 211 passed,
  8 failed. 4 failures are the missing main heading on the form pages
  (point 6). 1 is a fault in the check itself: on `/faq` it counted an in-page
  link whose words mention Student Login; every real Student Login link went
  to `https://learn.rulingmind.com`. 3 (withdrawal) failed because the test
  sign-in had expired; after a fresh sign-in the short run passed 60 of 60,
  including withdrawal (photo 404 and testimonial gone at once, the other
  stays), keyboard order and focus rings, skip link, phone menu and Escape,
  and reduced motion. Also checked: custom page, image addresses, captions and
  credits, alt text, unpublished links shown as plain words, expired licence
  hides image and caption at once, unpublishing a page and turning off the
  header take effect at once, admin preview needs sign-in, draft and preview
  parameters ignored, `/custom-pages` refused, no cookies, nothing in local
  storage, no script errors, no sideways scrolling at 390, 820 and 1366 px.
- *Regression (switch OFF, shared CMS components changed):* browser suite
  5-5 60 passed, 0 failed (accessibility 7/0); 5-6 52 passed, 0 failed
  (accessibility 5/0).
- *Production smoke test (switch ON, `next start`):* all 27 pages and the
  synthetic custom page 200, correct titles, `noindex, nofollow`, no admin
  addresses and no draft-only text in any page; pages
  `Cache-Control: private, no-cache, no-store`; no cookie.
- *Accessibility (axe):* the same findings in both modes on 23 pages; they
  already exist on the present website (header logo name, faint decorative
  numbers, a list of terms). New only on the 4 form pages: no main heading.
  **No real screen-reader test was done** (Stage 10).
- *Performance* (test database, Django development server, one visitor):
  site data median 107 ms, page data median 132 ms, image median 155 ms.
  Production page render (full answer, `next start`): median 0.30–0.95 s per
  page. The development server took 8–26 s per page because of compiling; not
  a production figure. No data cache (W2): every visit asks the backend twice.

- *Final verification (2026-12-24, `docs/reports/phase-2d-verification.md`):* full
  backend suite 1,796 passed, 0 failed, 0 skipped, 0 warnings; `npm run check` and
  the normal production build pass; browser switch ON 226 passed, 4 failed (the
  form pages' missing main heading), switch OFF 303 passed, 0 failed (every page
  word for word as before Phase 2D). Dry run for the four form pages:
  `docs/reports/phase-2d-form-pages-dry-run.md` (not applied).

**6. Known limits and owner decisions**

- *Form pages:* the 4 CMS drafts hold only the form section; the breadcrumb,
  top banner with the main heading, facts row, "Before you start" and "Prefer
  to read first?" exist only in code. Decide: add these sections to the drafts
  (a change to development database records, separate approval) before
  switching on.
- *Form wording* (labels, messages) still comes from the website code, not
  from the CMS.
- *Not-found status:* fixed by correction C3 (item 9 below): CMS mode now
  gives a real 404, decided in `proxy.ts` before rendering. The not-found page
  uses the site name and tagline from code.
- *"This website is not available"* is draft system text.
- *Pre-existing accessibility items* above, for Stage 10.
- *Before `media.0003` is applied* the public API sends no images (the
  licence fields it checks do not exist yet; treated as "not shown", never an
  error); before `testimonials.0001`–`0004`, no testimonials.
- *Switching on* also needs: the prepared migrations applied (with backups and
  separate approval), the pages, areas and any testimonials published by the
  two-person process, and a rebuild with the switch on.

**7. Notes for Stage 10 (hosting)**

- Proxy `/api/public/` to Django like `/api/`; do not add a cache in front of
  the data addresses (they are `no-store`), and keep `must-revalidate` for
  images so hiding an image takes effect at once.
- The rate limit needs the real visitor address from the trusted proxy
  (§4.13).
- Set `ACADEMY_PUBLIC_CMS` for both `next build` and `next start`, only after
  the owner approves switching on, the migrations are applied (with backups)
  and the pages are published by the two-person process.
- Search-engine indexing stays off (noindex) until the owner decides
  otherwise.

**8. Correction C2: form wording from the CMS (built 2026-12-24, owner-approved; six drafts not yet corrected)**

- *Switch ON:* each form uses the words of its page's **published** form section,
  mapped once by `frontend/src/lib/cms/formWording.ts` (`formWordingFromCms`);
  the Admin Console preview uses the same mapping on the draft. Fields, their
  order, required fields, lengths, formats, choice values and the server checks
  stay in code. If the published section lacks a text the form needs, the form
  is not shown (no hard-coded fallback). *Switch OFF:* the code words
  (`content/forms.ts`, `codeWording`), unchanged.
- The two length messages are plain templates in `content/forms.ts`
  (`validation.messageRange` "Write between {min} and {max} characters.",
  `validation.messageMax` "Use no more than {max} characters."), filled by
  `messageProblem`. The export takes them as they are; before, it passed the
  text "{min}" to a number-based function and so exported the max message for
  both (`tools/content-export/documents.mjs`).
- CMS rules (`apps/cms/form_wording.py`): both messages must keep their
  placeholders; every part, every field's wording and every fixed choice (Class
  6–12, "I am") must be present and shown (owner decision); every text the form
  needs, including the privacy tick-box text, its link and its message, must be
  filled in. The editor already offers no Hide, Add or Delete for those lists.
  Managed choices (contact topics, callback times and topics) can still be hidden.
- `manage.py correct_form_messages` (`apps/cms/form_message_corrections.py`):
  dry run by default; `--apply --fingerprint`; replaces only
  `messages.invalidMessageRange` in the six form drafts; refuses a page that is
  missing, published, in review, already corrected or edited; never publishes.
  The development drafts are corrected only after a verified backup and the
  owner's approval (report: `docs/reports/phase-2d-c2-implementation.md`).
  Applied to the six development drafts on 2026-12-24 and verified.

**9. Correction C3: real HTTP 404 and 503 (built 2026-12-24, owner-approved)**

- *Why:* in CMS mode the site layout streams (Suspense, needed for live data
  with `cacheComponents`), which fixes the status at 200 before a page can call
  `notFound()`. The decision is therefore made in `src/proxy.ts`, before
  rendering.
- *Backend:* `GET /api/public/live/?path=` answers only
  `{"live": bool, "ready": bool}`: is a page published at the address, and are
  the header, footer and valid Website details published (the same rule as
  `site()["ready"]`, `public.site_ready()`). Same rules as the other public
  addresses: no sign-in, GET/HEAD only, `no-store`, `noindex`, nothing written,
  a malformed path is simply not live. `/custom-pages` is a reserved address
  (`RESERVED_PREFIXES`), so no custom page can be given it.
- *Proxy* (`src/proxy.ts`): matcher `/admin`, `/admin/*`, `/custom-pages`,
  `/custom-pages/*` and every page address (not `/api/`, `/_next/` or files with
  an extension). `/admin` behaviour is unchanged. Switch OFF: public pages pass
  at once. Switch ON, in order: an address no CMS page can have → 404; live check
  (3-second limit, no cache, owner decision) fails or times out → 503; not
  ready → 503; not live → 404; live core route → passes; live custom page →
  `/custom-pages/<path>`. 404 = a rewrite to an address no route has, so
  Next.js answers with `app/not-found.tsx` (unchanged design) and status 404;
  `X-Robots-Tag: noindex, nofollow`, `no-store`. 503 = a small page in the
  navy/gold colours with the existing words "This website is not available /
  Please try again later.", `Retry-After: 60`, noindex, no details.
- `src/lib/cms/routes.ts`: the 27 core addresses and the address rule; a backend
  test checks the list against the route folders and the backend's `CORE_PATHS`.
- Cost with the switch ON: one small backend request per page view and per
  link-follow. A page unpublished in the instant between the check and the
  render still gets the old streamed not-found (status 200).
  Report: `docs/reports/phase-2d-c3-implementation.md`.

**10. C6 final integrated testing (reviewed and accepted 2026-12-25)**

- Report: `docs/reports/phase-2d-c6-testing.md` (kept unchanged); acceptance
  recorded in `docs/reports/phase-2d-correction-plan.md`.
- *Accepted design variation (owner decision, Option B):* with the CMS switch
  on, `/enquiry/student`, `/enquiry/course`, `/enquiry/class` and
  `/callback-request` use the form section layout "Text beside the form"
  (`panel-left`, from Stage 4A-4). Their "Before you start" panel is drawn under
  the page heading with an h3, where `/enquiry` and the present website draw it
  beside the form with an h2 (`panel-right`). Accepted as it is; no database
  change is required or planned for it.
- C4 (links to the form pages) stays deferred until the forms are opened.

### 4.13 Client address and rate limits (Stage 4A-1)

One implementation for the whole backend: `apps/core/net.py`, used by the
Admin Console sign-in limits and the public forms.

- **Address used only for rate limits.** It leaves `apps.core.net` only as a
  keyed hash (`salted_hmac` with the server's `SECRET_KEY` and a salt per
  purpose), used as a cache key that expires with the limit window. It is
  never stored in the database, written to a log, put in the audit log or
  returned in a response.
- **`X-Forwarded-For` is read only with trusted proxies.** The setting
  `TRUSTED_PROXY_COUNT` comes from `DJANGO_NUM_PROXIES` (default 0; negative
  or unreadable values count as 0). With n trusted proxies the n-th entry
  from the right is the client; entries further left were written by the
  client and are ignored. With 0 the header is never read. A missing, short
  or malformed header falls back to the connection address (`REMOTE_ADDR`).
- **Buckets.** An IPv6 address counts as its /64 network; an IPv4-mapped
  IPv6 address counts as the IPv4 address; anything unreadable shares one
  "unknown" bucket.
- **Fixed weakness (before 4A-1):** the settings turned 0 into "not set"
  (`0 or None`), and Django REST framework then used the whole
  client-supplied `X-Forwarded-For` header as the identity, so a client
  sending a new fake header with every request was never limited, and the raw
  value was part of the cache key. `REST_FRAMEWORK["NUM_PROXIES"]` now always
  equals `TRUSTED_PROXY_COUNT`, and the Academy's throttles use
  `apps.core.net` only.
- **Deployment check:** `manage.py check --deploy` warns (`core.W001`) while
  the count is 0, as a reminder to verify it. It cannot know the right
  number and never sets one.
- **Template value:** `backend/.env.example` ships with
  `DJANGO_NUM_PROXIES=0` (forwarded headers never trusted). No example or
  template suggests another number; the real count is set only after the
  verification below.

**How to verify `DJANGO_NUM_PROXIES` on the real hosting (never guess it):**

1. Write down the real path of a request: visitor → (CDN?) → (load
   balancer?) → Nginx → (Next.js?) → Django. Count only the proxies that
   **every** request must pass through **and** that **append** the address
   they received the request from to `X-Forwarded-For` (Nginx:
   `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`). A
   proxy that replaces the header, or that some requests can skip, needs a
   different set-up first; stop and review it.
2. Make sure Django cannot be reached except through those proxies (it
   listens only on a private address or the firewall blocks it). Otherwise
   anyone can connect directly and write the header themselves.
3. Set `DJANGO_NUM_PROXIES` to that count on a staging server, with the
   forms still switched off. Form POSTs are counted even while switched off,
   so the check needs no live form and stores nothing.
4. **Spoofing test:** from one computer, send four POSTs within a minute to
   `/api/forms/contact/` with the site's `Origin`, the header
   `X-Academy-Form: 1`, a JSON body, and a **different made-up**
   `X-Forwarded-For` value each time. The answers must be 503, 503, 503 and
   then **429**. If the fourth is not 429, the count is too high: a client
   can choose its own address.
5. **Separation test:** straight after, send one such POST from a
   **different network** (for example a phone on mobile data). It must get
   **503**, not 429. If it gets 429, the count is too low: every visitor
   shares the proxy's address.
6. Wait one minute (or ten for the hourly limit) before repeating, and
   record the result with the date and the hosting set-up. Repeat after any
   change to the proxies, CDN or load balancer.

### 4.13a Stage 10 Item 2: browser security headers and CSP (built 2026-12-25, REPORT-ONLY; accepted 2026-12-25)

Owner decisions D1–D9 (2026-12-25). **The Content Security Policy (CSP) is sent
as `Content-Security-Policy-Report-Only`: the browser reports what it would
block and blocks nothing.** Enforcement needs a separate owner approval
(changing `REPORT_ONLY` in the two files below). No migration, no new package,
no change to caching (Item 3), cookies, CSRF, MFA, sessions or publishing.

- **Where** (D7: production builds only; `next dev` sends none of the new
  headers):
  - `frontend/src/lib/security-headers.ts`: every policy text, in one place.
  - `frontend/next.config.ts` `headers()`: the shared headers on every page
    and file except `/api`.
  - `frontend/src/proxy.ts`: the CSP per page, plus `Referrer-Policy` and
    `X-Frame-Options` on public pages; the Admin Console's existing headers
    are unchanged.
  - `backend/apps/core/security_headers.py` (D8), straight after Django's
    `SecurityMiddleware`: every Django answer.
- **Why `script-src 'unsafe-inline'`** (D1, D2): every page, the Admin
  Console shells included, is pre-built (`cacheComponents`). Next.js puts
  its page data in 10–36 inline scripts per page that change per page and
  per build, and a nonce needs every page rendered on each request (the
  Next.js 16 CSP guide: nonces are incompatible with pre-built pages). Hashes
  cannot cover the page data, and a hash or nonce in the policy makes
  browsers ignore `'unsafe-inline'`. **Never `'unsafe-eval'`.** The only
  hand-written inline script is the fixed motion script in `app/layout.tsx`;
  React escapes all CMS text; the one `dangerouslySetInnerHTML` holds that
  constant. No nonce or Trusted Types trial (D2).
- **Policies** (report-only; `frame-ancestors` is part of each policy but is
  not sent while report-only, because browsers ignore it there;
  `X-Frame-Options` protects every page today):
  - *Public pages* (all 27, switch ON and OFF, and the not-found page):
    `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self';
    style-src-elem 'self'; style-src-attr 'unsafe-inline'; img-src 'self';
    font-src 'self'; connect-src 'self'; frame-src 'none'; media-src 'none';
    worker-src 'none'; manifest-src 'self'; object-src 'none'; base-uri
    'none'; form-action 'self'` (+ `frame-ancestors 'none'`). D3: style
    attributes allowed, `<style>` elements not. The `/contact` map embed has
    no approved address; its exact address is added only when it is approved.
  - *Admin Console*: the same, with `img-src 'self' data: blob:` (MFA QR
    code, upload preview) and `frame-src 'self'` (page preview); the preview
    frame (`/admin/preview/<id>/frame`) would get `frame-ancestors 'self'`.
  - *503 "not available" page* (switch ON): `default-src 'none'; style-src
    'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'`
    (`img-src 'self'` for the browser's own `/favicon.ico` request).
  - *Django answers*: `default-src 'none'; base-uri 'none'; form-action
    'none'`, only where an answer has no CSP of its own: the enforced
    `default-src 'none'; sandbox` of the Media Library and public image
    answers is kept unchanged. Headers a view sets itself are never replaced.
- **Other headers.** Next.js pages and files (not `/api`):
  `X-Content-Type-Options: nosniff`, `Permissions-Policy` (below),
  `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy:
  same-origin`, `X-Permitted-Cross-Domain-Policies: none`; public pages also
  `Referrer-Policy: same-origin` (D6) and `X-Frame-Options: DENY`. Django
  answers also get `Permissions-Policy` and `Cross-Origin-Resource-Policy:
  same-origin` (it already sent nosniff, `same-origin` referrer, COOP and
  `X-Frame-Options: DENY`).
  `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(),
  usb=(), serial=(), hid=(), bluetooth=(), midi=(), display-capture=(),
  publickey-credentials-get=(),
  publickey-credentials-create=(), xr-spatial-tracking=(), accelerometer=(),
  gyroscope=(), magnetometer=(), autoplay=(), fullscreen=(self)` (the same
  list in both files; a backend test compares them). The clipboard is not
  restricted (the Admin copy button). `browsing-topics` was removed
  (2026-12-25): Edge and Chrome 159 no longer recognise it and log an error
  on every page.
- **Admin report print view** (`/admin/print/<report>`): its A4 landscape,
  12 mm page rule moved from an inline `<style>` element (not allowed by
  `style-src-elem 'self'`) to
  `frontend/src/components/admin/reports/print-page.css`, as a named page
  (`@page report-print`) on the print wrapper `.report-print-page`, so it
  never applies to other printouts after in-app navigation.
- **Violation reports** (D4, R1): no report address. The test browsers find
  them (DevTools issues and console messages, with a deliberate-violation
  check that proves they are seen).
- **HSTS** (D5, *deferred*): Django's production settings already send it on
  Django's answers. For the Next.js pages it is to be added **in Nginx only,
  on HTTPS, at the production server set-up** (not now; there is no Nginx
  configuration yet), ramped `max-age=300` → `86400` → `31536000`,
  `includeSubDomains`, no preload, and never on localhost. Nginx must not add
  a CSP (two CSP headers are both applied).
- **Rollback:** restore the backed-up `next.config.ts`, `proxy.ts` and
  `base.py`, delete the two new files and their test, rebuild. No database
  part.

### 4.13b Stage 10 Item 3: cache policy (built 2026-12-25; accepted 2026-12-25)

Owner decisions C1–C5 (2026-12-25). No migration, no new package; the CSP stays
report-only and HSTS stays deferred. **Rule: nothing private, unpublished or
form-related may be kept by any cache, and nothing public may be kept by a
shared cache without checking with the server first.**

| Answer | `Cache-Control` | Set by |
|---|---|---|
| 27 public pages, switch **OFF** (pre-built) | `public, max-age=0, must-revalidate` (C1; was Next.js's `s-maxage=31536000`) | `src/proxy.ts` + `src/lib/cache-policy.ts`, production builds only |
| 27 public pages, switch **ON** | `private, no-cache, no-store, max-age=0, must-revalidate` | Next.js (pages call `connection()`) |
| Not-found page (switch ON, and `/custom-pages/*` in both modes) | `private, no-cache, no-store, max-age=0, must-revalidate` | Next.js (rendered per request) |
| 503 "website not available" page | `no-store` | `src/proxy.ts` |
| Not-found page, switch OFF | Next.js's own value (not shared; checked) | Next.js |
| Admin Console pages (preview and print included) | `no-store, must-revalidate` | `src/proxy.ts` `adminGate` |
| `/_next/static/*` | `public, max-age=31536000, immutable` (file names change with every build; cannot be overridden) | Next.js |
| Admin API, CSV exports, Admin image files | `no-store, private` (C4: images stay `no-store`) | `AdminSessionMiddleware` |
| Public data API, enquiry and form endpoints, health | `no-store` | each view |
| Public images | `public, max-age=0, must-revalidate` + ETag; every check runs **before** a 304, so a hidden image is never served from a cache | `apps/cms/public_views.py` |
| Any other Django answer (404, errors, slash redirects) | `no-store`, only where nothing was set (C2) | `apps/core/security_headers.py` |

- **No server-side caching:** no `use cache`, ISR or `revalidate`; every
  backend fetch is `no-store`; Django caches no answers. So publishing,
  unpublishing and image withdrawal need **no purge** and show at once
  (switch ON). An open browser tab gets a newly published header or footer
  at its next full page load (Next.js keeps shared layouts during in-site
  navigation).
- **`frontend/src/lib/cache-policy.ts`** holds no website text and is in the
  content export's skip list (`importer.py`, `export.mjs`).
- **Nginx / CDN rules (C3; to configure at the production server set-up,
  not now):**
  1. Never cache HTML pages or `/api/*` in Nginx `proxy_cache` or a CDN; never
     add, remove or rewrite the application's `Cache-Control` (the one-year
     immutable rule for `/_next/static/*` may be honoured as sent).
  2. If a CDN is ever used, purge any HTML it holds at every deploy and
     whenever the CMS switch is turned on or off.
  3. At every deploy, keep the previous build's `/_next/static` files for at
     least one deploy, so open tabs and revalidating caches never ask for a
     removed file.
  4. Route `/api/*` with Django's trailing slash added (§3.3), so no slash
     redirect is sent.
  5. Do not cache error answers (`proxy_cache_valid` none for 404/5xx).
- **Rollback:** restore `src/proxy.ts`, `apps/core/security_headers.py`,
  `importer.py` and `export.mjs` from the backup and delete
  `src/lib/cache-policy.ts`; rebuild. No database part.

### 4.13c Stage 10 Item 4: shared rate limits in Redis (built 2026-12-25; accepted 2026-12-25 for laptop work only; Linux staging checks blocked until a staging server exists)

Owner decisions RL1–RL17 (2026-12-25). No migration, no database change, no
frontend change. **Every existing limit, the requests that count and every
unlimited endpoint are unchanged (RL10).**

| Limit | Value | Counted per | Key (after `<prefix>:rl:`) |
|---|---|---|---|
| Admin sign-in endpoints | 10/min | hashed client address, POST only | `adm-ip:login:<hash>` |
| MFA verify, set-up, confirm | 10/min | hashed client address, POST only | `adm-ip:mfa:<hash>` |
| Password change, recovery codes, turning MFA off | 10/min | administrator | `adm-user:<id>` |
| Media uploads | 120/hour | administrator | `adm-user:<id>:media` |
| All six public forms together | 3/min and 10/hour | hashed client address, every POST (also while forms are off) | `forms-rate:burst:<hash>`, `forms-rate:sustained:<hash>` |
| Public images | 600/min | hashed client address | `public-media:<hash>` |

The sign-in lockout, the 5-wrong-codes MFA limit, django-otp's delays and
the single-use form tokens stay in MySQL, unchanged.

- **How it counts (RL1, RL2-B):** `backend/apps/core/ratelimit.py`. One Lua
  script per decision, run inside Redis as one step: drop request times older
  than the window, count the rest, refuse at the limit, otherwise record this
  request. It is the same exact sliding log as Django REST framework's own
  limiter (refused requests are not recorded; each limit decides on its own,
  so the hourly form limit also records a POST the per-minute limit refused).
  Time comes from the Redis server, so all servers share one clock. Requests
  arriving together from any number of processes can never both see the same
  count.
- **Keys (RL12):** `<prefix>:rl:<key>` with `ACADEMY_RATE_LIMIT_KEY_PREFIX`
  naming the environment (`rma-prod`, `rma-staging`, …). Only keyed hashes
  and administrator ids: no address, email address or token reaches Redis.
  A key expires one window after its last recorded request. At most `limit`
  entries per key.
- **Connection (RL4, RL6):** `ACADEMY_RATE_LIMIT_REDIS_URL` in the server's
  `.env` only (it holds the password). Connect timeout 0.25 s, read timeout
  0.25 s, **no automatic retries** (redis-py would otherwise retry 10 times),
  4 connections per server process, RESP2, no `CLIENT SETINFO`.
- **Redis outage (RL3, RL14):** any Redis error switches that server process
  to the previous per-process limiter (unchanged) for 30 seconds, then Redis
  is tried again. One warning per pause and one note on recovery are logged,
  naming only the kind of error, never the address, a key or the password.
  Worst extra wait for a visitor: one 0.25 s timeout per process per pause.
- **Start-up (RL5, RL15):** `config/settings/prod.py` refuses to start unless
  the URL is set, uses `redis://` (127.0.0.1, ::1 or localhost only),
  `rediss://` (TLS, required for another machine) or `unix://`, includes the
  Redis user's **name and** password (R3, 2026-12-26: the name is read from
  the address, otherwise from `?username=`; a missing or empty name and the
  switched-off `default` user are refused), and the prefix is
  `rma-<letters>`. Redis is not
  contacted at start-up. `manage.py check --deploy` reports `core.W002`
  while rate limits are per process.
- **Development and tests:** no URL, so the per-process limiter is used, as
  before. `ACADEMY_TEST_RATE_LIMIT_STORE=fakeredis` runs any tests against an
  imitation Redis (fakeredis + lupa, dev only, RL13) that executes the real
  Lua script. No Redis is installed on the development laptop (RL8).
- **Packages:** `redis==8.2.1` (needs Python 3.11+, RL17); dev only:
  `fakeredis==2.42.0`, `lupa==2.9`, `sortedcontainers==2.4.0`.

**Redis server set-up (RL6, RL7; at the Linux staging/production set-up, not
done yet).** Redis 7 or later, dedicated to these counters:

```
bind 127.0.0.1 -::1          # or: port 0 + unixsocket /run/redis/redis-server.sock, unixsocketperm 770
protected-mode yes
save ""
appendonly no
maxmemory <set from staging measurements>
maxmemory-policy noeviction
aclfile /etc/redis/users.acl
```

`users.acl` (one user; `#<sha256>` is the SHA-256 of a password generated on
the server, for example with `openssl rand -hex 32`):

```
user default off
user rma-ratelimit on #<sha256> resetchannels ~rma-prod:rl:* -@all +evalsha +script|load +time +pexpire +zremrangebyscore +zcard +zrange +zadd
```

Staging uses its own user and `~rma-staging:rl:*`. Redis checks the
commands inside the script against the same list.

**Still to do on Linux staging (not possible on the development laptop):**
real Redis with the permissions above (the app cannot run `FLUSHALL`, `KEYS`
or `CONFIG`, or touch other keys; staging cannot read production keys);
Gunicorn with several workers (11th sign-in POST → 429 from any worker;
forms 503, 503, 503, 429; 601st image → 429); several processes at once
(exactly the limit allowed); Redis stopped, blocked and full (fallback,
timeouts, recovery); memory per key measured and `maxmemory` set; the proxy
count checks of section 4.13 with Redis in place.

**Known, not changed (RL11):** wrong MFA codes sent at the same moment in
one sign-in are not all added to the 5-attempt counter (session data: last
write wins). The per-address MFA limit (10/min) and django-otp's own delay
(in MySQL) still apply: in the diagnostic only 1 of 10 simultaneous six-digit
guesses was compared with the device. A fix needs separate approval.

**Rollback:** restore the backed-up files (requirements, settings,
`checks.py`, the three limiter modules, `conftest.py`, docs), delete
`apps/core/ratelimit.py`, `apps/core/ratelimit_config.py` and
`apps/core/tests/test_ratelimit.py`, uninstall the four packages, remove the
two variables from the server's `.env` and restart. No database part.

---

## 5. Integrated admin panel (`/admin`)

- `academy.rulingmind.com/admin` is ONE **custom, RULINGMIND-branded Admin
  Console** built in Next.js, with one sign-in for every module.
- It talks only to staff-only endpoints under `/api/admin/*`.
- **Phase 1 (built):** secure sign-in and the console shell. See
  [decision 0003](decisions/0003-admin-console-authentication.md) and
  [admin-access-recovery.md](admin-access-recovery.md).
  - Sign-in: email + password, then TOTP MFA (authenticator app) with ten
    hashed one-time recovery codes. MFA is mandatory for all five roles
    (since 2026-12-21). An account without MFA sets it up at its next
    sign-in; a session opened without MFA is ended at its next request
    (reason `mfa_now_required`, written to the audit log).
  - Django session authentication (HttpOnly, SameSite=Lax cookies; Secure in
    production). The session key rotates at sign-in; sessions end after 30
    minutes idle or 8 hours in total; CSRF is checked on every
    state-changing request, including sign-in.
  - Lockout: 5 failed sign-ins per email address → 15 minutes (stored in the
    database as a keyed hash). Rate limit 10 attempts per minute per client
    (keyed hash of the client address from `apps.core.net`, see
    [section 4.13](#413-client-address-and-rate-limits-stage-4a-1); cache
    only, about a minute). No IP address is ever
    stored in the database, written to logs or put in the audit log.
  - Audit log (`apps.audit`): append-only, kept 1 year
    (`manage.py prune_audit_events`), no IP addresses, no secrets, only the
    names of changed fields.
  - Modules: Dashboard (real data only), Users and roles (Super Admin),
    Audit log, My account. The sidebar shows only modules that exist.
- `src/proxy.ts` (Next.js 16 renamed `middleware.ts` to `proxy.ts`): for
  `/admin` and `/admin/*` it redirects visitors without a session
  cookie to `/admin/login` and adds `X-Robots-Tag: noindex, nofollow` and
  `Cache-Control: no-store`. It is a convenience, not the security boundary:
  the API checks the session, role, MFA and permissions on every request,
  and the admin pages contain no data. Since Phase 2D C3 it also sees public
  page addresses (§4.12h item 9); with the CMS switch off they pass unchanged.
- Roles are Django groups (created by migration `accounts.0003`, no accounts
  created):
  - **Super Admin**: full access, including users, roles, the full audit log,
    custom pages and site settings (the Student Login address is Super Admin
    only);
  - **Publisher**: edit, review, publish and unpublish content; menus;
    academic structure;
  - **Editor**: edit content and submit it for review; never publish;
  - **Enquiry Manager**: enquiries only: view and change (assign, status,
    notes) from Stage 4B; never delete;
    no website content access;
  - **Viewer**: read-only.
  The permission table is fixed in `apps/accounts/roles.py` and granted by
  migrations `accounts.0003` and `cms.0002`.
- **Phase 3, Part A (completed and approved): academic records screens.**
  `/admin/academics` lists the seven classes, all alike, and the records:
  programmes, subjects, boards, courses, academic years, delivery modes,
  batches and fees. No migration, no data entered, no public change.
  - **Rules** are in `apps/academics/rules.py`. A change names the `updatedAt`
    that was seen, otherwise 409 `edit_conflict`. The seven classes cannot be
    deleted, hidden or renumbered. Short codes are fixed after creation.
    Records that a page or record uses cannot be deleted; the answer names
    where they are used.
  - **Fixed class programmes (built and accepted by the owner, 2026-12-27):**
    `rules.CLASS_PROGRAMME` fixes Foundation 6–8, Excel 9–10, Aspire 11–12.
    `check_class_programme` (inside `check_change`, so for edits, new classes and
    restored versions alike) refuses another or no programme on `programmeId`, and
    any class number outside 6–12. Changes that leave the programme alone are
    unaffected. Backend only: the Programme drop-down is unchanged (owner decision).
    No migration, no data change. Tests: `academics/tests/test_class_programme.py`
    (28); full suite 2,196 passed.
  - **Fees and batches** start private. Approving is a separate request;
    changing an approved one makes it private again.
  - **What a class offers** (`class-levels/<id>/offer`) is one table of
    subjects and boards per class, saved as a whole for that class only.
  - **Subject pages:** one independent page per class and subject,
    `/class-<n>/<subject>` (`cms/subject-pages`, Super Admin), always created
    empty. The pages `/subjects/mathematics` and `/subjects/science` stay.
  - Faculty profiles come later.
- **Stage 4A-1 (built and tested 2026-12-21; accepted): secure
  client address and form abuse protection.** No migration, no database
  change, forms still switched off. One shared client-address module
  (`apps/core/net.py`) for the Admin Console and the forms; the
  forwarded-IP spoofing weakness fixed; only keyed hashes in cache keys; one
  rate-limit budget shared by every public form; one-use form tokens (tokens
  now carry a random part); a deployment check reminding to verify
  `DJANGO_NUM_PROXIES`. Details: [section 4.12](#412-batch-2d-enquiry-and-contact-forms)
  and [section 4.13](#413-client-address-and-rate-limits-stage-4a-1). Owner
  decisions for Stage 4A (2026-12-21): six separate forms; labels and some
  dropdown choices editable in the CMS; validation and security in code;
  forms stay switched off until the consent and privacy arrangements for
  children are reviewed and approved (a tick-box alone is not treated as
  valid parental consent).
- **Stage 4A-2 (design approved; built; 1,015 tests accepted; migrations
  applied to the development database and verified 2026-12-21; stage
  accepted): one table
  for the six forms and database-enforced one-use tokens.** Owner decisions:
  plain SHA-256 of the complete signed token, UNIQUE index, the database as the
  final authority (no cache), two separate migrations with row guards, genuine
  concurrency tests. Backup taken by the owner first:
  `rulingmind-academy-db-backups/pre-stage4a2-2026-12-21` (39 tables). Details
  in [section 4.12](#412-batch-2d-enquiry-and-contact-forms).
- **Reports and analytics: summary (Stages R-1 to R-6 completed and
  accepted 2026-12-21).**
  Read-only reports R1–R7 in the Admin Console, built in stages R-1 to R-6
  (details of each stage below). Enquiry reports (R8) belong to Phase 4.
  R9 (testimonials and consent, `testimonials-consent`) was added in Stage
  5-6 (section 4.12f): Super Admin, Publisher, Editor and Viewer open it, the
  Enquiry Manager does not. No tables of their own, no migration.
  - **Where:** "Reports" in the sidebar (every role) → `/admin/reports`
    (the reports the role may open, grouped) → `/admin/reports/<key>`.
    The dashboard's "At a glance" cards summarise R1–R4 and R6. Print view:
    `/admin/print/<key>`.
  - **The reports:** R1 `academic-completeness`, R2 `class-offer`, R3
    `programmes-courses`, R4 `batches-fees`, R5 `publishing`, R6 `media`,
    R7 `admin-activity`. Every figure is worked out on the server
    (`apps/reports`); the screens only lay it out. Counts, never
    percentages; "Not entered yet" is kept apart from "Not offered" and
    from "No place to record this yet". R9 `testimonials-consent` came with
    Stage 5-6; the enquiry report (R8) waits for Phase 4.
  - **Who sees and exports what** (checked on the server for every request):

    | Role | Opens | CSV / print | Admin activity shown |
    |---|---|---|---|
    | Super Admin | R1–R7, R9 | yes | everyone's, with person and role filters |
    | Publisher | R1–R7, R9 | yes | own only |
    | Editor | R1–R7, R9 | no | own only |
    | Viewer | R1–R7, R9 | no | own only |
    | Enquiry Manager | R7 only | no | own only |

    Every endpoint needs a full sign-in with MFA (all roles). A refused
    report or export is recorded in the audit log as denied.
  - **Filters** are kept in the address, so a filtered report can be
    bookmarked, reloaded or shared with someone who may open it. Dates:
    7/30/90 days, 1 year, or chosen dates up to one year (a longer range is
    shortened to its last year and the screen says which days it covers;
    a range that ends before it starts, or ends in the future, is not used).
    A value that is not valid is ignored, never guessed, and named on the
    screen ("Not used, because the value is not valid").
  - **Exports** (R-5): CSV (UTF-8, at most 5,000 rows, formula-safe) and a
    print view for the browser's Print / Save as PDF; both recorded in the
    audit log with the person, report, format, filter names and row count,
    never contents, filter values or IP addresses.
  - **Never shown:** IP addresses (none are recorded), request ids, device
    details, passwords or other secrets; another person's activity to
    anyone but a Super Admin.
  - **Accessibility** (checked in R-6): WCAG AA text contrast measured on
    every report screen, the dashboard, the list and the print view; every
    field labelled; tables with captions and column headers; each chart has
    a caption and a hidden table with the same counts; loading and results
    announced (`role=status`), errors as alerts (`role=alert`); "Skip to
    main content" and a visible focus outline on every control, in reading
    order, filters usable with the keyboard.
- **Reports and analytics, Stage R-6 (completed and accepted 2026-12-21).**
  Complete testing, accessibility checks and documentation. No
  migration, no database change.
  - New server tests (`apps/reports/tests/test_r6_hardening.py`): MFA on
    every report and export endpoint, 15 kinds of invalid or hostile filter
    values on all seven reports, date ranges, bookmarked addresses, the
    two-person rule as the publishing report shows it, and a sweep of every
    role's answers and exports for IP addresses, secrets and other people's
    activity.
  - Fixes found by the checks: small text in the console frame raised to
    WCAG AA contrast (sidebar group labels, "Admin Console", the breadcrumb
    separator, the gold role badge); the print page's small heading uses the
    accessible gold; the print page has the "Skip to main content" target;
    the audit table (dashboard and audit log) has a caption for screen
    readers; a shortened date range is now stated on the screen.
- **Reports and analytics, Stage R-5 (completed and accepted 2026-12-21).** CSV export, print/PDF and the export audit for R1–R7. No
  migration: the audit log's existing fields hold the export entries, and
  "who may export" is decided by role, like approving wording.
  - **Who:** a Super Admin or a Publisher (`roles.can_export_reports`;
    session flag `exportReports`), and only reports their role may open. The
    admin activity report keeps its rule: everyone's events (with the "By
    person" rows) only for a Super Admin; a Publisher's export holds only
    their own, whatever is asked. Editors, Viewers and Enquiry Managers see
    a note instead of the buttons, and the server refuses them.
  - **`POST /api/admin/reports/<key>/export/`** with `{"format": "csv" |
    "print"}` and the report's usual filters in the address (POST with the
    CSRF token, as for any change). `apps/reports/export.py` lays the
    report's own answer out as one table (no calculation of its own); CSV is
    UTF-8 with a byte-order mark, `Content-Disposition: attachment`,
    `no-store`. The media export lists every image, not only the first 200.
  - **Limit:** at most 5,000 data rows; a longer export is refused (never cut
    short) with "Narrow the filters", and the refusal is recorded.
  - **Formula injection:** a text cell starting with = + - @, a tab or a line
    break (even after spaces) is written with a leading apostrophe.
  - **Print / Save as PDF:** `/admin/print/<key>?<filters>`, a full-window
    page outside the console frame (like the page preview). The server
    prepares the same table as the CSV and records the opening; the page
    shows the report, who prepared it, when, the filters in words and the
    rows, and prints on A4 landscape without the toolbar. Printing itself
    sends nothing more.
  - **Audit:** actions `reports.exported_csv` ("Report downloaded as CSV")
    and `reports.printed` ("Report opened for print or PDF"); target = the
    report; reason = the format (or `too_many_rows`, `export_not_allowed`);
    `changed_fields` = the names of the filters used (`filter:class`) and the
    number of rows (`rows:12`). Never the filter values, the report contents
    or an IP address. The audit log screen shows them as "Filters: class ·
    12 rows".
- **Reports and analytics, Stage R-4 (completed and accepted 2026-12-21).** Full screens for R5–R7 at `/admin/reports/<key>`
  (`components/admin/reports/ActivityReports.tsx`; the shared filter bar in
  `parts.tsx` gained period/dates, page type, person and role). No server
  change, no migration. Every report now has its full screen.
  - **R5 Publishing and review:** figures by state, the review waiting list
    (pages and site settings, who sent each and how long it has waited,
    oldest first), review activity counted from the audit log (bar charts of
    counts per day/week/month, drawn in plain CSS with a hidden table for
    screen readers; no percentages), every page with its states (links only
    navigate), and the site settings. Filters: period or dates (at most one
    year), class, page type, status.
  - **R6 Media usage:** totals, used/unused, missing description, recycle bin,
    shows people, space used (all versions and current versions), and the
    image list with states, uses, size and dimensions (no thumbnails are
    loaded). Filter: status.
  - **R7 Admin activity:** a Super Admin sees everyone's activity and may
    filter by person and role; every other role sees only their own, and the
    screen says so (the server decides; asking for someone else is ignored).
    Figures by outcome, sign-in and access events, events over time, by
    person (Super Admin only) and by action. No IP address, request id or
    device detail is part of the report or the screen.
  - Read only: no button that adds, edits, deletes, approves or publishes.
- **Reports and analytics, Stage R-3 (completed and accepted 2026-12-21).** Full screens for R1–R4 at `/admin/reports/<key>`
  (`components/admin/reports/AcademicReports.tsx`, shared parts in
  `parts.tsx`). No server change, no migration.
  - Every figure comes from the R-1 report; the screens only lay it out and
    put the server's values into words.
  - **Filters** (class, programme, board, subject, status) are kept in the
    address, so a filtered report can be reopened or bookmarked. Their
    choice lists come from the read-only academic lists. A value the server
    did not use is named ("Not used, because the value is not valid").
  - **R1:** one panel per class, item by item, "x of y items entered" or
    "Not entered yet", no percentages. **R2:** boards, subjects and
    combinations per class, "Not offered" kept apart from "Not entered yet".
    **R3:** programmes and courses. **R4:** batches and fees, amounts exactly
    as entered, published/approved versus private.
  - States: loading, error with "Try again", "your role cannot open this
    report", and "nothing entered" versus "nothing matches these filters".
    Wide tables scroll inside their panel on phones.
- **Reports and analytics, Stage R-2 (completed and accepted 2026-12-21).** No server change, no migration.
  - **Sidebar:** "Reports" under Overview, for every role (each role has at
    least its own activity report; the server decides the list).
  - **Dashboard "At a glance"** (`components/admin/reports/DashboardSummary.tsx`):
    seven class tiles (R1, "x of y items entered" or "Not entered yet"),
    boards and subjects (R2), courses, batches and fees (R3, R4), media
    (R6). A card is requested only when the role may see it; each card shows
    its own loading, error (with "Try again") and "your role cannot see
    this" state.
  - **`/admin/reports`**: the reports the server allows, grouped (Academic
    records, Website, Administration). **`/admin/reports/<key>`** names the
    report and shows its screen (R-3, R-4); an unknown report and a refused
    report each say so.
- **Reports and analytics, Stage R-1 (completed and accepted 2026-12-21).** `apps/reports`: read-only calculations, no tables of its
  own, no migration. `GET /api/admin/reports/` lists the reports a person
  may open; `GET /api/admin/reports/<key>/` returns one, with the filters it
  applied (a value that is not valid is ignored, never guessed).
  - **R1 `academic-completeness`**: every class 6–12, each item "entered",
    "partly", "not entered" or "no place to record this yet" (subject
    descriptions per class). Counts, never percentages.
  - **R2 `class-offer`**: boards, subjects and combinations per class;
    "Not offered" stays apart from "Not entered yet".
  - **R3 `programmes-courses`**, **R4 `batches-fees`** (public = published
    batch or approved fee).
  - **R5 `publishing`**: state of pages and site-wide areas, waiting list,
    activity counts from the audit log without names.
  - **R6 `media`**: used, unused, binned, missing alt text, storage.
  - **R7 `admin-activity`**: everyone's activity for a Super Admin (person
    and role filters), otherwise one's own. No IP addresses.
  - **Permissions:** R1 needs academic and website viewing; R2–R4 academic
    viewing; R5 and R6 website viewing; R7 any console role. Enquiry Managers
    see R7 only. Enquiry and testimonial reports wait for Phases 4 and 5.
  - **Filters:** date range (7/30/90 days, 1 year, or dates up to one
    year), class, programme, board, subject, status, page type, person and
    role. The screens came in R-2 to R-4, exports in R-5.
- **Security improvements (completed and accepted 2026-12-21).** No
  migration.
  - **MFA for every role** (`roles.py`): Editor and Viewer now need it too.
    `AdminSessionMiddleware` ends an older session without MFA.
  - **Two-person approval** (`apps/cms/approval.py`): a page or settings
    area is published only when it is in review and the person publishing is
    not one of its authors since the last publish: whoever saved a change,
    restored a version or submitted it. Approving wording only is reviewing,
    not authoring (the audit entry is marked `wording-only`). Authors come
    from the version history and, for trimmed versions, from the audit log.
  - **Batches and fees** (decision D3, `rules.approval_authors`): whoever
    added, changed or restored one since its last approval cannot publish or
    approve it. Making it private stays one person's decision.
  - **Unpublishing** stays a one-person action (decision D2).
  - **Audit:** refusals are recorded as "denied" (`RecordedRefusal`, written
    after the rollback): "Page publishing refused", "Website settings
    publishing refused", "Approval refused: needs a second person". Approved
    publishes carry `approved-by-second-person`.
  - **Console:** the review list says "You can review" or "Waiting for
    another person"; the publish button is off with the reason; a reviewer
    is warned before editing something that is in review; a refused batch or
    fee approval shows the reason.
  - Removed the unused `AVAILABLE_CLASSES = {10}` from the enquiry models.
- **Phase 3, Part B, Step B2 (completed and approved 2026-12-21): board
  pages and pages that follow the academic records.** No migration.
  - **Board pages for every class:** `cms/board-pages` lists them with the
    board's status in the class. Only a Super Admin creates one (POST), only
    for an active board that is not "not offered", at `/class-N/<board>`. It
    starts as an empty draft: nothing is copied from another class. Board and
    subject codes may never be the same (`rules.CLASHING`), so the addresses
    never clash. Class 10's three existing board pages are unchanged.
  - **Update from academic records** (`cms/academic_sync.py`,
    `pages/<id>/academic-update`): reads the records for the page's own class
    and returns a proposed draft plus every change, and saves nothing. Only
    "available" items are listed, plus "planned" on request. Items that stay
    keep all their text, links, images and tags; new items are empty; changed
    sections get draft wording. Text facts are not changed.
  - The editor shows the changes first, applies them only to the unsaved
    draft (with Undo), and saving is a separate step. That version is labelled
    "Updated from academic records" and the audit entry marks it. History,
    restore and the conflict check work as for any other save.
  - **Warnings, no automatic changes:** a board page whose board is paused or
    not offered shows a warning on the class screen, the page record and in
    the editor. Nothing is deleted or unpublished.
- **Phase 3, Part B, Steps B1 and B3 (completed and approved): class setup.**
  Migration `academics.0003_class_setup` adds three tables (`classboard`,
  `classsubject`, `courseoffering`) and the column `batch.timetable`. It was applied
  to the development database on 2026-12-21, after a verified backup.
  - **Boards and subjects of a class:** each class has its own list with a
    status (available, planned, paused, not offered) and its own order. No
    entry means "not entered yet"; "not offered" is a decision. A combination
    of subject and board needs both in the lists of the class. It never counts
    as more available than its board and subject (`countsAs`).
  - One request saves the whole class (`class-levels/<id>/offer`), with one
    version in its history. `academics/offers` reads all seven classes.
  - **Courses** cover several subjects of one class. The former column
    `course.offering` is kept but always empty; the migration moves its value.
  - **Batches** have optional days and times (`resources.timetable`).
  - Text about a class stays on its page only.
  - **Without the migration** (`setup.ready()`) records can be read, not
    changed, and nothing new is asked of the database.
- **Phase 3, history and restore of academic records (completed and approved).**
  Migration `academics.0002_history` adds one table, `academics_academicrevision`,
  and changes no other. It was applied to the development database on
  2026-12-20, after a verified backup.
  - **What is kept:** one numbered version for every add, change, reorder,
    delete and restore, with the whole content, who and when. The table has no
    link to the record, so the history outlives a deletion. The application
    never changes or deletes a version. A record from before the history gets
    a first version of its earlier state at its first change.
  - **What a class offers** has one history per class.
  - **Restoring** (`restoring.py`) is an ordinary change: same checks, same
    conflict rule, all or nothing, and it adds a new version. Approvals, the
    current year mark and the place in the list are not restored, so a
    restored fee or batch is private. A deleted record returns with its
    former id.
  - **Who:** anyone who may view academic records may read the history;
    only Publisher and Super Admin may restore. Restores are in the audit log.
  - **Without the table** every academic change is refused (409 `not_set_up`)
    and the screens are read-only, so no change can go unrecorded.
- **Phase 2B Stage 9, Parts A and B (completed and approved): site-wide areas.**
  `/admin/menus` holds the header menu and the footer; `/admin/settings` holds
  website details and branding, contact details, search engines, and legal and
  privacy.
  - **Part B (done and approved 2026-12-20):** the migration is applied to the development
    database, and five areas are copied as unpublished drafts.
    `tools/content-export/site-areas.mjs` writes
    `backend/apps/cms/import_data/site-areas.json` from the website files, and
    `python manage.py import_site_areas` checks it against the rendered header
    and footer. It is a read-only trial by default. Result:
    [site-areas-trial.md](reports/site-areas-trial.md). Contact details are
    never copied. The "not a school" statement is left empty until the owner confirms the
    wording; the legal area cannot be published without it. Do not publish the
    header or footer before the Class 10 wording of the subjects is settled
    (Phase 3).
  - **Storage:** `cms.SiteArea` and append-only `cms.SiteAreaRevision`,
    migration `cms.0003_site_areas`. Where it is not applied, `site_store.ready()` is false: the screens
    say that the tools are not switched on, saving answers 409 `not_set_up`,
    and everything else keeps working.
  - **Fields** are defined once in `apps/cms/site_areas.py`. The console builds
    its forms from that description and reuses the page editor, the comparison
    and the history (`lib/admin/site.ts` turns an area into a document).
  - **Workflow:** the same as for pages: draft with conflict check, preview,
    review, publish, restore. Links to unpublished pages must be confirmed
    exactly as shown, otherwise the server answers 409 `links_not_confirmed`.
  - **Roles:** Editors prepare header, footer and search drafts; Publishers and
    Super Admins publish them. Details, contact and legal: only a Super Admin
    edits them, and a different Publisher or Super Admin approves and
    publishes them (decision D1, 2026-12-21).
  - **Official details:** a contact detail, and the privacy contact, is shown
    only when it is ticked as official. Changing it removes the tick. Nothing
    is filled in automatically.
  - **Preview:** `/admin/preview/<page>?area=header` shows an area around any
    page with `components/cms/SiteChrome.tsx`. The public header and footer
    (`components/site/`) are unchanged until Phase 2D.
  - **Replaced:** the endpoints `cms/menus` and `cms/settings`, which saved
    without a draft. Their old tables stay, empty and unused.
  - **Still code:** the design of header and footer, and the version of the
    privacy notice that the forms record (Phase 4).
- **Phase 2B Stage 8 (approved): review, publish and page
  management.** No migration and no new package. Publishing changes only the
  console's records: the public website does not read them until Phase 2D.
  - **Review** (`/admin/review`) lists the pages waiting for review and the
    pages sent back. `/admin/pages/<id>/review` compares the draft with the
    published version, the original import or any kept version, section by
    section, and shows all wording. Logic without screens is in
    `lib/admin/release.ts`; screens are in `components/admin/release/`.
  - **Publishing** is refused while the page has problems, shows no section, or
    has a visible section without approved wording. Each section is approved on
    its own (`POST pages/<id>/wording`); publishing never approves anything.
    Hidden sections do not block, but do once they are shown. Links to
    unpublished pages are a warning. Search text and breadcrumbs have no
    approval mark; the review screen shows their changes.
  - **Every change must name its `lockVersion`.** A missing one is refused.
  - **Custom pages** (Super Admin): created empty or as an independent copy.
    A copy starts as draft wording; sections that belong only to the original
    kind of page are left out and named. The address is fixed once published.
  - **Unpublishing** (custom pages only) lists every page and menu that links
    to the page. The request must name exactly those links, so a link added
    meanwhile has to be confirmed as well.
  - **Deleting** is permanent and only for custom pages that were never
    published and that nothing links to, after typing the address.
  - **Earlier versions** open in the preview: `/admin/preview/<id>?version=<n>`.
  - Server code: `release.py` (checks), `links.py` (who links where) and
    `custom_pages.py` in `apps/cms`.
- **Phase 2B Stage 7 (approved): Media Library** at
  `/admin/media`. Two migrations (`media.0001`, `media.0002`) and one package
  (Pillow 13.0.0). Applied to the development database on 2026-12-20 after a
  verified MySQL backup (`2026-12-20-pre-media`): three empty tables and the
  media permissions; no page or revision changed.
  - **Files:** JPEG, PNG and WebP up to 5 MB and 25 megapixels. No SVG, GIF,
    PDF or animation. Django opens every file, turns it upright, removes camera
    and location data and stores new WebP copies (320, 800, 1,600 and at most
    2,560 px). The uploaded file itself is not kept. Only one picture is
    processed at a time, to save memory.
  - **Private:** files are in `backend/media/` (not in Git) and are only sent
    by `/api/admin/media/<id>/file/<version>/<size>` to signed-in
    administrators. Nginx must **not** serve this folder. How published images
    reach the public website is decided in Phase 2D.
  - **Versions:** replacing adds a version and never overwrites one. A page
    stores the image id **and** the version, so a replaced image changes only
    the page drafts that were ticked; published pages and other classes stay
    as they are.
  - **Deleting:** refused while a draft, a published page or the logo uses the
    image. Otherwise it goes to the recycle bin and can be restored. Permanent
    deletion is for Super Admins, from the bin only, and refused while a kept
    page version names the image. Nothing is deleted automatically.
  - **Permissions** (`accounts/roles.py`): Viewer looks; Editor uploads, edits,
    replaces and adds folders; Publisher also deletes and restores; Super Admin
    also deletes permanently and chooses the logo. Enquiry Manager: none.
  - **Logo:** three places in the site settings (dark background, light
    background, small icon). The public header keeps its present logo until
    Phase 2D.
  - **Limits:** 120 uploads per hour and administrator, 2 GB in total, 100
    folders (one level). Requests to `/api/admin/` above 6 MB are refused
    before they are read. Nginx needs `client_max_body_size 6m` there.
  - **Backup:** image files are not in the MySQL backup. Make both at the same
    time and keep them together: `python manage.py media_backup "<new folder>"`.
    After restoring both, run `python manage.py media_check` (reads only).
- **Phase 2B Stage 6 (approved): preview** at
  `/admin/preview/<id>`. No migration and no new package.
  - Shows the **saved draft** of a page in three real screen widths: desktop
    (1280 px or wider), tablet (820 px) and phone (390 px), scaled to fit.
    Unsaved typing is not shown; the screen says when there is some.
  - Data: `GET /api/admin/cms/pages/<id>/preview` (read only, permission
    `view_cms`: every role except Enquiry Manager). It returns the draft and
    the names of the shared academic records. There is no public or shareable
    preview address.
  - The page is drawn by `src/components/cms/` from the stored content: one
    component per kind of section, every layout of the section library. The
    public website does not use these components yet (Phase 2D).
  - The page sits in a frame, `/admin/preview/<id>/frame`, which loads no
    content: the preview screen sends it with `postMessage`, and both sides
    check origin and sender. `proxy.ts` sends `X-Frame-Options: SAMEORIGIN`
    for this one address and `DENY` for every other admin page.
  - Links and forms are switched off in the preview. The forms are drawings of
    the real ones and never contact the form service.
  - Header, footer and the Student Login address come from the website code
    until Stage 9.
- **Phase 2B Stage 5 (approved): sections and cards** in the
  same page editor. No migration and no new package.
  - Sections: add from the library, duplicate, move up or down, hide or show,
    delete, and the layout, background and spacing choices the library allows.
    Cards and list items: the same actions without design choices. Empty lists
    accept new items. The library's limits, the hero's place and the sections
    allowed once per page are checked on screen and again by Django.
  - Every action changes the unsaved draft only. It is stored with the same
    "Save draft" request as wording, as one new revision.
  - A copy gets new ids, is always draft wording and has no link name. The
    enquiry form can be moved or hidden, not copied or deleted.
  - Deleting asks first and can be undone until the next change. After saving,
    the page record's history can restore an earlier version as a new draft
    (the whole page, never published).
  - Conflicts are combined by section and item id, including moved, added and
    deleted ones. The audit log names what happened (for example
    `section-added`, `items-moved`) with section ids, never content.
  - A save is reported as successful only after Django returns the stored
    draft. A failed save stays on screen and the work stays in the editor.
- **Phase 2B Stage 4 (approved): page editor** at
  `/admin/pages/<id>/edit`, for every page and each class separately.
  - The form is built from `cms/section-types` (now also `seo`, `breadcrumbs`
    and `references`), so a new field in `library.py` appears by itself.
    `fixed` marks names used by code (form fields and choices) and `picker`
    marks icon and artwork choices. Names of shared records are shown, not edited.
  - Logic without screens is in `lib/admin/editor.ts`; controls are in
    `components/admin/editor/`. One section is on screen at a time.
  - Saving uses the existing draft endpoint with `lockVersion`. On a conflict
    the two versions are combined field by field; where both changed the same
    field a person chooses. Nothing is overwritten silently.
  - Unsaved changes are kept in this browser's localStorage, per user and page,
    for up to 7 days. Saving or discarding removes them. They hold website
    text only.
  - Changed words put a section back to "draft wording" for every role;
    approving is a separate tick box (Publisher and Super Admin).
  - The page record has Submit for review, Request changes and a read-only
    history. Publishing has its own screen (Stage 8).
- **Phase 2B Stage 3 (approved, read-only screens):** grouped Admin Console menu
  (`components/admin/navigation.tsx`), website figures on the dashboard,
  Website pages (`/admin/pages`), one record per page (`/admin/pages/<id>`) and
  Classes 6–12 (`/admin/classes`). Media, Menus and Site settings show what is
  really stored. New read-only endpoints: `cms/overview` and `cms/classes`.
  The menu entry's permission also guards its screen; Django checks every
  request again.
  Forms (`/admin/forms`, added 2026-12-27; read-only endpoint `cms/forms`): the six forms with their page, status and the server's forms on/off setting (shown, never changed), linking to the existing page editor; fields and checks stay in code (no form builder).
  Form Field Manager FM-1 (2026-12-27; owner decisions reverse decision 21 / D6, every safeguard kept): each form section may hold an optional `fields` list (`apps/cms/form_fields.py`; left out of the document when empty, so existing pages are unchanged): core fields keep their code rules (reorder within their part, switch off only server-optional ones), at most 8 additional `x_` fields of six fixed types with safe limits, no custom patterns, blocked categories, no student phone, email or address on Student Enquiry, published fields switched off never removed; only a Super Admin saves or restores a field change (refusal audited as `cms.form_fields_refused`); publishing a newly collected or newly required field needs `privacyConfirmed` (audited with the notice version); the public forms do not read the list yet (FM-2/FM-3).
  FM-2 (2026-12-27): migration `enquiries.0008` adds `Submission.extra_answers` (JSON, `{}` for existing rows) and `Submission.field_set` (the published page version used, e.g. `p12-r4`); reversing it refuses while any answers exist. `apps/enquiries/fields_runtime.py` reads the PUBLISHED field list (first published form page, like the managed choice lists) and checks switched-on additional fields with the existing rules of each type; answers are stored with their label, type and required flag (drop-downs also the choice label); empty optional answers, switched-off, unknown and draft-only fields are not stored; a switched-off optional core field is stored empty whatever is sent. The protection order is unchanged and the 8 KB request limit stays (owner decision S-A: switched-on additional text fields share at most 1,500 characters).
  FM-3 (2026-12-27): while the forms are on, `GET /api/forms/options/` also returns `fields`: for each form with a PUBLISHED field list, its `fieldSet`, the `order` of the shown fields and the switched-on additional fields (only `apps.enquiries.fields_runtime.PUBLIC_KEYS`, drop-downs with their shown choices only); drafts, switched-off fields and hidden choices are never sent, and with the forms off nothing is. The lists of all forms are read in one query (options measured at 20 queries, forms on). The public form (`frontend/src/components/forms/extraFields.tsx`, `PublicForm.tsx`) follows the published order, leaves out switched-off optional fields, draws the additional fields with their own label, help and example and a fixed input per type, checks them as the server does, and sends them; without a published list (and before the options arrive) it is exactly as built in code. `readOptions` refuses a malformed `fields` part (the form then stays closed).
  FM-4 (2026-12-27): `GET/PUT /api/admin/cms/forms/<form>/fields/` (`apps/cms/form_field_manager.py`): read by every CMS role (Viewer, Editor, Publisher read only; Enquiry Manager has no CMS access); PUT replaces only the form's field list in the page DRAFT through `services.save_draft`, so the Super Admin rule, checks, conflict rule, version history and audit (`form-fields`) are those of every draft save; nothing is published. Screen `/admin/forms/<form>/fields` (`components/admin/forms/FormFieldsModule.tsx`, linked from Forms): order with Up/Down buttons, show/hide optional core fields, add, edit and remove additional fields (published ones locked: key, type and choice values; switch off only), the 8-field count and the 1,500-character total. The publish dialog asks for the privacy confirmation when the server answers `privacy_confirmation_required`; the review screen shows a change to the field list (`FormFieldsNotice`), which the section comparison leaves out.
  FM-5 (2026-12-27): the enquiry detail shows `additionalAnswers` with the label, type and required flag saved with each answer, in the order of the published version recorded in `field_set` (MySQL keeps JSON keys in its own order; without that version, by key; one more query) and `record.fieldSet`. A verified privacy request, applied by a different person, may EMPTY an optional additional answer (`admin_privacy.emptiable_answers`): label, type and required flag stay, the value (and a drop-down's choice label) goes, the answer is marked `emptied`; required answers never change and answers are never rewritten. Only field names reach the history and the audit log. Nothing is emptied or deleted automatically.
- **Phase 2B Stage 2 (done; imported into the development database on
  2026-12-19 as 23 unpublished drafts and 15 shared records):**
  `tools/content-export/export.mjs` reads the website files and writes
  `backend/apps/cms/import_data/website-content.json`. The command
  `python manage.py import_site_content` checks it against the rendered pages.
  It is a dry run by default and uses a read-only MySQL transaction. The public
  website does not read this data yet. Dry-run result before the import:
  [website-import-dry-run.md](reports/website-import-dry-run.md).
- **Phase 2B Stage 1 (built):** section library corrected to match the 23 real
  pages, with layouts; wording approval limited to Super Admin and Publisher;
  read-only CMS permission flags in the admin session response. No migration
  and no public change. See the amendment in
  [decision 0004](decisions/0004-cms-content-model.md).
- **Phase 2A (built, backend only):** the CMS foundation. See
  [decision 0004](decisions/0004-cms-content-model.md).
  - `apps.cms`: pages with a whole-page JSON draft, append-only revisions
    (all published revisions kept, plus the newest 100 others per page),
    optimistic locking (409 on conflicting edits), review workflow, a library
    of 20 section types with strict validation (no HTML; safe formatting is
    structured JSON; safe links only), menus and a site-settings registry.
  - `apps.academics`: programmes, classes 6–12, boards, subjects, offerings,
    academic years, delivery modes, courses, batches and fees.
  - Admin API under `/api/admin/cms/` and `/api/admin/academics/`. Every
    change is audited with section ids and field names only, never content.
  - All new tables start **empty**. The public website does not read them
    yet. Content import, preview and the admin screens follow in Phases
    2B–2D, each after separate approval. Before Phase 2D switches the public
    routes, an exact comparison with the current pages must pass, and missing
    content must never silently fall back to the old content.
  - Database backup and restore: [database-backup.md](database-backup.md).
- **Multiple servers:** sessions, lockouts and the audit log live in MySQL, so
  several Next.js/Django instances can share them. Rate limits are
  counted in a dedicated Redis shared by every instance (section 4.13c);
  final deployment configuration is deferred until hosting is confirmed.
- Every feature that has manageable data ships with its admin screens in the
  same development step (frontend + backend + database + admin).
- Uses the same branding and design tokens as the public site, with
  **minimal animation** (quick hover/focus transitions and short fades only)
  for fast, professional operation. See
  [design-system.md §9](design-system.md#9-admin-panel-motion).

**Django's built-in admin** is **not installed** (`django.contrib.admin` is
not in `INSTALLED_APPS` and no URL serves it; checked 2026-12-21), so nothing
clashes with the custom panel at `/admin`. Adding it later would be a
separate decision (proposed path `/api/_backstage/`, restricted or disabled
in production).

---

## 6. Folder structure (implemented and planned)

```
rulingmind-academy/
├── .gitignore  .editorconfig  README.md
├── docs/
│   ├── architecture.md
│   ├── design-system.md           # visual + motion design system
│   ├── admin-access-recovery.md   # Admin Console break-glass recovery
│   ├── database-backup.md         # MySQL backup procedure
│   ├── reports/                   # CMS import and site-areas trial reports
│   └── decisions/                 # architecture decision records
├── tools/content-export/          # exports the website content for the CMS import
├── database/
│   └── mysql/                     # local MySQL setup scripts (already run; reference only)
│       ├── 00_precheck.sql        # read-only pre-check, run first
│       ├── 01_create_dev_database_and_user.sql
│       ├── 02_grant_test_database.sql  # test-database grant (Step 3, applied)
│       └── README.md              # setup procedure
├── backend/                       # Django + DRF (Step 3: implemented)
│   ├── manage.py
│   ├── pyproject.toml             # pytest + ruff configuration
│   ├── conftest.py                # test-database tripwire
│   ├── requirements/ base.txt  dev.txt  prod.txt
│   ├── .env.example               # committed template (.env is local only)
│   ├── config/
│   │   ├── env.py                 # dependency-free .env loader
│   │   ├── settings/ base.py  dev.py  test.py  prod.py
│   │   ├── urls.py
│   │   ├── wsgi.py  asgi.py
│   │   └── tests/
│   └── apps/
│       ├── core/                  # health check (implemented); shared base models, permissions
│       ├── accounts/              # custom User model, five roles, MFA recovery codes, lockout (implemented)
│       ├── adminconsole/          # Admin Console API under /api/admin/: sign-in, MFA, session,
│       │                          #   account, dashboard, users and roles (implemented)
│       ├── audit/                 # append-only audit log, 1-year retention, no IP (implemented)
│       ├── cms/                   # pages, revisions, review and publishing, site-wide areas (implemented)
│       ├── academics/             # classes, programmes, boards, subjects, courses, years, batches,
│       │                          #   fees, class setup, history and restore (implemented)
│       ├── media_library/         # Media Library: uploads, versions, folders, bin (implemented)
│       ├── reports/               # read-only reports R1–R7, CSV export, print (implemented)
│       ├── enquiries/             # public Enquiry and Contact form API, switched off (implemented);
│       │                          #   admin screens planned (Stage 4B)
│       └── integrations/moodle/   # future (not created)
└── frontend/                      # Next.js + TypeScript (Step 4: foundation implemented)
    ├── package.json  package-lock.json  next.config.ts  tsconfig.json
    ├── eslint.config.mjs  .env.example  .gitignore  README.md
    └── src/
        ├── app/
        │   ├── layout.tsx         # root layout: fonts, metadata, motion-mode script, skip link
        │   ├── globals.css        # Tailwind v4 @theme tokens, utilities, motion, accessibility
        │   ├── not-found.tsx      # branded 404
        │   ├── icon.svg           # PLACEHOLDER icon until the official logo is provided
        │   ├── (site)/            # public shell: layout.tsx, page.tsx (/), about/, programmes/,
        │   │                      #   class-6/ … class-12/ (class-10/ + cbse/, telangana-ssc/, ap-ssc/),
        │   │                      #   subjects/ (mathematics/, science/), teaching-method/,
        │   │                      #   admissions/, enquiry/ (+ student/, course/, class/),
        │   │                      #   callback-request/, contact/, faq/, faculty/,
        │   │                      #   privacy-policy/, terms/
        │   └── admin/             # Admin Console (implemented): login/, mfa/, password/,
        │                          #   preview/, print/ (full-window pages) and (console)/:
        │                          #   dashboard, pages, review, classes, academics, media,
        │                          #   menus, settings, reports, users, audit, account
        ├── components/
        │   ├── ui/                # Container, Section, Button, GlassCard, Eyebrow, SkipLink
        │   ├── motion/            # Reveal, PauseOffscreen
        │   ├── decor/             # BackgroundOrbs, FloatingSymbols, PlaceholderVisual
        │   ├── illustrations/     # HeroArtwork, SubjectArt, BoardMotif, ClassTenArtwork,
        │   │                      #   BoardHeroVisual, About/Programmes/Mathematics/Science/
        │   │                      #   TeachingArtwork, Admissions/Contact/Faq/FacultyArtwork,
        │   │                      #   registry (by-name lookup), Icons (SVG)
        │   ├── site/              # SiteHeader, NavLinks, MobileMenu, SiteFooter, PageHero,
        │   │   │                  #   PendingContent, LegalPlaceholderPage, SectionHeading, Wordmark,
        │   │   │                  #   Breadcrumbs, FaqList, CtaBand, BoardPage, CmsBlocks,
        │   │   │                  #   SubjectCompanion
        │   │   ├── cards/         # BoardCard, SubjectCard, ProgrammeCard
        │   │   └── home/          # the 10 homepage sections after the hero
        │   ├── cms/               # renders CMS page content (preview in the Admin Console)
        │   └── admin/             # Admin Console components (implemented, minimal motion):
        │                          #   ConsoleShell, navigation, ui, editor, media, academics,
        │                          #   release, reports, site, preview, screens, modules
        ├── content/               # home.ts, class10.ts, classes.ts, academics.ts, forms.ts,
        │   │                      #   navigation.ts, legal.ts,
        │   │                      #   types.ts (CMS content shapes); all public wording; draft flags
        │   └── pages/             # about.ts, programmes.ts, subjects.ts, teaching-method.ts,
        │                          #   admissions.ts, enquiry.ts, contact.ts, faq.ts, faculty.ts,
        │                          #   forms.ts (the four newer form pages)
        ├── lib/                   # cn, site facts, stagger, motion-mode script, reveal observer
        │   ├── cms/               # CMS document shapes and display rules
        │   └── admin/             # Admin Console API client, session and module types (implemented)
        └── proxy.ts               # guards /admin/* and adds noindex, no-store; in CMS mode
                                   #   real 404/503 for public pages (Next.js 16 name for middleware)
```

Design tokens live in `src/app/globals.css` (Tailwind v4 `@theme`), not in a
separate `styles/` folder. There is no `public/` folder yet; it will be added
when approved images or other static files exist.

The academic structure is stored as **data**, not code. All seven classes,
6–12, are equally represented, in three programme bands: Foundation
(Classes 6–8), Excel (Classes 9–10) and Aspire (Classes 11–12). The
currently defined subjects are Mathematics and Science, and the currently
defined boards are CBSE, Telangana SSC and AP SSC. Defining a subject or a
board does not mean every class offers it: which subjects and boards each
class actually offers, and their status, must come from the verified
academic records (`/admin/academics`), never from assumptions. New subjects
or boards can be added there later without code changes; the seven classes
are fixed.

---

## 7. Brand and design system

Full specification: [design-system.md](design-system.md) · decision record:
[0002 — Animated design system](decisions/0002-animated-design-system.md).

| Token | Hex | Typical use |
|---|---|---|
| Navy (primary) | `#10264D` | Headers, navigation, primary surfaces, text on light backgrounds |
| Gold (accent) | `#C49A42` | Highlights, calls to action, dividers, icons, glows |
| White | `#FFFFFF` | Backgrounds, text on navy |

Tagline: **Explore. Achieve. Lead.**

- **Public website:** premium, modern, animated EdTech design: navy-to-blue
  gradients, gold accent lighting, glassmorphism, soft blurred orbs, smooth
  scroll reveals, staggered interactive cards and elegant transitions.
- **Admin panel:** same branding, minimal animation.
- **Implementation:** Tailwind CSS v4 tokens (colour, surface, motion) defined
  once in `frontend/src/app/globals.css` and shared; **CSS animations only;
  no animation library installed** (Step 4); Motion may be added later only
  where React-based animation is genuinely required; animate mainly
  `transform` and `opacity`.
- **Safeguards:** `prefers-reduced-motion` respected; lite mode (lighter
  animations) for mobile, touch and low-powered devices, meaning **4 or fewer
  logical CPU cores, or 2 GB or less memory** (see
  [design-system.md §7.3](design-system.md#73-lite-mode-mobile-and-low-powered-devices));
  content never hidden without JavaScript; no WebGL,
  heavy 3D, autoplay video or continuous particles; mobile performance budget
  (LCP < 2.5 s, CLS < 0.1, INP < 200 ms, Lighthouse ≥ 90).
- **Contrast:** all text meets WCAG AA. Gold is not used for body text on
  white.
- **Images:** abstract on-brand placeholders until approved real Academy
  images are provided; no invented photos or claims.
- The design system applies to **all** current and future pages.

---

## 8. Environments

| | Development | Testing | Production |
|---|---|---|---|
| Location | Developer laptop | Laptop (automated tests); staging server later | Production server |
| Django settings | `config.settings.dev` | `config.settings.test` | `config.settings.prod` |
| MySQL server | Local 8.0.44 | Local 8.0.44 (staging: 8.4 LTS) | 8.4 LTS |
| Database | `rulingmind_academy_dev` | `test_rulingmind_academy_dev` (created/destroyed by pytest) | `rulingmind_academy_prod` (proposed) |
| DB user | `academy_user` | `academy_user` | Separate production user |
| URL | `localhost:3000` / `localhost:8000` | `staging.academy.rulingmind.com` (later) | `academy.rulingmind.com` |
| Debug | On | Off | Off — HTTPS, secure cookies, HSTS |

- Each environment has its own `.env` file and secrets.
- Only `.env.example` templates are ever committed.

---

## 9. Authentication, student login and Moodle (future)

### 9.1 Foundation (built early)

- A **custom User model** is created before the first migration, using email
  login and a role (staff / student). This avoids a painful migration later.

### 9.2 Phase A — Student accounts

- Students register and log in on the Academy site.
- The Academy database is the **single source of truth** for students and
  enrolments.

### 9.3 Phase B — Single sign-on to Moodle

- Django acts as an **OAuth 2 / OpenID Connect provider**
  (`django-oauth-toolkit`).
- Moodle's built-in OAuth 2 authentication uses it, so a student signs in once
  and is recognised on `learn.rulingmind.com`.

### 9.4 Phase C — Enrolment sync

- Django calls the **Moodle Web Services REST API** (e.g. create user, enrol
  in course) using a token stored as a secret.
- Calls run as background jobs via a lightweight database-backed queue or a
  scheduled management command (no Redis queue or Celery, to save memory; the
  small Redis of section 4.13c holds rate-limit counters only).

### 9.5 Moodle stays separate

- Moodle is a **separate future LMS** at `learn.rulingmind.com`.
- It runs on its **own server with its own database**. It never uses the
  Academy's `rulingmind_academy_*` databases or `academy_user`, and the
  Academy never reads Moodle's database directly; integration is only through
  SSO and the Moodle Web Services API.
- Moodle is **not** run on the development laptop; integration is developed
  against a staging Moodle instance.

---

## 10. Dependencies and tools

Items are marked *installed* once added. Each item is added
only in the step that needs it.

**Tools**

- Node.js v24 (*installed*), npm (*installed*)
- Python 3.11 (*installed*): compatible with Django 5.2 LTS
- MySQL Community Server 8.0.44 and MySQL command-line client (*installed*)
- No Docker; no PostgreSQL

**Backend (Python)**

- Core (*installed*, pinned in `backend/requirements/base.txt`):
  `Django` 5.2.20 LTS, `djangorestframework` 3.18.3, `mysqlclient` 2.2.8
- Dev/test (*installed*, `requirements/dev.txt`): `pytest` 8.4.2,
  `pytest-django` 4.14.0, `ruff` 0.17.8
- Production (`requirements/prod.txt`, Linux server only): `gunicorn`
- Environment configuration: custom loader `config/env.py` (no
  `django-environ`; see [section 4.6](#46-connection-configuration))
- *Deferred:* `drf-spectacular`, added when the frontend needs generated API
  types
- Later, when needed: `Pillow`, `django-oauth-toolkit`

**Frontend (npm)**

- Core (*installed*, Step 4): `next` 16.5.3, `react` / `react-dom` 19.3.1,
  `typescript` 5.9.3, `eslint` 10.17.0 + `eslint-config-next` 16.5.3,
  `@types/node`, `@types/react`, `@types/react-dom`
- Styling (*installed*): `tailwindcss` 4.3.3 with `@tailwindcss/turbopack`
  4.3.3 (Turbopack integration; no PostCSS configuration needed)
- Animation: **none installed.** CSS animations only. `motion` may be added
  later only where React-based animation is genuinely required, with
  approval; no other animation libraries
- Later, when needed: `zod` (validation), `vitest` +
  `@testing-library/react` (tests), `openapi-typescript` (API types)

---

## 11. Resource constraints (development laptop)

The development laptop has about **4 GB of RAM**. To keep it responsive:

- no Docker and no local Moodle;
- reuse the **already-installed MySQL server** instead of adding another
  database service; its settings are left unchanged because other local
  projects may rely on it;
- run only the dev servers needed for the current step;
- tests run from the terminal (pytest, vitest); no heavy browser automation
  locally;
- close unused browser tabs and VS Code extensions during development.

---

## 12. Development process

1. Work in small, separate steps.
2. Every applicable feature is delivered across frontend, backend, database
   and admin panel.
3. Each step is tested before moving to the next.
4. Git / GitHub is set up after website development is complete and tested.
5. Significant decisions are recorded in [`docs/decisions/`](decisions/).

---

## 13. Decisions

### Made

| # | Decision | Record |
|---|---|---|
| 0001 | Use MySQL (local 8.0.44, production 8.4 LTS) with `mysqlclient` | [0001-database-mysql.md](decisions/0001-database-mysql.md) |
| 0002 | Premium animated design system: Tailwind CSS v4, CSS-first motion, Motion only where needed; admin panel minimal motion | [0002-animated-design-system.md](decisions/0002-animated-design-system.md) |
| 0003 | Admin Console authentication: Django sessions, TOTP MFA (`django-otp`, `segno`), five roles, Super Admin-controlled reset, audit log without IP addresses | [0003-admin-console-authentication.md](decisions/0003-admin-console-authentication.md) |
| 0004 | CMS content model: whole-page JSON documents with append-only revisions, a validated section library, shared academic data in relational tables, fixed role permissions | [0004-cms-content-model.md](decisions/0004-cms-content-model.md) |

### Pending

Only open decisions are listed (reviewed 2026-12-21, Stage S0). The work
itself follows the approved remaining-stage plan: S0 documentation → 4A
forms → 4B enquiry management → 5 testimonials and media source details →
2D connect the public site to the CMS → 10 full checks; each stage needs
its own approval.

| Topic | What is still to be decided |
|---|---|
| Draft wording review | Wording marked draft in Batches 2A–2D and the redesign (including the homepage hero, About pillar and parents paragraph) awaits owner approval |
| Official details and logo | Phone, email, address, social media, the official logo, fees, schedules, eligibility and the admission procedure await management approval (labelled placeholders until then) |
| Contact location | Official address, verified directions URL and (separately approved) map embed; until then a placeholder and no map service |
| Privacy Policy, Terms and legal statement | Placeholders only; real texts need management/legal review. The "not a school" statement in the legal area stays empty until the owner confirms its wording |
| Six forms (Stage 4A) | Separate forms or one enquiry form with a type; the fields of General Contact, Student, Parent, Course and Class Enquiry and Callback Request; whether labels and dropdown options are editable in the CMS (earlier decision: fields stay in code, only wording is editable) |
| Enquiry handling (Stage 4B) | Retention period and deletion procedure; who may see, assign and export enquiries; email notifications (need approved official email details) |
| Enable live form submissions | Needs approval of the privacy notice, the retention period, who may access submissions, and the privacy contact; then set `ACADEMY_FORMS_ENABLED=True` (and a shared cache and trusted proxy count in production) |
| Testimonials (Stage 5) | Consent record, proof of source, approval and display rules; no testimonial is shown until they are decided |
| Media source and licence (Stage 5) | Which details to record (source, licence, credit, people's consent, expiry) |
| Faculty profiles | Deferred ("later"); profiles need recorded consent |
| Announcements | Proposed in Phase 2A (banner, homepage, selected pages) but not built and not yet in the stage plan: decide whether and when |
| Unused CMS tables | `cms_menu`, `cms_menuitem` and `cms_sitesetting` (Phase 2A) are empty and replaced by site-wide areas; removing them is a database change needing its own approval and backup |
| Production hosting | Must offer MySQL 8.4 LTS (or another supported release) |
| Shared rate limits and proxies in production | Set up the rate-limit Redis and run the Linux staging checks in [section 4.13c](#413c-stage-10-item-4-shared-rate-limits-in-redis-built-2026-12-25-awaiting-review); `DJANGO_NUM_PROXIES` must be verified on the real hosting with the steps in [section 4.13](#413-client-address-and-rate-limits-stage-4a-1), never assumed |
| Narrow the Step 2 development grant | Optional, done by the owner: replace the unescaped `rulingmind_academy_dev` grant with the escaped name (see [section 4.4](#44-restricted-application-user)) |
| Student accounts and Moodle sign-on | Future phases in [section 9](#9-authentication-student-login-and-moodle-future); not scheduled |
