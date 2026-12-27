"""Custom user model configuration tests.

These tests check the model definition only and do not touch the database.
Tests that save users will be added once the test-database grant is approved.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.accounts.models import User, normalise_email


def test_auth_user_model_is_custom():
    assert get_user_model() is User
    assert User._meta.label == "accounts.User"


def test_email_is_the_login_field():
    assert User.USERNAME_FIELD == "email"
    assert User.EMAIL_FIELD == "email"
    assert User.REQUIRED_FIELDS == []
    assert not hasattr(User, "username") or "username" not in [
        f.name for f in User._meta.get_fields()
    ]


def test_email_is_unique_and_index_safe_for_mysql():
    field = User._meta.get_field("email")
    assert field.unique is True
    # utf8mb4 = 4 bytes/char; MySQL InnoDB index limit is 3072 bytes.
    assert field.max_length * 4 <= 3072


def test_role_choices_and_default():
    field = User._meta.get_field("role")
    assert dict(field.choices) == {"staff": "Staff", "student": "Student"}
    assert field.default == User.Role.STUDENT


def test_new_users_are_not_staff_by_default():
    assert User._meta.get_field("is_staff").default is False
    assert User._meta.get_field("is_active").default is True


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Student@Example.COM ", "student@example.com"),
        ("ADMIN@RULINGMIND.COM", "admin@rulingmind.com"),
        ("", ""),
    ],
)
def test_normalise_email(raw, expected):
    assert normalise_email(raw) == expected


def test_create_user_requires_email():
    with pytest.raises(ValueError):
        User.objects.create_user(email="", password=None)


def test_create_superuser_rejects_non_staff():
    with pytest.raises(ValueError):
        User.objects.create_superuser(email="a@b.c", password=None, is_staff=False)


def test_str_and_names():
    user = User(email="a@b.c", first_name="Asha", last_name="Rao")
    assert str(user) == "a@b.c"
    assert user.get_full_name() == "Asha Rao"
    assert user.get_short_name() == "Asha"
