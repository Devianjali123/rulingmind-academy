# Stage 10 Item 4: Redis shared rate limiting — final review report

Prepared on 2026-12-25 for the owner's review. Documentation and verification only: no file other than this report was changed while preparing it.

Supporting documents:
- [stage-10-item-4-redis-rate-limiting.md](stage-10-item-4-redis-rate-limiting.md): implementation report;
- [architecture §4.13c](../architecture.md): design and Redis set-up.

**Status in one line:** built and tested on the development laptop, and ready for owner acceptance **as laptop work**. It is **not production-ready** until the Linux staging checks in §6 pass.

---

## 1. Files changed

Checked by comparing every backup with the current file, and by listing every project file changed since Item 4 began. Tool caches (`__pycache__`, `.ruff_cache`) are excluded.

### Added (5)

| File | What it is |
|---|---|
| `backend/apps/core/ratelimit.py` | The shared limiter. Holds the exact sliding-log Lua script and the Redis client (approved timeouts, no retries, pool of 4). Falls back to the previous per-process limiter for 30 s on any Redis error. `SharedRateThrottle` is the base for every existing limiter. |
| `backend/apps/core/ratelimit_config.py` | Plain-Python settings check used when production starts. It never contacts Redis, and its messages never show the address or password. Split out of `ratelimit.py` so the production settings can use it without loading Django REST framework. This is the one file not named in the plan. |
| `backend/apps/core/tests/test_ratelimit.py` | 54 new tests (§3.3) |
| `docs/reports/stage-10-item-4-redis-rate-limiting.md` | Implementation report |
| `docs/reports/stage-10-item-4-final-review.md` | This report |

### Modified (15)

| File | Change |
|---|---|
| `backend/apps/adminconsole/throttles.py` | Admin limiters build on `SharedRateThrottle` (was DRF's `SimpleRateThrottle`). Docstring updated. Keys, rates and the "GET/HEAD/OPTIONS not counted" rule unchanged. |
| `backend/apps/enquiries/views.py` | Form limiters build on `SharedRateThrottle`. Docstring updated. POST-only counting and rates read at request time unchanged. |
| `backend/apps/cms/public_views.py` | Public-image limiter builds on `SharedRateThrottle` (keeps its `rate = "600/min"`). |
| `backend/apps/enquiries/protection.py` | Docstring only |
| `backend/apps/core/checks.py` | New `check --deploy` warning `core.W002` while rate limits are per process |
| `backend/config/settings/base.py` | New `ACADEMY_RATE_LIMIT` block: URL and prefix from the environment; 0.25 s / 0.25 s / 30 s / pool 4 |
| `backend/config/settings/prod.py` | Refuses to start without valid rate-limit settings; the prefix must be set explicitly |
| `backend/config/settings/test.py` | URL forced empty and prefix `rma-test`, so tests never reach a real Redis |
| `backend/conftest.py` | Resets the limiter between tests. Optional `ACADEMY_TEST_RATE_LIMIT_STORE=fakeredis` mode runs any test on the shared path. |
| `backend/requirements/base.txt` | `redis==8.2.1` |
| `backend/requirements/dev.txt` | `fakeredis==2.42.0`, `lupa==2.9`, `sortedcontainers==2.4.0` (testing only) |
| `backend/.env.example` | Two variable names, empty, with comments (the template file only) |
| `backend/apps/adminconsole/tests/test_sessions.py` | **Test-only correction** (below) |
| `docs/architecture.md` | New §4.13c, plus short updates to three older notes and the open-items table. Line endings kept. |
| `docs/decisions/0003-admin-console-authentication.md` | The "production needs a shared cache" note now points to §4.13c |

### Deleted

None.

### Checked and not changed

`backend/apps/media_library/views.py` and `backend/apps/adminconsole/security.py`, both backed up in case they needed changing. The upload limiter inherits the shared base through `throttles.py`.

### Outside the project files

The four packages above were installed into `backend/.venv`. The package list before and after shows exactly those four added and nothing else changed.

### The test-only correction (owner-approved 2026-12-25)

`test_production_cookies_are_secure` loads the production settings with made-up values. After Item 4, production refuses to start without the rate-limit settings, so the test failed. Only this test was changed:

- **Key prefix:** `ACADEMY_RATE_LIMIT_KEY_PREFIX=rma-prod`, set as an environment value, like the existing made-up `DB_PASSWORD`.
- **Redis address:** the made-up `redis://rma-ratelimit:unused-in-this-test@127.0.0.1:6379/0` is placed into the already-loaded base settings with `monkeypatch.setitem` and undone after the test.
  - An environment value had no effect here: the test reloads only `prod.py`, and the address is read by `base.py`, which was already loaded.
  - On a real server both values come from the environment at start-up.
- No production setting, rate-limit code or other test was changed for it.

## 2. Implementation verification

### 2.1 Exact sliding log in one atomic Lua script (RL2-B)

```lua
local limit  = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local t      = redis.call('TIME')
local now    = tonumber(t[1]) * 1000000 + tonumber(t[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count  = redis.call('ZCARD', KEYS[1])
if count >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return {0, tonumber(oldest[2]) + window - now}
end
redis.call('ZADD', KEYS[1], now, string.format('%.0f-%.0f', now, count))
redis.call('PEXPIRE', KEYS[1], math.ceil(window / 1000))
return {1, 0}
```

- **Atomic.** Redis runs the whole script as one step, so "drop old times, count, decide, record" can't interleave with another request from any process or server. Two requests can never both see the last free place.
- **Same rule as before.** It is Django REST framework's exact sliding log:
  - times at or before `now − window` are dropped;
  - a request is refused at `count >= limit`;
  - refused requests are **not** recorded;
  - the wait is `oldest + window − now`.
  - Each limit decides on its own, as before. Example: the hourly form limit also records a POST that the per-minute limit refused.
- **One clock.** Time comes from the Redis server, so several servers share one clock.
- **Self-cleaning.** A key expires one window after its last recorded request, and holds at most `limit` entries.

### 2.2 Connection, timeouts, pause and fallback (RL3, RL4, RL14)

| Setting | Value | Verified by |
|---|---|---|
| Connect timeout | 0.25 s | client options test; closed-port test (fallback < 0.9 s) |
| Read timeout | 0.25 s | silent-socket test (about 0.25 s, one connection) |
| Automatic retries | 0 (redis-py's default would be 10) | client options test; silent-socket test (exactly one connection) |
| Retry pause | 30 s per server process | pause test: no attempt or warning within 30 s; tried again after |
| Connection pool | 4 per process | client options test |
| Protocol / client info | RESP2, no `CLIENT SETINFO` | client options test |

- **Fallback:** any Redis error (cannot connect, timeout, no permission, wrong password, memory full, other server errors) makes that process use the previous per-process limiter unchanged, for 30 s.
- **Logging:** one warning per pause, naming only the kind of error, and one note when Redis works again.
- **Bugs aren't hidden:** programming errors outside Redis's own error types are not caught.

### 2.3 Security, key prefixes and permissions (RL5, RL6, RL12, RL15)

- **Keys:** `<prefix>:rl:<existing key>`, for example `rma-prod:rl:adm-ip:login:<hash>`. The prefix names the environment (`rma-prod`, `rma-staging`; tests use `rma-test`).
- **Production refuses to start unless:**
  - the URL is set;
  - it uses `redis://` (only 127.0.0.1, ::1 or localhost), `rediss://` (TLS, required for another machine) or `unix://`;
  - it includes the Redis user's password;
  - the prefix is `rma-<lower-case letters>`.
  - Redis is not contacted at start-up.
- **The URL** (which contains the password) lives only in the server's environment file. `.env.example` has empty placeholders.
- **Redis permissions** are documented for staging, not yet applied (architecture §4.13c):
  - the default user is off;
  - one user, `rma-ratelimit`, is limited to keys `~rma-prod:rl:*` and to the commands `EVALSHA`, `SCRIPT LOAD`, `TIME`, `PEXPIRE`, `ZREMRANGEBYSCORE`, `ZCARD`, `ZRANGE`, `ZADD`;
  - everything else is denied (`-@all`).
- **Redis server settings:** no saving to disk, `noeviction`, and `maxmemory` set from staging measurements.

### 2.4 Existing rate limits preserved (RL10)

| Limit | Value | Unchanged |
|---|---|---|
| Admin sign-in endpoints | 10/min per hashed address, POST only | ✓ |
| MFA verify / set-up / confirm | 10/min per hashed address, POST only | ✓ |
| Password change, recovery codes, MFA off | 10/min per administrator | ✓ |
| Media uploads | 120/hour per administrator | ✓ |
| Six public forms together | 3/min and 10/hour per hashed address, every POST (also while off) | ✓ |
| Public images | 600/min per hashed address | ✓ |

- Endpoints without a limit still have none.
- The sign-in lockout, the 5-wrong-codes MFA limit, django-otp's delays and single-use form tokens stay in MySQL, untouched.
- Evidence: every existing rate-limit test passes on the per-process path (complete suite) and on the shared path (§3.3).

### 2.5 No addresses, emails or passwords in Redis keys or logs

- **Keys** contain only keyed hashes (HMAC with the server's secret key) or an administrator's numeric id. Stored entries contain only times.
- **Tests confirm** that keys and stored entries hold no client address, including forged `X-Forwarded-For` values.
- **Log messages** never contain the address, port, password or any key. Tested for timeouts, closed ports, recovery and every error type.
- Settings-check messages never repeat the URL.

## 3. Final laptop test results

| Check | Result |
|---|---|
| **Complete backend suite** | **1,933 passed, 0 failed** (10 min 59 s), after the approved test correction |
| Ruff check | all checks passed |
| Ruff format | 244 files already formatted |

### 3.1 New tests (`test_ratelimit.py`): 54 passed

| Group | Tests |
|---|---|
| Approved settings: timeouts, pause, pool, no retries, RESP2, no client info; tests never reach a real Redis; environment prefix | 4 |
| Production settings check: 6 valid forms accepted, 11 invalid refused without showing the address; `prod.py` calls the check; deploy warning on and off | 20 |
| Lua script: same decisions and waits as the previous rule over 2,400 random requests (6 sequences); exact window edge; refusals record nothing; same-microsecond requests; expiry; at most `limit` entries; wait in seconds | 12 |
| Real limits on the shared path: admin sign-in (10 then 429, also from a fresh connection); forms while off (503 ×3 then 429, no address in keys); admin reads not counted; same counts as the previous limiter | 4 |
| Concurrency: 24 threads released together against a limit of 5 → exactly 5 allowed | 1 |
| Outage and recovery: no-answer server (one 0.25 s timeout, no retry); closed port; 30 s pause; recovery note; 5 Redis error types fall back; programming errors surface; sign-in and forms still limited during an outage; nothing tried without a URL | 13 |

### 3.2 Concurrent requests

- **Within one process (tested):** 24 simultaneous decisions against a limit of 5 → exactly 5 allowed, 5 recorded.
- **Across separate processes (not tested):** needs a real Redis, so it is a staging check (§6).

### 3.3 Existing tests re-run on the shared path

The shared path uses fakeredis, an imitation Redis inside Python, approved RL13. It runs the real Lua script.

- **Files re-run:** sign-in, MFA, forms (4 files), images, media library and `apps/core`.
- **Result:** **371 passed, 1 skipped, 1 expected failure.**
  - The skipped test applies only without Redis.
  - The expected failure, `test_cache_keys_hold_hashes_never_addresses_or_tokens`, reads keys directly from the per-process cache. On this path the keys are in Redis, where the new tests check them.
- **The shared path really ran:** 0 fallback warnings, and 17 limits were enforced by the shared store.
- This mode is optional and off by default; it is not part of the complete suite count.

### 3.4 Production settings validation

- The 20 tests in §3.1 cover the check itself.
- `test_production_cookies_are_secure` loads `prod.py` for real. Before its correction, the load was refused for the missing prefix; after it, the load succeeds with valid made-up values.
- `manage.py check --deploy` with development settings reports `core.W002`, as intended.

## 4. Database and project safety

Checked fresh, read-only, while preparing this report.

| Item | Result |
|---|---|
| Development database | **43 tables, 489 rows**, 27 pages, 0 published: unchanged |
| Migrations | none run. `migrate --check`: nothing unapplied. `makemigrations --check --dry-run`: "No changes detected". No migration file added or changed. |
| Automated tests | used only the protected test database `test_rulingmind_academy_dev`, as always |
| `.env` and secrets | never opened, displayed or edited. Django loads `backend/.env` by itself whenever a management command or test starts, as in every earlier stage; its contents were never read by me. Only the template `.env.example` was edited. |
| Forms | OFF (`ACADEMY_FORMS["ENABLED"]` is `False`) |
| CMS switch | OFF. No frontend or environment file changed; the normal build in `.next` is the switch-OFF build (pre-built public pages, backend `127.0.0.1:8000`). |
| CSP | report-only (`REPORT_ONLY = True` in `apps/core/security_headers.py`, `REPORT_ONLY: boolean = true` in `frontend/src/lib/security-headers.ts`) |
| Frontend | no file changed during Item 4 |
| Redis | none installed or configured; nothing listening on port 6379 |
| Servers | none started; nothing listening on 3000, 8000, 3010 or 8010 |
| Publishing, deployment, GitHub | none. The project is not a git repository; nothing was pushed. |
| `rulingmind-skills` | not touched |

## 5. Backup and rollback

**Backup location:** `C:\Users\LENOVO\AppData\Local\Temp\claude\s\610368156599\scratchpad\item4\before\`. It is a temporary scratchpad folder: copy it somewhere permanent if you want to keep it.

**What it holds:**
- the original of every modified project file (15 changed, plus 2 checked and unchanged), with the same folder layout;
- `pip-freeze-before.txt` and `pip-freeze-after.txt`, the package lists before and after.

**Coverage:** every modified file is backed up, and every file that existed before Item 4 and was changed has its original there. The five added files have no "before" version; rolling back means deleting them.

**Rollback procedure:**
1. Copy every file from `item4\before\backend\…` and `item4\before\docs\…` back over the project files with the same paths. That is the 15 modified files; the 2 unchanged ones are identical either way.
2. Delete:
   - `backend/apps/core/ratelimit.py`;
   - `backend/apps/core/ratelimit_config.py`;
   - `backend/apps/core/tests/test_ratelimit.py`;
   - optionally the two Item 4 reports.
3. Run `backend\.venv\Scripts\python.exe -m pip uninstall redis fakeredis lupa sortedcontainers`.
4. On any server: remove `ACADEMY_RATE_LIMIT_REDIS_URL` and `ACADEMY_RATE_LIMIT_KEY_PREFIX` from its `.env`, and restart.
5. Run the complete backend suite to confirm (expected 1,879 tests, as before Item 4).

There is no database part.

## 6. Outstanding Linux staging verification (none done yet)

1. Real **Redis 7+** with the §4.13c settings and permissions file:
   - the app user can't run `FLUSHALL`, `KEYS` or `CONFIG`, or touch keys outside its prefix;
   - staging can't read production keys;
   - the client works without `CLIENT SETINFO`.
2. **Gunicorn with several workers.** From any worker:
   - the 11th sign-in POST in a minute → 429;
   - forms 503, 503, 503, 429, and the 11th in an hour → 429;
   - the 601st image in a minute → 429.
3. **Several separate processes** released together: exactly the limit allowed in total.
4. **Redis stopped, unresponsive and full** (`noeviction`), on the real network stack.
5. **Fallback and recovery:** the 0.25 s timeouts, the 30 s pause, the warnings and recovery notes, and per-process limits still applying meanwhile.
6. **Memory:** measure memory per key (including a client at the 600/min image limit), then set `maxmemory`.
7. **Production start-up** with the real settings, and refusal without them. Then the **proxy-count checks** of architecture §4.13, with Redis in place.
8. **Python 3.11+** on the server (required by `redis==8.2.1`).

## 7. Known issue: MFA wrong-code race (not fixed)

**Confirmed by a diagnostic against the protected test database (RL11, RL16).**
- When several wrong MFA codes arrive at the same moment in one sign-in, they aren't all added to the 5-attempt counter, because the session data is saved last-write-wins.
- **One at a time:** exactly 5 wrong codes, then the sign-in ends.
- **10 at the same moment:** all 10 processed. With the per-address limit raised for the test, 14.

**Guessing is still limited:**
- the per-address MFA limit (10/min, now shared);
- django-otp's own growing delay, stored in MySQL. Of 10 simultaneous six-digit guesses, **only 1 was actually compared** with the authenticator.

**This race has not been fixed.** A fix needs separate owner approval.

## 8. Final status

| Part | Status |
|---|---|
| Implementation on the development laptop | **Complete**, within the approved plan (RL1–RL17) |
| Laptop testing | **Complete:** 1,933/1,933 backend tests, Ruff clean, 54 new tests, shared-path re-run as expected |
| Linux staging verification (§6) | **Not started:** needs a staging server with Redis |
| Production | **Not ready.** Not deployed, not configured, and must not go live until §6 passes and the proxy count is verified |
| Known issue (§7) | Documented, not fixed, awaiting a separate decision |

**Item 4 is ready for owner acceptance as laptop implementation and testing.** Acceptance doesn't cover the staging checks, which stay open until a staging server exists. Stage 10 Item 5 has not been started.
