"""Rehearse the documented rollback in the temporary test database:

    migrate audit zero -> migrate otp_totp zero -> migrate accounts 0001

then migrate forward again. Proves every Phase 1 migration is reversible and
that existing tables (users, enquiries) survive with their rows.
"""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection

from apps.accounts.models import User

PHASE1_TABLES = {
    "audit_auditevent",
    "otp_totp_totpdevice",
    "accounts_recoverycode",
    "accounts_loginlockout",
}


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _user_columns() -> set[str]:
    with connection.cursor() as cursor:
        return {
            col.name
            for col in connection.introspection.get_table_description(cursor, "accounts_user")
        }


@pytest.mark.django_db(transaction=True)
def test_phase1_rollback_and_reapply():
    User.objects.create_user(email="keep@example.test", password="x")
    assert PHASE1_TABLES <= _tables()
    try:
        call_command("migrate", "audit", "zero", verbosity=0)
        call_command("migrate", "otp_totp", "zero", verbosity=0)
        call_command("migrate", "accounts", "0001", verbosity=0)
        assert not PHASE1_TABLES & _tables()
        assert not {"must_change_password", "password_changed_at", "security_stamp"} & (
            _user_columns()
        )
        assert {"accounts_user", "enquiries_submission"} <= _tables()
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM auth_group")
            assert cursor.fetchone()[0] == 0  # role groups removed
            cursor.execute("SELECT email FROM accounts_user")
            assert [row[0] for row in cursor.fetchall()] == ["keep@example.test"]
    finally:
        call_command("migrate", verbosity=0)
    assert PHASE1_TABLES <= _tables()
    assert User.objects.filter(email="keep@example.test").exists()
    from django.contrib.auth.models import Group

    assert Group.objects.count() == 5
