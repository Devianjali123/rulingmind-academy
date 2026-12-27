# 0003 — Admin Console authentication and access control

| | |
|---|---|
| Status | **Accepted** (Phase 1 built; awaiting owner review) |
| Date | 2026-12-18 |
| Related | [architecture.md §5](../architecture.md#5-integrated-admin-panel-admin), [admin-access-recovery.md](../admin-access-recovery.md) |

## Context

RULINGMIND Academy needs one integrated Admin Console at `/admin` that will
eventually manage the whole public website. Phase 0 fixed the requirements:
five roles, an audit log kept for one year without IP addresses,
Super Admin-controlled password resets (email is not configured), a
documented recovery path, and a design that works with one or several
server instances. Phase 1 builds sign-in and the console shell only.

## Decision

- **Sessions, not tokens.** Django's database-backed sessions with HttpOnly,
  SameSite=Lax cookies (Secure in production). The CSRF cookie is also
  HttpOnly; the console receives the token from `/api/admin/auth/session/`.
  CSRF is checked on every state-changing Admin API request, including
  sign-in and the MFA steps (DRF normally skips it for anonymous users).
- **Two-step sign-in.** After a correct password the session holds only a
  five-minute "pending" record; Django's `login()` runs after MFA succeeds,
  which rotates the session key and the CSRF token.
- **TOTP MFA with `django-otp` 1.8.1.** Its TOTP device model gives replay
  protection (a code cannot be used twice) and an exponential delay after
  wrong codes. Five wrong codes end the pending sign-in. QR codes are drawn
  as SVG by **`segno` 1.6.6** (no dependencies; chosen over `qrcode`, which
  adds `colorama` on Windows). django-otp's middleware is not used: the
  session records which factor was used (`totp`, `recovery` or `none`).
- **Recovery codes.** Ten one-time codes (about 59 bits each), stored only as
  HMAC-SHA256 keyed hashes; shown once; regenerating them needs the password.
- **Security stamp.** A per-user random value is part of Django's session
  hash, so rotating it signs the user out of every session. It rotates on
  password change or reset, role change, deactivation and MFA changes.
- **Timeouts.** 30 minutes idle, 8 hours absolute, enforced on the server by
  `AdminSessionMiddleware` for `/api/admin/` only.
- **Lockout and rate limits.** 5 failures per email address within 15
  minutes lock it for 15 minutes; the address is stored only as a keyed hash
  (unknown addresses are never kept). Per-client limit: 10 attempts per
  minute, keyed by an HMAC of the client IP held in the cache for about a
  minute. X-Forwarded-For is read only for the configured number of trusted
  proxies (`DJANGO_NUM_PROXIES`); entries a client adds are ignored.
- **Roles.** Five Django groups created by a reversible data migration, with
  custom permissions `access_admin_console`, `manage_admin_users` and
  `view_all_audit_events`. A user needs `is_staff`, `role=staff`, an active
  account and exactly one role group. `is_superuser` is not used for admin
  access. MFA is mandatory for every role (amended 2026-12-21; before
  that it was optional for Editor and Viewer). A session opened without MFA
  is ended at its next request.
- **User management safeguards.** Only Super Admins manage users. Nobody can
  change their own role, deactivate themselves or reset their own
  password/MFA through user management. The last active Super Admin cannot
  be demoted or deactivated (checked under a row lock).
- **Audit log.** `apps.audit.AuditEvent` is append-only (the model refuses
  updates and deletes; only `prune_audit_events` removes events older than
  365 days). It stores actor, action, outcome, reason code, target and the
  *names* of changed fields. It has no IP column and never stores passwords,
  codes, temporary passwords or field values.
- **Next.js `proxy.ts`** redirects `/admin/*` visitors without a session
  cookie to `/admin/login` and adds `noindex` and `no-store` headers. Real
  checks are in Django.

## Consequences

- Several server instances work without changes: sessions, lockouts and the
  audit log are in MySQL. Rate limits are counted in a dedicated Redis shared by
  every instance (Stage 10 Item 4, architecture section 4.13c).
- TOTP secrets are stored in `otp_totp_totpdevice.key` (the server must know
  them to check codes). Database backups must be protected accordingly.
- Rotating `SECRET_KEY` without listing the old key in
  `SECRET_KEY_FALLBACKS` invalidates recovery codes and signs everyone out.
- No email is configured, so password recovery is by a Super Admin or the
  break-glass command (see admin-access-recovery.md).
- Expired sessions should be cleared with `manage.py clearsessions` and old
  audit events with `manage.py prune_audit_events` (schedule once hosting is
  confirmed).
