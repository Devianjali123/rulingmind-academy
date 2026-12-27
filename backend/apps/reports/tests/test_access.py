"""Who may open which report, checked on the server; reports never write."""

from __future__ import annotations

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import ALL_REPORTS, ROLES, URL, client_for, report

pytestmark = pytest.mark.django_db

EXPECTED = {
    "super_admin": set(ALL_REPORTS),
    "publisher": set(ALL_REPORTS),
    "editor": set(ALL_REPORTS),
    "viewer": set(ALL_REPORTS),
    "enquiry_manager": {"admin-activity"},
}


@pytest.mark.parametrize("role", ROLES)
def test_each_role_is_offered_only_what_it_may_open(role):
    client = client_for(role)
    listed = {r["key"] for r in client.get(URL).json()["results"]}
    assert listed == EXPECTED[role]
    for key in ALL_REPORTS:
        response = report(client, key)
        if key in EXPECTED[role]:
            assert response.status_code == 200, (role, key)
            assert response.json()["key"] == key
        else:
            assert response.status_code == 403, (role, key)
            assert response.json()["code"] == "forbidden"


def test_a_refused_report_is_in_the_audit_log():
    client = client_for("enquiry_manager")
    before = AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count()
    assert report(client, "academic-completeness").status_code == 403
    event = AuditEvent.objects.filter(action=actions.ACCESS_DENIED).latest("id")
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count() == before + 1
    assert event.outcome == AuditEvent.Outcome.DENIED


def test_no_enquiry_report_exists_yet():
    """Not built as if forms already worked. The testimonial report is R9,
    ``testimonials-consent`` (Stage 5-6); these other names stay unknown."""
    client = client_for("super_admin")
    for key in ("enquiries", "submissions", "contact-messages", "testimonials", "reviews"):
        assert report(client, key).status_code == 404
    assert not any("enquir" in r["key"] for r in client.get(URL).json()["results"])


def test_signed_out_visitors_get_nothing():
    anonymous = AdminClient()
    assert anonymous.get(URL).status_code == 401
    for key in ALL_REPORTS:
        assert anonymous.get(f"{URL}{key}/").status_code == 401


@pytest.mark.parametrize("role", ROLES)
def test_a_session_without_mfa_gets_no_report(role):
    """MFA is mandatory for every role: such a session is ended, not served."""
    client = signed_in(make_admin(role, f"no-mfa-{role}@example.test"))
    store = client.session()
    store["adm_mfa"] = "none"
    store.save()
    response = client.get(f"{URL}admin-activity/")
    assert response.status_code == 401
    assert response.json()["reason"] == "mfa_now_required"


def test_reports_cannot_be_changed_through_the_api():
    client = client_for("super_admin")
    for method in ("post", "put", "patch", "delete"):
        assert client.send(method, f"{URL}publishing/", {}).status_code == 405


def test_opening_every_report_writes_nothing():
    """Reports are calculations only: no insert, update or delete at all."""
    client = client_for("super_admin")
    with CaptureQueriesContext(connection) as queries:
        for key in ALL_REPORTS:
            assert report(client, key).status_code == 200
    writes = [
        q["sql"]
        for q in queries.captured_queries
        if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
        and "django_session" not in q["sql"]
    ]
    assert writes == []
