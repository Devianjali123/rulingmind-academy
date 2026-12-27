# Stage 10 Item 6 — dependency vulnerability scanning and the DRF upgrade

Report updated 2026-12-27. **Status:**
- **Scans:** done.
- **DRF upgrade (3.16.1 → 3.18.3):** done and **accepted by the owner on 2026-12-27**. It is not to be reopened.
- **Other upgrades:** none made. Each one would need separate approval.
- **Pending:** one housekeeping decision about `frontend/next-env.d.ts` (§4).

Supporting files, all in the session scratchpad `…\scratchpad\item6\`:
- `item6-plan.md` (approved plan);
- `drf-upgrade-proposal.md` (approved proposal);
- the raw scan results (`npm-audit-all.json`, `pip-audit-runtime.json`, `pip-audit-dev.json`, `after\pip-audit-runtime.json`);
- logs (`drf-targeted2.log`, `drf-full.log`, `drf-security.json`, `c6dev-i6.out`, `c6\`).

---

## 1. Scans (owner-approved 2026-12-27)

**How they were run:**
- **Frontend:** `npm audit` on all dependencies, with its cache in the scratchpad. `npm audit fix` was not run.
- **Backend:** pip-audit 2.10.1 in a temporary environment outside the project (`…\item6\audit-venv`), using the PyPI vulnerability service, `--no-deps --disable-pip`. It ran on two exact lists built offline from `backend/.venv`:
  - running site: 10 packages;
  - development tools: 13 packages.
- **What was sent online:**
  - npm: the package names and versions from the lock file, sent to the npm registry;
  - pip-audit: one request per backend package name and version, sent to PyPI.
  - No code, files, `.env` or project details were sent.

### 1.1 Frontend: npm audit
**0 vulnerabilities** in all 433 packages: 17 runtime, 367 development and 94 optional. That covers info, low, moderate, high and critical.

### 1.2 Backend: running-site packages (before the upgrade)

PyPI's data has no official severity ratings; the impact column is assessed from the code.

| Package | Advisory | Fixed in | Affects the running website? |
|---|---|---|---|
| djangorestframework 3.16.1 | CVE-2026-114136 / GHSA-3547-9m27-7rxg: a compression "charset" lets a tiny JSON body expand into huge memory use | 3.18.2 | **Yes**: the JSON parser on the admin sign-in, and on the forms once switched on |
| djangorestframework 3.16.1 | PYSEC-2026-3827 / CVE-2026-73228: JSON bodies skip `DATA_UPLOAD_MAX_MEMORY_SIZE` | 3.17.2 | **Yes**: same endpoints (on a server, Nginx's size limit would also apply) |
| djangorestframework 3.16.1 | CVE-2026-114138 / GHSA-33wh-fxxf-88vv: a huge `Accept` header keeps a worker busy | 3.18.2 | **Yes**: every API endpoint (on a server, Nginx's header limits would also apply) |
| djangorestframework 3.16.1 | PYSEC-2026-3828 / CVE-2026-73229: AdminRenderer can reveal data | 3.17.2 | No: JSON renderer only |
| djangorestframework 3.16.1 | CVE-2026-114137 / GHSA-xw6w-gcfp-cf8m: TokenProxy deletion | 3.18.2 | No: the token add-on isn't installed |
| pillow 13.0.0 | CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9: ImageMath division crash | **no fix released** | No: `ImageMath` isn't used |

### 1.3 Backend: development and tool packages (not changed)

There are 12 unique advisories. PyPI listed some twice (23 raw entries).

| Package | Advisories | Fixed in | Affects the running website? |
|---|---|---|---|
| pip 24.0 | PYSEC-2026-1795, -1796, -196, -2875, -2876, -3721 | 26.2 covers all | No: used only when installing packages |
| setuptools 65.5.0 | PYSEC-2022-43012, PYSEC-2025-49, PYSEC-2026-1918, PYSEC-2026-3447, GHSA-xmj3-9gf7-h52w | 84.1.0 covers all | No |
| pytest 8.4.2 | PYSEC-2026-1845 (`/tmp` folders on Linux) | 9.0.3 | No: matters only for test runs on a shared Linux server (staging) |

The other 10 development packages had no advisories.

**Not covered:**
- gunicorn, which isn't installed on the laptop; scan it at staging;
- the Linux server's package set;
- Node, Python and MySQL themselves.

Results are valid on the scan date. Re-scan before each release.

## 2. DRF upgrade 3.16.1 → 3.18.3 (owner-approved and accepted 2026-12-27)

**Why 3.18.3 and not 3.18.2:**
- Per the official release notes, 3.18.3 (6 Oct 2026, the latest release) contains every 3.18.2 security fix.
- It also reverts a change to `order_by_precedence` that "was changed by mistake in 3.18.2". DRF uses that internally in content negotiation.

**Compatibility:** official requirements are Python ≥ 3.10 and Django ≥ 5.2. Django 5.2 and Python 3.11 are both listed.

**Breaking changes checked against the code:**
- Python 3.9 and Django 4.2/5.0/5.1 dropped; `coreapi` removed; new error format for list serializers; FloatField nan/inf; unique-validator changes. None of these affect us.
- **Intended change:** JSON bodies above 2.5 MB (`DATA_UPLOAD_MAX_MEMORY_SIZE`) are now refused. Our largest JSON documents are far smaller (200 KB, 100 KB and 8 KB caps).
- **No application code change was needed.**

### 2.1 Backup
Folder: `C:\Users\LENOVO\Downloads\New folder\rulingmind-academy-file-backups\pre-drf-upgrade-2026-12-27\`
- **Original files:** `backend/requirements/base.txt`, `docs/architecture.md` and `README.md`, with `SHA256.txt` (verified).
- **`wheels\`:** both package files, each identical to PyPI's published SHA-256:
  - `djangorestframework-3.16.1-py3-none-any.whl` `33a59f47fb9c85ede792cbf88bde71893bcda0667bc573f784649521f1102cec`, the rollback copy. It is identical to the installed 3.16.1 (238 files).
  - `djangorestframework-3.18.3-py3-none-any.whl` `8544bb674846731b1e3c9b309236ee1dc412905a0aa725be2ec193ca950a7d12`.
- **`venv-before\`:** the installed-package list (23) and the `backend/.venv` fingerprint (9,015 files, `c899d8e3…af45`).

### 2.2 Changes made

| Item | Before | After |
|---|---|---|
| DRF in `backend/.venv` | 3.16.1 | **3.18.3**. Installed from the verified file with `--no-deps --no-index`; only DRF changed; `pip check`: no broken requirements. |
| `backend/requirements/base.txt` | `djangorestframework==3.16.1` | `==3.18.3` (SHA `bcbaf1b8…298f`) |
| `docs/architecture.md` line 3059 | `djangorestframework` 3.16.1 | 3.18.3 (SHA `4a320112…5013`; Windows line endings kept) |
| `README.md` line 39 | DRF 3.16.1 | 3.18.3 (SHA `d9d9db2a…8561`; Windows line endings kept) |

No change to application code, tests, settings, migrations, the database or frontend source.

### 2.3 Verification (accepted by the owner)

| Check | Result |
|---|---|
| `manage.py check` | no issues |
| `check --deploy` (development settings) | W001, W002 and the 5 standard Django warnings that development settings always produce (production settings set those 5) |
| `makemigrations --check --dry-run` / `migrate --check` | no changes / nothing unapplied |
| Targeted tests: rate limits, forms, Admin sign-in/MFA/sessions, media, query budgets | **888 passed** |
| Security confirmation (scratchpad script, protected test database) | all three fixes confirmed: `charset=bz2_codec` refused (400; "Unsupported charset"); 3 MB JSON refused (400); 674 KB `Accept` header answered in 0.001 s (406). Normal sign-in 400 and public request 200 unchanged. |
| **Complete backend suite** | **1,959 passed, 0 failed, 0 errors, 0 skipped** (697.5 s) |
| Ruff check / format | all checks passed / 253 files formatted |
| pip-audit re-scan, running site (PyPI) | **djangorestframework 3.18.3: no known vulnerabilities.** Only Pillow CVE-2026-137940 remains (no fix released; `ImageMath` not used). |

**Browser regressions** (development server, temporary ports 3010/8010/934x only, protected test database; owner-approved):

| Run | Result |
|---|---|
| Switch OFF vs ON comparison | 23 of 27 identical (as before) |
| 27 pages, switch ON | 230 passed, 0 failed; accessibility 27 passed, 3 known |
| 27 pages, switch OFF | 304 passed, 0 failed; accessibility 25 passed, 3 known |
| C3 status checks OFF / ON | 155 pass, 2 fail / 187 pass, 4 fail: the known development-mode "artificial header" error details, as in Item 1 |
| C3 and C6 other checks | all pass |
| 5-5 Media Library and Testimonials | 60 passed, 0 failed; accessibility 5 passed, 2 known |
| 5-6 Reports | 52 passed, 0 failed; accessibility 3 passed, 2 known |

**Accepted by the owner:**
- The development-only skip-link "region" findings in 5-5 and 5-6, as Next.js development-overlay behaviour, subject to the earlier successful production checks.
- The decorative-number accessibility exemptions (Option A), which remain accepted.

### 2.4 Safety
- **Development database:** 43 tables, 489 rows, 27 pages, 0 published; per-table row counts and checksums identical. No test database left.
- **Item 5 database backup:** checksum `22bb2961bc2009db0f8ed65d40579e7f51ef2c31a5881df8b62f3a1905d71eb3` unchanged.
- **Normal production build:** unchanged (build id `vM1uNcO4SjX8p99hv9Brh`, all 1,800 files match).
- **Ports:** 3000, 8000, 3010, 8010, 934x and 6379 free; 3000 and 8000 never touched.
- **Not touched:** `.env`, forms, the CMS switch, publishing, deployment and GitHub.

### 2.5 Rollback (not needed; for the record)
1. Run `backend\.venv\Scripts\python.exe -m pip install --no-deps --no-index <backup>\wheels\djangorestframework-3.16.1-py3-none-any.whl`.
2. Restore the 3 files from the backup and verify them against `SHA256.txt`.
3. Rerun the rate-limit tests and the full suite.

No database part.

## 3. What remains open in Item 6 (each needs separate approval)

1. **pip 24.0 and setuptools 65.5.0 in `backend/.venv`:** development tools only; low priority.
2. **pytest 8.4.2 → 9.0.3:** matters only for test runs on a shared Linux server (staging).
3. **Pillow CVE-2026-137940:** no fix released. Re-check later. Not used by the Academy.
4. **Staging:** scan gunicorn and the server's own package set there.
5. **Re-scan** before each release.

## 4. Pending housekeeping decision (owner, 2026-12-27)

`frontend/next-env.d.ts` was rewritten automatically by the Next.js development server during the browser regressions.
- Its two type references now point to `./.next/dev/types/…`.
- The file is generated by Next.js, listed in `.gitignore`, and holds no code or content. A normal production build writes it back.
- **Owner decision: do not revert or modify it yet.** It is kept as a separate pending housekeeping item.

The leftover cache file `backend/apps/core/__pycache__/ratelimit_config.cpython-311.pyc` from R3 is also still a pending housekeeping decision.
