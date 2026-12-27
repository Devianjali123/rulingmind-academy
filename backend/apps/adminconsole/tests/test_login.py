"""Sign-in: who may sign in, identical failure responses, lockout, rate limits,
and proof that no IP address is stored or logged."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import LoginLockout, User
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import (
    DASHBOARD_URL,
    LOGIN_URL,
    PASSWORD,
    SESSION_URL,
    AdminClient,
    make_admin,
)

pytestmark = pytest.mark.django_db

CLIENT_IP = "203.0.113.77"


def test_session_endpoint_anonymous_and_headers():
    client = AdminClient()
    response = client.get(SESSION_URL)
    assert response.status_code == 200
    assert response.json()["state"] == "anonymous"
    assert response.json()["csrfToken"]
    assert "no-store" in response["Cache-Control"]
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert response["X-Request-ID"]


@pytest.mark.parametrize(
    "role", ["super_admin", "publisher", "editor", "enquiry_manager", "viewer"]
)
def test_every_role_needs_mfa_and_the_session_key_rotates(role):
    """A password alone never opens the console, for any role."""
    user = make_admin(role)
    client = AdminClient()
    before = client.session_key
    response = client.login(user.email)
    assert response.status_code == 200 and response.json()["state"] == "mfa_required"
    assert client.get(DASHBOARD_URL).status_code == 401
    body = client.sign_in(user).json()
    assert body["state"] == "authenticated"
    assert body["user"]["role"]["key"] == role and body["user"]["mfaRequired"] is True
    assert client.session_key and client.session_key != before
    assert client.get(DASHBOARD_URL).status_code == 200


@pytest.mark.parametrize("role", ["super_admin", "publisher", "enquiry_manager"])
def test_mfa_roles_without_device_must_set_up_first(role):
    user = make_admin(role, mfa=False)
    client = AdminClient()
    body = client.login(user.email).json()
    assert body["state"] == "mfa_setup_required"
    assert "user" not in body
    assert client.get(DASHBOARD_URL).status_code == 401


def test_enrolled_device_means_mfa_required_even_for_optional_role():
    user = make_admin("viewer", mfa=True)
    client = AdminClient()
    assert client.login(user.email).json()["state"] == "mfa_required"
    assert client.get(DASHBOARD_URL).status_code == 401


def test_wrong_password_and_unknown_email_look_identical():
    make_admin("editor", email="real@example.test")
    first = AdminClient().login("real@example.test", "wrong-password-123")
    second = AdminClient().login("nobody@example.test", "wrong-password-123")
    assert first.status_code == second.status_code == 400
    a, b = first.json(), second.json()
    a.pop("csrfToken", None)
    b.pop("csrfToken", None)
    assert (
        a
        == b
        == {
            "status": "error",
            "code": "invalid_credentials",
            "message": "Email or password is incorrect.",
        }
    )


def _student():
    return User.objects.create_user(email="student@example.test", password=PASSWORD)


def _staff_without_role():
    return User.objects.create_user(
        email="norole@example.test", password=PASSWORD, is_staff=True, role=User.Role.STAFF
    )


def _inactive():
    return make_admin("editor", email="inactive@example.test", is_active=False)


def _not_staff_flag():
    user = make_admin("editor", email="notstaff@example.test")
    user.is_staff = False
    user.save()
    return user


def _two_roles():
    user = make_admin("viewer", email="tworoles@example.test")
    user.groups.add(Group.objects.get(name="Editor"))
    return user


def _superuser_without_role():
    return User.objects.create_superuser(email="root@example.test", password=PASSWORD)


@pytest.mark.parametrize(
    "factory",
    [
        _student,
        _staff_without_role,
        _inactive,
        _not_staff_flag,
        _two_roles,
        _superuser_without_role,
    ],
)
def test_accounts_without_a_valid_admin_role_are_refused(factory):
    user = factory()
    response = AdminClient().login(user.email)
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_credentials"


def test_lockout_after_five_failures_and_release():
    user = make_admin("editor")
    client = AdminClient()
    for _ in range(5):
        assert client.login(user.email, "wrong-password-123").status_code == 400
    locked = client.login(user.email)  # correct password, still refused
    assert locked.status_code == 429
    assert locked.json()["code"] == "locked"
    assert AuditEvent.objects.filter(action=actions.LOGIN_LOCKED).exists()

    LoginLockout.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
    assert client.login(user.email).json()["state"] == "mfa_required"  # password accepted
    assert not LoginLockout.objects.exists()  # cleared by the successful sign-in


def test_lockout_counter_resets_after_quiet_window():
    user = make_admin("editor")
    client = AdminClient()
    for _ in range(4):
        client.login(user.email, "wrong-password-123")
    LoginLockout.objects.update(last_failure_at=timezone.now() - timedelta(minutes=16))
    client.login(user.email, "wrong-password-123")
    assert LoginLockout.objects.get().failure_count == 1


def test_unknown_addresses_are_locked_too_without_storing_the_address():
    client = AdminClient()
    for _ in range(5):
        client.login("ghost@example.test", "wrong-password-123")
    assert client.login("ghost@example.test", "x").json()["code"] == "locked"
    entry = LoginLockout.objects.get()
    assert "ghost" not in entry.email_hash and len(entry.email_hash) == 64


def test_ip_rate_limit_ten_per_minute():
    client = AdminClient()
    codes = [
        client.login(f"user{i}@example.test", "wrong-password-123").status_code for i in range(11)
    ]
    assert codes[:10] == [400] * 10
    assert codes[10] == 429


def test_spoofed_forwarded_for_does_not_bypass_rate_limit_without_trusted_proxy():
    with override_settings(TRUSTED_PROXY_COUNT=0):
        client = AdminClient()
        codes = [
            client.login(
                f"u{i}@example.test", "bad-password-1", HTTP_X_FORWARDED_FOR=f"198.51.100.{i}"
            ).status_code
            for i in range(11)
        ]
    assert codes[10] == 429


def test_only_the_trusted_proxy_entry_is_used():
    with override_settings(TRUSTED_PROXY_COUNT=1):
        client = AdminClient()
        codes = [
            client.login(
                f"u{i}@example.test",
                "bad-password-1",
                HTTP_X_FORWARDED_FOR=f"10.9.9.{i}, {CLIENT_IP}",  # left part is client-supplied
            ).status_code
            for i in range(11)
        ]
        assert codes[10] == 429
        other = AdminClient()
        response = other.login(
            "u@example.test", "bad-password-1", HTTP_X_FORWARDED_FOR="198.51.100.200"
        )
        assert response.status_code == 400  # a different real client is not blocked


def test_no_ip_address_in_database_or_logs(caplog):
    user = make_admin("editor")
    caplog.set_level(logging.DEBUG)
    with override_settings(TRUSTED_PROXY_COUNT=1):
        client = AdminClient(REMOTE_ADDR="192.0.2.10")
        for _ in range(6):
            client.login(user.email, "wrong-password-123", HTTP_X_FORWARDED_FOR=CLIENT_IP)
        client.login(user.email, PASSWORD, HTTP_X_FORWARDED_FOR=CLIENT_IP)
    rows = [
        *AuditEvent.objects.values_list(
            "actor_email",
            "action",
            "reason",
            "target_type",
            "target_id",
            "target_label",
            "request_id",
        ),
        *LoginLockout.objects.values_list("email_hash"),
    ]
    flat = " ".join(str(value) for row in rows for value in row)
    for ip in (CLIENT_IP, "192.0.2.10"):
        assert ip not in flat
        assert ip not in caplog.text
    field_names = {f.name for f in AuditEvent._meta.get_fields()} | {
        f.name for f in LoginLockout._meta.get_fields()
    }
    assert not any("ip" in name.split("_") or "addr" in name for name in field_names)


def test_failed_login_audit_does_not_store_typed_unknown_email():
    AdminClient().login("Typo.Person@Example.test", "wrong-password-123")
    event = AuditEvent.objects.get(action=actions.LOGIN_FAILED)
    assert event.actor_id is None and event.actor_email == ""


def test_body_must_be_json_object():
    client = AdminClient()
    response = client.client.post(
        LOGIN_URL,
        data="email=a",
        content_type="application/x-www-form-urlencoded",
        HTTP_X_CSRFTOKEN=client.token,
    )
    assert response.status_code == 400
