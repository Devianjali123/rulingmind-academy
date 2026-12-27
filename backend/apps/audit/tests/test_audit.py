"""Audit log: events written, no secrets or IPs, append-only, 1-year pruning,
and who can see which events."""

from __future__ import annotations

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.adminconsole.tests.helpers import (
    AUDIT_URL,
    CONFIRM_URL,
    DASHBOARD_URL,
    LOGOUT_URL,
    PASSWORD,
    PASSWORD_URL,
    SETUP_URL,
    USERS_URL,
    VERIFY_URL,
    AdminClient,
    make_admin,
    signed_in,
    totp_code,
)
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.audit.service import record

pytestmark = pytest.mark.django_db


def test_security_actions_are_recorded_without_secrets():
    from django_otp.plugins.otp_totp.models import TOTPDevice

    admin = make_admin("super_admin", mfa=False)
    client = AdminClient()
    client.login(admin.email, "wrong-password-123")
    client.login(admin.email)
    client.post(SETUP_URL)
    device = TOTPDevice.objects.get(user=admin, confirmed=False)
    code = totp_code(device)
    codes = client.post(CONFIRM_URL, {"code": code}).json()["recoveryCodes"]
    created = client.post(USERS_URL, {"email": "e@example.test", "role": "editor"}).json()
    temporary = created["temporaryPassword"]
    uid = created["user"]["id"]
    client.patch(f"{USERS_URL}{uid}/", {"role": "viewer"})
    reset = client.post(f"{USERS_URL}{uid}/reset-password/").json()["temporaryPassword"]
    client.post(f"{USERS_URL}{uid}/reset-mfa/")
    client.patch(f"{USERS_URL}{uid}/", {"isActive": False})
    client.post(PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": "Fresh-Secret-Phrase-8"})
    client.post(LOGOUT_URL)

    recorded = set(AuditEvent.objects.values_list("action", flat=True))
    assert {
        actions.LOGIN_FAILED,
        actions.LOGIN_SUCCEEDED,
        actions.MFA_ENROLLED,
        actions.USER_CREATED,
        actions.ROLE_CHANGED,
        actions.PASSWORD_RESET,
        actions.MFA_RESET,
        actions.USER_DEACTIVATED,
        actions.PASSWORD_CHANGED,
        actions.LOGOUT,
    } <= recorded

    dump = " ".join(str(row) for row in AuditEvent.objects.values_list())
    for secret in [
        PASSWORD,
        "wrong-password-123",
        "Fresh-Secret-Phrase-8",
        temporary,
        reset,
        code,
        *codes,
        *(c.replace("-", "") for c in codes),
        device.key,
    ]:
        assert secret not in dump
    assert "127.0.0.1" not in dump


def test_events_are_append_only():
    event = record(actions.LOGOUT)
    event.reason = "changed"
    with pytest.raises(RuntimeError):
        event.save()
    with pytest.raises(RuntimeError):
        event.delete()


def test_prune_removes_only_events_older_than_one_year():
    old = record(actions.LOGOUT, reason="old")
    edge = record(actions.LOGOUT, reason="edge")
    recent = record(actions.LOGOUT, reason="recent")
    now = timezone.now()
    AuditEvent.objects.filter(pk=old.pk).update(occurred_at=now - timedelta(days=366))
    AuditEvent.objects.filter(pk=edge.pk).update(occurred_at=now - timedelta(days=364))

    out = StringIO()
    call_command("prune_audit_events", "--dry-run", stdout=out)
    assert "1 audit event(s)" in out.getvalue()
    assert AuditEvent.objects.filter(pk=old.pk).exists()

    call_command("prune_audit_events", stdout=StringIO())
    remaining = set(AuditEvent.objects.values_list("pk", flat=True))
    assert old.pk not in remaining and {edge.pk, recent.pk} <= remaining
    assert AuditEvent.objects.filter(action=actions.AUDIT_PRUNED).exists()


@pytest.mark.parametrize("role_key", ["publisher", "editor", "enquiry_manager", "viewer"])
def test_non_super_admins_see_only_their_own_events(role_key):
    admin = make_admin("super_admin")
    user = make_admin(role_key)
    signed_in(admin)
    client = signed_in(user)
    body = client.get(AUDIT_URL).json()
    assert body["scope"] == "own"
    assert body["total"] >= 1
    assert {e["actor"]["id"] for e in body["results"]} == {user.pk}
    # The actor filter cannot widen the view.
    widened = client.get(f"{AUDIT_URL}?actor={admin.pk}").json()
    assert {e["actor"]["id"] for e in widened["results"]} == {user.pk}
    dashboard = client.get(DASHBOARD_URL).json()
    assert "adminAccounts" not in dashboard
    assert {e["actor"]["id"] for e in dashboard["recentActivity"]} == {user.pk}


def test_super_admin_sees_everything_and_can_filter():
    admin = make_admin("super_admin")
    editor = make_admin("editor")
    signed_in(editor)
    client = signed_in(admin)
    body = client.get(AUDIT_URL).json()
    assert body["scope"] == "all"
    assert {editor.pk, admin.pk} <= {e["actor"]["id"] for e in body["results"] if e["actor"]}
    only_editor = client.get(f"{AUDIT_URL}?actor={editor.pk}").json()["results"]
    assert only_editor and all(e["actor"]["id"] == editor.pk for e in only_editor)
    by_action = client.get(f"{AUDIT_URL}?action={actions.LOGIN_SUCCEEDED}").json()["results"]
    assert by_action and all(e["action"] == actions.LOGIN_SUCCEEDED for e in by_action)
    dashboard = client.get(DASHBOARD_URL).json()
    assert dashboard["adminAccounts"]["active"] == 2


def test_audit_pagination():
    admin = make_admin("super_admin")
    for _ in range(30):
        record(actions.LOGOUT, actor=admin)
    client = signed_in(admin)
    first = client.get(AUDIT_URL).json()
    assert len(first["results"]) == 25 and first["pages"] == 2
    second = client.get(f"{AUDIT_URL}?page=2").json()
    assert second["page"] == 2 and len(second["results"]) == first["total"] - 25
    assert client.get(f"{AUDIT_URL}?page=999").json()["page"] == 2


def test_audit_model_has_no_ip_column():
    names = {f.name for f in AuditEvent._meta.get_fields()}
    assert not names & {"ip", "ip_address", "remote_addr", "ip_hash", "user_agent"}


def test_mfa_verify_flow_is_audited():
    admin = make_admin("super_admin")
    client = AdminClient()
    client.login(admin.email)
    from apps.adminconsole.tests.helpers import device_of

    client.post(VERIFY_URL, {"code": totp_code(device_of(admin)), "method": "totp"})
    assert AuditEvent.objects.filter(action=actions.MFA_VERIFIED, actor=admin).exists()
