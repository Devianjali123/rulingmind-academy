# Stage 10 Item 7: laptop browser testing, final report

**Status:** draft for owner review. It is in the scratchpad only, not in the project.
**Date:** 2026-12-27.

## 1. Summary
- Every approved laptop test ran.
- All functional and accessibility checks match the accepted baselines.
- The new animation-mode tests found no site fault. The 6 timing failures come from the test driver's threshold (§3).
- The normal build, the build cache and `next-env.d.ts` were restored exactly.
- One restoration check failed: `next build` deleted 4 generated files in `frontend/.next/dev/types` (§4). **Owner decision (Option 1):** leave them missing until the next development-server start writes them again.
- Item 7 manual checks (Part 2) and staging checks (Part 3) are still to do.

## 2. Test results

**Set-up:**
- Production builds served by `next start` on port 3010.
- Test backends on 8010, using the protected test database (`test_rulingmind_academy_*`) only.
- Browsers on ports 9340–9349.
- Ports 3000 and 8000 were never used.
- Main round 01:37–02:35, then the follow-ups.
- Browsers: Edge 159.0.4402.78 and Chrome 159.0.8154.113.

| Check | Switch ON | Switch OFF | Same as baseline? |
|---|---|---|---|
| C3 statuses (main) | 189 passed / 0 failed; accessibility 2/0 | 156 / 0; accessibility 1/0 | Yes |
| C3, backend down | 14 / 0; accessibility 1/0 | 9 / 0 | Yes |
| C6 extra | 254 / 0 (13 warnings) | 228 / 0 (13 warnings) | Yes |
| Edge audit (27 pages + not-found + `/admin/login`) | statuses correct; keyboard OK | same | Yes |
| Chrome audit | statuses correct; keyboard OK | same | Yes |
| All 27 public pages | 230 / 0 | 304 / 0, including the word-for-word comparison | Yes |
| Admin 5-5 (Media Library, Testimonials) | — | 60 / 0; accessibility 7/0 | Yes |
| Admin 5-6 (Reports) | — | 52 / 0; accessibility 5/0 | Yes |
| Animation modes, Edge | 6 key pages: 429 / 3 | all 27 pages: 1,690 / 2 | New test |
| Animation modes, Chrome | — | 6 key pages: 431 / 1 | New test |

**Accessibility:** the only findings are the accepted Option A decorative-number contrast items on `/`, `/admissions` and `/subjects/mathematics`. Whether `/admissions` is caught varies between runs, as in earlier runs.

**Console:** only the expected 404 messages, on the not-found test page and (switch ON) on `/faq`. The C3 test data leaves `/faq` unpublished on purpose. Both match the accepted Item 1 and Item 2 runs.

**Development-only findings:** the skip-link "region" finding and the C3 error details did not appear, as expected for production builds.

**Animation modes checked:**
- **Modes covered:** full mode (8 cores emulated) at 1366 and 1920 px; reduced motion at 1366 and 390 px; lite mode at 1366 and 390 px.
- **Passed in every mode:**
  - the correct mode is chosen;
  - all content is visible after scrolling;
  - headlines are fully visible;
  - layout shift is 0.1 or less;
  - no sideways scrolling and no console errors;
  - no new accessibility findings.
- **Passed for each mode's own behaviour:**
  - reduced: nothing hidden and no running animations;
  - lite: headlines show at once (PF4) and the glows use the ready-made fade (PF5);
  - full: the entrance animation and live blur are kept.

## 3. The six animation-driver timing failures

| # | Browser | Build | Mode | Page |
|---|---|---|---|---|
| 1 | Edge | switch OFF | full, 1366 px | `/` |
| 2 | Edge | switch OFF | lite, 1366 px | `/` |
| 3 | Chrome | switch OFF | full, 1366 px | `/` |
| 4 | Edge | switch ON | full, 1366 px | `/` |
| 5 | Edge | switch ON | full, 1920 px | `/` |
| 6 | Edge | switch ON | lite, 1366 px | `/` |

**What the check found:** 3.2 seconds after loading started, without scrolling, the 17 lower sections of the home page were still hidden. All of them became visible when the page was scrolled.

**Explanation:**
- A safety rule in the site's stylesheet shows any section that hasn't been revealed 2.5 seconds after it is drawn. The timer starts when the section is drawn, not when loading starts.
- A separate timing check (18 loads: Edge and Chrome, lite and full, switch ON and OFF) found that the sections became visible 2.49–3.04 s after they first appeared. That is the 2.5 s fail-safe working as designed.
- On loads where the home page arrived late (about 0.7–1.2 s after loading started), the driver's 3.2 s check came just before the fail-safe finished.

**Conclusion:** a driver threshold issue, not a site fault. No change was made.

**Also recorded:** the first switch-ON animation run gave 108 failures because every page returned 503. My runner started it after the 27-page driver had switched the header off in the test data on purpose, so the 503s were the site's correct response. The run was repeated on a fresh test backend, which gave the result above. The first run's files are kept as `run/motion-on-edge-first-run-503`.

## 4. Restoration

| Item | Original | After restoration |
|---|---|---|
| Normal production build | 1,800 files; build id `vM1uNcO4SjX8p99hv9Brh` | identical; every file checked by SHA-256 |
| `frontend/.next/cache` | 38 files | identical |
| `frontend/next-env.d.ts` | `0f70629890b72a0a82e91972cc032c04b658b26c265373cb711cf576bfbf8fcc` (2026-12-27 00:45:59) | identical, same time |
| `frontend/.next/dev` | 1,504 files | 1,500 unchanged; **4 deleted** |

**The 4 missing generated files** in `frontend/.next/dev/types/`:
- `routes.d.ts`
- `root-params.d.ts`
- `cache-life.d.ts`
- `validator.ts`

**Reason:**
- At the first test build (01:37:27), Next.js's `removeStaleDevTypes` step deleted the folder. Next.js does this on purpose whenever no development server is running.
- The plan had checked only the build's main clean-up step, which keeps `.next/dev`. It missed this second step, and `.next/dev` was not backed up.

**Effect:** only type checking and the editor are affected, because `next-env.d.ts` points to two of these files. The website, the builds and the database are not affected.

**Owner decision (Option 1):** leave the files missing until the next development-server start writes them again. Nothing was copied from the production build.

**Other checks:**
- **Development database:** identical before and after (43 tables, 489 rows, 27 pages, 0 published, matching checksums); no test database left behind.
- **Item 5 database backup:** `22bb2961…1eb3`, unchanged.
- **Project files:** all 626 source files unchanged, and no new `.pyc` files.
- **Ports:** 3000 and 8000 were never used, and all temporary servers are stopped.

## 5. Test-script backup (Option A)
- **Location:** `C:\Users\LENOVO\Downloads\New folder\rulingmind-academy-file-backups\test-tools-2026-12-27\`
- **Contents:** 218 scripts, in the same folder layout as the scratchpad:
  - `browser` 130, `s10` 6, `item1` 7, `item2` 10, `item3` 2, `item4` 1, `item5` 34 (+ `item5/pf8` 5), `item6` 4, `stage2d` 3;
  - 16 `testserver*.py` files.
- **Verification:** `SHA256SUMS.txt`; all 218 copies match their originals, checked once after copying and again at the end.
- **README:** `README.txt` (`642d2f86…c8cc2`).
- **Not copied:**
  - logs, screenshots and `accounts.json`;
  - the pip-audit environment;
  - project-file backups and one-off helper scripts.
- **Real email addresses:** none in the copied scripts.
- **Originals:** the scratchpad files are unchanged.
- **Not in the backup yet:** the new Item 7 tools (`motion7.mjs`, `timing7.mjs`, `item7.sh`, `followup.sh`) exist only in the scratchpad.

## 6. Open items
- **Item 7:** Part 2 manual checks and Part 3 staging checks.
- **`frontend/.next/dev/types`:** written again at the next development-server start (Option 1).
- **Animation-driver threshold:** if the test is used again, measure from when the sections are drawn, not from navigation start. This needs approval.
- **Pending housekeeping:** the R3 `.pyc` and the `.next/dev` size.

## 7. Follow-up: development-only hydration warning (2026-12-27)

**What was seen:** in the development server, `/enquiry` showed the warning "A tree hydrated but some attributes of the server rendered HTML didn't match the client properties". It pointed at `frontend/src/components/motion/Reveal.tsx` line 26: the client render had `data-reveal`, while the page also had `data-revealed`.

**Root cause:**
- The Item 5 PF2 head script reveals sections already in view by setting `data-revealed` before React hydrates. This is by design.
- React's development build reports that extra attribute; its production build doesn't compare attributes at all.
- So this is a development warning only. Hydration still succeeded, the reveal worked, and the production site was not affected.

**Correction (approved):**
- Added React's built-in `suppressHydrationWarning` to the `<div>` in `Reveal.tsx`. It covers that one element only; the elements inside are still checked.
- Nothing else changed: PF2, `reveal-observer.ts`, the CSS, the animations and the design are as before.
- **File SHA-256:** before `5f376f1638a530fd17164e86ff44e63c0911c622eddfc68e9b2a332e828ed98f`, after `3f469ebe18c9ea907df51cd2ec5e7bfd8be4b27883ef2269ff8b04f19892f5d8`.
- **Backup:** `rulingmind-academy-file-backups\pre-reveal-hydration-2026-12-27\`, holding the original file and `SHA256.txt` (verified).

**Checks:**

| Check | Result |
|---|---|
| `npm run check` (types + lint) | Pass, exit 0 |
| Production, switch OFF: all 27 pages | 304 passed, 0 failed; 3 accepted decorative-number items |
| Production, switch ON (isolated test build, test database): all 27 pages | 230 passed, 0 failed; same 3 accepted items |
| Production animation modes, key pages (Edge / Chrome) | OFF 430/2 and 429/3; ON 429/3 and 430/2. Every failure is the known 3.2 s driver timing check (§3); all content was visible after scrolling, with no console errors and no new accessibility findings |
| Development server | **Pass, checked by the owner.** `http://localhost:3000/enquiry` was hard-reloaded (Ctrl + Shift + R) and the hydration warning no longer appears |

**Notes on the checks:**
- The automated development check on port 3010 was not run, because the owner's development server on port 3000 held the development lock. It was not stopped.
- The owner's manual check replaces it.

**Restoration after the production checks:**
- normal build: 1,800 files identical, build id `vM1uNcO4SjX8p99hv9Brh`;
- `.next/cache`: identical;
- `next-env.d.ts`: identical (`0f706298…8fcc`);
- development database: unchanged;
- ports 3000 and 8000: not touched.

The restored production build is older than this correction, so the correction will be included at the next rebuild.

**Effect on §6 open items:** the owner's development server regenerated `frontend/.next/dev/types` (all 4 files) at 11:23, so that item is resolved.
