"""Public form API (no authentication; see protection.py for safeguards).

GET  /api/forms/config/   -> {"enabled": bool, "token": str, "privacyNoticeVersion": str}
GET  /api/forms/options/  -> {"enabled": false} while the forms are off; when on,
                             every choice of the six forms (apps.enquiries.choices)
POST /api/forms/contact/           -> 201 {"status": "received", "reference": "MSG-..."}
POST /api/forms/student-enquiry/   -> 201 {... "reference": "STU-..."}
POST /api/forms/enquiry/           -> 201 {... "reference": "PAR-..."}  (Parent Enquiry)
POST /api/forms/course-enquiry/    -> 201 {... "reference": "CRS-..."}
POST /api/forms/class-enquiry/     -> 201 {... "reference": "CLS-..."}
POST /api/forms/callback-request/  -> 201 {... "reference": "CBK-..."}

Other responses (never containing submitted values):
400 {"status": "invalid", "errors": {field: [message]}}
400 {"status": "rejected"}      spam checks failed (honeypot / timing token)
403 {"status": "forbidden"}     untrusted origin or missing form header
409 {"status": "duplicate", "reference": "MSG-..."}
                                this form token was already used; nothing new was
                                saved; "reference" is the copy saved first
413 {"status": "too_large"}
415 {"status": "unsupported"}   body is not JSON
429 {"status": "rate_limited"}
503 {"status": "disabled"}      live collection switched off (the default)
500 {"status": "error"}         the submission was NOT saved

Nothing from the request body is logged.
"""

from __future__ import annotations

import logging

from django.db import DatabaseError
from django.utils import timezone
from rest_framework import exceptions, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.ratelimit import SharedRateThrottle

from . import choices, protection, storage
from .serializers import FORM_SERIALIZERS, EnquirySerializer

logger = logging.getLogger(__name__)

NO_STORE = {"Cache-Control": "no-store"}


def _reply(code: int, body: dict) -> Response:
    return Response(body, status=code, headers=NO_STORE)


class _FormThrottle(SharedRateThrottle):
    """Per-client limit on form POSTs, ONE budget shared by every public form
    (the key does not name the form), so more forms never mean more attempts.

    The client is identified by apps.core.net (trusted proxies only; never
    the raw X-Forwarded-For header) and the cache key holds only a keyed hash
    of it, never an address. Every POST counts, including refused ones and
    while the forms are switched off. Rates come from
    settings.ACADEMY_FORMS["RATES"] at request time. Counted in the shared
    Redis store when configured (required in production), otherwise per
    process (apps.core.ratelimit; docs/architecture.md section 4.13c)."""

    scope = "forms"

    def __init__(self):  # rate is resolved lazily in allow_request
        pass

    def get_rate(self):
        return protection.form_settings()["RATES"][self.scope]

    def get_cache_key(self, request, view):
        return f"forms-rate:{self.scope}:{protection.client_rate_key(request)}"

    def allow_request(self, request, view):
        if request.method != "POST":
            return True
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class FormBurstThrottle(_FormThrottle):
    scope = "burst"


class FormSustainedThrottle(_FormThrottle):
    scope = "sustained"


class FormConfigView(APIView):
    """Tells the page whether live submissions are on and issues a timing token."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        config = protection.form_settings()
        return _reply(
            status.HTTP_200_OK,
            {
                "enabled": bool(config["ENABLED"]),
                "token": protection.issue_token(),
                "privacyNoticeVersion": config["PRIVACY_NOTICE_VERSION"],
            },
        )


class FormOptionsView(APIView):
    """The choices of the six forms. Nothing is shown while the forms are off,
    so academic records are not exposed before the forms are approved."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        if not protection.form_settings()["ENABLED"]:
            return _reply(status.HTTP_200_OK, {"enabled": False})
        return _reply(status.HTTP_200_OK, {"enabled": True, **choices.public_options()})


class _SubmissionView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [FormBurstThrottle, FormSustainedThrottle]
    serializer_class: type = EnquirySerializer
    kind = "submission"

    def initial(self, request, *args, **kwargs):
        # Cheap checks first, before throttling counts or parsing the body.
        if not protection.origin_is_trusted(request) or not protection.has_form_header(request):
            raise exceptions.PermissionDenied()
        if protection.body_too_large(request):
            raise _TooLarge()
        super().initial(request, *args, **kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, exceptions.Throttled):
            return _reply(status.HTTP_429_TOO_MANY_REQUESTS, {"status": "rate_limited"})
        if isinstance(exc, exceptions.PermissionDenied | exceptions.NotAuthenticated):
            return _reply(status.HTTP_403_FORBIDDEN, {"status": "forbidden"})
        if isinstance(exc, _TooLarge):
            return _reply(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, {"status": "too_large"})
        if isinstance(exc, exceptions.UnsupportedMediaType):
            return _reply(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, {"status": "unsupported"})
        if isinstance(exc, exceptions.ParseError):
            return _reply(status.HTTP_400_BAD_REQUEST, {"status": "invalid", "errors": {}})
        if isinstance(exc, exceptions.MethodNotAllowed):
            return _reply(status.HTTP_405_METHOD_NOT_ALLOWED, {"status": "method_not_allowed"})
        return super().handle_exception(exc)

    def post(self, request: Request) -> Response:
        config = protection.form_settings()
        if not config["ENABLED"]:
            return _reply(status.HTTP_503_SERVICE_UNAVAILABLE, {"status": "disabled"})

        data = request.data
        if not isinstance(data, dict):
            return _reply(status.HTTP_400_BAD_REQUEST, {"status": "invalid", "errors": {}})

        # Spam checks: honeypot must be empty; timing token must be valid.
        if data.get("website") or not protection.token_is_valid(data.get("form_token")):
            logger.info("Form %s rejected by spam checks.", self.kind)
            return _reply(status.HTTP_400_BAD_REQUEST, {"status": "rejected"})

        serializer = self.serializer_class(data=data)
        if not serializer.is_valid():
            return _reply(
                status.HTTP_400_BAD_REQUEST, {"status": "invalid", "errors": serializer.errors}
            )

        instance = serializer.to_model(
            acknowledged_at=timezone.now(), notice_version=config["PRIVACY_NOTICE_VERSION"]
        )
        # One row per form token: the database's UNIQUE index decides (storage.py).
        try:
            storage.save_submission(instance, data["form_token"])
        except storage.DuplicateSubmission as duplicate:
            logger.info("Form %s duplicate refused.", self.kind)
            return _reply(
                status.HTTP_409_CONFLICT,
                {"status": "duplicate", "reference": duplicate.reference},
            )
        except DatabaseError as error:
            # Nothing was saved. Log the kind of failure only: never the
            # submitted content and never the database's message (it can quote
            # stored values).
            logger.error("Form %s could not be saved (%s).", self.kind, type(error).__name__)
            return _reply(status.HTTP_500_INTERNAL_SERVER_ERROR, {"status": "error"})

        logger.info("Form %s received.", self.kind)
        return _reply(
            status.HTTP_201_CREATED, {"status": "received", "reference": instance.reference}
        )


class _TooLarge(exceptions.APIException):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE


def _view(name: str) -> type[_SubmissionView]:
    serializer = FORM_SERIALIZERS[name]
    return type(
        f"{serializer.__name__.removesuffix('Serializer')}View",
        (_SubmissionView,),
        {"serializer_class": serializer, "kind": str(serializer.form)},
    )


#: One view per form, all with the same protections (see _SubmissionView).
FORM_VIEWS = {name: _view(name) for name in FORM_SERIALIZERS}
EnquiryView = FORM_VIEWS["enquiry"]
ContactView = FORM_VIEWS["contact"]
