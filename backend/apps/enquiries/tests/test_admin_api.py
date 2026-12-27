"""Stage 4B-2: the read-only enquiry API of the Admin Console.

Synthetic data only, in the protected test database. Nothing here touches the
development database (see conftest.py).
"""

from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from apps.accounts import roles
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.enquiries import admin_api
from apps.enquiries.models import (
    REFERENCE_PREFIX,
    EnquiryEvent,
    EnquiryEventKind,
    EnquiryNote,
    Form,
    Submission,
    SubmissionStatus,
    new_reference,
)

pytestmark = pytest.mark.django_db

BASE = "/api/admin/enquiries/"
OVERVIEW = BASE + "overview/"
SEARCH = BASE + "search/"
ALLOWED = ["super_admin", "enquiry_manager"]
REFUSED = ["publisher", "editor", "viewer"]

# Values that must never appear in a list response, the audit log or a log line.
MOBILE, EMAIL = "+919876543210", "parent.person@example.com"
MESSAGE = "Please call about the Class 9 batch timings."
STUDENT = "Kiran Student"


def make(form: str = Form.PARENT_ENQUIRY, *, at: datetime | None = None, **fields) -> Submission:
    defaults = {
        "name": "Test Person",
        "privacy_acknowledged_at": timezone.now(),
        "privacy_notice_version": "draft-2026-12",
    }
    submission = Submission.objects.create(
        reference=new_reference(REFERENCE_PREFIX[Form(form)]),
        form=form,
        form_token_hash=secrets.token_hex(32),
        **{**defaults, **fields},
    )
    if at is not None:
        Submission.objects.filter(pk=submission.pk).update(created_at=at)
        submission.refresh_from_db()
    return submission


def client_for(role: str = "enquiry_manager", **extra) -> tuple[AdminClient, object]:
    user = make_admin(role, **extra)
    return signed_in(user), user


def detail_url(submission: Submission) -> str:
    return f"{BASE}{submission.reference}/"


def refs(response) -> list[str]:
    assert response.status_code == 200, response.content
    return [row["reference"] for row in response.json()["results"]]


# --- access: roles, sign-in, MFA, inactive ---------------------------------------------------


def _all_requests(client: AdminClient, reference: str) -> list:
    return [
        client.get(OVERVIEW),
        client.get(BASE),
        client.post(SEARCH, {"q": "Test"}),
        client.get(f"{BASE}{reference}/"),
    ]


def test_signed_out_requests_are_refused_with_401():
    submission = make()
    for response in _all_requests(AdminClient(), submission.reference):
        assert response.status_code in (401, 403)  # 403 only for the CSRF-less POST
        assert submission.name not in response.content.decode()
    assert AdminClient().get(BASE).status_code == 401


@pytest.mark.parametrize("role", REFUSED)
def test_roles_without_enquiry_access_are_refused_and_audited(role):
    submission = make(mobile=MOBILE, message=MESSAGE)
    client, user = client_for(role)
    for response in _all_requests(client, submission.reference):
        assert response.status_code == 403
        assert response.json()["code"] == "forbidden"
        body = response.content.decode()
        assert submission.reference not in body and MESSAGE not in body
    denied = AuditEvent.objects.filter(actor=user, action=actions.ACCESS_DENIED)
    assert denied.count() == 4
    assert not AuditEvent.objects.filter(action=actions.ENQUIRY_VIEWED).exists()


@pytest.mark.parametrize("role", ALLOWED)
def test_super_admin_and_enquiry_manager_have_access(role):
    submission = make()
    client, _ = client_for(role)
    for response in _all_requests(client, submission.reference):
        assert response.status_code == 200, response.content


def test_a_deactivated_account_is_signed_out():
    client, user = client_for()
    assert client.get(BASE).status_code == 200
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert client.get(BASE).status_code == 401
    assert client.get(OVERVIEW).status_code == 401


def test_an_account_whose_role_is_removed_is_refused():
    client, user = client_for()
    user.groups.clear()
    assert client.get(BASE).status_code == 403


def test_a_session_without_mfa_cannot_read_enquiries():
    client, _ = client_for()
    store = client.session()
    store["adm_mfa"] = "none"
    store.save()
    assert client.get(BASE).status_code == 401


def test_a_staff_account_without_any_role_is_refused():
    client, user = client_for()
    user.groups.clear()
    assert client.get(OVERVIEW).status_code == 403
    assert client.get(detail_url(make())).status_code == 403


def test_search_needs_the_csrf_token():
    client, _ = client_for()
    assert client.post(SEARCH, {"q": "Test"}, csrf=False).status_code == 403


def test_responses_are_not_stored_by_browsers():
    client, _ = client_for()
    for response in _all_requests(client, make().reference):
        assert "no-store" in response["Cache-Control"]


# --- overview ---------------------------------------------------------------------------------


def test_overview_on_an_empty_database():
    client, user = client_for()
    body = client.get(OVERVIEW).json()
    zero = {"total": 0, "active": 0, "closed": 0}
    assert body["total"] == 0 and body["unassigned"] == zero and body["assignedToMe"] == zero
    assert body["retention"] == {
        "approved": False,
        "message": "No retention period approved. Nothing is deleted automatically.",
    }
    assert [s["count"] for s in body["byStatus"]] == [0, 0, 0]
    assert [f["form"] for f in body["byForm"]] == Form.values  # all six, even at zero
    assert all(f["count"] == 0 for f in body["byForm"])
    assert body["staff"] == [{"id": user.pk, "name": user.email}]


def test_overview_counts():
    client, me = client_for()
    other = make_admin("super_admin", email="boss@example.test")
    make(Form.CONTACT)
    make(Form.CONTACT, status=SubmissionStatus.IN_PROGRESS, assigned_to=me)
    make(Form.CALLBACK_REQUEST, status=SubmissionStatus.CLOSED, assigned_to=other)
    make(Form.CLASS_ENQUIRY, assigned_to=me)
    make(Form.CLASS_ENQUIRY, status=SubmissionStatus.CLOSED, assigned_to=me)
    make(Form.CLASS_ENQUIRY, status=SubmissionStatus.CLOSED)
    body = client.get(OVERVIEW).json()
    assert body["total"] == 6
    assert {s["status"]: s["count"] for s in body["byStatus"]} == {
        "new": 2,
        "in_progress": 1,
        "closed": 3,
    }
    # Closed enquiries are included in both counts, and shown separately.
    assert body["unassigned"] == {"total": 2, "active": 1, "closed": 1}
    assert body["assignedToMe"] == {"total": 3, "active": 2, "closed": 1}
    counts = {f["form"]: f["count"] for f in body["byForm"]}
    assert counts == {
        "contact": 2,
        "student_enquiry": 0,
        "parent_enquiry": 0,
        "course_enquiry": 0,
        "class_enquiry": 3,
        "callback_request": 1,
    }


def test_staff_list_has_only_active_accounts_that_may_view_enquiries():
    client, me = client_for()
    boss = make_admin("super_admin", email="boss@example.test")
    gone = make_admin("enquiry_manager", email="gone@example.test")
    gone.is_active = False
    gone.save(update_fields=["is_active"])
    for role in REFUSED:
        make_admin(role)
    ids = {row["id"] for row in client.get(OVERVIEW).json()["staff"]}
    assert ids == {me.pk, boss.pk}


# --- list: filters, sorting, pagination -------------------------------------------------------


def test_empty_list():
    client, _ = client_for()
    body = client.get(BASE).json()
    assert body == {
        "results": [],
        "page": 1,
        "pages": 1,
        "pageSize": 25,
        "total": 0,
        "sort": "newest",
    }


def test_filter_by_form_and_status():
    client, _ = client_for()
    a = make(Form.CONTACT)
    b = make(Form.CONTACT, status=SubmissionStatus.CLOSED)
    make(Form.CALLBACK_REQUEST)
    assert set(refs(client.get(BASE, data={"form": "contact"}))) == {a.reference, b.reference}
    assert refs(client.get(BASE, data={"form": "contact", "status": "closed"})) == [b.reference]


def test_filter_by_assignee_me_none_and_person():
    client, me = client_for()
    other = make_admin("super_admin", email="boss@example.test")
    mine, theirs, nobody = make(assigned_to=me), make(assigned_to=other), make()
    assert refs(client.get(BASE, data={"assigned": "me"})) == [mine.reference]
    assert refs(client.get(BASE, data={"assigned": "none"})) == [nobody.reference]
    assert refs(client.get(BASE, data={"assigned": str(other.pk)})) == [theirs.reference]


def test_filter_by_received_dates_includes_both_end_days():
    client, _ = client_for()
    tz = timezone.get_current_timezone()
    day = lambda d, h=12: datetime(2026, 12, d, h, tzinfo=tz)  # noqa: E731
    before = make(at=day(9, 23))
    first = make(at=day(10, 0))
    last = make(at=day(12, 23))
    after = make(at=day(13, 0))
    found = refs(client.get(BASE, data={"from": "2026-12-10", "to": "2026-12-12"}))
    assert set(found) == {first.reference, last.reference}
    assert before.reference not in found and after.reference not in found
    assert set(refs(client.get(BASE, data={"from": "2026-12-13"}))) >= {after.reference}
    assert refs(client.get(BASE, data={"to": "2026-12-09"})) == [before.reference]


def test_duplicate_indicator_and_filters():
    client, _ = client_for()
    first = make(mobile=MOBILE)
    second = make(Form.CALLBACK_REQUEST, mobile=MOBILE)
    by_email_a = make(email=EMAIL)
    by_email_b = make(Form.CONTACT, email=EMAIL.upper())  # email match ignores case
    alone = make(mobile="+919000000001", email="alone@example.com")
    marked = make(duplicate_of=alone)
    rows = {r["reference"]: r for r in client.get(BASE).json()["results"]}
    for s in (first, second, by_email_a, by_email_b):
        assert rows[s.reference]["possibleDuplicate"] is True
    assert rows[alone.reference]["possibleDuplicate"] is False
    assert rows[marked.reference]["duplicateOf"] == alone.reference
    possible = refs(client.get(BASE, data={"duplicates": "possible"}))
    assert set(possible) == {first.reference, second.reference, by_email_a.reference,
                             by_email_b.reference}  # fmt: skip
    assert refs(client.get(BASE, data={"duplicates": "marked"})) == [marked.reference]


def test_blank_contact_details_never_count_as_duplicates():
    client, _ = client_for()
    make(mobile="", email="")
    make(mobile="", email="")
    assert client.get(BASE, data={"duplicates": "possible"}).json()["total"] == 0


def test_sorting_by_received_date():
    client, _ = client_for()
    now = timezone.now()
    old, mid, new = make(at=now - timedelta(days=2)), make(at=now - timedelta(days=1)), make()
    assert refs(client.get(BASE)) == [new.reference, mid.reference, old.reference]
    assert refs(client.get(BASE, data={"sort": "oldest"})) == [
        old.reference,
        mid.reference,
        new.reference,
    ]


def test_pagination():
    client, _ = client_for()
    now = timezone.now()
    made = [make(at=now - timedelta(minutes=i)) for i in range(30)]
    first = client.get(BASE).json()
    assert (first["total"], first["pages"], len(first["results"])) == (30, 2, 25)
    second = client.get(BASE, data={"page": "2"}).json()
    assert [r["reference"] for r in second["results"]] == [s.reference for s in made[25:]]
    response = client.get(BASE, data={"page": "3"})
    assert response.status_code == 400 and "page" in response.json()["fields"]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"form": "parent"}, "form"),
        ({"status": "deleted"}, "status"),
        ({"assigned": "someone"}, "assigned"),
        ({"assigned": "-1"}, "assigned"),
        ({"assigned": "0"}, "assigned"),
        ({"duplicates": "yes"}, "duplicates"),
        ({"from": "22-12-2026"}, "from"),
        ({"from": "2026-02-30"}, "from"),
        ({"from": "2026-12-12", "to": "2026-12-10"}, "to"),
        ({"sort": "name"}, "sort"),
        ({"sort": "-created_at"}, "sort"),
        ({"page": "0"}, "page"),
        ({"page": "two"}, "page"),
        ({"page": "1.5"}, "page"),
        ({"ordering": "name"}, "unknown"),
        ({"mobile": MOBILE}, "unknown"),
    ],
)
def test_invalid_filters_are_refused(params, field):
    client, _ = client_for()
    response = client.get(BASE, data=params)
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "invalid" and field in body["fields"]
    assert MOBILE not in response.content.decode()  # the value is never echoed


@pytest.mark.parametrize("key", ["q", "search"])
def test_a_search_term_in_the_address_is_refused(key):
    client, _ = client_for()
    make(name="Findable Name")
    response = client.get(BASE, data={key: "Findable"})
    assert response.status_code == 400
    if key == "q":
        assert response.json()["code"] == "search_not_allowed_in_address"
    assert "Findable" not in response.content.decode()


# --- search (POST body only) ------------------------------------------------------------------


def test_search_by_reference_name_mobile_and_email():
    client, _ = client_for()
    person = make(name="Lakshmi Rao", mobile=MOBILE, email=EMAIL)
    other = make(name="Someone Else", mobile="+919000000002", email="else@example.com")

    def search(q, **filters):
        return refs(client.post(SEARCH, {"q": q, **filters}))

    assert search(person.reference) == [person.reference]
    assert search(person.reference.lower()) == [person.reference]
    assert search("lakshmi") == [person.reference]
    for written in ("+91 98765 43210", "9876543210", "09876543210", "919876543210"):
        assert search(written) == [person.reference]
    assert search(EMAIL.upper()) == [person.reference]
    assert search("parent.person@") == []  # email addresses match only whole
    assert search("Someone", form="parent_enquiry") == [other.reference]
    assert search("Someone", status="closed") == []


@pytest.mark.parametrize(
    "body", [{"q": "a"}, {"q": "x" * 101}, {"q": 12345}, {"q": ["a", "b"]}, {"page": "x"}]
)
def test_invalid_searches_are_refused(body):
    client, _ = client_for()
    assert client.post(SEARCH, body).status_code == 400


def test_a_search_body_that_is_not_an_object_is_refused():
    client, _ = client_for()
    response = client.client.post(
        SEARCH,
        data=json.dumps(["q"]),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.token,
    )
    assert response.status_code == 400


def test_get_on_search_and_post_on_list_are_not_allowed():
    client, _ = client_for()
    assert client.get(SEARCH).status_code == 405
    assert client.post(BASE, {}).status_code == 405


# --- list privacy -----------------------------------------------------------------------------


def test_list_rows_carry_no_contact_details_message_notes_or_history():
    client, user = client_for()
    s = make(
        Form.STUDENT_ENQUIRY,
        mobile=MOBILE,
        email=EMAIL,
        message=MESSAGE,
        student_name=STUDENT,
        student_class=9,
    )
    EnquiryNote.objects.create(submission=s, author=user, body="Secret internal note")
    EnquiryEvent.objects.create(submission=s, kind=EnquiryEventKind.NOTE_ADDED)
    for response in (client.get(BASE), client.post(SEARCH, {"q": "Test"})):
        text = response.content.decode()
        for value in (MOBILE, "9876543210", EMAIL, MESSAGE, STUDENT, "Secret internal note"):
            assert value not in text
        row = response.json()["results"][0]
        assert set(row) == {
            "reference",
            "form",
            "formLabel",
            "name",
            "studentClass",
            "status",
            "statusLabel",
            "assignedTo",
            "receivedAt",
            "possibleDuplicate",
            "duplicateOf",
            "privacyRequest",
        }


def test_privacy_requests_are_flagged_in_the_list():
    client, _ = client_for()
    request = make(Form.CONTACT, topic="privacy")
    ordinary = make(Form.CONTACT, topic="general")
    rows = {r["reference"]: r for r in client.get(BASE).json()["results"]}
    assert rows[request.reference]["privacyRequest"] is True
    assert rows[ordinary.reference]["privacyRequest"] is False


# --- detail -----------------------------------------------------------------------------------

EXPECTED_FIELDS = {
    Form.CONTACT: ["name", "role", "email", "mobile", "topic", "message"],
    Form.STUDENT_ENQUIRY: [
        "student_name",
        "student_class",
        "programme",
        "board",
        "subject",
        "message",
        "name",
        "mobile",
        "email",
    ],
    Form.PARENT_ENQUIRY: [
        "name",
        "mobile",
        "email",
        "student_name",
        "student_class",
        "programme",
        "board",
        "subject",
        "message",
    ],
    Form.COURSE_ENQUIRY: [
        "name",
        "role",
        "mobile",
        "email",
        "course",
        "student_class",
        "programme",
        "message",
    ],
    Form.CLASS_ENQUIRY: [
        "name",
        "role",
        "mobile",
        "email",
        "student_class",
        "programme",
        "board",
        "message",
    ],
    Form.CALLBACK_REQUEST: [
        "name",
        "mobile",
        "preferred_time",
        "student_class",
        "programme",
        "topic",
    ],
}


@pytest.mark.parametrize("form", Form.values)
def test_detail_shows_the_fields_of_each_form(form):
    client, _ = client_for()
    s = make(
        form,
        role="parent_guardian",
        mobile=MOBILE,
        email=EMAIL,
        student_name=STUDENT,
        student_class=10,
        programme="excel",
        board="cbse",
        subject="mathematics",
        course="excel-maths",
        topic="general" if form == Form.CONTACT else "fees",
        preferred_time="evening",
        message=MESSAGE,
        choice_labels={
            "board": "CBSE",
            "subject": "Mathematics",
            "course": "Excel Maths",
            "preferred_time": "Evening (4 pm to 7 pm)",
            "topic": "Fees",
            "category": "General question",
        },
        guardian_confirmed=form == Form.STUDENT_ENQUIRY,
        form_version="2026-12",
    )
    body = client.get(detail_url(s)).json()
    assert body["reference"] == s.reference and body["form"] == form
    assert body["formLabel"] == Form(form).label
    assert body["status"] == "new" and body["assignedTo"] is None
    fields = {f["key"]: f for f in body["fields"]}
    assert [f["key"] for f in body["fields"]] == EXPECTED_FIELDS[form]
    if "student_class" in fields:
        assert fields["student_class"]["display"] == "Class 10"
        assert fields["programme"]["display"] == "Excel (Classes 9–10)"
    if "board" in fields:
        assert fields["board"]["display"] == "CBSE"
    if "role" in fields:
        assert fields["role"]["display"] == "Parent/Guardian"
    if "topic" in fields:
        expected = "General question" if form == Form.CONTACT else "Fees"
        assert fields["topic"]["display"] == expected
    assert fields["mobile"]["value"] == MOBILE
    record = body["record"]
    assert record["privacyNoticeVersion"] == "draft-2026-12"
    assert record["privacyAcknowledgedAt"] == s.privacy_acknowledged_at.isoformat()
    assert record["formVersion"] == "2026-12"
    if form == Form.STUDENT_ENQUIRY:
        assert record["guardianConfirmed"] is True
    else:
        assert record["guardianConfirmed"] is None
    text = json.dumps(body)
    assert s.form_token_hash not in text and "token" not in text


def test_detail_shows_assignee_notes_history_and_duplicates():
    client, me = client_for()
    first = make(mobile=MOBILE, email=EMAIL, at=timezone.now() - timedelta(days=1))
    s = make(mobile=MOBILE, email="other@example.com", assigned_to=me, duplicate_of=first)
    third = make(Form.CONTACT, email="other@example.com", duplicate_of=s)
    EnquiryNote.objects.create(submission=s, author=me, author_email=me.email, body="Called.")
    EnquiryEvent.objects.create(
        submission=s,
        actor=me,
        actor_email=me.email,
        kind=EnquiryEventKind.STATUS_CHANGED,
        from_value="new",
        to_value="in_progress",
    )
    body = client.get(detail_url(s)).json()
    assert body["assignedTo"] == {"id": me.pk, "name": me.email, "email": me.email}
    assert body["notes"][0]["body"] == "Called." and body["notes"][0]["author"] == me.email
    assert body["history"][0] | {"occurredAt": None} == {
        "kind": "status_changed",
        "label": "Status changed",
        "from": "new",
        "to": "in_progress",
        "fields": [],
        "actor": me.email,
        "occurredAt": None,
    }
    duplicates = body["duplicates"]
    assert duplicates["duplicateOf"]["reference"] == first.reference
    assert [d["reference"] for d in duplicates["markedDuplicates"]] == [third.reference]
    possible = {d["reference"]: d["matchedOn"] for d in duplicates["possible"]}
    assert possible == {first.reference: ["mobile"], third.reference: ["email"]}
    assert duplicates["possibleTotal"] == 2
    assert MOBILE not in json.dumps(duplicates)  # matches name the field, not the value


def test_possible_duplicates_shown_are_limited():
    client, _ = client_for()
    s = make(mobile=MOBILE)
    for _ in range(admin_api.POSSIBLE_DUPLICATES_SHOWN + 3):
        make(mobile=MOBILE)
    duplicates = client.get(detail_url(s)).json()["duplicates"]
    assert len(duplicates["possible"]) == admin_api.POSSIBLE_DUPLICATES_SHOWN
    assert duplicates["possibleTotal"] == admin_api.POSSIBLE_DUPLICATES_SHOWN + 3


@pytest.mark.parametrize("reference", ["MSG-AAAAAAAA", "msg-aaaaaaaa", "1", "MSG-AAAA", "x" * 40])
def test_unknown_or_malformed_references_are_not_found_and_not_audited(reference):
    client, _ = client_for()
    make()
    response = client.get(f"{BASE}{reference}/")
    assert response.status_code == 404 and response.json()["code"] == "not_found"
    assert not AuditEvent.objects.filter(action=actions.ENQUIRY_VIEWED).exists()


def test_database_ids_do_not_open_an_enquiry():
    client, _ = client_for()
    s = make()
    assert client.get(f"{BASE}{s.pk}/").status_code == 404


# --- audit and logs ---------------------------------------------------------------------------


def test_each_detail_view_is_audited_with_the_reference_only():
    client, user = client_for()
    s = make(name="Audit Person", mobile=MOBILE, email=EMAIL, message=MESSAGE)
    client.get(detail_url(s))
    client.get(detail_url(s))
    events = AuditEvent.objects.filter(action=actions.ENQUIRY_VIEWED)
    assert events.count() == 2
    event = events.first()
    assert event.actor_id == user.pk and event.outcome == "success"
    assert event.target_type == "enquiries.submission"
    assert event.target_label == s.reference and event.changed_fields == []
    stored = json.dumps(
        list(AuditEvent.objects.values()), default=str
    )  # every column of every event
    for value in ("Audit Person", MOBILE, "9876543210", EMAIL, MESSAGE):
        assert value not in stored
    assert actions.LABELS[actions.ENQUIRY_VIEWED] == "Enquiry opened"


def test_overview_list_and_search_write_no_audit_entries_and_keep_no_search_terms():
    client, _ = client_for()
    make(name="Findable Name")
    before = AuditEvent.objects.count()
    client.get(OVERVIEW)
    client.get(BASE, data={"form": "parent_enquiry"})
    client.post(SEARCH, {"q": "Findable"})
    assert AuditEvent.objects.count() == before
    assert "Findable" not in json.dumps(list(AuditEvent.objects.values()), default=str)


def test_nothing_personal_is_logged(caplog):
    client, _ = client_for()
    s = make(name="Logged Person", mobile=MOBILE, email=EMAIL, message=MESSAGE)
    with caplog.at_level(logging.DEBUG):
        client.get(OVERVIEW)
        client.get(BASE)
        client.post(SEARCH, {"q": "Logged Person"})
        client.get(detail_url(s))
        client.get(BASE, data={"q": "Logged Person"})
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for value in ("Logged Person", MOBILE, EMAIL, MESSAGE):
        assert value not in logged


def test_reading_changes_no_enquiry_note_or_history():
    client, user = client_for()
    s = make()
    EnquiryNote.objects.create(submission=s, author=user, body="Note.")
    snapshot = list(Submission.objects.values())
    client.get(detail_url(s))
    client.get(BASE)
    client.post(SEARCH, {"q": "Test"})
    assert list(Submission.objects.values()) == snapshot
    assert EnquiryNote.objects.count() == 1 and EnquiryEvent.objects.count() == 0


@pytest.mark.parametrize("role", [r.key for r in roles.ROLES])
def test_session_flags_follow_the_permissions(role):
    client, _ = client_for(role)
    flags = client.get("/api/admin/auth/session/").json()["user"]["permissions"]
    allowed = role in ALLOWED
    assert flags["viewEnquiries"] is allowed and flags["changeEnquiries"] is allowed
