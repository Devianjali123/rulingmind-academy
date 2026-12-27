"""Admin session state.

Sign-in has two stages. After a correct password the session holds only a
short-lived *pending* record (user id, security stamp, attempt counter); the
user is NOT logged in. Django's ``login()`` runs only after MFA succeeds (or
straight away for an optional-MFA role without an enrolled device), which
also rotates the session key and the CSRF token.

Session keys (all values are non-secret):
    adm_pending   {"uid", "stamp", "at", "stage", "attempts"}
    adm_auth_at   when the full sign-in completed (absolute timeout)
    adm_seen_at   last activity (idle timeout; refreshed at most once a minute)
    adm_mfa       "totp" | "recovery" | "none"
    adm_prev_login  previous sign-in time shown on the dashboard
"""

from __future__ import annotations

import time

from django.contrib.auth import get_user_model
from django.contrib.auth import login as django_login
from django.middleware.csrf import get_token
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts import roles
from apps.audit import actions
from apps.audit.service import record

from .security import admin_settings, recovery_codes_remaining

PENDING = "adm_pending"
AUTH_AT = "adm_auth_at"
SEEN_AT = "adm_seen_at"
MFA = "adm_mfa"
PREV_LOGIN = "adm_prev_login"

STAGE_VERIFY = "verify"
STAGE_SETUP = "setup"

BACKEND = "django.contrib.auth.backends.ModelBackend"


def console_role(user) -> roles.Role | None:
    """The user's role if they may use the Admin Console at all."""
    role = roles.role_of(user)
    if role is None or not user.has_perm(roles.CONSOLE):
        return None
    return role


def confirmed_device(user) -> TOTPDevice | None:
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


def mfa_needed(user, role: roles.Role) -> bool:
    return role.mfa_required or confirmed_device(user) is not None


# ---------------------------------------------------------------------------
# Pending (password accepted, MFA outstanding)
# ---------------------------------------------------------------------------
def start_pending(request, user, stage: str) -> None:
    request.session.cycle_key()
    request.session[PENDING] = {
        "uid": user.pk,
        "stamp": user.security_stamp,
        "at": time.time(),
        "stage": stage,
        "attempts": 0,
    }


def pending_user(request):
    """(user, pending dict) for a valid pending sign-in, else (None, None)."""
    pending = request.session.get(PENDING)
    if not isinstance(pending, dict):
        return None, None
    if time.time() - float(pending.get("at", 0)) > admin_settings()["PENDING_LOGIN_SECONDS"]:
        clear_pending(request)
        return None, None
    user = get_user_model().objects.filter(pk=pending.get("uid")).first()
    if user is None or user.security_stamp != pending.get("stamp") or console_role(user) is None:
        clear_pending(request)
        return None, None
    return user, pending


def count_pending_failure(request, pending: dict) -> int:
    """Increase the attempt counter; return attempts left (0 = sign-in ended)."""
    pending["attempts"] = int(pending.get("attempts", 0)) + 1
    left = admin_settings()["MFA_MAX_ATTEMPTS"] - pending["attempts"]
    if left <= 0:
        clear_pending(request)
        return 0
    request.session[PENDING] = pending
    return left


def clear_pending(request) -> None:
    request.session.pop(PENDING, None)


# ---------------------------------------------------------------------------
# Full sign-in
# ---------------------------------------------------------------------------
def complete_login(request, user, mfa_method: str) -> None:
    previous = user.last_login
    clear_pending(request)
    django_request = getattr(request, "_request", request)
    django_login(django_request, user, backend=BACKEND)  # rotates session key and CSRF token
    if django_request is not request:
        request.user = user  # keep DRF's request in step
    now = time.time()
    request.session[AUTH_AT] = now
    request.session[SEEN_AT] = now
    request.session[MFA] = mfa_method
    request.session[PREV_LOGIN] = previous.isoformat() if previous else None
    record(actions.LOGIN_SUCCEEDED, request=request, actor=user, reason=f"mfa_{mfa_method}")


def is_admin_session(request) -> bool:
    return request.session.get(AUTH_AT) is not None


# ---------------------------------------------------------------------------
# Payloads
# ---------------------------------------------------------------------------
def user_payload(request, user) -> dict:
    role = roles.role_of(user)
    auth_at = request.session.get(AUTH_AT)
    config = admin_settings()
    device = confirmed_device(user)
    return {
        "id": user.pk,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "role": {"key": role.key, "name": role.name} if role else None,
        "mfaEnabled": device is not None,
        "mfaRequired": bool(role and role.mfa_required),
        "recoveryCodesRemaining": recovery_codes_remaining(user) if device else 0,
        "mustChangePassword": user.must_change_password,
        "previousLogin": request.session.get(PREV_LOGIN),
        "passwordChangedAt": user.password_changed_at.isoformat()
        if user.password_changed_at
        else None,
        "permissions": {
            "manageUsers": user.has_perm(roles.MANAGE_USERS),
            "viewAllAudit": user.has_perm(roles.VIEW_ALL_AUDIT),
            # For showing and hiding controls only. Every endpoint checks again.
            "viewCms": user.has_perm(roles.VIEW_CMS),
            "editContent": user.has_perm(roles.EDIT_CONTENT),
            "approveWording": roles.can_approve_wording(user),
            "publishContent": user.has_perm(roles.PUBLISH_CONTENT),
            "managePages": user.has_perm(roles.MANAGE_PAGES),
            "manageNavigation": user.has_perm(roles.MANAGE_NAVIGATION),
            "manageSettings": user.has_perm(roles.MANAGE_SETTINGS),
            "viewAcademics": user.has_perm(roles.VIEW_ACADEMICS),
            "manageAcademics": user.has_perm(roles.MANAGE_ACADEMICS),
            "manageMedia": user.has_perm(roles.MANAGE_MEDIA),
            "binMedia": user.has_perm(roles.BIN_MEDIA),
            "purgeMedia": user.has_perm(roles.PURGE_MEDIA),
            "exportReports": roles.can_export_reports(user),
            "viewEnquiries": user.has_perm(roles.VIEW_ENQUIRIES),
            "changeEnquiries": user.has_perm(roles.CHANGE_ENQUIRIES),
            # Testimonials (Stage 5-4 screens; owner decision T1).
            "viewTestimonials": user.has_perm(roles.VIEW_TESTIMONIALS),
            "editTestimonials": user.has_perm(roles.EDIT_TESTIMONIALS),
            "publishTestimonials": user.has_perm(roles.PUBLISH_TESTIMONIALS),
            "withdrawTestimonialConsent": user.has_perm(roles.WITHDRAW_TESTIMONIAL_CONSENT),
        },
        "session": {
            "expiresAt": (auth_at + config["ABSOLUTE_TIMEOUT_SECONDS"]) if auth_at else None,
            "idleTimeoutSeconds": config["IDLE_TIMEOUT_SECONDS"],
        },
    }


def state_payload(request) -> dict:
    """What the Admin Console needs to decide which screen to show."""
    base = {"csrfToken": get_token(request)}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and is_admin_session(request):
        if console_role(user) is not None:
            return {**base, "state": "authenticated", "user": user_payload(request, user)}
    pending_account, pending = pending_user(request)
    if pending_account is not None:
        state = "mfa_setup_required" if pending["stage"] == STAGE_SETUP else "mfa_required"
        return {**base, "state": state, "pending": {"email": pending_account.email}}
    return {**base, "state": "anonymous"}
