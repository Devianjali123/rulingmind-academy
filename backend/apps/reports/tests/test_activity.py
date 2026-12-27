"""R7: the same visibility rule as the audit log, and no IP addresses."""

from __future__ import annotations

import datetime as dt
import json

import pytest
from django.utils import timezone

from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import client_for, report

pytestmark = pytest.mark.django_db


def get(who, **params):
    response = report(client_for(who), "admin-activity", **params)
    assert response.status_code == 200, response.content
    return response.json()


def test_a_super_admin_sees_everyone():
    publisher = client_for("publisher")  # signs in: its events are in the log
    assert publisher
    body = get("super_admin")
    assert body["scope"] == "all"
    emails = {p["email"] for p in body["byPerson"]}
    assert {"report-super_admin@example.test", "report-publisher@example.test"} <= emails
    roles_of = {p["email"]: p["role"] for p in body["byPerson"]}
    assert roles_of["report-publisher@example.test"] == "Publisher"
    assert body["counts"]["events"] == sum(p["count"] for p in body["byPerson"])


@pytest.mark.parametrize("role", ["publisher", "editor", "viewer", "enquiry_manager"])
def test_everyone_else_sees_only_their_own_activity(role):
    client_for("super_admin")  # someone else's events exist
    body = get(role)
    assert body["scope"] == "own"
    assert "byPerson" not in body
    own = AuditEvent.objects.filter(actor__email=f"report-{role}@example.test").count()
    assert body["counts"]["events"] == own


def test_person_and_role_filters_are_for_a_super_admin_only():
    client_for("super_admin")
    editor = client_for("editor")
    assert editor
    editor_id = (
        AuditEvent.objects.filter(actor__email="report-editor@example.test").first().actor_id
    )
    body = get("super_admin", actor=editor_id)
    assert body["filters"]["actor"] == editor_id
    assert {p["email"] for p in body["byPerson"]} == {"report-editor@example.test"}
    by_role = get("super_admin", role="editor")
    assert {p["email"] for p in by_role["byPerson"]} == {"report-editor@example.test"}
    # For anyone else the filters are ignored: they still see only their own.
    mine = get("publisher", actor=editor_id, role="editor")
    assert "actor" not in mine["filters"] and "role" not in mine["filters"]


def test_outcomes_security_counts_and_date_range():
    client_for("super_admin")
    now = timezone.now()
    for days, action, outcome in (
        (1, actions.LOGIN_FAILED, AuditEvent.Outcome.FAILURE),
        (2, actions.ACCESS_DENIED, AuditEvent.Outcome.DENIED),
        (100, actions.LOGIN_LOCKED, AuditEvent.Outcome.DENIED),
    ):
        AuditEvent.objects.create(
            action=action, outcome=outcome, occurred_at=now - dt.timedelta(days=days)
        )
    body = get("super_admin")
    assert body["security"]["signInFailed"] == 1
    assert body["security"]["accessDenied"] == 1
    assert body["security"]["lockedOut"] == 0  # 100 days ago: outside the 30 days
    assert get("super_admin", period="1y")["security"]["lockedOut"] == 1
    denied = get("super_admin", status="denied")
    assert denied["counts"]["events"] == denied["counts"]["denied"] == 1
    assert sum(p["count"] for p in body["series"]["points"]) == body["counts"]["events"]


def test_no_ip_address_or_request_detail_is_shown():
    client_for("super_admin")
    text = json.dumps(get("super_admin", period="1y")).lower()
    for word in ("ip", "ipaddress", "ip_address", "request_id", "requestid", "address"):
        assert f'"{word}"' not in text
    assert "127.0.0.1" not in text
