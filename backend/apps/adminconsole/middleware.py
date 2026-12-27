"""Admin session timeouts and response headers.

Runs after AuthenticationMiddleware, for ``/api/admin/`` only:

* ends the session after IDLE_TIMEOUT_SECONDS without activity or
  ABSOLUTE_TIMEOUT_SECONDS after sign-in (both enforced on the server);
* drops a pending MFA sign-in after PENDING_LOGIN_SECONDS;
* ends a session that was opened without MFA when the role now requires it
  (MFA became mandatory for every role on 2026-12-21);
* refuses requests larger than MAX_REQUEST_BYTES before anything reads them;
* adds ``Cache-Control: no-store``, ``X-Robots-Tag: noindex, nofollow`` and
  an ``X-Request-ID`` that audit events reference.

Public routes and the form API are not touched.
"""

from __future__ import annotations

import time
import uuid

from django.conf import settings
from django.contrib.auth import logout
from django.http import JsonResponse

from apps.audit import actions
from apps.audit.service import record

from . import session
from .security import admin_settings

ADMIN_PREFIX = "/api/admin/"
ACTIVITY_GRANULARITY_SECONDS = 60


class AdminSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(ADMIN_PREFIX):
            return self.get_response(request)
        request.admin_request_id = uuid.uuid4().hex
        self._enforce_timeouts(request)
        response = self._too_large(request) or self.get_response(request)
        response["Cache-Control"] = "no-store, private"
        response["X-Robots-Tag"] = "noindex, nofollow"
        response["X-Request-ID"] = request.admin_request_id
        return response

    @staticmethod
    def _too_large(request):
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length <= settings.ADMIN_SECURITY["MAX_REQUEST_BYTES"]:
            return None
        message = "This is too large to send."
        return JsonResponse(
            {"status": "error", "code": "too_large", "message": message}, status=413
        )

    @staticmethod
    def _enforce_timeouts(request) -> None:
        store = request.session
        config = admin_settings()
        now = time.time()

        pending = store.get(session.PENDING)
        if isinstance(pending, dict) and (
            now - float(pending.get("at", 0)) > config["PENDING_LOGIN_SECONDS"]
        ):
            store.pop(session.PENDING, None)

        auth_at = store.get(session.AUTH_AT)
        if auth_at is None:
            return
        seen_at = store.get(session.SEEN_AT, auth_at)
        reason = None
        if now - float(auth_at) > config["ABSOLUTE_TIMEOUT_SECONDS"]:
            reason = "absolute_timeout"
        elif now - float(seen_at) > config["IDLE_TIMEOUT_SECONDS"]:
            reason = "idle_timeout"
        if not reason and request.user.is_authenticated:
            role = session.console_role(request.user)
            if (
                role is not None
                and role.mfa_required
                and store.get(session.MFA)
                not in (
                    "totp",
                    "recovery",
                )
            ):
                reason = "mfa_now_required"
        if reason:
            user = request.user if request.user.is_authenticated else None
            logout(request)  # flushes the session; request.user becomes anonymous
            request.admin_session_ended = reason
            record(actions.SESSION_EXPIRED, request=request, actor=user, reason=reason)
            return
        if now - float(seen_at) >= ACTIVITY_GRANULARITY_SECONDS:
            store[session.SEEN_AT] = now
