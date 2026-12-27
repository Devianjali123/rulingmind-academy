"""create_super_admin and reset_admin_access (interactive commands)."""

from __future__ import annotations

from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts import roles
from apps.accounts.management.commands import _prompts
from apps.accounts.models import LoginLockout, RecoveryCode, User
from apps.adminconsole import security
from apps.adminconsole.tests.helpers import make_admin
from apps.audit import actions
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

STRONG = "Owner-Chosen-Passphrase-31"


def run(command, answers, passwords, *args, interactive=True):
    out, err = StringIO(), StringIO()
    with (
        mock.patch.object(_prompts, "is_interactive", return_value=interactive),
        mock.patch.object(_prompts, "ask", side_effect=answers),
        mock.patch("getpass.getpass", side_effect=passwords),
    ):
        call_command(command, *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def test_create_super_admin():
    out, err = run("create_super_admin", ["Owner@Example.test", "Priya", ""], [STRONG, STRONG])
    user = User.objects.get(email="owner@example.test")
    assert user.is_staff and user.is_active and not user.is_superuser
    assert user.role == User.Role.STAFF and user.first_name == "Priya"
    assert roles.role_of(user) == roles.SUPER_ADMIN
    assert user.check_password(STRONG) and not user.must_change_password
    assert STRONG not in out and STRONG not in err
    assert "owner@example.test" not in out  # confirmation without credentials
    assert "Super Admin account created." in out
    assert AuditEvent.objects.filter(action=actions.USER_CREATED, target_id=str(user.pk)).exists()


def test_create_super_admin_rejects_weak_then_accepts():
    out, err = run(
        "create_super_admin",
        ["owner@example.test", "", ""],
        ["short", "short", STRONG, "different", STRONG, STRONG],
    )
    assert "do not match" in err and "too short" in err
    assert "short" not in out
    assert User.objects.filter(email="owner@example.test").exists()


def test_create_super_admin_gives_up_after_three_bad_passwords():
    with pytest.raises(CommandError, match="Nothing was changed"):
        run("create_super_admin", ["owner@example.test", "", ""], ["123"] * 6)
    assert not User.objects.exists()


def test_create_super_admin_refuses_non_interactive_and_duplicates():
    with pytest.raises(CommandError, match="interactive terminal"):
        run("create_super_admin", [], [], interactive=False)
    make_admin("viewer", email="owner@example.test")
    with pytest.raises(CommandError, match="already exists"):
        run("create_super_admin", ["owner@example.test"], [])
    with pytest.raises(CommandError, match="valid email"):
        run("create_super_admin", ["not-an-email"], [])


def test_reset_admin_access_full_recovery():
    user = make_admin("publisher", email="lost@example.test")
    user.is_active = False
    user.save()
    for _ in range(5):
        security.register_failure(user.email)
    security.generate_recovery_codes(user)
    out, err = run(
        "reset_admin_access",
        ["RESET"],
        [STRONG, STRONG],
        "--email",
        "LOST@example.test",
        "--reset-mfa",
        "--reactivate",
        "--grant-super-admin",
    )
    user.refresh_from_db()
    assert user.is_active and user.must_change_password and user.check_password(STRONG)
    assert roles.role_of(user) == roles.SUPER_ADMIN
    assert not TOTPDevice.objects.filter(user=user).exists()
    assert not RecoveryCode.objects.filter(user=user).exists()
    assert not LoginLockout.objects.exists()
    assert STRONG not in out and STRONG not in err
    event = AuditEvent.objects.get(action=actions.BREAK_GLASS)
    assert {"password", "mfa", "role", "is_active"} <= set(event.changed_fields)


def test_reset_admin_access_needs_confirmation():
    user = make_admin("publisher", email="lost@example.test")
    stamp = user.security_stamp
    with pytest.raises(CommandError, match="Not confirmed"):
        run("reset_admin_access", ["reset"], [], "--email", user.email)
    user.refresh_from_db()
    assert user.security_stamp == stamp and not user.must_change_password


def test_reset_admin_access_refuses_unknown_or_student():
    User.objects.create_user(email="student@example.test", password="x")
    with pytest.raises(CommandError, match="No admin account"):
        run("reset_admin_access", [], [], "--email", "student@example.test")
