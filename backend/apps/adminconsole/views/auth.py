"""Sign-in, MFA, sign-out and password endpoints.

GET  /api/admin/auth/session/        current state + CSRF token (no sign-in needed)
POST /api/admin/auth/login/          {email, password}
POST /api/admin/auth/mfa/verify/     {code, method: "totp" | "recovery"}
POST /api/admin/auth/mfa/setup/      start authenticator set-up (returns QR + key)
POST /api/admin/auth/mfa/confirm/    {code} -> recovery codes (shown once)
POST /api/admin/auth/logout/
POST /api/admin/auth/password/       {currentPassword, newPassword}
"""

from __future__ import annotations

import base64
import time

import segno
from django.contrib.auth import authenticate, logout, password_validation, update_session_auth_hash
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.models import User, normalise_email
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.audit.service import record

from .. import security, session
from ..api import AdminAPIView, ApiError
from ..throttles import AdminIPThrottle, AdminUserThrottle

MAX_EMAIL = 254
MAX_PASSWORD = 1024
INVALID_LOGIN = "Email or password is incorrect."


def _text(data: dict, key: str, limit: int) -> str:
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        return ""
    return value


def _staff_account(email: str) -> User | None:
    """Existing staff account for audit attribution only (never revealed)."""
    if not email:
        return None
    return User.objects.filter(email=email, is_staff=True).first()


def _bad_code(request, pending: dict, user) -> Response:
    left = session.count_pending_failure(request, pending)
    record(actions.MFA_FAILED, request=request, actor=user, outcome=AuditEvent.Outcome.FAILURE)
    if left == 0:
        record(
            actions.MFA_ATTEMPTS_EXCEEDED,
            request=request,
            actor=user,
            outcome=AuditEvent.Outcome.DENIED,
        )
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "mfa_attempts_exceeded",
            "Too many incorrect codes. Please sign in again.",
        )
    raise ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid_code",
        "That code is not correct. Please try again.",
        attemptsLeft=left,
    )


class _PublicAuthView(AdminAPIView):
    """Reachable before sign-in; CSRF is still enforced on POST."""

    permission_classes = [AllowAny]
    throttle_classes = [AdminIPThrottle]
    ip_throttle_scope = "login"


class SessionStateView(_PublicAuthView):
    def get(self, request):
        return Response(session.state_payload(request))


class LoginView(_PublicAuthView):
    def post(self, request):
        data = self.body()
        email = normalise_email(_text(data, "email", MAX_EMAIL))
        password = _text(data, "password", MAX_PASSWORD)
        if not email or not password:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_credentials", INVALID_LOGIN)

        if security.lockout_active(email):
            record(
                actions.LOGIN_LOCKED,
                request=request,
                actor=_staff_account(email),
                outcome=AuditEvent.Outcome.DENIED,
            )
            raise ApiError(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "locked",
                "Too many failed sign-in attempts. Please try again in 15 minutes.",
            )

        user = authenticate(request._request, username=email, password=password)
        role = session.console_role(user) if user is not None else None
        if user is None or role is None:
            locked = security.register_failure(email)
            record(
                actions.LOGIN_FAILED,
                request=request,
                actor=_staff_account(email),
                outcome=AuditEvent.Outcome.FAILURE,
                reason="not_admin" if user is not None else "bad_credentials",
            )
            if locked:
                record(
                    actions.LOGIN_LOCKED,
                    request=request,
                    actor=_staff_account(email),
                    outcome=AuditEvent.Outcome.DENIED,
                    reason="threshold_reached",
                )
            raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_credentials", INVALID_LOGIN)

        security.clear_failures(email)
        if request.user is not None and request.user.is_authenticated:
            logout(request._request)  # never mix a new sign-in with an existing session
        if session.mfa_needed(user, role):
            stage = session.STAGE_VERIFY if session.confirmed_device(user) else session.STAGE_SETUP
            session.start_pending(request, user, stage)
        else:
            session.complete_login(request, user, "none")
        return Response(session.state_payload(request))


class MfaVerifyView(_PublicAuthView):
    ip_throttle_scope = "mfa"

    def post(self, request):
        user, pending = session.pending_user(request)
        if user is None or pending.get("stage") != session.STAGE_VERIFY:
            raise ApiError(status.HTTP_401_UNAUTHORIZED, "login_expired", "Please sign in again.")
        data = self.body()
        code = _text(data, "code", 64).strip()
        method = data.get("method", "totp")

        if method == "recovery":
            if not security.use_recovery_code(user, code):
                return _bad_code(request, pending, user)
            record(
                actions.RECOVERY_CODE_USED,
                request=request,
                actor=user,
                reason=f"remaining_{security.recovery_codes_remaining(user)}",
            )
            session.complete_login(request, user, "recovery")
            return Response(session.state_payload(request))

        if method != "totp" or not (code.isdigit() and len(code) == 6):
            return _bad_code(request, pending, user)
        with transaction.atomic():
            device = (
                TOTPDevice.objects.select_for_update().filter(user=user, confirmed=True).first()
            )
            verified = device is not None and device.verify_token(code)  # rejects reused codes
        if not verified:
            return _bad_code(request, pending, user)
        record(actions.MFA_VERIFIED, request=request, actor=user)
        session.complete_login(request, user, "totp")
        return Response(session.state_payload(request))


def _mfa_subject(request):
    """The user setting up MFA: a pending sign-in (stage "setup") or a fully
    signed-in user without MFA. Returns (user, pending or None)."""
    user, pending = session.pending_user(request)
    if user is not None:
        if pending.get("stage") != session.STAGE_SETUP:
            raise ApiError(
                status.HTTP_409_CONFLICT, "mfa_already_enabled", "MFA is already set up."
            )
        return user, pending
    account = getattr(request, "user", None)
    if (
        account is not None
        and account.is_authenticated
        and session.is_admin_session(request)
        and session.console_role(account) is not None
    ):
        if account.must_change_password:
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "password_change_required",
                "Choose a new password first.",
            )
        return account, None
    raise ApiError(status.HTTP_401_UNAUTHORIZED, "login_expired", "Please sign in again.")


class MfaSetupView(_PublicAuthView):
    ip_throttle_scope = "mfa"

    def post(self, request):
        user, _pending = _mfa_subject(request)
        if session.confirmed_device(user) is not None:
            raise ApiError(
                status.HTTP_409_CONFLICT, "mfa_already_enabled", "MFA is already set up."
            )
        TOTPDevice.objects.filter(user=user, confirmed=False).delete()
        device = TOTPDevice.objects.create(user=user, name="Authenticator app", confirmed=False)
        uri = device.config_url
        qr = segno.make(uri, error="m")
        return Response(
            {
                "secret": base64.b32encode(device.bin_key).decode("ascii"),
                "otpauthUri": uri,
                "qrSvgDataUri": qr.svg_data_uri(scale=5, border=2, dark="#10264D"),
                "issuer": "RULINGMIND Academy",
                "account": user.email,
            }
        )


class MfaConfirmView(_PublicAuthView):
    ip_throttle_scope = "mfa"

    def post(self, request):
        user, pending = _mfa_subject(request)
        code = _text(self.body(), "code", 64).strip()
        with transaction.atomic():
            device = (
                TOTPDevice.objects.select_for_update().filter(user=user, confirmed=False).last()
            )
            if device is None:
                raise ApiError(
                    status.HTTP_409_CONFLICT, "mfa_setup_missing", "Start the set-up again."
                )
            verified = code.isdigit() and len(code) == 6 and device.verify_token(code)
            if verified:
                device.confirmed = True
                device.save(update_fields=["confirmed"])
                TOTPDevice.objects.filter(user=user, confirmed=False).delete()
        if not verified:
            if pending is not None:
                return _bad_code(request, pending, user)
            raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_code", "That code is not correct.")

        codes = security.generate_recovery_codes(user)
        record(actions.MFA_ENROLLED, request=request, actor=user, target=user)
        if pending is not None:
            session.complete_login(request, user, "totp")
        else:
            # Signed in already: end the user's OTHER sessions, keep this one.
            user.rotate_security_stamp()
            user.save(update_fields=["security_stamp"])
            update_session_auth_hash(request._request, user)
            request.session[session.MFA] = "totp"
        return Response({**session.state_payload(request), "recoveryCodes": codes})


class LogoutView(_PublicAuthView):
    throttle_classes: list = []

    def post(self, request):
        user = request.user if request.user is not None and request.user.is_authenticated else None
        if user is not None:
            record(actions.LOGOUT, request=request, actor=user)
        logout(request._request)
        return Response(session.state_payload(request))


class PasswordChangeView(AdminAPIView):
    allow_during_password_change = True
    throttle_classes = [AdminUserThrottle]

    def post(self, request):
        data = self.body()
        current = _text(data, "currentPassword", MAX_PASSWORD)
        new = _text(data, "newPassword", MAX_PASSWORD)
        user = request.user
        if not user.check_password(current):
            record(
                actions.PASSWORD_CHANGED,
                request=request,
                outcome=AuditEvent.Outcome.FAILURE,
                reason="wrong_current_password",
            )
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={"currentPassword": ["Your current password is not correct."]},
            )
        if not new or new == current:
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={"newPassword": ["Choose a new password that is different."]},
            )
        try:
            password_validation.validate_password(new, user)
        except ValidationError as exc:
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={"newPassword": list(exc.messages)},
            ) from exc

        user.set_password(new)
        user.must_change_password = False
        user.password_changed_at = timezone.now()
        user.rotate_security_stamp()
        user.save(
            update_fields=[
                "password",
                "must_change_password",
                "password_changed_at",
                "security_stamp",
            ]
        )
        update_session_auth_hash(request._request, user)  # keeps THIS session, ends the others
        request.session[session.SEEN_AT] = time.time()
        record(actions.PASSWORD_CHANGED, request=request, target=user)
        return Response(session.state_payload(request))
