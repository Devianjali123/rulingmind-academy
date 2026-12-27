"""Stage 4B-3: enquiry handling actions (status, assignee, notes, duplicates),
their history and audit entries, and protection against lost updates.

Synthetic data only, in the protected test database (conftest.py).
"""

from __future__ import annotations

import json
import logging
import threading

import pytest
from django.contrib.auth.models import Group, Permission
from django.db import connection

from apps.accounts import roles
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.enquiries import admin_actions
from apps.enquiries.models import (
    EnquiryEvent,
    EnquiryEventKind,
    EnquiryNote,
    Form,
    Submission,
    SubmissionStatus,
)

from .test_admin_api import EMAIL, MESSAGE, MOBILE, STUDENT, make

pytestmark = pytest.mark.django_db

BASE = "/api/admin/enquiries/"
ALLOWED = ["super_admin", "enquiry_manager"]
REFUSED = ["publisher", "editor", "viewer"]
ACTION_AUDITS = {
    actions.ENQUIRY_STATUS_CHANGED,
    actions.ENQUIRY_ASSIGNED,
    actions.ENQUIRY_NOTE_ADDED,
    actions.ENQUIRY_DUPLICATE_MARKED,
    actions.ENQUIRY_DUPLICATE_CLEARED,
}


def url(s: Submission | str, action: str) -> str:
    reference = s if isinstance(s, str) else s.reference
    return f"{BASE}{reference}/{action}/"


def client_for(role: str = "enquiry_manager", **extra):
    user = make_admin(role, **extra)
    return signed_in(user), user


def fresh(s: Submission) -> Submission:
    return Submission.objects.get(pk=s.pk)


def personal(s: Submission) -> tuple[str, ...]:
    return tuple(v for v in (s.name, s.mobile, s.email, s.message, s.student_name) if v)


def sample(**extra) -> Submission:
    return make(
        Form.STUDENT_ENQUIRY,
        name="Private Parent",
        mobile=MOBILE,
        email=EMAIL,
        message=MESSAGE,
        student_name=STUDENT,
        **extra,
    )


def all_changes(client: AdminClient, s: Submission, staff_id: int, other: Submission) -> list:
    return [
        client.post(url(s, "status"), {"status": "closed", "lockVersion": 1}),
        client.post(url(s, "assignee"), {"assignee": staff_id, "lockVersion": 1}),
        client.post(url(s, "notes"), {"body": "A note."}),
        client.post(url(s, "duplicate"), {"duplicateOf": other.reference, "lockVersion": 1}),
    ]


# --- who may change ---------------------------------------------------------------------------


@pytest.mark.parametrize("role", ALLOWED)
def test_super_admin_and_enquiry_manager_can_make_every_change(role):
    client, user = client_for(role)
    s, other = sample(), make()
    responses = all_changes(client, s, user.pk, other)
    assert [r.status_code for r in responses] == [200, 409, 201, 409]  # 409: version moved on
    s = fresh(s)
    assert s.status == "closed" and s.lock_version == 2 and s.notes.count() == 1
    version = 2
    assert (
        client.post(url(s, "assignee"), {"assignee": user.pk, "lockVersion": version}).status_code
        == 200
    )
    assert (
        client.post(
            url(s, "duplicate"), {"duplicateOf": other.reference, "lockVersion": version + 1}
        ).status_code
        == 200
    )
    s = fresh(s)
    assert (s.assigned_to_id, s.duplicate_of_id, s.lock_version) == (user.pk, other.pk, 4)


@pytest.mark.parametrize("role", REFUSED)
def test_roles_without_enquiry_access_cannot_change_anything(role):
    client, user = client_for(role)
    manager = make_admin("enquiry_manager", email="em@example.test")
    s, other = sample(), make()
    for response in all_changes(client, s, manager.pk, other):
        assert response.status_code == 403 and response.json()["code"] == "forbidden"
        assert s.reference not in response.content.decode()
    s = fresh(s)
    assert (s.status, s.assigned_to_id, s.duplicate_of_id, s.lock_version) == ("new", None, None, 1)
    assert not EnquiryNote.objects.exists() and not EnquiryEvent.objects.exists()
    assert AuditEvent.objects.filter(actor=user, action=actions.ACCESS_DENIED).count() == 4
    assert not AuditEvent.objects.filter(action__in=ACTION_AUDITS).exists()


def test_signed_out_requests_change_nothing():
    s, other = sample(), make()
    manager = make_admin("enquiry_manager", email="em@example.test")
    for response in all_changes(AdminClient(), s, manager.pk, other):
        assert response.status_code in (401, 403)
    assert fresh(s).lock_version == 1 and not EnquiryNote.objects.exists()


def test_an_inactive_account_is_signed_out_and_changes_nothing():
    client, user = client_for()
    user.is_active = False
    user.save(update_fields=["is_active"])
    s = sample()
    assert client.post(url(s, "status"), {"status": "closed", "lockVersion": 1}).status_code == 401
    assert fresh(s).status == "new"


def test_a_session_without_mfa_changes_nothing():
    client, _ = client_for()
    store = client.session()
    store["adm_mfa"] = "none"
    store.save()
    s = sample()
    assert client.post(url(s, "notes"), {"body": "A note."}).status_code == 401
    assert not EnquiryNote.objects.exists()


def test_changes_need_the_csrf_token():
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "status"), {"status": "closed", "lockVersion": 1}, csrf=False)
    assert response.status_code == 403 and fresh(s).status == "new"


@pytest.mark.parametrize("action", ["status", "assignee", "notes", "duplicate"])
def test_only_post_is_accepted(action):
    client, _ = client_for()
    s = sample()
    assert client.get(url(s, action)).status_code == 405
    assert client.patch(url(s, action), {}).status_code == 405
    assert client.client.delete(url(s, action), HTTP_X_CSRFTOKEN=client.token).status_code == 405


@pytest.mark.parametrize("reference", ["MSG-AAAAAAAA", "msg-aaaaaaaa", "1"])
def test_unknown_enquiries_are_not_found(reference):
    client, _ = client_for()
    make()
    response = client.post(url(reference, "status"), {"status": "closed", "lockVersion": 1})
    assert response.status_code == 404
    assert client.post(url(reference, "notes"), {"body": "A note."}).status_code == 404
    assert not AuditEvent.objects.filter(action__in=ACTION_AUDITS).exists()


def test_a_database_id_is_not_an_enquiry_address():
    client, _ = client_for()
    s = sample()
    assert client.post(url(str(s.pk), "notes"), {"body": "A note."}).status_code == 404


# --- status -----------------------------------------------------------------------------------


def test_status_change_returns_the_enquiry_and_records_history_and_audit():
    client, user = client_for()
    s = sample()
    response = client.post(url(s, "status"), {"status": "in_progress", "lockVersion": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "in_progress" and body["lockVersion"] == 2
    assert body["history"][-1]["kind"] == "status_changed"
    event = EnquiryEvent.objects.get()
    assert (event.from_value, event.to_value, event.fields) == ("new", "in_progress", ["status"])
    assert event.actor_id == user.pk and event.actor_email == user.email
    audit = AuditEvent.objects.get(action=actions.ENQUIRY_STATUS_CHANGED)
    assert audit.actor_id == user.pk and audit.target_label == s.reference
    assert audit.changed_fields == ["status"] and audit.reason == "new_to_in_progress"
    assert not AuditEvent.objects.filter(action=actions.ENQUIRY_VIEWED).exists()


@pytest.mark.parametrize(
    "body",
    [
        {"status": "deleted", "lockVersion": 1},
        {"status": "", "lockVersion": 1},
        {"status": None, "lockVersion": 1},
        {"status": ["closed"], "lockVersion": 1},
        {"status": "closed"},
        {"status": "closed", "lockVersion": "1"},
        {"status": "closed", "lockVersion": 0},
        {"status": "closed", "lockVersion": True},
        {"status": "closed", "lockVersion": 1, "assigned_to": 1},
    ],
)
def test_invalid_status_requests_are_refused(body):
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "status"), body)
    assert response.status_code == 400 and response.json()["code"] == "invalid"
    assert fresh(s).status == "new" and fresh(s).lock_version == 1
    assert not EnquiryEvent.objects.exists()


def test_setting_the_same_status_is_refused_without_changes():
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "status"), {"status": "new", "lockVersion": 1})
    assert response.status_code == 400 and response.json()["code"] == "no_change"
    assert fresh(s).lock_version == 1 and not EnquiryEvent.objects.exists()


def test_every_status_can_be_reached_from_every_other():
    client, _ = client_for()
    s = sample()
    version = 1
    for target in ["closed", "new", "in_progress", "closed", "in_progress", "new"]:
        response = client.post(url(s, "status"), {"status": target, "lockVersion": version})
        assert response.status_code == 200
        version += 1
    assert fresh(s).lock_version == 7 and EnquiryEvent.objects.count() == 6


# --- assignment -------------------------------------------------------------------------------


def test_assign_reassign_and_unassign():
    client, me = client_for()
    boss = make_admin("super_admin", email="boss@example.test")
    s = sample()
    body = client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 1}).json()
    assert body["assignedTo"] == {"id": me.pk, "name": me.email, "email": me.email}
    client.post(url(s, "assignee"), {"assignee": boss.pk, "lockVersion": 2})
    body = client.post(url(s, "assignee"), {"assignee": None, "lockVersion": 3}).json()
    assert body["assignedTo"] is None and body["lockVersion"] == 4
    history = [(e.kind, e.from_value, e.to_value) for e in EnquiryEvent.objects.all()]
    assert history == [
        ("assigned", "", me.email),
        ("assigned", me.email, boss.email),
        ("unassigned", boss.email, ""),
    ]
    reasons = list(
        AuditEvent.objects.filter(action=actions.ENQUIRY_ASSIGNED)
        .order_by("id")
        .values_list("reason", "changed_fields")
    )
    assert reasons == [
        ("assigned", ["assigned_to"]),
        ("reassigned", ["assigned_to"]),
        ("unassigned", ["assigned_to"]),
    ]


@pytest.mark.parametrize("target", ["publisher", "editor", "viewer", "inactive", "no_role"])
def test_unauthorised_assignees_are_refused(target):
    client, _ = client_for()
    if target == "inactive":
        user = make_admin("enquiry_manager", email="gone@example.test")
        user.is_active = False
        user.save(update_fields=["is_active"])
    elif target == "no_role":
        user = make_admin("enquiry_manager", email="norole@example.test")
        user.groups.clear()
    else:
        user = make_admin(target)
    s = sample()
    response = client.post(url(s, "assignee"), {"assignee": user.pk, "lockVersion": 1})
    assert response.status_code == 400 and "assignee" in response.json()["fields"]
    assert fresh(s).assigned_to_id is None and fresh(s).lock_version == 1


def test_an_account_holding_two_roles_is_not_an_assignee():
    client, _ = client_for()
    user = make_admin("enquiry_manager", email="two@example.test")
    user.groups.add(Group.objects.get(name="Publisher"))
    s = sample()
    response = client.post(url(s, "assignee"), {"assignee": user.pk, "lockVersion": 1})
    assert response.status_code == 400


@pytest.mark.parametrize("value", [0, -1, 999999, "1", True, 1.5, [1]])
def test_malformed_or_unknown_assignees_are_refused(value):
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "assignee"), {"assignee": value, "lockVersion": 1})
    assert response.status_code == 400
    assert client.post(url(s, "assignee"), {"lockVersion": 1}).status_code == 400


def test_assigning_the_same_person_again_changes_nothing():
    client, me = client_for()
    s = sample(assigned_to=None)
    client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 1})
    response = client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 2})
    assert response.status_code == 400 and response.json()["code"] == "no_change"
    response = client.post(url(make(), "assignee"), {"assignee": None, "lockVersion": 1})
    assert response.json()["code"] == "no_change"


def test_assignment_never_changes_roles_or_permissions():
    client, me = client_for()
    other = make_admin("super_admin", email="boss@example.test")
    before = {u.pk: set(u.groups.values_list("name", flat=True)) for u in (me, other)}
    client.post(url(sample(), "assignee"), {"assignee": other.pk, "lockVersion": 1})
    after = {u.pk: set(u.groups.values_list("name", flat=True)) for u in (me, other)}
    assert before == after


# --- notes ------------------------------------------------------------------------------------


def test_notes_are_added_in_order_with_author_and_time():
    client, me = client_for()
    s = sample()
    first = client.post(url(s, "notes"), {"body": "  First note.  "})
    assert first.status_code == 201
    client.post(url(s, "notes"), {"body": "Second\r\n\r\n\r\nnote."})
    notes = client.get(f"{BASE}{s.reference}/").json()["notes"]
    assert [n["body"] for n in notes] == ["First note.", "Second\n\nnote."]
    assert all(n["author"] == me.email and n["createdAt"] for n in notes)
    s = fresh(s)
    assert s.lock_version == 1  # a note overwrites nothing, so the version stays
    assert [e.kind for e in EnquiryEvent.objects.all()] == ["note_added", "note_added"]
    audits = AuditEvent.objects.filter(action=actions.ENQUIRY_NOTE_ADDED)
    assert audits.count() == 2 and all(a.changed_fields == ["notes"] for a in audits)
    stored = json.dumps(list(AuditEvent.objects.values()), default=str)
    stored += json.dumps(list(EnquiryEvent.objects.values()), default=str)
    assert "First note" not in stored and "Second" not in stored


@pytest.mark.parametrize(
    "body",
    [
        {"body": ""},
        {"body": "   \n\t  "},
        {"body": "\u200b\u0000"},
        {"body": None},
        {"body": 42},
        {},
        {"body": "x" * (admin_actions.NOTE_MAX + 1)},
        {"body": "x" * 10_000},
        {"body": "Fine.", "lockVersion": 1},
    ],
)
def test_empty_too_long_or_malformed_notes_are_refused(body):
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "notes"), body)
    assert response.status_code == 400
    assert not EnquiryNote.objects.exists() and not EnquiryEvent.objects.exists()


def test_a_note_of_the_maximum_length_is_accepted():
    client, _ = client_for()
    response = client.post(url(sample(), "notes"), {"body": "x" * admin_actions.NOTE_MAX})
    assert response.status_code == 201


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_notes_and_history_cannot_be_edited_or_deleted_through_the_api(method):
    client, _ = client_for()
    s = sample()
    client.post(url(s, "notes"), {"body": "Keep me."})
    note = EnquiryNote.objects.get()
    call = getattr(client.client, method)
    for path in (
        url(s, "notes"),
        f"{url(s, 'notes')}{note.pk}/",
        f"{BASE}{s.reference}/history/",
        f"{BASE}{s.reference}/",
    ):
        response = call(
            path,
            data=json.dumps({"body": "Changed."}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.token,
        )
        assert response.status_code in (404, 405)
    assert EnquiryNote.objects.get().body == "Keep me." and EnquiryEvent.objects.count() == 1
    assert Submission.objects.filter(pk=s.pk).exists()


def test_notes_never_appear_in_the_list_or_search():
    client, _ = client_for()
    s = sample()
    client.post(url(s, "notes"), {"body": "Very private note"})
    for response in (client.get(BASE), client.post(BASE + "search/", {"q": s.reference})):
        assert "Very private note" not in response.content.decode()


# --- duplicates -------------------------------------------------------------------------------


def test_mark_correct_and_clear_a_duplicate():
    client, _ = client_for()
    original, better, s = make(mobile=MOBILE), make(email=EMAIL), sample()
    body = client.post(
        url(s, "duplicate"), {"duplicateOf": original.reference.lower(), "lockVersion": 1}
    ).json()
    assert body["duplicates"]["duplicateOf"]["reference"] == original.reference
    client.post(url(s, "duplicate"), {"duplicateOf": better.reference, "lockVersion": 2})
    body = client.post(url(s, "duplicate"), {"duplicateOf": None, "lockVersion": 3}).json()
    assert body["duplicates"]["duplicateOf"] is None
    history = [(e.kind, e.from_value, e.to_value) for e in EnquiryEvent.objects.all()]
    assert history == [
        ("marked_duplicate", "", original.reference),
        ("marked_duplicate", original.reference, better.reference),
        ("duplicate_cleared", better.reference, ""),
    ]
    audit = list(
        AuditEvent.objects.filter(action__in=ACTION_AUDITS)
        .order_by("id")
        .values_list("action", "reason", "changed_fields")
    )
    assert audit == [
        (actions.ENQUIRY_DUPLICATE_MARKED, "marked", ["duplicate_of"]),
        (actions.ENQUIRY_DUPLICATE_MARKED, "corrected", ["duplicate_of"]),
        (actions.ENQUIRY_DUPLICATE_CLEARED, "", ["duplicate_of"]),
    ]
    # Never merged, never deleted, nothing else changed.
    assert Submission.objects.count() == 3
    for record in (original, better):
        assert fresh(record).duplicate_of_id is None and fresh(record).lock_version == 1
    assert fresh(s).status == "new"


@pytest.mark.parametrize(
    "value",
    ["", "   ", "CLS-AAAA", "not a reference", 42, ["CLS-AAAAAAAA"], "CLS-OOOOOOOO"],
)
def test_malformed_duplicate_targets_are_refused(value):
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "duplicate"), {"duplicateOf": value, "lockVersion": 1})
    assert response.status_code == 400 and "duplicateOf" in response.json()["fields"]
    assert fresh(s).duplicate_of_id is None


def test_a_missing_target_enquiry_is_refused():
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "duplicate"), {"duplicateOf": "CLS-AAAAAAAA", "lockVersion": 1})
    assert response.status_code == 400 and fresh(s).duplicate_of_id is None
    assert client.post(url(s, "duplicate"), {"lockVersion": 1}).status_code == 400


def test_an_enquiry_cannot_be_its_own_duplicate():
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "duplicate"), {"duplicateOf": s.reference, "lockVersion": 1})
    assert response.status_code == 400 and fresh(s).duplicate_of_id is None


def test_circular_and_chained_duplicate_links_are_refused():
    client, _ = client_for()
    a, b, c = make(), make(), make()
    assert (
        client.post(url(a, "duplicate"), {"duplicateOf": b.reference, "lockVersion": 1}).status_code
        == 200
    )
    # B -> A would close a circle.
    response = client.post(url(b, "duplicate"), {"duplicateOf": a.reference, "lockVersion": 1})
    assert response.status_code == 400 and "circular" in response.json()["fields"]["duplicateOf"][0]
    # C -> A: A is itself a duplicate; choose the original (B).
    response = client.post(url(c, "duplicate"), {"duplicateOf": a.reference, "lockVersion": 1})
    assert response.status_code == 400
    # B -> C: others are marked against B.
    response = client.post(url(b, "duplicate"), {"duplicateOf": c.reference, "lockVersion": 1})
    assert response.status_code == 400
    assert (
        client.post(url(c, "duplicate"), {"duplicateOf": b.reference, "lockVersion": 1}).status_code
        == 200
    )
    links = dict(Submission.objects.values_list("reference", "duplicate_of__reference"))
    assert links == {a.reference: b.reference, b.reference: None, c.reference: b.reference}


def test_duplicate_history_and_audit_hold_no_contact_values():
    client, _ = client_for()
    original, s = make(mobile=MOBILE, email=EMAIL), sample()
    client.post(url(s, "duplicate"), {"duplicateOf": original.reference, "lockVersion": 1})
    stored = json.dumps(list(AuditEvent.objects.values()), default=str)
    stored += json.dumps(list(EnquiryEvent.objects.values()), default=str)
    for value in (*personal(s), "9876543210"):
        assert value not in stored


# --- lost-update protection -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("action", "body"),
    [
        ("status", {"status": "closed"}),
        ("assignee", {"assignee": None}),
        ("duplicate", {"duplicateOf": None}),
    ],
)
def test_a_stale_version_is_refused_with_the_current_number(action, body):
    client, me = client_for()
    s = sample()
    client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 1})  # now version 2
    response = client.post(url(s, action), {**body, "lockVersion": 1})
    assert response.status_code == 409
    assert response.json()["code"] == "edit_conflict" and response.json()["lockVersion"] == 2
    assert fresh(s).lock_version == 2 and EnquiryEvent.objects.count() == 1


def test_a_future_version_is_refused_too():
    client, _ = client_for()
    s = sample()
    response = client.post(url(s, "status"), {"status": "closed", "lockVersion": 5})
    assert response.status_code == 409 and fresh(s).status == "new"


@pytest.fixture
def role_groups():
    """Transactional tests empty the test database between tests, including
    the role groups that migration accounts.0003 creates; put them back."""
    for role in roles.ROLES:
        group, _ = Group.objects.get_or_create(name=role.name)
        for name in role.permissions:
            app_label, codename = name.split(".")
            found = Permission.objects.filter(
                content_type__app_label=app_label, codename=codename
            ).first()
            if found is not None:
                group.permissions.add(found)


def _together(*calls) -> list:
    """Run the calls at the same moment, each in its own thread and database
    connection; return their responses."""
    barrier = threading.Barrier(len(calls))
    results: list = [None] * len(calls)

    def run(index, call):
        try:
            barrier.wait()
            results[index] = call()
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i, c)) for i, c in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    return results


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("role_groups")
def test_simultaneous_changes_never_overwrite_each_other():
    one, _ = client_for("enquiry_manager")
    two, _ = client_for("super_admin")
    for round_ in range(5):
        s = sample()
        responses = _together(
            lambda s=s: one.post(url(s, "status"), {"status": "closed", "lockVersion": 1}),
            lambda s=s: two.post(url(s, "status"), {"status": "in_progress", "lockVersion": 1}),
        )
        codes = sorted(r.status_code for r in responses)
        assert codes == [200, 409], round_
        winner = next(r for r in responses if r.status_code == 200).json()["status"]
        s = fresh(s)
        assert s.status == winner and s.lock_version == 2
        assert EnquiryEvent.objects.filter(submission=s).count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("role_groups")
def test_simultaneous_opposite_duplicate_links_never_make_a_circle():
    one, _ = client_for("enquiry_manager")
    two, _ = client_for("super_admin")
    for _round in range(5):
        a, b = make(), make()
        responses = _together(
            lambda a=a, b=b: one.post(
                url(a, "duplicate"), {"duplicateOf": b.reference, "lockVersion": 1}
            ),
            lambda a=a, b=b: two.post(
                url(b, "duplicate"), {"duplicateOf": a.reference, "lockVersion": 1}
            ),
        )
        assert sorted(r.status_code for r in responses) == [200, 400]
        a, b = fresh(a), fresh(b)
        assert (a.duplicate_of_id is None) != (b.duplicate_of_id is None)  # exactly one link


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("role_groups")
def test_simultaneous_notes_are_all_kept():
    one, _ = client_for("enquiry_manager")
    two, _ = client_for("super_admin")
    s = sample()
    responses = _together(
        lambda: one.post(url(s, "notes"), {"body": "From one."}),
        lambda: two.post(url(s, "notes"), {"body": "From two."}),
    )
    assert [r.status_code for r in responses] == [201, 201]
    assert sorted(EnquiryNote.objects.values_list("body", flat=True)) == ["From one.", "From two."]


# --- responses and logs -----------------------------------------------------------------------


def test_errors_never_echo_submitted_values():
    client, _ = client_for()
    s = sample()
    for action, body in (
        ("status", {"status": MOBILE, "lockVersion": 1}),
        ("assignee", {"assignee": MOBILE, "lockVersion": 1}),
        ("duplicate", {"duplicateOf": EMAIL, "lockVersion": 1}),
        ("notes", {"body": MESSAGE * 100}),
    ):
        text = client.post(url(s, action), body).content.decode()
        assert MOBILE not in text and EMAIL not in text and MESSAGE not in text


def test_nothing_personal_is_logged(caplog):
    client, me = client_for()
    original, s = make(mobile=MOBILE), sample()
    with caplog.at_level(logging.DEBUG):
        client.post(url(s, "status"), {"status": "closed", "lockVersion": 1})
        client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 2})
        client.post(url(s, "notes"), {"body": "Logged note text"})
        client.post(url(s, "duplicate"), {"duplicateOf": original.reference, "lockVersion": 3})
        client.post(url(s, "status"), {"status": "closed", "lockVersion": 1})  # a conflict
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for value in (*personal(s), "Logged note text", "9876543210"):
        assert value not in logged


def test_action_audit_entries_hold_only_the_reference_and_field_names():
    client, me = client_for()
    original, s = make(), sample()
    client.post(url(s, "status"), {"status": "closed", "lockVersion": 1})
    client.post(url(s, "assignee"), {"assignee": me.pk, "lockVersion": 2})
    client.post(url(s, "notes"), {"body": "Note."})
    client.post(url(s, "duplicate"), {"duplicateOf": original.reference, "lockVersion": 3})
    events = AuditEvent.objects.filter(action__in=ACTION_AUDITS)
    assert events.count() == 4
    for event in events:
        assert event.target_type == "enquiries.submission"
        assert event.target_id == str(s.pk) and event.target_label == s.reference
        assert event.actor_id == me.pk and event.outcome == "success"
    stored = json.dumps(list(events.values()), default=str)
    for value in (*personal(s), "Note.", original.reference):
        assert value not in stored
    assert all(action in actions.LABELS for action in ACTION_AUDITS)


def test_the_status_values_are_unchanged():
    assert SubmissionStatus.values == ["new", "in_progress", "closed"]
    assert {k for k, _ in EnquiryEventKind.choices} >= {
        "status_changed",
        "assigned",
        "unassigned",
        "note_added",
        "marked_duplicate",
        "duplicate_cleared",
    }
