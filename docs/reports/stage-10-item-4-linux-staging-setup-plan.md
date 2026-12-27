# Stage 10 Item 4 — Linux staging readiness and set-up plan (Redis shared rate limiting)

Prepared 2026-12-26. Read-only planning: no server contacted, nothing installed, no project file, configuration or database changed.
Baseline: laptop implementation accepted; R3 accepted; full backend suite 1,959 passed / 0 failed; staging not started. R1–R7 stay documented (§15).

## 1. Staging server

| Item | Recommendation | Why |
|---|---|---|
| Purpose | a **separate** server used only for staging; never shares a database, Redis or `.env` with production | staging must be safe to break |
| OS | Ubuntu 24.04 LTS (or Debian 12) | long support; packaged Redis 7, MySQL 8.0, Nginx |
| CPU / RAM / disk | **2 vCPU, 4 GB RAM, 40 GB SSD** (minimum 2 GB RAM if the frontend is built elsewhere) | MySQL + Redis + Gunicorn + Next.js; a Next.js build alone can need ~2 GB |
| Python | **3.11.x** to match the laptop (3.11.9); 3.12 only if you choose it and the full suite passes on it | `redis==8.2.1` needs 3.11+ |
| MySQL | 8.0.x (laptop: 8.0.44) | same behaviour as tested |
| Node.js | 22 LTS (`next` 16.5.3 needs ≥ 20.9) | frontend |
| Network | firewall allows only 80/443 publicly and SSH from your address; MySQL, Redis (6379 or socket) and Gunicorn (8000) bound to the machine only | §8: Django must be reachable only through Nginx |
| Access | staging address not public-facing (password or IP allow-list in Nginx), `noindex` | never a second public site |
| Snapshot | provider snapshot before set-up and before each test round | fastest rollback (§13) |

## 2. Redis 7+ installation

- Install the distribution package (Ubuntu 24.04 / Debian 12: Redis **7.0.x**, BSD licence). Redis 7.4+/8.x from redis.io use different licences — owner decision only if a newer version is wanted.
- Runs as its own `redis` system user, systemd service, starts on boot.
- `/etc/redis/redis.conf` (from architecture §4.13c):

```
bind 127.0.0.1 -::1            # or: port 0 + unixsocket /run/redis/redis-server.sock + unixsocketperm 770
protected-mode yes
save ""
appendonly no
maxmemory 64mb                 # temporary floor until §6 measurement
maxmemory-policy noeviction
aclfile /etc/redis/users.acl
```

- If the Unix socket is chosen, add the Gunicorn service user to the `redis` group (socket permission 770).
- Check: `redis-server --version` ≥ 7.0; `ss -ltnp` shows Redis only on 127.0.0.1/::1 (or no TCP port at all).

## 3. Redis users (ACL)

`/etc/redis/users.acl` (mode 640, owner `redis`). `#<sha256>` = SHA-256 of a password generated **on the server** (`openssl rand -hex 32`); the passwords are typed only into the server's files, never into chat or the project.

```
user default off
user rma-staging-rl on #<sha256-app> resetchannels ~rma-staging:rl:* -@all +evalsha +script|load +time +pexpire +zremrangebyscore +zcard +zrange +zadd
user rma-ops on #<sha256-ops> resetchannels %R~rma-staging:rl:* -@all +ping +info +dbsize +scan +type +ttl +pttl +zcard +zrange +memory|usage +config|get +acl|whoami +acl|log +slowlog|get
```

- **App user** (`rma-staging-rl`): exactly the approved command list; keys only under `rma-staging:rl:`. Production later uses `rma-ratelimit` and `~rma-prod:rl:*` with a different password.
- **Operator user** (`rma-ops`, new, needs approval): read-only keys (`%R~`, Redis 7), read-only commands for checks and memory measurement; cannot write, delete, `FLUSHALL`, `KEYS`, `CONFIG SET` or touch ACLs. Used only from the server console with `redis-cli --user rma-ops --askpass`.
- Changes to Redis settings during tests (e.g. small `maxmemory` for O3) are made by editing `redis.conf` as root and restarting, not through a Redis user.
- App URL in staging `.env` (owner enters it): `redis://rma-staging-rl:<password>@127.0.0.1:6379/0` or `unix://rma-staging-rl:<password>@/run/redis/redis-server.sock?db=0`, and `ACADEMY_RATE_LIMIT_KEY_PREFIX=rma-staging`. R3 makes the server refuse to start if the user name is missing or `default`.

ACL acceptance checks (operator console):
- `AUTH rma-staging-rl …` then `FLUSHALL`, `KEYS *`, `CONFIG GET maxmemory`, `GET rma-prod:rl:x`, `ZADD other:key 1 a` → all `NOPERM`.
- `AUTH default …` → refused (user off).
- `rma-ops` `ZADD rma-staging:rl:x 1 a` → `NOPERM`.

## 4. Gunicorn

- Install from `requirements/prod.txt` (`gunicorn>=23,<24`) into the server's virtual environment.
- Settings (a `gunicorn.conf.py` outside the project or in the systemd unit — the project has none yet; adding one to the project needs approval):

```
bind = "127.0.0.1:8000"
worker_class = "sync"
threads = 1          # Gunicorn turns "sync" with threads > 1 into gthread; R1: never above 4
workers = 3          # see §5
timeout = 30
graceful_timeout = 30
accesslog = None     # owner decision §14: access logs record addresses
```

- `DJANGO_SETTINGS_MODULE` defaults to `config.settings.prod` in `config/wsgi.py`; Django reads `backend/.env` itself, so the unit needs no secrets.
- systemd unit runs as a non-root user, `Restart=on-failure`; warnings from `apps.core.ratelimit` go to the console → journal (`journalctl -u <unit>`).
- No `gevent` / `eventlet` workers (R1: the 4-connection pool would be exhausted).

## 5. Choosing the number of workers

1. Start: `workers = min(2 × vCPU + 1, RAM for Django ÷ memory per worker)`.
2. Measure memory per worker after warm-up (`ps -o rss` per worker; Django + DRF is typically 80–150 MB).
3. Keep MySQL connections in mind: with `CONN_MAX_AGE=60` each worker holds up to one connection.
4. Keep **R2** in mind: during a Redis outage each worker counts alone, so the effective limit is W × limit (W = 3 → admin sign-in up to 30/min per address, forms 9/min).
5. Recommendation for staging: **W = 3** (2 vCPU). At least 2 is required to test sharing between processes.

## 6. Redis memory measurement and maxmemory

1. Empty Redis: `INFO memory` → `used_memory` (base).
2. Create keys with the P-tests and measure with `rma-ops`: `MEMORY USAGE <key>` for keys holding 1, 10 and 600 entries (600 = a client at the public-image limit).
3. Run the P1–P5 loads; record `used_memory_peak`.
4. Size: `maxmemory = base + (expected active clients × bytes per client) × 4`, minimum **64 MB**. Expected active clients: the owner's estimate of distinct visitors per minute at peak.
5. Keep `noeviction`. Re-measure after any limit change.
6. Record all figures with date and Redis version in the staging report.

## 7. Nginx routing

Every `/api/` request goes from Nginx **straight to Gunicorn**; everything else to Next.js. The Next.js `/api/*` rewrite (`next.config.ts`) is then never used on the server (it stays for development; no change).

```
location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
location / {
    proxy_pass http://127.0.0.1:3000;
    proxy_set_header Host $host;
}
```

- Nginx must **set** `X-Forwarded-Proto` (Django trusts it for HTTPS: `SECURE_PROXY_SSL_HEADER`).
- Check: Gunicorn sees no `/api/` request arriving from the Next.js process (Next.js server calls to Django are only `/api/public/site/`, `/api/public/pages/`, `/api/public/live/`, all unlimited, made directly to `127.0.0.1:8000` via `BACKEND_INTERNAL_URL`).
- Observation outside Item 4 (no action proposed): those direct Next.js → Django calls carry no `X-Forwarded-Proto`, so with `SECURE_SSL_REDIRECT=True` Django would answer them with a redirect, and their `Host` is `127.0.0.1:8000`. It does not matter now (CMS switch off) but must be reviewed before the CMS switch is ever turned on.

## 8. Real client address and trusted proxies

- Path with no CDN: visitor → Nginx → Gunicorn: **one** proxy that appends → `DJANGO_NUM_PROXIES=1`. With a CDN in front that appends, 2, and Nginx must accept connections only from the CDN.
- Set the value only after X1–X4 (§10) pass; never guess. Until then it stays 0 (`core.W001` reminds).
- Django reachable only through Nginx: Gunicorn bound to 127.0.0.1, firewall closed (X2).
- Addresses reach Redis only as keyed hashes (X6).

## 9. Post-start-up proof that Redis is used (R4)

After every start (or deploy):
1. `manage.py check --deploy` (prod settings): no `core.W002`.
2. Journal: no `Shared rate-limit store unavailable` warning since start.
3. One wrong admin sign-in POST (expected 400).
4. `rma-ops`: `SCAN 0 MATCH rma-staging:rl:adm-ip:login:* ` → one key; `ZCARD` = 1; `PTTL` ≤ 60000.
5. `INFO commandstats` → `cmdstat_evalsha` calls increased; `ACL LOG` → no failed sign-ins.

All five → Redis is in use. Any failing → stop and report.

## 10. The 27 staging checks

**Sharing between processes (P1–P8)** — from any worker:

| # | Check | Expected |
|---|---|---|
| P1 | 11 admin sign-in POSTs in one minute | 10 normal answers, 11th **429** |
| P2 | form POSTs (forms off) | 503, 503, 503, **429**; 11th in an hour **429** |
| P3 | 601 public-image requests in a minute | 601st **429** |
| P4 | 4 separate client processes × 10 sign-in POSTs released together | exactly **10** allowed in total |
| P5 | MFA verify, admin account actions (10/min per admin), uploads (120/h per admin) | limit + 1 → 429 |
| P6 | admin GET/HEAD/OPTIONS | no key created |
| P7 | restart Gunicorn mid-window | count survives |
| P8 | keys read with `rma-ops` | only `rma-staging:rl:` + hash / admin id; expiry ≤ window; no address, email or token |

**Outage and recovery (O1–O7):**

| # | Check | Expected |
|---|---|---|
| O1 | `systemctl stop redis-server` | answers continue; ≤ 0.25 s extra once per worker per 30 s; one warning per worker per pause; per-worker limits apply |
| O2 | Redis frozen (`kill -STOP`) | one ~0.25 s timeout, no retries, fallback |
| O3 | Redis full (tiny `maxmemory`, `noeviction`) | OOM → fallback + warning; no visitor wrongly refused |
| O4 | wrong app password / missing command (staging `.env` / ACL edited by owner) | fallback; warning names only `AuthenticationError` / `NoPermissionError` |
| O5 | Redis started again | back on Redis within 30 s; one "available again" note |
| O6 | Redis restarted (empty) | script reloaded automatically, no fallback; counts start at zero |
| O7 | all logs from O1–O6 | no address, port, password, key or client address |

**Start-up (S1–S5):**

| # | Check | Expected |
|---|---|---|
| S1 | valid staging settings | starts; no `core.W002` |
| S2 | URL missing / prefix missing / `redis://` to a remote host / no password | refuses; message shows no address |
| S3 | URL with password but **no user name**, and with user `default` | **refuses to start** (R3, implemented 2026-12-26); message names the problem only |
| S4 | §9 proof after start | all five pass |
| S5 | start with Redis stopped | starts; falls back; recovers when Redis starts |

**Proxy (X1–X6):**

| # | Check | Expected |
|---|---|---|
| X1 | write down the real path (CDN? Nginx → Gunicorn) | recorded with date |
| X2 | direct connection to Gunicorn from outside | fails |
| X3 | spoofing: 4 form POSTs each with a different fake `X-Forwarded-For` | 503, 503, 503, **429** |
| X4 | separation: straight after, one POST from another network | **503** |
| X5 | `check --deploy` with the count set | no `core.W001` |
| X6 | keys after X3/X4 | two different hashed keys, no address text |

**MFA (M1)** — observation only, staging database: repeat the race diagnostic with real workers; record codes processed and codes django-otp compared. No fix (needs separate approval).

Plus the §6 memory measurements.

## 11. Full backend suite on Linux

- Separate test virtual environment with `requirements/dev.txt` (adds pytest, ruff, fakeredis, lupa); not installed into the server's running environment.
- Uses `config.settings.test` (Redis URL forced empty; tests never reach Redis) and the protected test database `test_rulingmind_academy_dev` on the staging MySQL; `conftest.py` aborts on any other name.
- Needs a MySQL user allowed to create and drop **only** `test_rulingmind_academy_%` — created by the owner (I never create accounts or change privileges).
- Command (from `backend/`): `PYTHONDONTWRITEBYTECODE=1 python -m pytest -p no:cacheprovider -q -rfEsxX`
- Expected **1,959 passed, 0 failed**. Optional extra run: `ACADEMY_TEST_RATE_LIMIT_STORE=fakeredis` on the rate-limit files.
- Afterwards: no `test_` database left; staging database counts unchanged.

## 12. Staging database backup

- Before set-up and before each test round: `mysqldump --single-transaction --routines --triggers --events` of the staging database, stored outside the project folder and copied off the server.
- Verify: SHA-256 recorded; file non-empty and ends with `-- Dump completed`; table and row counts noted; a test restore into a scratch database `rulingmind_academy_restorecheck` (owner approval) with matching counts, then dropped.
- No test writes to the staging database except M1 (session rows only) and P-tests (no database rows: limits live in Redis).

## 13. Rollback and recovery

| Situation | Action |
|---|---|
| Redis fails during tests | nothing: automatic fallback (RL14); restart Redis |
| Bad Redis/ACL settings | restore `redis.conf` / `users.acl` from their copies; restart Redis |
| Bad Gunicorn/Nginx settings | restore the previous file; `nginx -t`; reload / restart |
| Remove Item 4 from staging | final-review §5 procedure (restore files, uninstall the 4 packages) — note production settings refuse to start without the two values, so this is a code rollback, not a setting |
| Remove R3 only | restore the 3 files from `rulingmind-academy-file-backups/pre-r3-2026-12-26` |
| Database damaged | restore the §12 backup (owner approval) |
| Server unusable | restore the provider snapshot (§1) |

## 14. Prerequisites and owner decisions

1. Who provides the staging server; provider; snapshot ability.
2. OS (Ubuntu 24.04 recommended) and Python 3.11 vs 3.12.
3. Redis 7.0 distribution package (recommended) or newer.
4. Approve the `rma-ops` operator user and the ACL file (§3).
5. TCP 127.0.0.1 or Unix socket for Redis.
6. Gunicorn: sync, threads 1, workers 3 (or your number), accepting R2.
7. Access logs (Nginx and Gunicorn) — they record client addresses; keep off or approve a format and retention (DPDP).
8. CDN or not (sets the proxy count path).
9. MySQL test user limited to `test_rulingmind_academy_%` (owner creates).
10. Staging `.env` values entered by the owner on the server.
11. Peak distinct-visitor estimate for `maxmemory`.
12. Approval to save this plan as `docs/reports/…` and, separately, to begin staging.

## 15. Risks (unchanged R1–R7)

| # | Risk | Status / staging check |
|---|---|---|
| R1 | threads > 4 or async workers exhaust the 4-connection pool | sync, threads 1 (§4) |
| R2 | per-worker limits during an outage (W × limit) | approved design; §5, O1 |
| R3 | URL without user name | **fixed in code 2026-12-26**; S3 confirms |
| R4 | no positive start-up signal | §9 procedure, S4 |
| R5 | `/api/` by two paths breaks the proxy count | §7, X1 |
| R6 | MFA race more reachable with workers | M1, observation only |
| R7 | counts lost on Redis restart | O6 |
