# Stage 10 Item 4: shared rate limiting in Redis

Built and tested on the development laptop on 2026-12-25, as the owner decided (RL1–RL17). **Awaiting owner review.**

- No database change, no migration and no frontend change.
- No Redis server was installed or configured (RL8).
- Forms stay off, the CMS switch stays off and the CSP stays report-only.
- Every existing rate limit is unchanged (RL10), and so is every endpoint that has none.
- Details of the design: architecture §4.13c.

## 1. Files

| File | Change |
|---|---|
| `backend/apps/core/ratelimit.py` (new) | Shared limiter. One atomic Lua script per decision: an exact sliding log, the same rule as before (RL2-B). It falls back to the previous per-process limiter on any Redis error, for 30 s (RL3, RL14). |
| `backend/apps/core/ratelimit_config.py` (new) | Settings check used at production start-up. Plain Python; it never contacts Redis (RL15). |
| `backend/apps/core/tests/test_ratelimit.py` (new) | 54 tests |
| `backend/apps/adminconsole/throttles.py`, `apps/enquiries/views.py`, `apps/cms/public_views.py` | Each limiter now builds on the shared base. Keys, rates and which requests count are unchanged. |
| `backend/config/settings/base.py` | `ACADEMY_RATE_LIMIT`: URL and prefix from the environment. Connect 0.25 s, read 0.25 s, pause 30 s, pool 4 (RL4). |
| `backend/config/settings/prod.py` | Refuses to start without valid settings (RL5, RL15). |
| `backend/config/settings/test.py` | URL forced empty, prefix `rma-test`. |
| `backend/apps/core/checks.py` | `check --deploy` warning `core.W002` while rate limits are per process. |
| `backend/conftest.py` | Resets the limiter between tests. Optional `ACADEMY_TEST_RATE_LIMIT_STORE=fakeredis` mode runs any test on the shared path. |
| `backend/requirements/base.txt` | `redis==8.2.1` (RL9) |
| `backend/requirements/dev.txt` | `fakeredis==2.42.0`, `lupa==2.9`, `sortedcontainers==2.4.0` (RL13) |
| `backend/.env.example` | The two variable names, empty, with comments |
| `backend/apps/enquiries/protection.py` | Docstring only |
| `docs/architecture.md` §4.13c and three short notes; `docs/decisions/0003-…md` | Documentation |

- Only these four packages were installed into `backend/.venv` (checked against the package list from before).
- Backups of every edited file: `C:\Users\LENOVO\AppData\Local\Temp\claude\s\610368156599\scratchpad\item4\before\`.
- **One file not named in the plan:** `ratelimit_config.py` was split out of `ratelimit.py`, so the production settings can check the values without loading Django REST framework.

## 2. Laptop test results

| Check | Result |
|---|---|
| New tests (`test_ratelimit.py`) | **54 passed** |
| The Lua script compared with Django REST framework's own rule | 2,400 random requests over 6 sequences, every decision and wait identical, plus the exact window edge |
| Simultaneous requests (24 threads released together, limit 5) | exactly 5 allowed, 5 recorded |
| Refused requests | record nothing; at most `limit` entries per key; keys expire one window after the last recorded request |
| Admin sign-in on the shared path | 10 × 400, then 429; a fresh connection (another "server process") also gets 429; only a hashed key, prefixed `rma-test:rl:adm-ip:login:` |
| Forms (still off) on the shared path | 503, 503, 503, 429. The keys hold no address (forged left-hand `X-Forwarded-For` ignored). Per-minute limit recorded 3; hourly recorded 4, exactly as the previous limiter does (checked side by side). |
| Admin GET requests | not counted (no key created) |
| Redis that never answers | fallback after about 0.25 s, one connection attempt (no retries), one warning naming only `TimeoutError` |
| Closed port | fallback in under 0.9 s, one warning |
| 30-second pause | no new attempt and no new warning within 30 s; tried again after 30 s |
| Recovery | back to Redis, one "available again" note |
| Memory full, no permission, wrong password, other Redis errors | all fall back; programming errors are not hidden |
| Sign-in and forms during an outage | still limited per process (10 then 429; 503 × 3 then 429) |
| Logs | never contain the address, port, password or key |
| Start-up settings check | 6 valid forms accepted. 11 invalid ones refused (empty URL, bad prefix, wrong scheme, remote host without TLS, no password, unreadable), and no error message shows the address or password. |
| `check --deploy` (development settings) | `core.W002` reported, as intended |
| Existing rate-limit tests re-run **on the shared path** (imitation Redis) | **371 passed, 1 skipped, 1 expected failure.** The skip is a check that only applies without Redis. The failure is `test_cache_keys_hold_hashes_never_addresses_or_tokens`, which reads keys directly from the per-process cache; on this path they are in Redis and are checked by the new tests instead. 0 fallback warnings and 17 limits enforced by the shared store, so the shared path really ran. |
| **Complete backend suite** (default path) | first run 1,932 passed, 1 failed (see §3); **after the approved test correction: 1,933 passed, 0 failed** |
| Ruff check and format | clean (244 files) |
| Development database (read-only count) | 43 tables, 489 rows, 27 pages, 0 published: unchanged |
| Servers and ports | none started; nothing listening on 6379, 8010, 3010, 8000 or 3000 |
| Frontend | no file changed; CSP still report-only (`REPORT_ONLY = true` in both files) |

## 3. The one failure: corrected with owner approval

**What failed:** `apps/adminconsole/tests/test_sessions.py::test_production_cookies_are_secure`.
- The test loads the production settings with made-up environment values.
- After Item 4, production refuses to start without the rate-limit settings (RL5). The first error was: `Required environment variable ACADEMY_RATE_LIMIT_KEY_PREFIX is not set.`

**Correction (approved 2026-12-25; this test only):**
- `ACADEMY_RATE_LIMIT_KEY_PREFIX=rma-prod`, set like `DB_PASSWORD`.
- The made-up URL `redis://rma-ratelimit:unused-in-this-test@127.0.0.1:6379/0`, placed into the already-loaded base settings with `monkeypatch.setitem` and undone after the test.
- **Why the URL is different:** the test reloads only `prod.py`, while the URL is read by `base.py`, which is already loaded, so setting it as an environment value had no effect.
- On a real server both values come from the server's environment at start-up, so production is unaffected.
- No production setting, rate-limit code or other test changed.

**Result:** the test passes; complete suite **1,933 passed, 0 failed**; Ruff check and format clean (244 files).

## 4. MFA wrong-code race (RL11, RL16): diagnostic only, not fixed

Run against the protected test database. Script: `C:\Users\LENOVO\AppData\Local\Temp\claude\s\610368156599\scratchpad\item4\test_mfa_race_diag.py`.

| Scenario | Wrong codes processed | Design |
|---|---|---|
| One at a time (control) | 5 (4 × "not correct", then "too many codes") | 5 |
| 10 at the same moment, real per-address limit (10/min) | 10, then 429 from the per-address limit | at most 5 |
| 10 at the same moment, per-address limit raised (test only) | 14 | at most 5 |
| 10 six-digit guesses at the same moment, limit raised | 10 answered "not correct", but **django-otp compared only 1** with the device | — |

**Confirmed:** wrong codes sent at the same moment aren't all added to the 5-attempt counter. The session data is saved last-write-wins.

**The real limit on guessing still holds:** the per-address 10/min, plus django-otp's own delay, which is stored in MySQL and so shared. A fix needs separate approval.

## 5. Still to do on Linux staging (RL8)

1. Real Redis 7+ with the §4.13c settings and permissions file. The app user must be unable to run `FLUSHALL`, `KEYS` or `CONFIG`, or to touch keys outside its prefix. Staging must be unable to read production keys. `CLIENT SETINFO` must not be needed.
2. Gunicorn with several workers. From any worker: the 11th sign-in POST in a minute → 429; forms 503, 503, 503, 429, and the 11th in an hour → 429; the 601st image in a minute → 429.
3. Several separate processes released together: exactly the limit allowed in total.
4. Redis stopped, blocked (no answer) and full (`noeviction`): fallback, the 0.25 s timeouts, the 30 s pause and recovery, on the real network stack.
5. Memory per key measured (for example a client at the image limit), and `maxmemory` set from it.
6. Production start-up with the real settings, and refusal without them.
7. The proxy-count checks of architecture §4.13, with Redis in place.
8. Python 3.11+ on the server (needed by `redis==8.2.1`).

## 6. Rollback

1. Restore the backed-up files.
2. Delete `apps/core/ratelimit.py`, `apps/core/ratelimit_config.py` and `apps/core/tests/test_ratelimit.py`.
3. Run `pip uninstall redis fakeredis lupa sortedcontainers`.
4. Remove the two variables from the server's `.env`, and restart.

There is no database part.
