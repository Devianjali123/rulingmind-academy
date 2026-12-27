"""Passwords: change rules, Super Admin temporary passwords, forced change."""

from __future__ import annotations

import pytest
from django.contrib.auth import password_validation

from apps.accounts.models import LoginLockout, User
from apps.adminconsole import security
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import (
    DASHBOARD_URL,
    PASSWORD,
    PASSWORD_URL,
    USERS_URL,
    AdminClient,
    make_admin,
    signed_in,
)

pytestmark = pytest.mark.django_db


def _change(client, current, new):
    return client.post(PASSWORD_URL, {"currentPassword": current, "newPassword": new})


def test_current_password_required():
    client = signed_in(make_admin("editor"))
    response = _change(client, "not-my-password-1", "Brand-New-Password-9")
    assert response.status_code == 400
    assert "currentPassword" in response.json()["fields"]


@pytest.mark.parametrize("weak", ["short1A!", "123456789012345", "password1234", PASSWORD])
def test_weak_or_same_password_rejected(weak):
    client = signed_in(make_admin("editor"))
    response = _change(client, PASSWORD, weak)
    assert response.status_code == 400
    assert "newPassword" in response.json()["fields"]


def test_password_change_success():
    user = make_admin("editor", must_change_password=True)
    client = AdminClient()
    client.sign_in(user)
    response = _change(client, PASSWORD, "Brand-New-Password-9")
    assert response.status_code == 200
    assert response.json()["user"]["mustChangePassword"] is False
    user.refresh_from_db()
    assert user.check_password("Brand-New-Password-9")
    assert user.password_changed_at is not None
    assert client.get(DASHBOARD_URL).status_code == 200
    assert AuditEvent.objects.filter(action=actions.PASSWORD_CHANGED, outcome="success").exists()


def test_temporary_passwords_are_strong_and_unique():
    sample = {security.generate_temporary_password() for _ in range(50)}
    assert len(sample) == 50
    for value in sample:
        assert len(value) == 23
        password_validation.validate_password(value, User(email="x@example.test"))


def test_super_admin_reset_forces_change_and_clears_lockout():
    admin = make_admin("super_admin")
    target = make_admin("editor")
    for _ in range(5):
        AdminClient().login(target.email, "wrong-password-123")
    assert LoginLockout.objects.exists()

    response = signed_in(admin).post(f"{USERS_URL}{target.pk}/reset-password/")
    assert response.status_code == 200
    temporary = response.json()["temporaryPassword"]
    assert response.json()["user"]["mustChangePassword"] is True
    assert not LoginLockout.objects.exists()

    assert AdminClient().login(target.email, PASSWORD).status_code == 400  # old one is gone
    client = AdminClient()
    body = client.sign_in(target, temporary).json()
    assert body["state"] == "authenticated" and body["user"]["mustChangePassword"] is True
    assert client.get(DASHBOARD_URL).status_code == 403
    assert _change(client, temporary, "Chosen-By-Editor-55").status_code == 200
    assert client.get(DASHBOARD_URL).status_code == 200

    event = AuditEvent.objects.get(action=actions.PASSWORD_RESET)
    assert event.actor_id == admin.pk and event.target_id == str(target.pk)
