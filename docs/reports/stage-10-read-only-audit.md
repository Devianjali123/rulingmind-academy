# Stage 10 — complete read-only QA audit

Date: 2026-12-25. **Status: awaiting owner review.** This was an inspection only: nothing was fixed.

## 1. Executive summary

- **Code and behaviour are in good shape.**
  - No Critical issue was found.
  - Every automated test passes (backend 1,860 of 1,860).
  - Pages behave correctly in Edge and Chrome at every width tested.
  - Keyboard use works, and every focused control shows a focus ring.
  - Security controls are strong: MFA for every role, two-person publishing, CSRF, refusals that reveal no data, and
    image uploads that are re-encoded.
- **Deployment readiness is the weak point.** The project has no server configuration yet:
  - no Nginx, Gunicorn or HTTPS set-up, and no shared cache;
  - no Content-Security-Policy or browser security headers on the website's pages;
  - the legal and official texts are still placeholders.
- **Verdict:**

  | Next step | Ready? |
  |---|---|
  | Owner's final review | **Yes** |
  | GitHub preparation | **Yes**, after the owner's decision. Secrets are excluded by `.gitignore`; see §8. |
  | Deployment | **No.** The High items in §4 must be done first. |

**How the evidence was gathered.** "Measured" means actually run today; "code review" means read from the code
only.

- **Measured: new runs for this audit**, on temporary ports only:
  - the existing normal production build (switch OFF), served on 3010;
  - headless **Edge 159** and **Chrome 159**, with 29 addresses each;
  - query counts and response times of the public data, on the protected test database.
- **Measured: C6 results from earlier today**, all on the protected test database:
  - switch ON and OFF;
  - production builds;
  - the Admin Console regressions 5-5 and 5-6.
- **Code review:** everything else, and especially Firefox and Safari, which are not installed on this laptop.

**Scope.** The audit plan names 23 public pages. The site has **27 core pages**: the 23 original pages plus the four
newer form pages. All 27 were audited, plus the not-found page and `/admin/login`.

## 2. Passed checks

### 2.1 Accessibility (automated, WCAG 2.2 AA rules)

| Check | Result |
|---|---|
| One `h1` on every page; no skipped heading levels | **Pass**, all 29 addresses |
| Landmarks | **Pass**: one `main` per page; header, nav and footer present; skip link “Skip to main content” is the first Tab stop |
| Images | **Pass**: no `<img>` without alt; no unnamed `svg role="img"` |
| Form fields | **Pass**: no unlabelled input, select or textarea |
| Page language and titles | **Pass**: `lang="en-IN"`; every page has its own title |
| Keyboard (full Tab cycle, 5 pages at 1366 and 390 px) | **Pass**: Tab reaches every control and cycles back. Every focused control shows a focus ring (0 without). None is hidden behind the sticky header (`scroll-padding-top: 5.5rem`). |
| Phone menu (27 pages, Edge and Chrome) | **Pass**: opens, shows all 7 class links, Escape closes it |
| Reflow at 320 px (WCAG 1.4.10) | **Pass**: no sideways scrolling on any page |
| 200 % zoom (683 CSS px) | **Pass**: no sideways scrolling |
| Text spacing (WCAG 1.4.12) | **Pass**: no overflow. The only “clipped” element is the hidden skip link, as intended. |
| Windows high-contrast (forced colours) | **Pass**: renders, no overflow (screenshot kept) |
| Reduced motion | **Pass** (C6 and earlier stages): the site honours it |
| Touch-target spacing (WCAG 2.5.8) | **Pass**: the 23 small header and footer links are 20 px tall, but none has another target within 12 px of its centre, so the spacing exception applies |

### 2.2 Security (code review plus earlier and today's measured checks)

| Area | Result |
|---|---|
| Authentication | **Pass** |
| Roles and permissions | **Pass** |
| CSRF | **Pass** |
| Cookies | **Pass** (production) |
| Script injection (XSS) | **Pass** |
| Database injection | **Pass** |
| Uploads | **Pass** |
| Refusals and errors | **Pass** |
| Public data | **Pass** |
| Health address | **Pass** |
| Secrets | **Pass** |

What each line means:
- **Authentication:**
  - MFA is required for every role;
  - sign-in lockout after 5 failures in 15 minutes is stored in the database;
  - 30-minute idle and 8-hour absolute session limits;
  - passwords need at least 12 characters, checked against common passwords.
- **Roles and permissions:** every admin address needs sign-in by default (`DEFAULT_PERMISSION_CLASSES`). Role
  rights in the database match the code exactly. Open access applies only to sign-in, the public data, health and the
  forms (which are off).
- **CSRF:** DRF session authentication enforces it; a signed-out POST got `csrf_failed` today.
- **Cookies (production):** Secure, HttpOnly, SameSite=Lax, HTTPS redirect, HSTS from Django, `X-Frame-Options:
  DENY`.
- **Script injection:** React escapes text. The only inline script is a fixed constant
  (`frontend/src/lib/motion-mode.ts`). CMS links refuse `javascript:`, `data:` and `vbscript:` (tested).
- **Database injection:** no raw SQL from user input; the one formatted query quotes a Django-known table name
  (`backend/apps/cms/importer.py:509`).
- **Uploads:**
  - size, pixel and decompression-bomb limits; known formats only;
  - every image is re-encoded to WebP with its metadata removed;
  - random folder names in a private folder;
  - served with `default-src 'none'; sandbox` and `nosniff`;
  - rate limit of 120 an hour per administrator.
- **Refusals and errors:** signed-out admin requests get a short 401/403 JSON with no data, no IDs and no stack
  traces (checked through the website and Django). Production 404 and 503 pages show no internal details.
- **Public data:** no database numbers, checksums, authors, reviewers, consent details, cookies or caching
  (C6, production).
- **Health address:** shows only ok or unavailable, with no versions, hosts or names.
- **Secrets:**
  - no password in the SQL scripts (`IDENTIFIED BY RANDOM PASSWORD`);
  - `.gitignore` excludes `.env`, `.env.*`, keys, media, builds and logs;
  - `backend/.env` exists and is ignored; its contents were **not** read.

### 2.3 Performance (measured on this 4 GB laptop)

- **Public data addresses (protected test database, in-process):**
  - 1–8 queries each, no query repeated (no one-query-per-item pattern);
  - 30–90 ms each;
  - with the switch ON, a page view makes three calls, about 130 ms.
- **Admin lists:** paged at 25 rows; testimonials join their programme in one query.
- **Images:** public pages currently contain no `<img>`, only CSS and SVG. CMS images are pre-sized WebP with an
  ETag. `next/image` offers AVIF and WebP.
- **Fonts:** 63 KB in all, self-hosted by `next/font`.
- **CSS:** 21 KB transferred. **JavaScript:** 163 KB transferred on every page (654 KB uncompressed).
- **Layout shift (CLS):** at most 0.02 on any page, rated good.
- **Static pages:** with the switch OFF, all 27 are pre-built (`○` in the build). With the switch ON, pages are never
  stored by shared caches (C6, production).

### 2.4 Responsive design

- **Widths:** no sideways scrolling at 320, 390, 820, 1024 or 1920 px on any of the 29 addresses (Edge). Chrome was
  checked at 390 and 1366 px.
- **Phone menu:** works on every page.
- **Admin Console:** testimonials, Media Library, R9, preview and the image sheet fit phone and tablet widths (5-5,
  5-6, today).

### 2.5 Browser compatibility

| Browser | How | Result |
|---|---|---|
| Edge 159 (Chromium) | **Measured**, full audit | Pass |
| Chrome 159 | **Measured**: 29 addresses, statuses, overflow, phone menu, console | **29 of 29 pass** |
| Firefox | **Code review only** (not installed) | Expected to work from Firefox 128 (Tailwind 4 baseline); see L6 |
| Safari / iOS | **Code review only** (no Mac or iPhone) | Expected to work from Safari 16.4 for the website and 17 for the Admin Console; see L6 |

### 2.6 Functional regression

- **Classes 6–12:** every page links all seven class pages in both modes; the phone menu shows all seven (C6 and
  today).
- **Programmes:** Foundation (Classes 6–8), Excel (9–10) and Aspire (11–12), worded the same in every content file:
  - `frontend/src/content/academics.ts`, `home.ts`;
  - `pages/admissions.ts`, `faq.ts`, `programmes.ts`.
- **Student Login:** only `https://learn.rulingmind.com` (C6, 28 checks in each mode).
- **CMS ON/OFF (C6, protected test database, production builds):**
  - published, unpublished, missing and unavailable pages, noindex and caching: all passed;
  - switch OFF: word for word as before.
- **Media Library and Testimonials:**
  - signed-out access is refused (today);
  - the empty list and roles were covered on the test database in 5-5, 5-6 and 5-7.
- **Accepted Option B difference** on the four form pages: preserved and unchanged.
- **Backend:** 1,860 tests pass. Ruff, TypeScript and ESLint pass (C6).

## 3. Failed checks (automated accessibility findings, all known from earlier stages)

The automated WCAG 2.2 AA rules flagged four issues: three are listed below and one is in the warnings (L3). Each
appeared in exactly the same way in C3 and C6.

| # | Rule (WCAG) | Pages | Severity | Code |
|---|---|---|---|---|
| L1 | Label in name, 2.5.3 (Level A): the header logo link is named “RULINGMIND Academy: home”, while its visible text includes the decorative “R” mark | all 27 | **Low**: the words “RULINGMIND Academy” are in the name, so speech-input users can still use it | `frontend/src/components/site/SiteHeader.tsx:18`; CMS mode `frontend/src/components/cms/SiteChrome.tsx:273` |
| L2 | Info and relationships, 1.3.1: a `<dl>` whose groups contain an icon `<span>` next to the `<dt>`/`<dd>` | `/`, `/about` | **Low–Medium**: screen readers may announce the list badly | `frontend/src/components/site/home/ParentsSection.tsx:56`; `frontend/src/app/(site)/about/page.tsx:48` |
| L2b | The same markup is drawn by the CMS components in switch-ON mode | `/`, `/about` | Low | C6 switch-ON run |

## 4. Warnings, by severity

### High (before deployment)

1. **H1: no deployment configuration in the project.**
   - Nothing exists yet for: Nginx, Gunicorn, the service set-up (systemd or similar), the HTTPS certificate,
     sending `/api/*` to Django with the trailing slash, `client_max_body_size 6m` for uploads, and making sure
     `backend/media` is never served.
   - The plan is in `docs/architecture.md` (§3.3, §4.13, media notes), but nothing is written or tested.
   - The website's own `/api` rule points to whatever `BACKEND_INTERNAL_URL` was when it was built
     (`frontend/next.config.ts`). The real server must not depend on it.
2. **H2: no shared cache configured.** `CACHES` is not set in `backend/config/settings/base.py` or `prod.py`, so
   each Gunicorn worker counts rate limits on its own.
   - The sign-in lockout is in the database, so it is not affected.
   - The documents already say a shared cache such as Redis is required before production and before the forms open.
   - `DJANGO_NUM_PROXIES` must be measured on the real host, never guessed.
3. **H3: content not ready for a public launch (not a code fault).** Privacy Policy, Terms, the legal statement and
   the official contact, fees, schedules and logo are labelled placeholders, and draft wording still awaits approval
   (`docs/architecture.md`, open decisions). The site must not go public with them.

### Medium

1. **M1: no Content-Security-Policy, and few browser security headers on the website's pages.**
   - Django's headers cover only Django's answers.
   - For pages served by Next.js:
     - public pages get no `Strict-Transport-Security`, `X-Frame-Options`/`frame-ancestors`,
       `X-Content-Type-Options` or `Permissions-Policy`;
     - Admin Console pages get only `X-Frame-Options`, `Referrer-Policy`, `X-Robots-Tag` and `Cache-Control`
       (`frontend/src/proxy.ts`, `adminGate`);
     - `frontend/next.config.ts` has no `headers()`.
   - Add these in Nginx or Next.js. The inline motion script (`frontend/src/app/layout.tsx:46`) will need a CSP hash
     or nonce.
   - A CSP matters most for the Admin Console, which handles enquiries and consent records.
2. **M2: caching of static pages with the switch OFF.**
   - Production pages are sent with `Cache-Control: s-maxage=31536000`, the Next.js default for pre-built pages. A
     shared cache such as a CDN or Nginx `proxy_cache` could keep them for a year.
   - Use no shared page cache, or purge it on every deploy and on switching the CMS on.
   - **Correction to the C6 report:** section 2e says every page sends `no-store` in both modes. That came from the
     development server. In the production build, switch OFF sends the header above. The production check C6 relied
     on (switch ON: never shared-cacheable) still passed. The C6 report was not edited.
3. **M3: slow first display on slow phones.**
   - Measured once in Edge with 4× slower CPU and a ~1.6 Mbit/s, 150 ms connection; numbers vary on this laptop.

     | Page | First paint | Largest content | Time the page was busy |
     |---|---|---|---|
     | `/` | 8.2 s | 9.2 s | 0.35 s |
     | `/class-6` | 4.5 s | 5.5 s | 0.23 s |
     | `/contact` | 7.9 s | 9.1 s | 3.5 s |
     | `/enquiry/student` | 3.3 s | 3.9 s | 1.2 s |

   - Even on the fast desktop connection, the largest content appeared after 1.5–9 s, with the laptop under load.
   - **Causes found in the code:**
     - content inside reveal blocks stays invisible until the script runs, with a 2.5 s fallback
       (`frontend/src/app/globals.css:254`);
     - the hero fades in;
     - every page loads the same 163 KB of JavaScript, including the form-status code and the CMS image helpers.
   - The `/contact` and `/enquiry/student` figures include a failing form-settings request, because no backend ran in
     this test.
   - Real-device testing is needed before deciding.
4. **M4: dependency vulnerability scan not run.** `npm audit` and `pip-audit` need to contact online databases, which
   this audit did not do. See §5.

### Low

- **L3, decorative numbers (WCAG 1.4.3, colour contrast):** the faint card numbers are `aria-hidden` decoration, which
  WCAG exempts. Automated tools flag them on `/`, `/admissions` and `/subjects/mathematics`. Files:
  - `components/site/home/AboutSection.tsx:45`, `components/cms/Cards.tsx:101`;
  - `app/(site)/admissions/page.tsx:158`, `components/cms/Steps.tsx:95`;
  - `app/(site)/subjects/mathematics/page.tsx:46`, `components/cms/Facts.tsx:232`.
- **L4, small text:** the 10.4 px “Academy” in the wordmark and the 10.4–11.2 px “Class” and “View class” labels on
  class cards. Not a WCAG failure; a readability choice.
- **L5, tick boxes:** 16–20 px on the form pages (WCAG 2.5.8). Their labels are clickable; check again when the forms
  open (C4).
- **L6, browser support:**
  - Tailwind 4 needs Safari 16.4, Firefox 128 or Chrome 111 (for `color-mix`, `@property`, layers); older browsers
    show reduced styling.
  - The Admin Console uses `toSorted` (`frontend/src/components/admin/academics/fields.tsx:42`) and `URL.canParse`
    (`frontend/src/lib/admin/editor.ts:506`). These need Safari 17, Firefox 115 or Chrome 120.
  - `field-sizing` works in Chromium only; it only affects auto-growing text boxes.
- **L7, user list:** a few queries per administrator (`backend/apps/adminconsole/views/users.py:53`). Fine for a
  small team.
- **L8, switch ON:** three backend calls per page view with no cache (~130 ms here). Under heavy load the 3-second
  live check gives a 503 (C3 risk 2); seen once on the development server in C6.
- **L9, tests:** 23 `ResourceWarning`s (unclosed files) in image tests. Test housekeeping only.
- **L10, database versions:** development uses MySQL 8.0.44; production is planned on 8.4 LTS, which is untested.
- **L11, unused tables:** `cms_menu`, `cms_menuitem`, `cms_sitesetting` (known; removal needs its own approval).
- **Known and accepted:**
  - the `region` axe finding in the page editor (Next.js development overlay);
  - the Option B layout of the four form pages.

## 5. Not tested, and why

| Check | Why not | What is needed |
|---|---|---|
| Real screen readers | Needs assistive software and a person | NVDA with Firefox and Chrome on Windows; VoiceOver with Safari (iPhone and Mac); TalkBack with Chrome (Android) |
| Firefox and Safari | Not installed; no Mac or iPhone | Real browsers or a device service |
| Real phones and tablets | No devices in this audit | At least one low-cost Android phone and one iPhone |
| Admin Console signed in, in production mode | Needs the owner's sign-in, and other roles have no accounts on development | The owner signs in as Super Admin (menu, Testimonials, R9, Media Library) |
| Admin accessibility outside the development overlay | Needs a signed-in production build | As above, then an axe check |
| Forms switched on, and C4 links | Forms stay off (C4 deferred) | Full form, keyboard, error-message and tick-box tests at C4 |
| Dependency vulnerability scan | Needs online lookups | Owner's approval to run `npm audit --omit=dev` and `pip-audit` |
| Real hosting: Nginx, HTTPS, HSTS, certificates, `/api` routing, private media, upload size, proxy count | No server exists; production must not be touched | A staging server |
| Load and soak testing | Laptop only | A staging server |
| Backup and restore drill on production | No production system | Restore a backup to staging |
| CMS ON with the real development drafts | Switch stays OFF in development | Tested as an identical copy on the test database (C6) |

## 6. Real-world tests still required

1. **Accessibility:**
   - screen readers: NVDA, VoiceOver and TalkBack on the 27 pages and the Admin Console;
   - keyboard-only use of the Admin Console when signed in;
   - 200 % zoom and high-contrast mode on real devices.
2. **Browsers and devices:** Firefox, Safari on macOS and iOS, and a low-cost Android phone, on a real mobile network.
3. **Staging server:**
   - Nginx and HTTPS;
   - security headers and CSP checked with an external header scanner;
   - `/api` routing; private media; 6 MB upload limit; proxy count measured;
   - shared cache; MySQL 8.4;
   - load test; backup and restore drill.
4. **Before opening the forms (C4):**
   - privacy notice approved;
   - forms tested end to end;
   - rate limits checked with several workers.
5. **Speed:** a real-device speed check on the staging server.

## 7. Recommended correction order

1. Decide on the content (H3): legal texts, official details, approval of draft wording. This does not block GitHub.
2. GitHub preparation (§8).
3. Deployment set-up on a staging server: H1, then H2, then M1 with a tested CSP, then M2.
4. Run the real-world tests (§6) on staging; fix what they find.
5. Speed improvements (M3) if the real-device results confirm them. For example, show the hero and the first
   section without waiting for the script.
6. The small accessibility items: L2 first, then L1, L3, L4 and L5.
7. Dependency scan (M4) before every release.
8. C4 and opening the forms, only after the privacy notice is approved.

## 8. Readiness

- **Final review: ready.**
- **GitHub preparation: ready to start, after the owner's approval.**
  - The folder is not yet a git repository.
  - `.gitignore` already excludes `.env` files, keys, `node_modules`, `.next`, `backend/media`, `staticfiles`, logs
    and dumps.
  - Before the first commit, a file list should be reviewed to confirm nothing private is included. The database
    backups are kept outside the project folder.
- **Deployment: not ready.** H1–H3 and M1–M2 must be done first, and the real-world tests in §6 run on staging.

## 9. What this audit changed

- **Unchanged:**
  - no application code, test, setting, configuration or existing document;
  - development database: 43 tables and 489 rows, the same as C6; 27 pages, 0 published; no migration;
  - forms OFF and the CMS switch OFF;
  - nothing published, deployed or pushed; the RULINGMIND Skills project untouched;
  - no `.env` file read.
- **Build:** `frontend/.next` is the same normal build (BUILD_ID time 2026-12-25 10:02:53); it was only served.
- **Temporary servers:** ports 3010 and 934x/9350 only, all stopped; 3000 and 8000 were never used.
- **Test database:** created and removed by the measurement script.
- **The only new file is this report.** Measurements, logs and screenshots are in the session scratchpad.
