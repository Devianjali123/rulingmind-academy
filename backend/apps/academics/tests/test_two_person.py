"""Two-person approval for publishing a batch and approving a fee (decision D3).

Made-up records in the guarded test database only."""

from __future__ import annotations

import pytest

from apps.academics import rules
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent

from .test_api import URL
from .test_history import restore
from .test_rules import admin, change, private  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def first():
    return signed_in(make_admin("publisher", "first-publisher@example.test"))


@pytest.fixture
def second():
    return signed_in(make_admin("publisher", "second-publisher@example.test"))


@pytest.mark.parametrize("resource", ["fees", "batches"])
def test_whoever_changed_it_cannot_approve_it(private, first, second, resource):  # noqa: F811
    _model, data, gate, edit = private[resource]
    made = first.post(f"{URL}/{resource}/", data).json()
    url = f"{URL}/{resource}/{made['id']}/"
    response = change(first, url, **{gate: True})
    assert response.status_code == 400
    assert "another Publisher or Super Admin" in response.json()["fields"][gate][0]
    assert first.get(url).json()[gate] is False
    event = AuditEvent.objects.get(
        action=actions.ACADEMIC_APPROVAL_REFUSED, outcome=AuditEvent.Outcome.DENIED
    )
    assert event.reason == "own_changes" and event.target_id == str(made["id"])

    assert change(second, url, **{gate: True}).json()[gate] is True
    approved = AuditEvent.objects.filter(action=actions.ACADEMIC_UPDATED).latest("id")
    assert rules.SECOND_PERSON in approved.changed_fields

    # Making it private again is one person's decision, and does not make them an author.
    assert change(first, url, **{gate: False}).json()[gate] is False
    assert change(first, url, **{gate: True}).json()[gate] is True

    # A change makes it private again, and its author needs a second person again.
    assert change(second, url, **edit).json()[gate] is False
    assert change(second, url, **{gate: True}).status_code == 400
    assert change(first, url, **{gate: True}).json()[gate] is True


@pytest.mark.parametrize("resource", ["fees", "batches"])
def test_restoring_counts_as_a_change(private, admin, first, second, resource):  # noqa: F811
    _model, data, gate, edit = private[resource]
    pk = admin.post(f"{URL}/{resource}/", data).json()["id"]
    url = f"{URL}/{resource}/{pk}/"
    change(admin, url, **edit)
    assert restore(first, resource, pk, 1).status_code == 200
    assert change(first, url, **{gate: True}).status_code == 400
    assert change(admin, url, **{gate: True}).status_code == 400  # added and changed it
    assert change(second, url, **{gate: True}).json()[gate] is True


def test_editors_still_cannot_approve(private, first):  # noqa: F811
    _model, data, gate, _edit = private["fees"]
    pk = first.post(f"{URL}/fees/", data).json()["id"]
    editor = signed_in(make_admin("editor"))
    assert change(editor, f"{URL}/fees/{pk}/", **{gate: True}).status_code == 403
