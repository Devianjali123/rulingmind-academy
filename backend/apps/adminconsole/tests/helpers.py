"""Test helpers for the Admin API.

Synthetic accounts only, created inside the guarded temporary test database
(test_rulingmind_academy_*; see the project conftest.py). Nothing here touches
the development database.
"""

from __future__ import annotations

import copy
import json
import time

from django.conf import settings
from django.contrib.auth.models import Group
from django.test import Client, override_settings
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts import roles
from apps.accounts.models import User

PASSWORD = "Correct-Horse-Battery-42"
SESSION_URL = "/api/admin/auth/session/"
LOGIN_URL = "/api/admin/auth/login/"
VERIFY_URL = "/api/admin/auth/mfa/verify/"
SETUP_URL = "/api/admin/auth/mfa/setup/"
CONFIRM_URL = "/api/admin/auth/mfa/confirm/"
LOGOUT_URL = "/api/admin/auth/logout/"
PASSWORD_URL = "/api/admin/auth/password/"
DASHBOARD_URL = "/api/admin/dashboard/"
AUDIT_URL = "/api/admin/audit/"
USERS_URL = "/api/admin/users/"
PROFILE_URL = "/api/admin/account/profile/"
RECOVERY_URL = "/api/admin/account/recovery-codes/"
MFA_DISABLE_URL = "/api/admin/account/mfa/disable/"


def make_admin(
    role_key: str = "super_admin",
    email: str | None = None,
    *,
    mfa: bool | None = None,
    password: str = PASSWORD,
    **extra,
) -> User:
    """Staff account with one role. ``mfa`` defaults to the role's requirement."""
    role = roles.ROLES_BY_KEY[role_key]
    user = User.objects.create_user(
        email=email or f"{role_key}@example.test",
        password=password,
        is_staff=True,
        role=User.Role.STAFF,
        **extra,
    )
    user.groups.add(Group.objects.get(name=role.name))
    if mfa if mfa is not None else role.mfa_required:
        TOTPDevice.objects.create(user=user, name="Test app", confirmed=True)
    return user


def device_of(user: User) -> TOTPDevice:
    return TOTPDevice.objects.get(user=user, confirmed=True)


def totp_code(device: TOTPDevice, offset_steps: int | None = None) -> str:
    """A valid code. By default the current step, or the next step (still
    accepted with tolerance 1) when the current one was already used."""
    device.refresh_from_db()
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time()
    if offset_steps is None:
        offset_steps = 1 if device.last_t >= totp.t() else 0
    totp.time = time.time() + offset_steps * device.step
    return f"{totp.token():0{device.digits}d}"


def admin_settings(**overrides) -> override_settings:
    value = copy.deepcopy(settings.ADMIN_SECURITY)
    for key, item in overrides.items():
        if isinstance(item, dict):
            value[key] = {**value[key], **item}
        else:
            value[key] = item
    return override_settings(ADMIN_SECURITY=value)


class AdminClient:
    """Browser-like client: CSRF enforced, token taken from API responses."""

    def __init__(self, **defaults):
        self.client = Client(enforce_csrf_checks=True, **defaults)
        self.token = ""
        self.refresh()

    def _track(self, response):
        try:
            body = response.json()
        except ValueError:
            return response
        if isinstance(body, dict) and body.get("csrfToken"):
            self.token = body["csrfToken"]
        return response

    def refresh(self):
        return self._track(self.client.get(SESSION_URL))

    def get(self, url, **extra):
        return self._track(self.client.get(url, **extra))

    def send(self, method: str, url: str, data=None, *, csrf: bool = True, **extra):
        headers = {"HTTP_X_CSRFTOKEN": self.token} if csrf else {}
        headers.update(extra)
        call = getattr(self.client, method)
        return self._track(
            call(url, data=json.dumps(data or {}), content_type="application/json", **headers)
        )

    def post(self, url, data=None, **kwargs):
        return self.send("post", url, data, **kwargs)

    def patch(self, url, data=None, **kwargs):
        return self.send("patch", url, data, **kwargs)

    @property
    def session_key(self) -> str | None:
        cookie = self.client.cookies.get(settings.SESSION_COOKIE_NAME)
        return cookie.value if cookie else None

    def session(self):
        return self.client.session

    def login(self, email: str, password: str = PASSWORD, **extra):
        return self.post(LOGIN_URL, {"email": email, "password": password}, **extra)

    def sign_in(self, user: User, password: str = PASSWORD):
        """Complete sign-in (password + TOTP where needed). Returns final response."""
        response = self.login(user.email, password)
        assert response.status_code == 200, response.content
        state = response.json()["state"]
        if state == "mfa_required":
            response = self.post(VERIFY_URL, {"code": totp_code(device_of(user)), "method": "totp"})
            assert response.status_code == 200, response.content
        assert response.json()["state"] == "authenticated", response.content
        return response


def signed_in(user: User, password: str = PASSWORD) -> AdminClient:
    client = AdminClient()
    client.sign_in(user, password)
    return client
