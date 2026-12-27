"""Sessions: idle and absolute timeouts, logout, cookie flags, and the
security stamp signing users out everywhere."""

from __future__ import annotations

import importlib
import sys
import time

import pytest
from django.conf import settings

from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import (
    DASHBOARD_URL,
    LOGOUT_URL,
    PASSWORD,
    PASSWORD_URL,
    USERS_URL,
    AdminClient,
    make_admin,
    signed_in,
)

pytestmark = pytest.mark.django_db


def _age_session(client: AdminClient, **keys):
    store = client.session()
    for key, value in keys.items():
        store[key] = value
    store.save()


def test_idle_timeout_after_30_minutes():
    user = make_admin("editor")
    client = signed_in(user)
    _age_session(client, adm_seen_at=time.time() - 31 * 60)
    response = client.get(DASHBOARD_URL)
    assert response.status_code == 401
    assert response.json()["reason"] == "idle_timeout"
    assert AuditEvent.objects.filter(action=actions.SESSION_EXPIRED, reason="idle_timeout").exists()
    assert client.get(DASHBOARD_URL).status_code == 401  # session is gone


def test_activity_within_idle_window_keeps_session():
    user = make_admin("editor")
    client = signed_in(user)
    _age_session(client, adm_seen_at=time.time() - 29 * 60)
    assert client.get(DASHBOARD_URL).status_code == 200
    assert time.time() - client.session()["adm_seen_at"] < 5  # activity refreshed


def test_absolute_timeout_after_8_hours_even_when_active():
    user = make_admin("editor")
    client = signed_in(user)
    _age_session(client, adm_auth_at=time.time() - 8 * 3600 - 5, adm_seen_at=time.time())
    response = client.get(DASHBOARD_URL)
    assert response.status_code == 401 and response.json()["reason"] == "absolute_timeout"


def test_logout_ends_session():
    user = make_admin("editor")
    client = signed_in(user)
    response = client.post(LOGOUT_URL)
    assert response.status_code == 200 and response.json()["state"] == "anonymous"
    assert client.get(DASHBOARD_URL).status_code == 401
    assert AuditEvent.objects.filter(action=actions.LOGOUT, actor=user).exists()


def test_plain_django_session_is_not_an_admin_session():
    user = make_admin("super_admin")
    client = AdminClient()
    client.client.force_login(user)  # bypasses the admin sign-in and MFA
    assert client.get(DASHBOARD_URL).status_code == 401


def test_cookie_flags():
    user = make_admin("editor")
    client = signed_in(user)
    cookie = client.client.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    csrf = client.client.cookies[settings.CSRF_COOKIE_NAME]
    assert csrf["httponly"] is True
    assert settings.SESSION_EXPIRE_AT_BROWSER_CLOSE is True
    assert settings.SESSION_COOKIE_AGE == 8 * 3600


def test_production_cookies_are_secure(monkeypatch):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "academy.example.test")
    monkeypatch.setenv("DB_PASSWORD", "unused-in-this-test")
    monkeypatch.setenv("ACADEMY_RATE_LIMIT_KEY_PREFIX", "rma-prod")
    # The URL is read by base.py, which is already loaded (only prod.py is reloaded
    # below), so the made-up value goes into the loaded settings; undone after the test.
    import config.settings.base as base_settings

    monkeypatch.setitem(
        base_settings.ACADEMY_RATE_LIMIT,
        "REDIS_URL",
        "redis://rma-ratelimit:unused-in-this-test@127.0.0.1:6379/0",
    )
    sys.modules.pop("config.settings.prod", None)
    prod = importlib.import_module("config.settings.prod")
    try:
        assert prod.SESSION_COOKIE_SECURE is True
        assert prod.CSRF_COOKIE_SECURE is True
        assert prod.SESSION_COOKIE_HTTPONLY is True
        assert prod.CSRF_COOKIE_HTTPONLY is True
        assert prod.SESSION_COOKIE_SAMESITE == "Lax"
        assert prod.DEBUG is False
    finally:
        sys.modules.pop("config.settings.prod", None)


def test_own_password_change_keeps_this_session_and_ends_others():
    user = make_admin("editor")
    here = signed_in(user)
    elsewhere = signed_in(user)
    new_password = "Another-Strong-Pass-77"
    response = here.post(PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": new_password})
    assert response.status_code == 200, response.content
    assert here.get(DASHBOARD_URL).status_code == 200
    assert elsewhere.get(DASHBOARD_URL).status_code == 401


@pytest.mark.parametrize(
    "action",
    ["reset-password", "reset-mfa", "role", "deactivate"],
)
def test_super_admin_changes_sign_the_target_out_everywhere(action):
    admin = make_admin("super_admin")
    target = make_admin("publisher")
    admin_client = signed_in(admin)
    target_client = signed_in(target)
    assert target_client.get(DASHBOARD_URL).status_code == 200

    url = f"{USERS_URL}{target.pk}/"
    if action == "role":
        response = admin_client.patch(url, {"role": "viewer"})
    elif action == "deactivate":
        response = admin_client.patch(url, {"isActive": False})
    else:
        response = admin_client.post(f"{url}{action}/")
    assert response.status_code == 200, response.content
    assert target_client.get(DASHBOARD_URL).status_code == 401
    assert admin_client.get(DASHBOARD_URL).status_code == 200
