"""My account.

PATCH /api/admin/account/profile/         {firstName, lastName}
POST  /api/admin/account/recovery-codes/  {password} -> new codes (shown once)
POST  /api/admin/account/mfa/disable/     {password, code}  (optional-MFA roles only)
"""

from __future__ import annotations

from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework import status
from rest_framework.response import Response

from apps.accounts.models import RecoveryCode
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.audit.service import record

from .. import security, session
from ..api import AdminAPIView, ApiError
from ..throttles import AdminUserThrottle

NAME_LIMIT = 150


def _require_password(request, data: dict) -> None:
    password = data.get("password", "")
    if not isinstance(password, str) or not request.user.check_password(password):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "invalid",
            "Please check the highlighted fields.",
            fields={"password": ["Your password is not correct."]},
        )


class ProfileView(AdminAPIView):
    def patch(self, request):
        data = self.body()
        user = request.user
        changed, errors = [], {}
        for key, field in (("firstName", "first_name"), ("lastName", "last_name")):
            if key not in data:
                continue
            value = data[key]
            if not isinstance(value, str) or len(value.strip()) > NAME_LIMIT:
                errors[key] = [f"Use at most {NAME_LIMIT} characters."]
                continue
            if getattr(user, field) != value.strip():
                setattr(user, field, value.strip())
                changed.append(field)
        if errors:
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields=errors,
            )
        if changed:
            user.save(update_fields=changed)
            record(actions.PROFILE_UPDATED, request=request, target=user, changed_fields=changed)
        return Response(session.state_payload(request))


class RecoveryCodesView(AdminAPIView):
    throttle_classes = [AdminUserThrottle]

    def post(self, request):
        _require_password(request, self.body())
        if session.confirmed_device(request.user) is None:
            raise ApiError(status.HTTP_409_CONFLICT, "mfa_not_enabled", "Set up MFA first.")
        codes = security.generate_recovery_codes(request.user)
        record(actions.RECOVERY_CODES_REGENERATED, request=request, target=request.user)
        return Response({**session.state_payload(request), "recoveryCodes": codes})


class MfaDisableView(AdminAPIView):
    throttle_classes = [AdminUserThrottle]

    def post(self, request):
        data = self.body()
        user = request.user
        role = session.console_role(user)
        if role is None or role.mfa_required:
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "mfa_required_for_role", "Your role requires MFA."
            )
        _require_password(request, data)
        code = data.get("code", "")
        with transaction.atomic():
            device = (
                TOTPDevice.objects.select_for_update().filter(user=user, confirmed=True).first()
            )
            ok = (
                device is not None
                and isinstance(code, str)
                and code.isdigit()
                and len(code) == 6
                and device.verify_token(code)
            )
            if ok:
                TOTPDevice.objects.filter(user=user).delete()
                RecoveryCode.objects.filter(user=user).delete()
        if not ok:
            record(
                actions.MFA_DISABLED,
                request=request,
                outcome=AuditEvent.Outcome.FAILURE,
                reason="invalid_code",
            )
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={"code": ["That code is not correct."]},
            )
        user.rotate_security_stamp()
        user.save(update_fields=["security_stamp"])
        update_session_auth_hash(request._request, user)
        request.session[session.MFA] = "none"
        record(actions.MFA_DISABLED, request=request, target=user)
        return Response(session.state_payload(request))
