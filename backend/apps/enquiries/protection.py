"""Abuse protection for the public form endpoints.

* Cross-site request protection without cookies: the browser ``Origin`` must
  be one of ``DJANGO_CSRF_TRUSTED_ORIGINS``, the body must be JSON and the
  custom ``X-Academy-Form`` header must be present. A page on another site
  cannot send that header or a JSON body without a CORS pre-flight, and this
  API never grants CORS.
* Timing token: ``GET /api/forms/config/`` issues a signed timestamp. A
  submission must return it at least ``MIN_FILL_SECONDS`` and at most
  ``MAX_TOKEN_AGE`` later (stops instant bot posts and replayed old forms).
* One use per token: the database stores the plain SHA-256 of each saved
  token under a UNIQUE index, so a double click, a resent request or a replay
  is answered 409 "duplicate" with the first copy's reference and never
  stores a second row (apps.enquiries.storage). This does not depend on the
  cache, the number of server processes or restarts.
* Honeypot: a visually hidden ``website`` field that people never fill in.
* Size cap and per-client rate limits (see throttles in views.py). The client
  is identified by apps.core.net and only a keyed hash reaches the cache.

Rate limits are counted in the shared Redis store when it is configured
(required in production), otherwise per process (apps.core.ratelimit;
docs/architecture.md section 4.13c).
"""

from __future__ import annotations

import secrets
import time

from django.conf import settings
from django.core import signing

from apps.core import net

TOKEN_SALT = "apps.enquiries.form-token"  # noqa: S105 - signing namespace, not a secret
RATE_SALT = "apps.enquiries.form-rate"
FORM_HEADER = "HTTP_X_ACADEMY_FORM"
MAX_BODY_BYTES = 8 * 1024


def form_settings() -> dict:
    return settings.ACADEMY_FORMS


def issue_token() -> str:
    """Signed issue time plus a random part, so every page load gets its own
    token (two visitors in the same second must not share one: tokens are
    single-use)."""
    payload = {"t": int(time.time()), "n": secrets.token_urlsafe(12)}
    return signing.dumps(payload, salt=TOKEN_SALT, compress=False)


def token_is_valid(token: object) -> bool:
    if not isinstance(token, str) or not token or len(token) > 200:
        return False
    config = form_settings()
    try:
        payload = signing.loads(token, salt=TOKEN_SALT, max_age=config["MAX_TOKEN_AGE"])
    except signing.BadSignature:  # includes SignatureExpired
        return False
    issued = payload.get("t") if isinstance(payload, dict) else None
    if not isinstance(issued, int):
        return False
    return time.time() - issued >= config["MIN_FILL_SECONDS"]


def client_rate_key(request) -> str:
    """Keyed hash identifying the client for the shared form rate limit."""
    return net.rate_key(request, salt=RATE_SALT)


def origin_is_trusted(request) -> bool:
    origin = request.META.get("HTTP_ORIGIN", "")
    return bool(origin) and origin in settings.CSRF_TRUSTED_ORIGINS


def has_form_header(request) -> bool:
    return request.META.get(FORM_HEADER) == "1"


def body_too_large(request) -> bool:
    try:
        length = int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        return True
    return length > MAX_BODY_BYTES
