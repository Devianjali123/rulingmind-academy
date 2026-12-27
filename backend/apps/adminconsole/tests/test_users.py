"""Users and roles module (Super Admin)."""

from __future__ import annotations

import pytest

from apps.accounts import roles
from apps.accounts.models import User
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import USERS_URL, AdminClient, make_admin, signed_in

pytestmark = pytest.mark.django_db


def test_create_admin_user_returns_temporary_password_once():
    admin = make_admin("super_admin")
    client = signed_in(admin)
    response = client.post(
        USERS_URL,
        {
            "email": " New.Editor@Example.test ",
            "firstName": "Asha",
            "lastName": "Rao",
            "role": "editor",
        },
    )
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["user"]["email"] == "new.editor@example.test"
    assert body["user"]["role"]["key"] == "editor"
    assert body["user"]["mustChangePassword"] is True
    temporary = body["temporaryPassword"]

    created = User.objects.get(email="new.editor@example.test")
    assert created.is_staff and created.role == User.Role.STAFF and not created.is_superuser
    assert roles.role_of(created) == roles.EDITOR
    assert created.check_password(temporary)
    # The temporary password is never returned again.
    assert "temporaryPassword" not in client.get(f"{USERS_URL}{created.pk}/").json()
    event = AuditEvent.objects.get(action=actions.USER_CREATED)
    assert temporary not in str(event.__dict__)


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"email": "not-an-email", "role": "editor"}, "email"),
        ({"email": "a@example.test", "role": "owner"}, "role"),
        ({"email": "a@example.test"}, "role"),
        ({"email": "a@example.test", "role": "editor", "firstName": "x" * 151}, "firstName"),
    ],
)
def test_create_validation(payload, field):
    client = signed_in(make_admin("super_admin"))
    response = client.post(USERS_URL, payload)
    assert response.status_code == 400 and field in response.json()["fields"]


def test_duplicate_email_rejected_case_insensitively():
    make_admin("viewer", email="taken@example.test")
    client = signed_in(make_admin("super_admin"))
    response = client.post(USERS_URL, {"email": "TAKEN@example.test", "role": "editor"})
    assert response.status_code == 400 and "email" in response.json()["fields"]


def test_students_are_never_listed_or_editable():
    student = User.objects.create_user(email="student@example.test", password="x")
    admin = make_admin("super_admin")
    client = signed_in(admin)
    emails = [row["email"] for row in client.get(USERS_URL).json()["results"]]
    assert emails == [admin.email]
    assert client.get(f"{USERS_URL}{student.pk}/").status_code == 404
    assert client.patch(f"{USERS_URL}{student.pk}/", {"role": "editor"}).status_code == 404


def test_name_update_and_reactivation_are_audited():
    admin = make_admin("super_admin")
    target = make_admin("viewer", is_active=False)
    client = signed_in(admin)
    response = client.patch(f"{USERS_URL}{target.pk}/", {"firstName": "Ravi", "isActive": True})
    assert response.status_code == 200
    assert response.json()["user"]["isActive"] is True
    assert AuditEvent.objects.filter(action=actions.USER_REACTIVATED).exists()
    updated = AuditEvent.objects.get(action=actions.USER_UPDATED)
    assert updated.changed_fields == ["first_name"]
    assert "Ravi" not in str(updated.__dict__)  # names of fields only, never values


def test_clear_lockout():
    admin = make_admin("super_admin")
    target = make_admin("editor")
    for _ in range(5):
        AdminClient().login(target.email, "wrong-password-123")
    client = signed_in(admin)
    assert client.get(f"{USERS_URL}{target.pk}/").json()["user"]["lockedOut"] is True
    response = client.post(f"{USERS_URL}{target.pk}/clear-lockout/")
    assert response.json()["user"]["lockedOut"] is False
    assert AuditEvent.objects.filter(action=actions.LOCKOUT_CLEARED).exists()


def test_list_includes_roles_catalogue():
    client = signed_in(make_admin("super_admin"))
    catalogue = client.get(USERS_URL).json()["roles"]
    assert [r["key"] for r in catalogue] == [
        "super_admin",
        "publisher",
        "editor",
        "enquiry_manager",
        "viewer",
    ]
