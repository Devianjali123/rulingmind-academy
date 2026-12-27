"""Session authentication for the Admin API.

DRF's own ``SessionAuthentication`` checks CSRF only for signed-in users. The
Admin API checks it on EVERY state-changing request, including sign-in and
the MFA steps, so a third-party page can never drive the login flow.
"""

from __future__ import annotations

from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import SAFE_METHODS


class CsrfFailed(exceptions.PermissionDenied):
    default_code = "csrf_failed"


class AdminSessionAuthentication(SessionAuthentication):
    def authenticate(self, request):
        if request.method not in SAFE_METHODS:
            try:
                self.enforce_csrf(request)
            except exceptions.PermissionDenied as exc:
                raise CsrfFailed("CSRF check failed.") from exc
        user = getattr(request._request, "user", None)
        if user is None or not user.is_authenticated or not user.is_active:
            return None
        return (user, None)
