"""Database-backed user tests.

Run only against the temporary test database test_rulingmind_academy_dev
(created and removed by pytest-django). The project conftest.py aborts the run
if any other database is connected.
"""

import pytest
from django.contrib.auth import authenticate
from django.db import IntegrityError, connection, transaction

from apps.accounts.models import User
from apps.core.health import check_database

pytestmark = pytest.mark.django_db


def test_connected_to_temporary_test_database_only():
    with connection.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        assert cursor.fetchone()[0] == "test_rulingmind_academy_dev"


def test_health_check_against_real_test_database():
    assert check_database() is True


def test_create_user_defaults_and_normalised_email():
    user = User.objects.create_user(email="  New.Student@Example.COM ", password="Str0ng-pass-123")
    user.refresh_from_db()
    assert user.email == "new.student@example.com"
    assert user.role == User.Role.STUDENT
    assert user.is_active is True
    assert user.is_staff is False
    assert user.is_superuser is False
    assert user.check_password("Str0ng-pass-123")
    assert user.password != "Str0ng-pass-123"  # stored hashed, never plain text


def test_user_without_password_cannot_log_in():
    user = User.objects.create_user(email="nopass@example.com")
    assert user.has_usable_password() is False


def test_duplicate_email_rejected_via_manager():
    User.objects.create_user(email="dup@example.com", password="x")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(email="DUP@Example.com", password="y")


def test_duplicate_email_rejected_by_mysql_even_without_normalising():
    # Bypass the manager: MySQL's case-insensitive collation still enforces uniqueness.
    User.objects.create(email="case@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create(email="CASE@EXAMPLE.COM")


def test_create_superuser():
    admin = User.objects.create_superuser(email="Owner@Example.com", password="Str0ng-pass-123")
    assert admin.email == "owner@example.com"
    assert admin.is_staff is True
    assert admin.is_superuser is True
    assert admin.role == User.Role.STAFF


def test_authenticate_with_email_any_case():
    User.objects.create_user(email="login@example.com", password="Str0ng-pass-123")
    assert authenticate(username="login@example.com", password="Str0ng-pass-123") is not None
    assert authenticate(username="LOGIN@example.com", password="Str0ng-pass-123") is not None
    assert authenticate(username="login@example.com", password="wrong") is None


def test_inactive_user_cannot_authenticate():
    User.objects.create_user(email="off@example.com", password="Str0ng-pass-123", is_active=False)
    assert authenticate(username="off@example.com", password="Str0ng-pass-123") is None


def test_unicode_names_round_trip_utf8mb4():
    user = User.objects.create_user(email="telugu@example.com", first_name="రవి", last_name="శర్మ")
    user.refresh_from_db()
    assert user.get_full_name() == "రవి శర్మ"
