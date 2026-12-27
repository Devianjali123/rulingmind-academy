"""Base class and error format for the Admin API.

Every error response has the shape
    {"status": "error", "code": "<machine code>", "message": "<plain English>"}
plus optional extra keys (e.g. "fields" for validation errors). Messages never
contain submitted values, passwords or codes.
"""

from __future__ import annotations

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.audit.service import record

from .authentication import AdminSessionAuthentication, CsrfFailed
from .permissions import Denied, IsAdminSession, NotSignedIn


class ApiError(exceptions.APIException):
    def __init__(self, http_status: int, code: str, message: str, **extra):
        super().__init__(detail=message, code=code)
        self.status_code = http_status
        self.error_code = code
        self.extra = extra


class RecordedRefusal(ApiError):
    """An ApiError that is also written to the audit log as "denied".

    Recorded by the error handler, after the transaction of the refused change
    was rolled back, so the audit entry is kept. ``audit`` holds the action,
    the target and a short reason."""

    def __init__(self, http_status: int, code: str, message: str, *, audit: dict, **extra):
        super().__init__(http_status, code, message, **extra)
        self.audit = audit


def error(http_status: int, code: str, message: str, **extra) -> Response:
    return Response(
        {"status": "error", "code": code, "message": message, **extra}, status=http_status
    )


def field_errors(serializer_errors: dict) -> ApiError:
    fields = {
        name: [str(message) for message in (messages if isinstance(messages, list) else [messages])]
        for name, messages in serializer_errors.items()
    }
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the highlighted fields.",
        fields=fields,
    )


class AdminAPIView(APIView):
    authentication_classes = [AdminSessionAuthentication]
    permission_classes = [IsAdminSession]
    throttle_classes: list = []
    required_perm: str | None = None
    allow_during_password_change = False

    def handle_exception(self, exc):
        if isinstance(exc, RecordedRefusal):
            record(
                exc.audit["action"],
                request=self.request,
                outcome=AuditEvent.Outcome.DENIED,
                reason=exc.audit.get("reason", ""),
                target=exc.audit.get("target"),
            )
        if isinstance(exc, ApiError):
            return error(exc.status_code, exc.error_code, str(exc.detail), **exc.extra)
        if isinstance(exc, CsrfFailed):
            return error(
                status.HTTP_403_FORBIDDEN,
                "csrf_failed",
                "Your session security check failed. Reload the page and try again.",
            )
        if isinstance(exc, NotSignedIn | exceptions.NotAuthenticated):
            ended = getattr(self.request._request, "admin_session_ended", None)
            return error(
                status.HTTP_401_UNAUTHORIZED,
                "not_authenticated",
                "Please sign in." if not ended else "Your session ended. Please sign in again.",
                **({"reason": ended} if ended else {}),
            )
        if isinstance(exc, Denied | exceptions.PermissionDenied):
            code = getattr(exc, "error_code", "forbidden")
            user = getattr(self.request, "user", None)
            if user is not None and user.is_authenticated and code == "forbidden":
                record(
                    actions.ACCESS_DENIED,
                    request=self.request,
                    outcome=AuditEvent.Outcome.DENIED,
                    reason=self.__class__.__name__[:64],
                )
            return error(status.HTTP_403_FORBIDDEN, code, str(exc.detail))
        if isinstance(exc, exceptions.Throttled):
            return error(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "rate_limited",
                "Too many attempts. Please wait a minute and try again.",
            )
        if isinstance(exc, exceptions.ParseError | exceptions.UnsupportedMediaType):
            return error(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
        if isinstance(exc, exceptions.MethodNotAllowed):
            return error(status.HTTP_405_METHOD_NOT_ALLOWED, "method_not_allowed", "Not allowed.")
        if isinstance(exc, exceptions.NotFound):
            return error(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        return super().handle_exception(exc)

    def body(self) -> dict:
        data = self.request.data
        if not isinstance(data, dict):
            raise ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
        return data
