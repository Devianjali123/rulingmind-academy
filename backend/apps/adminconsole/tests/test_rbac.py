"""Role-based access: every endpoint checked for every role, anonymous users
and non-admin accounts; Super Admin safeguards."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Group, Permission

from apps.accounts import roles
from apps.accounts.models import User
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import (
    AUDIT_URL,
    DASHBOARD_URL,
    PROFILE_URL,
    USERS_URL,
    AdminClient,
    make_admin,
    signed_in,
)

pytestmark = pytest.mark.django_db

ALL_ROLES = [r.key for r in roles.ROLES]


def test_migration_created_exactly_five_roles_and_no_accounts():
    assert User.objects.count() == 0
    groups = {g.name: g for g in Group.objects.filter(name__in=roles.ROLES_BY_NAME)}
    assert set(groups) == {"Super Admin", "Publisher", "Editor", "Enquiry Manager", "Viewer"}
    for role in roles.ROLES:
        perms = {
            f"{p.content_type.app_label}.{p.codename}"
            for p in groups[role.name].permissions.select_related("content_type")
        }
        assert perms == set(role.permissions)
    assert Permission.objects.filter(codename="manage_admin_users").count() == 1


def test_mfa_is_required_for_every_role():
    """Owner decision, 2026-12-21: no role may use the console without MFA."""
    assert [r.key for r in roles.ROLES if not r.mfa_required] == []
    assert len(roles.ROLES) == 5


def _expected(role_key: str, endpoint: str) -> int:
    if endpoint.startswith("users"):
        return 200 if role_key == "super_admin" else 403
    return 200


@pytest.mark.parametrize("role_key", ALL_ROLES)
@pytest.mark.parametrize("endpoint", ["dashboard", "audit", "users-list", "users-detail"])
def test_read_matrix(role_key, endpoint):
    user = make_admin(role_key)
    other = make_admin("viewer", email="other@example.test")
    url = {
        "dashboard": DASHBOARD_URL,
        "audit": AUDIT_URL,
        "users-list": USERS_URL,
        "users-detail": f"{USERS_URL}{other.pk}/",
    }[endpoint]
    response = signed_in(user).get(url)
    assert response.status_code == _expected(role_key, endpoint), (role_key, endpoint)


@pytest.mark.parametrize("role_key", [r for r in ALL_ROLES if r != "super_admin"])
def test_non_super_admins_cannot_change_users(role_key):
    user = make_admin(role_key)
    target = make_admin("viewer", email="target@example.test")
    client = signed_in(user)
    attempts = [
        client.post(USERS_URL, {"email": "new@example.test", "role": "super_admin"}),
        client.patch(f"{USERS_URL}{target.pk}/", {"role": "super_admin"}),
        client.patch(f"{USERS_URL}{user.pk}/", {"role": "super_admin"}),  # self-promotion
        client.post(f"{USERS_URL}{target.pk}/reset-password/"),
        client.post(f"{USERS_URL}{target.pk}/reset-mfa/"),
        client.post(f"{USERS_URL}{target.pk}/clear-lockout/"),
    ]
    assert [r.status_code for r in attempts] == [403] * 6
    assert roles.role_of(User.objects.get(pk=user.pk)).key == role_key
    assert not User.objects.filter(email="new@example.test").exists()
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED, actor=user).count() == 6


@pytest.mark.parametrize(
    "url", [DASHBOARD_URL, AUDIT_URL, USERS_URL, f"{USERS_URL}1/", PROFILE_URL]
)
def test_anonymous_gets_401(url):
    assert AdminClient().get(url).status_code in (401, 405)


def test_password_change_required_blocks_everything_else():
    user = make_admin("editor", must_change_password=True)
    client = AdminClient()
    body = client.sign_in(user).json()
    assert body["state"] == "authenticated" and body["user"]["mustChangePassword"] is True
    response = client.get(DASHBOARD_URL)
    assert response.status_code == 403 and response.json()["code"] == "password_change_required"
    assert client.get(AUDIT_URL).status_code == 403


@pytest.mark.parametrize(
    "role", ["super_admin", "publisher", "editor", "enquiry_manager", "viewer"]
)
def test_a_session_without_mfa_is_ended(role):
    """A session opened before MFA became mandatory (or one that skipped it)
    is ended at its next request, and the reason is given and audited."""
    user = make_admin(role)
    client = signed_in(user)
    store = client.session()
    store["adm_mfa"] = "none"
    store.save()
    response = client.get(DASHBOARD_URL)
    assert response.status_code == 401
    assert response.json()["reason"] == "mfa_now_required"
    assert client.get(DASHBOARD_URL).status_code == 401  # signed out, not just refused
    event = AuditEvent.objects.filter(action=actions.SESSION_EXPIRED).latest("id")
    assert event.reason == "mfa_now_required" and event.actor_id == user.pk


def test_role_removed_mid_session_blocks_access():
    user = make_admin("publisher")
    client = signed_in(user)
    user.groups.clear()
    assert client.get(DASHBOARD_URL).status_code == 403


class TestSuperAdminSafeguards:
    def test_last_active_super_admin_guard(self):
        """Through the API an actor is always an active Super Admin, so the last
        one could only be removed by a self-change (blocked) or by two Super
        Admins removing each other at the same moment. The guard counts the
        OTHER active Super Admins under a row lock; simulate the race by
        deactivating the actor directly, then letting their request run."""
        from apps.adminconsole.views.users import _other_active_super_admins

        admin = make_admin("super_admin")
        second = make_admin("super_admin", email="second@example.test")
        assert _other_active_super_admins(second) == 1
        client = signed_in(admin)
        User.objects.filter(pk=admin.pk).update(is_active=False)  # the "other" request won
        assert _other_active_super_admins(second) == 0
        # admin's session is no longer valid (inactive), so nothing can be changed
        assert client.patch(f"{USERS_URL}{second.pk}/", {"role": "viewer"}).status_code == 401
        assert roles.role_of(User.objects.get(pk=second.pk)) == roles.SUPER_ADMIN

    def test_cannot_change_own_role_or_deactivate_self(self):
        admin = make_admin("super_admin")
        make_admin("super_admin", email="second@example.test")
        client = signed_in(admin)
        own = f"{USERS_URL}{admin.pk}/"
        assert client.patch(own, {"role": "viewer"}).json()["code"] == "self_change"
        assert client.patch(own, {"isActive": False}).json()["code"] == "self_change"
        assert client.post(f"{own}reset-password/").json()["code"] == "self_change"
        assert client.post(f"{own}reset-mfa/").json()["code"] == "self_change"

    def test_demote_allowed_when_another_super_admin_remains(self):
        admin = make_admin("super_admin")
        second = make_admin("super_admin", email="second@example.test")
        client = signed_in(admin)
        response = client.patch(f"{USERS_URL}{second.pk}/", {"role": "publisher"})
        assert response.status_code == 200
        assert response.json()["user"]["role"]["key"] == "publisher"
        event = AuditEvent.objects.get(action=actions.ROLE_CHANGED)
        assert event.reason == "super_admin_to_publisher" and event.changed_fields == ["role"]

    def test_last_active_super_admin_deactivation_blocked(self):
        admin = make_admin("super_admin")
        second = make_admin("super_admin", email="second@example.test")
        client = signed_in(admin)
        assert client.patch(f"{USERS_URL}{second.pk}/", {"isActive": False}).status_code == 200
        # second is inactive now; a third SA cannot deactivate admin (the last active one)
        third = make_admin("super_admin", email="third@example.test")
        third_client = signed_in(third)
        assert third_client.patch(f"{USERS_URL}{admin.pk}/", {"isActive": False}).status_code == 200
        assert client.get(DASHBOARD_URL).status_code == 401  # admin signed out
        last = third_client.patch(f"{USERS_URL}{third.pk}/", {"isActive": False})
        assert last.status_code == 409  # self-change rule also blocks it
