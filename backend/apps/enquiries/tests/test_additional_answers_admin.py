"""Form Field Manager FM-5: additional answers on the enquiry detail, and emptying
optional ones through a verified privacy request.

* The detail shows each answer with the label, type and required flag saved WITH it,
  so a later change to the field list never changes what an answer means.
* Existing enquiry permissions apply (no access without enquiry rights).
* A verified privacy request, applied by a different person, may EMPTY an optional
  additional answer (never rewrite it); a required one never changes. Only field
  names reach the history and the audit log; nothing is deleted automatically.

Synthetic data only, in the guarded test database.
"""

from __future__ import annotations

import pytest

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.enquiries.models import EnquiryEvent, Form, Submission

from .test_admin_api import client_for, detail_url
from .test_admin_privacy import apply, enquiry, stored_text, team, url, verified
from .test_extra_fields import core, extra, form_page

pytestmark = pytest.mark.django_db

SECRET_TEXT = "Distinctive answer 7Q2W"
ANSWERS = {
    "x_school": {"label": "School name", "type": "text", "required": True,
                 "value": "Test School"},
    "x_notes": {"label": "Anything else", "type": "textarea", "required": False,
                "value": SECRET_TEXT},
    "x_heard": {"label": "How did you hear about us", "type": "select", "required": False,
                "value": "friend", "choiceLabel": "From a friend"},
    "x_children": {"label": "Number of children", "type": "number", "required": False,
                   "value": 2},
}  # fmt: skip


def with_answers(**extra) -> Submission:
    return enquiry(Form.PARENT_ENQUIRY, extra_answers=ANSWERS, field_set="p3-r2", **extra)


# --- the detail --------------------------------------------------------------------------------


def test_the_detail_shows_answers_with_their_saved_labels():
    """In the order of the published version the enquiry was sent with."""
    items = [*core("enquiry"), *(extra(key, "text", a["label"]) for key, a in ANSWERS.items())]
    page = form_page(items, form="enquiry", path="/enquiry")
    field_set = f"p{page.pk}-r{page.published_revision.number}"
    client, _user = client_for("enquiry_manager")
    s = enquiry(Form.PARENT_ENQUIRY, extra_answers=ANSWERS, field_set=field_set)
    body = client.get(detail_url(s)).json()
    assert body["record"]["fieldSet"] == field_set
    answers = {a["field"]: a for a in body["additionalAnswers"]}
    assert list(answers) == list(ANSWERS)  # the order of the form they were sent with
    assert answers["x_school"] == {"field": "x_school", "label": "School name", "type": "text",
                                   "required": True, "value": "Test School", "choiceLabel": "",
                                   "emptied": False}  # fmt: skip
    assert answers["x_heard"]["choiceLabel"] == "From a friend"
    assert answers["x_children"]["value"] == 2


def test_without_that_version_the_answers_come_by_key():
    client, _user = client_for("enquiry_manager")
    body = client.get(detail_url(with_answers())).json()  # "p3-r2" does not exist here
    assert [a["field"] for a in body["additionalAnswers"]] == sorted(ANSWERS)


def test_an_enquiry_without_additional_answers_shows_none():
    client, _user = client_for("enquiry_manager")
    body = client.get(detail_url(enquiry())).json()
    assert body["additionalAnswers"] == [] and body["record"]["fieldSet"] == ""


@pytest.mark.parametrize("role", ["viewer", "editor", "publisher"])
def test_roles_without_enquiry_access_see_nothing(role):
    client, _user = client_for(role)
    response = client.get(detail_url(with_answers()))
    assert response.status_code == 403
    assert SECRET_TEXT not in response.content.decode()


def test_only_optional_answers_with_a_value_may_be_emptied():
    client, _user = client_for("enquiry_manager")
    body = client.get(detail_url(with_answers())).json()
    extra = [c for c in body["privacy"]["correctable"] if c.get("emptyOnly")]
    assert {c["field"] for c in extra} == {"x_notes", "x_heard", "x_children"}
    assert all(c["required"] is False for c in extra)


# --- emptying through a privacy request --------------------------------------------------------


def test_a_verified_request_empties_optional_answers_by_a_second_person():
    v_client, _verifier, a_client, _applier = team()
    s = with_answers()
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {"x_notes": "", "x_heard": ""})
    assert response.status_code == 200, response.content
    s.refresh_from_db()
    emptied = {"label": "Anything else", "type": "textarea", "required": False, "value": "",
               "emptied": True}  # fmt: skip
    assert s.extra_answers["x_notes"] == emptied
    heard = s.extra_answers["x_heard"]
    assert heard["value"] == "" and heard["choiceLabel"] == ""
    assert s.extra_answers["x_school"] == ANSWERS["x_school"]  # untouched
    assert s.extra_answers["x_children"] == ANSWERS["x_children"]
    # Names only in the history and the audit log; never the old values.
    event = EnquiryEvent.objects.filter(submission=s).latest("id")
    assert event.fields == ["x_heard", "x_notes"]
    audit = AuditEvent.objects.filter(action=actions.DETAILS_CORRECTED).latest("id")
    assert audit.changed_fields == ["x_heard", "x_notes"]
    text = stored_text()
    assert SECRET_TEXT not in text and "From a friend" not in text
    # The detail keeps the label and type and says it was emptied.
    body = a_client.get(detail_url(s)).json()
    notes = next(a for a in body["additionalAnswers"] if a["field"] == "x_notes")
    assert notes["emptied"] is True and notes["value"] == "" and notes["label"] == "Anything else"
    assert "x_notes" not in {c["field"] for c in body["privacy"]["correctable"]}


def test_a_core_correction_and_an_emptied_answer_together():
    v_client, _verifier, a_client, _applier = team()
    s = with_answers()
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {"name": "New Spelling", "x_children": ""})
    assert response.status_code == 200, response.content
    s.refresh_from_db()
    assert s.name == "New Spelling" and s.extra_answers["x_children"]["emptied"] is True


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"x_notes": "A rewritten answer"}, "x_notes"),  # only emptying is allowed
        ({"x_school": ""}, "x_school"),  # a required answer never changes
        ({"x_unknown": ""}, "x_unknown"),
    ],
)
def test_answers_are_never_rewritten_and_required_ones_stay(changes, field):
    v_client, _verifier, a_client, _applier = team()
    s = with_answers()
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, changes)
    assert response.status_code == 400
    assert field in response.json()["fields"]
    s.refresh_from_db()
    assert s.extra_answers == ANSWERS


def test_the_person_who_verified_cannot_empty_answers():
    v_client, _verifier, _a_client, _applier = team()
    s = with_answers()
    request_id = verified(v_client, s)
    response = apply(v_client, s, request_id, {"x_notes": ""})
    assert response.status_code == 403
    s.refresh_from_db()
    assert s.extra_answers == ANSWERS


def test_an_unverified_request_cannot_empty_answers():
    from .test_admin_privacy import recorded

    v_client, _verifier, a_client, _applier = team()
    s = with_answers()
    request_id = recorded(v_client, s)
    assert apply(a_client, s, request_id, {"x_notes": ""}).status_code == 409
    s.refresh_from_db()
    assert s.extra_answers == ANSWERS


def test_an_already_emptied_answer_is_not_offered_again():
    v_client, _verifier, a_client, _applier = team()
    s = with_answers()
    first = verified(v_client, s)
    assert apply(a_client, s, first, {"x_notes": ""}).status_code == 200
    second = verified(v_client, s)
    response = apply(a_client, s, second, {"x_notes": ""})
    assert response.status_code == 400  # no longer emptiable
    assert Submission.objects.get(pk=s.pk).extra_answers["x_notes"]["emptied"] is True


def test_nothing_is_emptied_without_a_request():
    """No automatic clean-up: answers stay until a verified request empties them."""
    s = with_answers()
    client, _user = client_for("super_admin")
    client.get(detail_url(s))
    s.refresh_from_db()
    assert s.extra_answers == ANSWERS
    assert url(s)  # the only way to change answers is the privacy request workflow


# --- query budget ------------------------------------------------------------------------------


def test_the_detail_with_answers_stays_within_the_detail_budget():
    """FM-5 measurement (2026-12-27), with a possible duplicate on file: 13 queries
    without additional answers, 14 with them. Reading the form order of the version an
    enquiry was sent with is one more query, and only when it has a field list."""
    from apps.core.tests.query_budget import count

    client, _user = client_for("enquiry_manager")
    plain = count(client, detail_url(enquiry()))
    items = [*core("enquiry"), *(extra(key, "text", a["label"]) for key, a in ANSWERS.items())]
    page = form_page(items, form="enquiry", path="/enquiry")
    field_set = f"p{page.pk}-r{page.published_revision.number}"
    s = enquiry(Form.PARENT_ENQUIRY, extra_answers=ANSWERS, field_set=field_set)
    answered = count(client, detail_url(s))
    assert plain.status == answered.status == 200
    assert answered.queries <= plain.queries + 1
    assert answered.queries <= ANSWERED_DETAIL_LIMIT


#: Measured worst case (14) + 2, as PF8. The PF8 detail limit (13) is unchanged and
#: still holds for its own data in apps/enquiries/tests/test_query_budget.py.
ANSWERED_DETAIL_LIMIT = 16
