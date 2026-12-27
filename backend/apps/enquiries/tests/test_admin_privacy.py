"""Stage 4B-4: privacy requests (owner decisions P1-P10, 2026-12-22) and the
migration that adds them.

Synthetic data only, in the protected test database (conftest.py).
"""

from __future__ import annotations

import json
import logging

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.enquiries import admin_privacy
from apps.enquiries.models import (
    EnquiryEvent,
    Form,
    PrivacyRequest,
    PrivacyStatus,
    Submission,
)

from .test_admin_actions import _together, role_groups  # noqa: F401 - fixture
from .test_admin_api import make

pytestmark = pytest.mark.django_db

BASE = "/api/admin/enquiries/"
RETENTION = "No retention period approved. Nothing is deleted automatically."
OLD_MOBILE, NEW_MOBILE = "+919876543210", "+919123456780"
OLD_EMAIL, NEW_EMAIL = "old.address@example.com", "new.address@example.com"
OLD_NAME, NEW_NAME = "Old Spelling", "New Spelling"
NOTE = "Caller asked by phone; see ticket"
PRIVACY_AUDITS = {
    actions.PRIVACY_REQUEST_RECORDED,
    actions.PRIVACY_REQUEST_VERIFIED,
    actions.PRIVACY_REQUEST_DECLINED,
    actions.PRIVACY_CORRECTION_REFUSED,
    actions.DETAILS_CORRECTED,
}
RECORD = {"requester": "self", "channel": "other_channel", "reason": "incorrect_details"}


def team():
    """Two authorised people: one verifies, the other applies."""
    verifier = make_admin("enquiry_manager", email="verifier@example.test")
    applier = make_admin("super_admin", email="applier@example.test")
    return signed_in(verifier), verifier, signed_in(applier), applier


def enquiry(form: str = Form.PARENT_ENQUIRY, **extra) -> Submission:
    fields = {"name": OLD_NAME, "mobile": OLD_MOBILE, "email": OLD_EMAIL, "message": "Keep me."}
    if form in (Form.STUDENT_ENQUIRY, Form.PARENT_ENQUIRY):
        fields["student_name"] = "Old Student"
    if form == Form.CALLBACK_REQUEST:
        fields.pop("email")
    return make(form, **{**fields, **extra})


def url(s: Submission, tail: str = "") -> str:
    return f"{BASE}{s.reference}/privacy-requests/{tail}"


def recorded(client: AdminClient, s: Submission, **extra) -> int:
    response = client.post(url(s), {**RECORD, **extra})
    assert response.status_code == 201, response.content
    return PrivacyRequest.objects.filter(submission=s).latest("id").pk


def verified(client: AdminClient, s: Submission, method: str = "email_on_record") -> int:
    request_id = recorded(client, s)
    response = client.post(url(s, f"{request_id}/verify/"), {"method": method})
    assert response.status_code == 200, response.content
    return request_id


def apply(client: AdminClient, s: Submission, request_id: int, changes: dict, version=None):
    version = version or Submission.objects.get(pk=s.pk).lock_version
    return client.post(url(s, f"{request_id}/apply/"), {"changes": changes, "lockVersion": version})


def stored_text() -> str:
    """Every column of the audit log, the history and the privacy requests
    (except the staff note, which belongs on the request)."""
    requests = list(PrivacyRequest.objects.values())
    for row in requests:
        row.pop("note")
    return json.dumps(
        [list(AuditEvent.objects.values()), list(EnquiryEvent.objects.values()), requests],
        default=str,
    )


# --- the whole workflow -----------------------------------------------------------------------


def test_record_verify_and_apply_by_two_people():
    v_client, verifier, a_client, applier = team()
    s = enquiry()
    request_id = recorded(v_client, s, note=NOTE)
    body = v_client.post(url(s, f"{request_id}/verify/"), {"method": "email_on_record"}).json()
    privacy = body["privacy"]["requests"][0]
    assert privacy["status"] == "verified" and privacy["verifiedBy"] == verifier.email
    assert privacy["verificationMethod"] == "email_on_record" and privacy["verifiedAt"]
    response = apply(a_client, s, request_id, {"mobile": NEW_MOBILE, "name": NEW_NAME})
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["lockVersion"] == 2
    done = body["privacy"]["requests"][0]
    assert done["status"] == "completed" and done["completedBy"] == applier.email
    assert done["correctedFields"] == ["mobile", "name"] and done["note"] == NOTE
    s = Submission.objects.get(pk=s.pk)
    assert (s.mobile, s.name, s.email, s.message) == (NEW_MOBILE, NEW_NAME, OLD_EMAIL, "Keep me.")
    kinds = [(e.kind, e.to_value, e.fields) for e in EnquiryEvent.objects.order_by("id")]
    assert kinds == [
        ("privacy_recorded", "incorrect_details", []),
        ("privacy_verified", "email_on_record", []),
        ("corrected", "", ["mobile", "name"]),
    ]
    audit = list(
        AuditEvent.objects.filter(action__in=PRIVACY_AUDITS)
        .order_by("id")
        .values_list("action", "actor_id", "reason", "changed_fields", "target_label")
    )
    assert audit == [
        (actions.PRIVACY_REQUEST_RECORDED, verifier.pk, "incorrect_details", [], s.reference),
        (actions.PRIVACY_REQUEST_VERIFIED, verifier.pk, "email_on_record", [], s.reference),
        (
            actions.DETAILS_CORRECTED,
            applier.pk,
            "privacy_request",
            ["mobile", "name"],
            s.reference,
        ),
    ]


def test_old_and_new_values_and_the_note_are_kept_nowhere(caplog):
    v_client, _, a_client, _ = team()
    s = enquiry()
    with caplog.at_level(logging.DEBUG):
        request_id = recorded(v_client, s, note=NOTE)
        v_client.post(url(s, f"{request_id}/verify/"), {"method": "mobile_on_record"})
        apply(
            a_client,
            s,
            request_id,
            {"mobile": NEW_MOBILE, "email": NEW_EMAIL, "name": NEW_NAME, "student_name": ""},
        )
    stored = stored_text()
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for value in (
        OLD_MOBILE,
        NEW_MOBILE,
        "9876543210",
        "9123456780",
        OLD_EMAIL,
        NEW_EMAIL,
        OLD_NAME,
        NEW_NAME,
        "Old Student",
        NOTE,
    ):
        assert value not in stored, value
        assert value not in logged, value
    assert "Old Student" not in json.dumps(list(Submission.objects.values()), default=str)


# --- correctable fields (P1, P2, P3) ----------------------------------------------------------

EXPECTED = {
    Form.CONTACT: {"name": True, "mobile": False, "email": True},
    Form.STUDENT_ENQUIRY: {"name": True, "mobile": True, "email": False, "student_name": True},
    Form.PARENT_ENQUIRY: {"name": True, "mobile": True, "email": False, "student_name": False},
    Form.COURSE_ENQUIRY: {"name": True, "mobile": True, "email": False},
    Form.CLASS_ENQUIRY: {"name": True, "mobile": True, "email": False},
    Form.CALLBACK_REQUEST: {"name": True, "mobile": True},
}


@pytest.mark.parametrize("form", Form.values)
def test_each_form_offers_only_its_own_identity_and_contact_fields(form):
    fields = {f["field"]: f["required"] for f in admin_privacy.correctable_fields(form)}
    assert fields == EXPECTED[form]
    client, _ = signed_in(make_admin("enquiry_manager")), None
    body = client.get(f"{BASE}{enquiry(form).reference}/").json()
    assert {f["field"]: f["required"] for f in body["privacy"]["correctable"]} == EXPECTED[form]


@pytest.mark.parametrize("form", Form.values)
def test_every_correctable_field_can_be_corrected_on_every_form(form):
    v_client, _, a_client, _ = team()
    s = enquiry(form)
    values = {
        "name": NEW_NAME,
        "mobile": "+91 91234 56780",
        "email": NEW_EMAIL.upper(),
        "student_name": "New Student",
    }
    changes = {f: values[f] for f in EXPECTED[form]}
    request_id = verified(v_client, s, "mobile_on_record")
    assert apply(a_client, s, request_id, changes).status_code == 200
    s = Submission.objects.get(pk=s.pk)
    assert s.name == NEW_NAME and s.mobile == NEW_MOBILE  # stored the way the forms store it
    if "email" in changes:
        assert s.email == NEW_EMAIL  # lower case, as the forms store it
    if "student_name" in changes:
        assert s.student_name == "New Student"


@pytest.mark.parametrize(
    "field",
    [
        "message",
        "role",
        "student_class",
        "programme",
        "board",
        "subject",
        "course",
        "topic",
        "preferred_time",
        "reference",
        "form",
        "status",
        "created_at",
        "privacy_notice_version",
        "privacy_acknowledged_at",
        "guardian_confirmed",
        "form_version",
        "choice_labels",
        "form_token_hash",
        "assigned_to",
        "duplicate_of",
        "lock_version",
    ],
)
def test_fields_outside_the_allowlist_are_refused(field):
    v_client, _, a_client, _ = team()
    s = enquiry(Form.STUDENT_ENQUIRY, student_class=9, message="Keep me.")
    before = list(Submission.objects.filter(pk=s.pk).values())
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {field: "x", "name": NEW_NAME})
    assert response.status_code == 400 and field in response.json()["fields"]
    assert list(Submission.objects.filter(pk=s.pk).values()) == before
    assert PrivacyRequest.objects.get().status == "verified"  # still open


def test_email_cannot_be_added_to_a_form_that_does_not_collect_it():
    v_client, _, a_client, _ = team()
    s = enquiry(Form.CALLBACK_REQUEST)
    request_id = verified(v_client, s, "mobile_on_record")
    response = apply(a_client, s, request_id, {"email": NEW_EMAIL})
    assert response.status_code == 400 and Submission.objects.get(pk=s.pk).email == ""


@pytest.mark.parametrize(
    ("form", "field"),
    [
        (Form.PARENT_ENQUIRY, "email"),
        (Form.PARENT_ENQUIRY, "student_name"),
        (Form.CONTACT, "mobile"),
        (Form.CLASS_ENQUIRY, "email"),
    ],
)
def test_optional_fields_may_be_emptied(form, field):
    v_client, _, a_client, _ = team()
    s = enquiry(form)
    request_id = verified(v_client, s, "email_on_record")
    assert apply(a_client, s, request_id, {field: "  "}).status_code == 200
    assert getattr(Submission.objects.get(pk=s.pk), field) == ""


@pytest.mark.parametrize(
    ("form", "field"),
    [
        (Form.CONTACT, "name"),
        (Form.CONTACT, "email"),
        (Form.STUDENT_ENQUIRY, "mobile"),
        (Form.STUDENT_ENQUIRY, "student_name"),
        (Form.PARENT_ENQUIRY, "mobile"),
        (Form.CALLBACK_REQUEST, "name"),
    ],
)
def test_required_fields_can_never_be_emptied(form, field):
    v_client, _, a_client, _ = team()
    s = enquiry(form)
    before = getattr(s, field)
    request_id = verified(v_client, s, "mobile_on_record" if s.mobile else "email_on_record")
    response = apply(a_client, s, request_id, {field: ""})
    assert response.status_code == 400 and field in response.json()["fields"]
    assert getattr(Submission.objects.get(pk=s.pk), field) == before


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("mobile", "12345"),
        ("mobile", "+44 7700 900123"),
        ("email", "not-an-email"),
        ("email", "a@b"),
        ("name", "R2-D2"),
        ("name", "x"),
        ("name", "A" * 101),
        ("student_name", "12345"),
        ("name", 42),
        ("name", None),
        ("mobile", ["9876543210"]),
        ("email", "x" * 400 + "@example.com"),
    ],
)
def test_invalid_values_follow_the_public_form_rules(field, value):
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {field: value})
    assert response.status_code == 400 and field in response.json()["fields"]
    text = response.content.decode()
    if isinstance(value, str) and len(value) > 3:
        assert value not in text  # never echoed


def test_the_message_never_changes():
    v_client, _, a_client, _ = team()
    s = enquiry(message="Original words.")
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {"message": "Removed at the person's request"})
    assert response.status_code == 400
    assert Submission.objects.get(pk=s.pk).message == "Original words."


def test_unchanged_values_are_refused_as_no_change():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    response = apply(a_client, s, request_id, {"mobile": "98765 43210", "email": OLD_EMAIL.upper()})
    assert response.status_code == 400 and response.json()["code"] == "no_change"
    assert Submission.objects.get(pk=s.pk).lock_version == 1


@pytest.mark.parametrize(
    "body",
    [
        {"changes": {}, "lockVersion": 1},
        {"changes": [], "lockVersion": 1},
        {"changes": "name", "lockVersion": 1},
        {"lockVersion": 1},
        {"changes": {"name": NEW_NAME}},
        {"changes": {"name": NEW_NAME}, "lockVersion": "1"},
        {"changes": {"name": NEW_NAME}, "lockVersion": 1, "status": "closed"},
    ],
)
def test_malformed_corrections_are_refused(body):
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    response = a_client.post(url(s, f"{request_id}/apply/"), body)
    assert response.status_code == 400 and Submission.objects.get(pk=s.pk).name == OLD_NAME


# --- verification (P5) ------------------------------------------------------------------------


def test_only_methods_using_details_on_record_are_offered_and_accepted():
    v_client, _, _, _ = team()
    no_email = enquiry(Form.CALLBACK_REQUEST)
    body = v_client.get(f"{BASE}{no_email.reference}/").json()["privacy"]
    assert [m["value"] for m in body["verificationMethods"]] == ["mobile_on_record"]
    request_id = recorded(v_client, no_email)
    response = v_client.post(url(no_email, f"{request_id}/verify/"), {"method": "email_on_record"})
    assert response.status_code == 400
    assert PrivacyRequest.objects.get().status == "unverified"
    no_mobile = enquiry(Form.CONTACT, mobile="")
    request_id = recorded(v_client, no_mobile)
    response = v_client.post(
        url(no_mobile, f"{request_id}/verify/"), {"method": "mobile_on_record"}
    )
    assert response.status_code == 400


@pytest.mark.parametrize(
    "body",
    [
        {"method": "id_card"},
        {"method": ""},
        {},
        {"method": "email_on_record", "email": NEW_EMAIL},
        {"method": "mobile_on_record", "mobile": NEW_MOBILE},
    ],
)
def test_unapproved_methods_or_newly_supplied_details_are_refused(body):
    v_client, _, _, _ = team()
    s = enquiry()
    request_id = recorded(v_client, s)
    response = v_client.post(url(s, f"{request_id}/verify/"), body)
    assert response.status_code == 400
    assert PrivacyRequest.objects.get().status == "unverified"
    assert NEW_EMAIL not in response.content.decode()


def test_an_unverified_request_cannot_be_applied():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = recorded(v_client, s)
    response = apply(a_client, s, request_id, {"name": NEW_NAME})
    assert response.status_code == 409 and response.json()["code"] == "not_verified"
    assert Submission.objects.get(pk=s.pk).name == OLD_NAME


def test_a_request_is_verified_only_once():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    response = a_client.post(url(s, f"{request_id}/verify/"), {"method": "mobile_on_record"})
    assert response.status_code == 409 and response.json()["code"] == "request_state"


# --- two people (P4) --------------------------------------------------------------------------


def test_the_verifier_cannot_apply_and_the_refusal_is_audited():
    v_client, verifier, _, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    response = apply(v_client, s, request_id, {"name": NEW_NAME})
    assert response.status_code == 403 and response.json()["code"] == "second_person_required"
    assert Submission.objects.get(pk=s.pk).name == OLD_NAME
    assert PrivacyRequest.objects.get().status == "verified"
    refusal = AuditEvent.objects.get(action=actions.PRIVACY_CORRECTION_REFUSED)
    assert refusal.outcome == "denied" and refusal.actor_id == verifier.pk
    assert refusal.reason == "same_person_verified" and refusal.target_label == s.reference


def test_the_person_who_recorded_may_apply_if_someone_else_verified():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = recorded(a_client, s)
    v_client.post(url(s, f"{request_id}/verify/"), {"method": "email_on_record"})
    assert apply(a_client, s, request_id, {"name": NEW_NAME}).status_code == 200


# --- recording (P6, P7, P9) -------------------------------------------------------------------


def test_requests_arriving_in_a_general_contact_enquiry_name_it():
    v_client, _, _, _ = team()
    s, contact = enquiry(), make(Form.CONTACT, topic="privacy")
    body = v_client.post(
        url(s),
        {**RECORD, "channel": "general_contact", "sourceReference": contact.reference.lower()},
    ).json()
    assert body["privacy"]["requests"][0]["sourceReference"] == contact.reference


@pytest.mark.parametrize(
    "extra",
    [
        {"channel": "general_contact"},
        {"channel": "general_contact", "sourceReference": "CLS-AAAAAAAA"},
        {"channel": "other_channel", "sourceReference": "MSG-AAAAAAAA"},
        {"requester": "friend"},
        {"requester": None},
        {"channel": "email"},
        {"reason": "because"},
        {"reason": ""},
        {"note": "x" * 501},
        {"note": 5},
        {"requesterName": "Someone"},
        {"requesterMobile": NEW_MOBILE},
        {"requesterEmail": NEW_EMAIL},
    ],
)
def test_invalid_requests_and_requester_details_are_refused(extra):
    v_client, _, _, _ = team()
    s = enquiry()
    response = v_client.post(url(s), {**RECORD, **extra})
    assert response.status_code == 400
    assert not PrivacyRequest.objects.exists() and not EnquiryEvent.objects.exists()
    text = response.content.decode()
    assert NEW_MOBILE not in text and NEW_EMAIL not in text


def test_a_non_contact_enquiry_cannot_be_the_source():
    v_client, _, _, _ = team()
    s, other = enquiry(), make(Form.CLASS_ENQUIRY)
    response = v_client.post(
        url(s), {**RECORD, "channel": "general_contact", "sourceReference": other.reference}
    )
    assert response.status_code == 400 and not PrivacyRequest.objects.exists()


def test_a_note_of_500_characters_is_kept_with_the_request_only():
    v_client, _, _, _ = team()
    s = enquiry()
    request_id = recorded(v_client, s, note="n" * 500)
    assert PrivacyRequest.objects.get(pk=request_id).note == "n" * 500
    assert "n" * 500 not in stored_text()


def test_only_one_open_request_per_enquiry():
    v_client, _, a_client, _ = team()
    s = enquiry()
    first = recorded(v_client, s)
    response = v_client.post(url(s), RECORD)
    assert response.status_code == 409 and response.json()["code"] == "open_request_exists"
    v_client.post(url(s, f"{first}/verify/"), {"method": "email_on_record"})
    assert v_client.post(url(s), RECORD).status_code == 409  # verified is still open
    apply(a_client, s, first, {"name": NEW_NAME})
    assert v_client.post(url(s), RECORD).status_code == 201  # completed: a new one may start
    assert PrivacyRequest.objects.filter(submission=s).count() == 2


def test_requests_on_other_enquiries_are_separate():
    v_client, _, _, _ = team()
    a, b = enquiry(), enquiry()
    recorded(v_client, a)
    assert v_client.post(url(b), RECORD).status_code == 201
    request_on_a = PrivacyRequest.objects.get(submission=a).pk
    # A request is reached only through its own enquiry.
    response = v_client.post(url(b, f"{request_on_a}/verify/"), {"method": "email_on_record"})
    assert response.status_code == 404


# --- decline (P8) -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "reason", ["could_not_be_verified", "withdrawn", "no_change_needed", "other"]
)
def test_unverified_or_verified_requests_can_be_declined(reason):
    v_client, decliner, a_client, _ = team()
    s = enquiry()
    request_id = recorded(v_client, s)
    body = v_client.post(url(s, f"{request_id}/decline/"), {"reason": reason}).json()
    request = body["privacy"]["requests"][0]
    assert request["status"] == "declined" and request["declineReason"] == reason
    assert request["declinedBy"] == decliner.email and request["declinedAt"]
    assert Submission.objects.filter(pk=s.pk).exists()  # nothing deleted
    assert apply(a_client, s, request_id, {"name": NEW_NAME}).status_code == 409
    event = EnquiryEvent.objects.latest("id")
    assert (event.kind, event.to_value) == ("privacy_declined", reason)
    assert AuditEvent.objects.get(action=actions.PRIVACY_REQUEST_DECLINED).reason == reason
    second = verified(v_client, s)
    assert v_client.post(url(s, f"{second}/decline/"), {"reason": reason}).status_code == 200


@pytest.mark.parametrize("body", [{"reason": "spam"}, {"reason": ""}, {}, {"reason": None}])
def test_a_decline_needs_an_approved_reason(body):
    v_client, _, _, _ = team()
    s = enquiry()
    request_id = recorded(v_client, s)
    assert v_client.post(url(s, f"{request_id}/decline/"), body).status_code == 400
    assert PrivacyRequest.objects.get().status == "unverified"


def test_finished_requests_cannot_be_declined_or_reused():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    apply(a_client, s, request_id, {"name": NEW_NAME})
    for step, body in (
        ("decline/", {"reason": "other"}),
        ("verify/", {"method": "email_on_record"}),
    ):
        response = v_client.post(url(s, f"{request_id}/{step}"), body)
        assert response.status_code == 409
    assert apply(v_client, s, request_id, {"name": "Third Name"}).status_code == 409


def test_the_database_insists_on_a_method_and_a_decline_reason():
    s = enquiry()
    for status in ("verified", "completed", "declined"):
        with pytest.raises(IntegrityError), transaction.atomic():
            PrivacyRequest.objects.create(
                submission=s, requester="self", channel="other_channel", reason="other",
                status=status,
            )  # fmt: skip
    with pytest.raises(IntegrityError), transaction.atomic():
        PrivacyRequest.objects.create(
            submission=s, requester="robot", channel="other_channel", reason="other"
        )
    with pytest.raises(RuntimeError):
        PrivacyRequest.objects.create(
            submission=s, requester="self", channel="other_channel", reason="other"
        ).delete()


# --- concurrency and versions -----------------------------------------------------------------


def test_a_stale_enquiry_version_is_refused():
    v_client, _, a_client, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    v_client.post(f"{BASE}{s.reference}/status/", {"status": "closed", "lockVersion": 1})
    response = apply(a_client, s, request_id, {"name": NEW_NAME}, version=1)
    assert response.status_code == 409 and response.json()["code"] == "edit_conflict"
    assert response.json()["lockVersion"] == 2
    assert Submission.objects.get(pk=s.pk).name == OLD_NAME
    assert PrivacyRequest.objects.get().status == "verified"


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("role_groups")
def test_simultaneous_corrections_never_overwrite_each_other():
    v_client, _, a_client, _ = team()
    third = signed_in(make_admin("super_admin", email="third@example.test"))
    for round_ in range(3):
        s = enquiry()
        request_id = verified(v_client, s)
        responses = _together(
            lambda s=s, r=request_id: a_client.post(
                url(s, f"{r}/apply/"), {"changes": {"name": "First Writer"}, "lockVersion": 1}
            ),
            lambda s=s, r=request_id: third.post(
                url(s, f"{r}/apply/"), {"changes": {"name": "Second Writer"}, "lockVersion": 1}
            ),
        )
        assert sorted(r.status_code for r in responses) == [200, 409], round_
        s = Submission.objects.get(pk=s.pk)
        assert s.lock_version == 2 and s.name in ("First Writer", "Second Writer")
        assert EnquiryEvent.objects.filter(submission=s, kind="corrected").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("role_groups")
def test_simultaneous_recordings_leave_one_open_request():
    one = signed_in(make_admin("enquiry_manager", email="one@example.test"))
    two = signed_in(make_admin("super_admin", email="two@example.test"))
    s = enquiry()
    responses = _together(lambda: one.post(url(s), RECORD), lambda: two.post(url(s), RECORD))
    assert sorted(r.status_code for r in responses) == [201, 409]
    assert PrivacyRequest.objects.filter(submission=s, status__in=["unverified"]).count() == 1


# --- access -----------------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["publisher", "editor", "viewer"])
def test_other_roles_cannot_use_any_privacy_step(role):
    v_client, _, _, _ = team()
    s = enquiry()
    request_id = verified(v_client, s)
    client = signed_in(make_admin(role))
    for path, body in (
        (url(s), RECORD),
        (url(s, f"{request_id}/verify/"), {"method": "email_on_record"}),
        (url(s, f"{request_id}/decline/"), {"reason": "other"}),
        (url(s, f"{request_id}/apply/"), {"changes": {"name": NEW_NAME}, "lockVersion": 1}),
    ):
        response = client.post(path, body)
        assert response.status_code == 403 and s.reference not in response.content.decode()
    assert Submission.objects.get(pk=s.pk).name == OLD_NAME
    assert PrivacyRequest.objects.get().status == "verified"


def test_signed_out_and_csrf_less_requests_are_refused():
    v_client, _, _, _ = team()
    s = enquiry()
    assert AdminClient().post(url(s), RECORD).status_code in (401, 403)
    assert v_client.post(url(s), RECORD, csrf=False).status_code == 403
    assert not PrivacyRequest.objects.exists()


def test_a_session_without_mfa_cannot_record():
    v_client, _, _, _ = team()
    store = v_client.session()
    store["adm_mfa"] = "none"
    store.save()
    assert v_client.post(url(enquiry()), RECORD).status_code == 401


def test_privacy_requests_never_appear_in_the_list_or_search():
    v_client, _, _, _ = team()
    s = enquiry()
    recorded(v_client, s, note="Listed note text")
    for response in (v_client.get(BASE), v_client.post(BASE + "search/", {"q": s.reference})):
        text = response.content.decode()
        assert "Listed note text" not in text and "privacy_requests" not in text


# --- retention and the migration --------------------------------------------------------------


def test_the_retention_message_is_exact_everywhere():
    assert admin_privacy.RETENTION_MESSAGE == RETENTION
    client = signed_in(make_admin("enquiry_manager"))
    assert client.get(BASE + "overview/").json()["retention"]["message"] == RETENTION
    assert client.get(f"{BASE}{enquiry().reference}/").json()["privacy"]["retention"] == RETENTION


@pytest.mark.django_db(transaction=True)
def test_rollback_of_0007_and_reapply():
    try:
        call_command("migrate", "enquiries", "0006", verbosity=0)
        assert "enquiries_privacyrequest" not in connection.introspection.table_names()
    finally:
        call_command("migrate", verbosity=0)
    assert "enquiries_privacyrequest" in connection.introspection.table_names()


@pytest.mark.django_db(transaction=True)
def test_rollback_never_drops_privacy_requests():
    s = enquiry()
    PrivacyRequest.objects.create(
        submission=s, requester="self", channel="other_channel", reason="other"
    )
    try:
        with pytest.raises(RuntimeError, match="Rollback of enquiries.0007 stopped"):
            call_command("migrate", "enquiries", "0006", verbosity=0)
        assert PrivacyRequest.objects.count() == 1
    finally:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM enquiries_privacyrequest")
            cursor.execute("DELETE FROM enquiries_submission")
        call_command("migrate", verbosity=0)
    assert PrivacyStatus.values == ["unverified", "verified", "completed", "declined"]
