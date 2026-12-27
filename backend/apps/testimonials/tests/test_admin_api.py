"""Stage 5-2: the testimonial Admin API and workflow.

Synthetic data only, in the protected test database; every row made here is
removed after its test. Nothing touches the development database.
"""

from __future__ import annotations

import datetime as dt

import pytest
from django.utils import timezone

from apps.academics.models import Programme
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.testimonials import claims, display
from apps.testimonials.models import RevisionAction, Status, Testimonial

pytestmark = pytest.mark.django_db

BASE = "/api/admin/testimonials/"
TEXT = "The classes were clear and the teachers explained every step patiently."
CONSENT = {
    "consentGivenBy": "self",
    "consentGiverName": "Synthetic Person",
    "consentDate": "2026-12-01",
    "consentMethod": "email",
    "consentProofReference": "Synthetic proof folder",
    "consentScope": "Synthetic scope",
}


def payload(**extra) -> dict:
    return {
        "personName": "Synthetic Person",
        "nameDisplay": "first_name_initial",
        "personRole": "student",
        "text": TEXT,
        **extra,
    }


def url(t, action: str = "") -> str:
    reference = t if isinstance(t, str) else t["reference"]
    return f"{BASE}{reference}/" + (f"{action}/" if action else "")


@pytest.fixture
def editor():
    return signed_in(make_admin("editor", email="editor@example.test"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher", email="publisher@example.test"))


def create(client, **extra) -> dict:
    response = client.post(BASE + "create/", payload(**extra))
    assert response.status_code == 201, response.content
    return response.json()


def act(client, t: dict, action: str, expect: int = 200, **body) -> dict:
    body.setdefault("lockVersion", t["lockVersion"])
    if action == "publish":  # the reviewer's T8 confirmation; tests below omit it on purpose
        body.setdefault("confirmNoClaims", True)
    response = client.post(url(t, action), body)
    assert response.status_code == expect, (action, response.status_code, response.content)
    return response.json()


def ready(editor, **extra) -> dict:
    """A testimonial with complete consent, sent for review by the editor."""
    return act(editor, create(editor, **{**CONSENT, **extra}), "submit")


# --- reading -----------------------------------------------------------------------------------


def test_overview_starts_with_zero_everywhere(editor):
    body = editor.get(BASE + "overview/").json()
    assert body["counts"]["total"] == 0
    assert all(body["counts"][s] == 0 for s in Status.values)
    assert body["limits"]["textMax"] == 600
    assert body["permissions"] == {
        "edit": True,
        "publish": False,
        "withdrawConsent": True,
        "seePrivateConsent": True,
    }
    assert "No retention period" in body["notice"]


def test_list_filters_search_and_pagination(editor):
    first = create(editor, classNumber=9)
    create(editor, personRole="parent_guardian", personName="Other Synthetic")
    assert editor.get(BASE).json()["count"] == 2
    assert editor.get(BASE + "?class=9").json()["results"][0]["reference"] == first["reference"]
    assert editor.get(BASE + "?role=parent_guardian").json()["count"] == 1
    assert editor.get(BASE + "?consent=incomplete").json()["count"] == 2
    assert editor.get(BASE + "?status=published").json()["count"] == 0
    found = editor.post(BASE + "search/", {"q": "Other Synth"}).json()
    assert found["count"] == 1 and found["results"][0]["displayName"] == "Other S."
    assert editor.post(BASE + "search/", {"q": first["reference"]}).json()["count"] == 1
    row = editor.get(BASE).json()["results"][0]
    assert "personName" not in row and "consentGiverName" not in row and "text" not in row
    page = editor.get(BASE + "?page=9").json()
    assert page["page"] == 1 and page["pages"] == 1


@pytest.mark.parametrize(
    "query",
    ["?q=Synthetic", "?status=deleted", "?class=5", "?page=0", "?colour=red", "?consent=maybe"],
)
def test_bad_filters_and_search_in_the_address_are_refused(editor, query):
    assert editor.get(BASE + query).status_code == 400


def test_search_needs_two_to_one_hundred_characters(editor):
    assert editor.post(BASE + "search/", {"q": "a"}).status_code == 400
    assert editor.post(BASE + "search/", {"q": "a" * 101}).status_code == 400


def test_unknown_reference_is_not_found(editor):
    assert editor.get(BASE + "TST-ABCDEFGH/").status_code == 404
    assert editor.get(BASE + "not-a-reference/").status_code == 404


def test_viewer_does_not_see_private_consent_details(editor):
    t = create(editor, **CONSENT)
    viewer = signed_in(make_admin("viewer", email="viewer@example.test"))
    body = viewer.get(url(t)).json()
    assert body["consent"]["giverName"] is None and body["consent"]["proofReference"] is None
    assert body["consent"]["privateDetailsHidden"] is True and body["consent"]["complete"]
    entries = viewer.get(url(t, "history")).json()["entries"]
    assert entries[0]["snapshot"]["consentGiverName"] is None
    assert not any(e["restorable"] for e in entries)
    assert not any(body["workflow"][k] for k in body["workflow"] if k.startswith("can"))
    own = editor.get(url(t)).json()["consent"]
    assert own["giverName"] == "Synthetic Person" and own["proofReference"]


# --- create, edit and preview ------------------------------------------------------------------


def test_create_makes_a_draft_with_history_and_an_audit_entry_without_values(editor):
    t = create(editor, classNumber=10)
    assert t["status"] == "draft" and t["lockVersion"] == 1
    assert t["preview"] == {
        "displayName": "Synthetic P.",
        "caption": "Student, Class 10",
        "text": TEXT,
    }
    assert t["consent"]["complete"] is False and "consentDate" in t["consent"]["missing"]
    event = AuditEvent.objects.get(action="testimonials.created")
    assert event.target_label == t["reference"]
    assert "Synthetic" not in str(event.changed_fields) + event.reason + event.target_label
    assert "personName" in event.changed_fields  # the field name only


@pytest.mark.parametrize(
    ("extra", "field"),
    [
        ({"text": "x" * 601}, "text"),
        ({"text": "   "}, "text"),
        ({"personName": ""}, "personName"),
        ({"nameDisplay": "nickname"}, "nameDisplay"),
        ({"nameDisplay": "anonymous"}, "displayLabel"),
        ({"classNumber": 5}, "classNumber"),
        ({"classNumber": "9"}, "classNumber"),
        ({"programme": "no-such-programme"}, "programme"),
        ({"consentDate": "2999-01-01"}, "consentDate"),
        ({"consentDate": "01/12/2026"}, "consentDate"),
        ({"subjectIsMinor": True, "consentGivenBy": "self"}, "consentGivenBy"),
        ({"photoMediaUid": "a" * 32}, "unknown"),
        ({"status": "published"}, "unknown"),
    ],
)
def test_invalid_input_is_refused_with_the_field_named(editor, extra, field):
    response = editor.post(BASE + "create/", payload(**extra))
    assert response.status_code == 400
    assert field in response.json()["fields"]
    assert Testimonial.objects.count() == 0


def test_exactly_600_characters_is_accepted(editor):
    assert create(editor, text="a " * 300)["textLength"] <= 600


@pytest.mark.parametrize(
    "wording",
    [
        "I scored 98 in maths.",
        "I got 95% in the exam.",
        "My result was 590 out of 600.",
        "I was the district topper.",
        "I got AIR 120.",
        "Got 9.8/10 CGPA.",
        "My rank improved.",
        "I won a gold medal.",
    ],
)
def test_possible_claims_are_saved_with_a_warning_not_refused(editor, wording):
    t = create(editor, text=wording)
    assert t["claims"] and t["claimsWarning"] == claims.WARNING
    assert t["publishNeeds"] == {"confirmNoClaims": True, "claimReviewReason": True}
    assert editor.get(BASE).json()["results"][0]["possibleClaim"] is True
    assert act(editor, t, "submit")["status"] == "in_review"  # flagged, not blocked


def test_a_possible_claim_in_the_anonymous_label_is_flagged(editor):
    t = create(editor, nameDisplay="anonymous", displayLabel="State topper")
    assert t["claimsWarning"] == claims.WARNING and "State topper" in t["claims"]


def test_an_innocent_word_like_mark_is_saved_with_a_warning(editor, publisher):
    t = ready(editor, text="These classes left a mark on how I study.")
    assert t["claims"] == ["mark"] and t["claimsWarning"] == claims.WARNING
    refused = act(publisher, t, "publish", 400)
    assert "claimReviewReason" in refused["fields"]
    assert "review required" in refused["fields"]["claimReviewReason"][0]
    done = act(
        publisher,
        t,
        "publish",
        claimReviewReason="'mark' means an impression here, not a score.",
    )
    assert done["status"] == "published"
    entry = publisher.get(url(t, "history")).json()["entries"][0]
    assert entry["action"] == "published" and entry["claimsConfirmed"] is True
    assert entry["claimsFlagged"] is True
    assert entry["claimReviewReason"] == "'mark' means an impression here, not a score."
    event = AuditEvent.objects.get(action="testimonials.published")
    assert event.reason == "approved-by-second-person;flag-explained"
    assert "claimReviewReason" in event.changed_fields
    assert "impression" not in event.reason + str(event.changed_fields)  # text in history only


@pytest.mark.parametrize("reason", ["", "   ", None])
def test_flagged_wording_cannot_be_published_without_a_reason(editor, publisher, reason):
    t = ready(editor, text="I scored well in confidence.")
    refused = act(publisher, t, "publish", 400, claimReviewReason=reason)
    assert "claimReviewReason" in refused["fields"]
    assert Testimonial.objects.get().status == Status.IN_REVIEW


@pytest.mark.parametrize("confirm", [None, False, "true", 1])
def test_publishing_always_needs_the_reviewers_confirmation(editor, publisher, confirm):
    t = ready(editor)  # nothing flagged
    assert t["claims"] == [] and t["publishNeeds"]["confirmNoClaims"] is True
    body = {"lockVersion": t["lockVersion"]}
    if confirm is not None:
        body["confirmNoClaims"] = confirm
    refused = publisher.post(url(t, "publish"), body)
    assert refused.status_code == 400 and "confirmNoClaims" in refused.json()["fields"]
    assert Testimonial.objects.get().status == Status.IN_REVIEW


def test_removing_a_keyword_does_not_skip_the_confirmation(editor, publisher):
    t = ready(editor, text="Nobody in my school did better than me.")  # a claim no pattern finds
    assert t["claims"] == []
    refused = publisher.post(url(t, "publish"), {"lockVersion": t["lockVersion"]})
    assert refused.status_code == 400 and "confirmNoClaims" in refused.json()["fields"]
    # The reviewer, not the keyword list, decides: they return it instead.
    assert act(publisher, t, "return", note="Achievement claim.")["status"] == "draft"


def test_the_author_cannot_give_the_confirmation(publisher):
    t = ready(publisher)
    refused = act(publisher, t, "publish", 403, claimReviewReason="Fine.")
    assert refused["code"] == "own_changes"
    assert Testimonial.objects.get().status == Status.IN_REVIEW


def test_unauthorised_roles_cannot_give_the_confirmation(editor):
    t = ready(editor)
    for role in ("editor", "viewer", "enquiry_manager"):
        client = signed_in(make_admin(role, email=f"other-{role}@example.test"))
        response = client.post(
            url(t, "publish"), {"lockVersion": t["lockVersion"], "confirmNoClaims": True}
        )
        assert response.status_code == 403, role
    assert Testimonial.objects.get().status == Status.IN_REVIEW


def test_the_database_refuses_a_publish_entry_without_confirmation(editor):
    from django.db import IntegrityError, transaction

    from apps.testimonials.models import TestimonialRevision

    row = Testimonial.objects.get(reference=create(editor)["reference"])
    for extra in ({}, {"claims_confirmed": True, "claims_flagged": True}):
        with pytest.raises(IntegrityError), transaction.atomic():
            TestimonialRevision.objects.create(
                testimonial=row, number=9, action="published", snapshot={}, **extra
            )


@pytest.mark.parametrize(
    "wording", ["Fresh air and calm classes helped me.", "Class 10 felt easier.", "Remarkable!"]
)
def test_ordinary_wording_is_not_mistaken_for_a_claim(wording):
    assert claims.found_claims(wording) == []


# --- Stage 5-4 follow-up: clearer position, selection, prize and grade claims -------------------


@pytest.mark.parametrize(
    ("wording", "found"),
    [
        ("I came first in class after these lessons.", "first in class"),
        ("I came 1st in my school.", "1st in my school"),
        ("I stood second in the district.", "second in the district"),
        ("I was number one in my class.", "number one in my class"),
        ("Highest in the state!", "Highest in the state"),
        ("She was top of her class.", "top of her class"),
        ("Now I am in the top 10.", "top 10"),
        ("I cracked JEE Main this year.", "cracked JEE"),
        ("I cleared NEET on my first attempt.", "cleared NEET"),
        ("I got selected for the olympiad.", "selected for the olympiad"),
        ("I got into IIT.", "got into IIT"),
        ("I won first prize in the science fair.", "won first prize"),
        ("I received a scholarship.", "received a scholarship"),
        ("I got A1 grade in maths.", "A1 grade"),
        ("Grade A+ in every subject.", "Grade A+"),
        ("I got centum in maths.", "centum"),
        ("I passed in first division.", "first division"),
        ("I got 98 in maths.", "got 98 in maths"),
    ],
)
def test_position_selection_prize_and_grade_claims_are_flagged(wording, found):
    assert found in claims.found_claims(wording)


@pytest.mark.parametrize(
    "wording",
    [
        "It was the first time I enjoyed maths.",
        "I was the first in my family to study online.",
        "My first class was fun.",
        "First in line to ask questions, always.",
        "She cleared my doubts patiently.",
        "The teachers won my confidence.",
        "The top floor of our home is quiet for classes.",
        "Top tips every week helped me.",
        "I got into the habit of revising daily.",
        "I was selected to read in assembly.",
        "I attend the olympiad preparation classes.",
        "The best-in-class explanations made sense.",
        "My grade improved in confidence.",
        "Our school was far, so online classes helped.",
        "I am in Class 9 and the lessons are clear.",
    ],
)
def test_near_miss_ordinary_wording_is_not_flagged(wording):
    assert claims.found_claims(wording) == []


def test_came_first_in_class_is_saved_flagged_and_needs_a_reviewer_reason(editor, publisher):
    t = ready(editor, text="I came first in class after these classes.")
    assert t["status"] == "in_review"  # saved and sent, with the warning
    assert t["claims"] == ["first in class"] and t["claimsWarning"] == claims.WARNING
    assert t["publishNeeds"] == {"confirmNoClaims": True, "claimReviewReason": True}
    # The confirmation alone is not enough for flagged wording.
    refused = act(publisher, t, "publish", 400)
    assert "claimReviewReason" in refused["fields"]
    reason = "Synthetic: the person agreed to remove this before any public use."
    done = act(publisher, t, "publish", claimReviewReason=reason)
    assert done["status"] == "published"
    entry = publisher.get(url(t, "history")).json()["entries"][0]
    assert entry["claimsConfirmed"] is True and entry["claimsFlagged"] is True
    assert entry["claimReviewReason"] == reason
    assert entry["snapshot"]["text"] == "I came first in class after these classes."
    event = AuditEvent.objects.get(action="testimonials.published")
    assert event.reason == "approved-by-second-person;flag-explained"
    assert "first in class" not in event.reason + str(event.changed_fields)
    assert "Synthetic" not in event.reason + str(event.changed_fields)


def test_the_author_cannot_confirm_newly_flagged_wording(publisher):
    t = ready(publisher, text="I stood second in the district.")
    refused = act(publisher, t, "publish", 403, claimReviewReason="Fine.")
    assert refused["code"] == "own_changes"
    assert Testimonial.objects.get().status == Status.IN_REVIEW


def test_edit_changes_needs_the_current_version_and_records_history(editor):
    t = create(editor)
    changed = act(editor, t, "edit", personName="Synthetic Person Two", nameDisplay="initials")
    assert changed["lockVersion"] == 2 and changed["preview"]["displayName"] == "S. P. T."
    stale = editor.post(url(t, "edit"), {"personRole": "other", "lockVersion": 1})
    assert stale.status_code == 409 and stale.json()["code"] == "edit_conflict"
    assert stale.json()["lockVersion"] == 2
    same = editor.post(url(t, "edit"), {"personName": "Synthetic Person Two", "lockVersion": 2})
    assert same.status_code == 400 and same.json()["code"] == "no_change"
    actions = [e["action"] for e in editor.get(url(t, "history")).json()["entries"]]
    assert actions == ["edited", "created"]


def test_consent_only_change_is_recorded_as_consent(editor):
    t = create(editor)
    act(editor, t, "edit", **CONSENT)
    assert editor.get(url(t, "history")).json()["entries"][0]["action"] == "consent_recorded"


def test_wording_is_free_before_review_and_needs_approval_after(editor):
    t = act(editor, create(editor), "edit", text="Typing fixed before review.")
    t = act(editor, t, "submit")
    t = act(editor, t, "return")
    refused = editor.post(
        url(t, "edit"), {"text": "Changed wording.", "lockVersion": t["lockVersion"]}
    )
    assert refused.status_code == 400
    assert {"personApprovedWording", "wordingNote"} <= set(refused.json()["fields"])
    t = act(
        editor,
        t,
        "edit",
        text="Changed wording.",
        personApprovedWording=True,
        wordingNote="Spelling corrected; the person approved by email.",
    )
    assert t["originalText"] == "Typing fixed before review."
    assert t["wordingLocked"] is True
    entry = editor.get(url(t, "history")).json()["entries"][0]
    assert entry["action"] == "wording_corrected" and entry["personApprovedWording"] is True
    assert AuditEvent.objects.filter(action="testimonials.wording_corrected").exists()


def test_preview_saves_nothing_and_reports_length_and_claims(editor):
    response = editor.post(
        BASE + "preview/",
        {
            "personName": "Synthetic Person",
            "nameDisplay": "full_name",
            "personRole": "student",
            "text": "I scored well.",
        },
    )
    body = response.json()
    assert response.status_code == 200 and body["preview"]["displayName"] == "Synthetic Person"
    assert body["textLength"] == 14 and body["claims"] == ["scored"]
    assert Testimonial.objects.count() == 0


@pytest.mark.parametrize(
    ("choice", "label", "expected"),
    [
        ("full_name", "", "Synthetic Middle Person"),
        ("first_name_initial", "", "Synthetic P."),
        ("initials", "", "S. M. P."),
        ("anonymous", "A Class 8 student", "A Class 8 student"),
    ],
)
def test_name_display_rules(choice, label, expected):
    assert display.display_name("Synthetic Middle Person", choice, label) == expected


# --- the workflow ------------------------------------------------------------------------------


def test_the_full_workflow_with_two_people(editor, publisher):
    t = ready(editor)
    assert t["status"] == "in_review" and t["workflow"]["waitingForAnotherPerson"]
    seen = publisher.get(url(t)).json()
    assert seen["workflow"]["canPublish"] and not seen["workflow"]["waitingForAnotherPerson"]
    t = act(publisher, seen, "publish")
    assert t["status"] == "published" and t["publishedBy"]
    assert act(editor, t, "edit", 409, personRole="other")["code"] == "not_editable"
    assert act(editor, t, "archive", 409)["code"] == "unpublish_first"
    assert act(editor, t, "unpublish", 403)["code"] == "forbidden"
    t = act(publisher, t, "unpublish", note="Paused.")
    assert t["status"] == "unpublished"
    t = act(editor, t, "archive")
    t = act(editor, t, "restore")
    assert t["status"] == "draft"
    actions = [e["action"] for e in editor.get(url(t, "history")).json()["entries"]]
    assert actions == ["restored", "archived", "unpublished", "published", "submitted", "created"]
    event = AuditEvent.objects.get(action="testimonials.published")
    assert event.reason == "approved-by-second-person;no-claims-confirmed"


def test_a_publisher_cannot_publish_their_own_submission(publisher):
    t = ready(publisher)
    assert publisher.get(url(t)).json()["workflow"]["ownChanges"] is True
    refused = act(publisher, t, "publish", 403)
    assert refused["code"] == "own_changes"
    assert AuditEvent.objects.filter(
        action="testimonials.published", outcome="denied", reason="own_changes"
    ).exists()
    assert Testimonial.objects.get().status == Status.IN_REVIEW


def test_a_publisher_who_edited_cannot_publish_but_another_can(editor, publisher):
    t = act(publisher, create(editor, **CONSENT), "edit", personRole="other")
    t = act(editor, t, "submit")
    assert act(publisher, t, "publish", 403)["code"] == "own_changes"
    other = signed_in(make_admin("super_admin", email="sa@example.test"))
    assert act(other, t, "publish")["status"] == "published"


def test_returning_from_review_does_not_make_the_reviewer_an_author(editor, publisher):
    t = act(publisher, ready(editor), "return", note="Please check the scope.")
    t = act(editor, t, "submit")
    assert act(publisher, t, "publish")["status"] == "published"


def test_after_a_publish_the_old_authors_may_approve_the_next_change(editor, publisher):
    t = act(publisher, ready(editor), "publish")
    t = act(publisher, t, "unpublish")
    t = act(publisher, t, "edit", personRole="other")
    t = act(publisher, t, "submit")
    assert act(publisher, t, "publish", 403)["code"] == "own_changes"
    other = signed_in(make_admin("super_admin", email="sa@example.test"))
    assert act(other, t, "publish")["status"] == "published"


def test_publish_needs_review_first(editor, publisher):
    t = create(editor, **CONSENT)
    assert act(publisher, t, "publish", 409)["code"] == "review_required"


@pytest.mark.parametrize("missing", list(CONSENT))
def test_publish_needs_every_consent_detail(editor, publisher, missing):
    consent = {**CONSENT, missing: ""}
    t = act(editor, create(editor, **consent), "submit")
    refused = act(publisher, t, "publish", 409)
    assert refused["code"] == "consent_incomplete" and missing in refused["missing"]
    assert publisher.get(url(t)).json()["workflow"]["canPublish"] is False


def test_under_18_needs_guardian_consent_to_publish(editor, publisher):
    t = ready(editor, subjectIsMinor=True, consentGivenBy="parent_guardian")
    assert act(publisher, t, "publish")["status"] == "published"
    refused = editor.post(BASE + "create/", payload(**{**CONSENT, "subjectIsMinor": True}))
    assert refused.status_code == 400 and "consentGivenBy" in refused.json()["fields"]


def test_flagging_is_checked_again_at_publication(editor, publisher):
    t = ready(editor)
    Testimonial.objects.filter(reference=t["reference"]).update(text="I got 99% marks.")
    refused = act(publisher, publisher.get(url(t)).json(), "publish", 400)
    assert "claimReviewReason" in refused["fields"]


def test_in_review_changes_need_a_return_to_draft_first(editor):
    t = ready(editor)
    assert act(editor, t, "edit", 409, personRole="other")["code"] == "not_editable"
    later = act(editor, t, "edit", consentReviewDate="2027-06-01")  # reminder only
    assert later["status"] == "in_review" and later["consent"]["reviewDate"] == "2027-06-01"


def test_archive_and_restore_rules(editor):
    t = act(editor, create(editor), "archive")
    assert act(editor, t, "archive", 409)["code"] == "already_archived"
    assert act(editor, t, "edit", 409, personRole="other")["code"] == "archived"
    assert act(editor, t, "restore")["status"] == "draft"


# --- consent withdrawal (T6) -------------------------------------------------------------------


def test_an_editor_can_record_withdrawal_and_it_unpublishes_and_archives_at_once(editor, publisher):
    t = act(publisher, ready(editor), "publish")
    response = editor.post(url(t, "withdraw-consent"), {"note": "Asked by phone."})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "archived" and body["consent"]["withdrawn"]["by"]
    row = Testimonial.objects.get()
    assert row.consent_withdrawn_at is not None and row.status == Status.ARCHIVED
    assert row.revisions.order_by("-number").first().action == RevisionAction.CONSENT_WITHDRAWN
    event = AuditEvent.objects.get(action="testimonials.consent_withdrawn")
    assert event.reason == "was_published" and "phone" not in event.reason
    assert row.revisions.count() == 4  # nothing deleted


def test_withdrawal_cannot_be_reversed_or_republished_by_anyone(editor, publisher):
    t = editor.post(url(ready(editor), "withdraw-consent"), {}).json()
    for client in (
        editor,
        publisher,
        signed_in(make_admin("super_admin", email="sa@example.test")),
    ):
        fresh = client.get(url(t)).json()
        assert act(client, fresh, "restore", 409)["code"] == "consent_withdrawn"
        assert (
            client.post(url(t, "submit"), {"lockVersion": fresh["lockVersion"]}).status_code == 409
        )
        assert client.post(
            url(t, "publish"), {"lockVersion": fresh["lockVersion"]}
        ).status_code in (
            403,
            409,
        )
        assert client.post(url(t, "withdraw-consent"), {}).json()["code"] in (
            "already_withdrawn",
            "forbidden",
        )
    assert Testimonial.objects.get().status == Status.ARCHIVED


def test_withdrawal_is_never_blocked_by_a_stale_version(editor, publisher):
    t = create(editor)
    act(editor, t, "edit", personRole="other")  # version 2 now
    response = publisher.post(url(t, "withdraw-consent"), {"lockVersion": 1})
    assert response.status_code == 200 and response.json()["status"] == "archived"


# --- history and restoring an earlier version --------------------------------------------------


def test_restore_an_earlier_version(editor):
    t = create(editor)
    t = act(editor, t, "edit", personRole="parent_guardian", classNumber=8)
    restored = editor.post(url(t, "history/1/restore"), {"lockVersion": t["lockVersion"]})
    assert restored.status_code == 200, restored.content
    body = restored.json()
    assert body["personRole"] == "student" and body["classNumber"] is None
    entry = editor.get(url(t, "history")).json()["entries"][0]
    assert entry["action"] == "revision_restored" and "version 1" in entry["note"]


def test_restoring_old_wording_after_review_needs_the_persons_approval(editor):
    t = act(editor, act(editor, create(editor), "submit"), "return")
    t = act(
        editor, t, "edit", text="Newer wording.", personApprovedWording=True, wordingNote="Fixed."
    )
    refused = editor.post(url(t, "history/1/restore"), {"lockVersion": t["lockVersion"]})
    assert refused.status_code == 400 and "personApprovedWording" in refused.json()["fields"]
    ok = editor.post(
        url(t, "history/1/restore"),
        {"lockVersion": t["lockVersion"], "personApprovedWording": True, "wordingNote": "Back."},
    )
    assert ok.status_code == 200 and ok.json()["text"] == TEXT


def test_restoring_never_changes_consent_or_the_under_18_flag(editor):
    t = create(editor)
    t = act(editor, t, "edit", subjectIsMinor=True, consentGivenBy="parent_guardian")
    t = act(editor, t, "edit", personRole="other")
    body = editor.post(url(t, "history/1/restore"), {"lockVersion": t["lockVersion"]}).json()
    assert body["consent"]["subjectIsMinor"] is True
    assert body["consent"]["givenBy"] == "parent_guardian"


def test_restoring_is_refused_while_published_or_in_review(editor, publisher):
    t = ready(editor)
    assert act(editor, t, "history/1/restore", 409)["code"] == "not_restorable"
    assert (
        editor.post(url(t, "history/99/restore"), {"lockVersion": t["lockVersion"]}).status_code
        == 404
    )


def test_a_programme_reference_is_kept(editor):
    Programme.objects.create(key="synthetic", name="Synthetic programme")
    t = create(editor, programme="synthetic")
    assert t["programme"] == {"key": "synthetic", "name": "Synthetic programme"}
    assert t["preview"]["caption"] == "Student, Synthetic programme"


def test_review_reminder_is_shown_but_nothing_changes(editor, publisher):
    soon = (timezone.localdate() + dt.timedelta(days=5)).isoformat()
    t = act(publisher, ready(editor, consentReviewDate=soon), "publish")
    assert t["consent"]["reviewDue"] is True and t["status"] == "published"
    assert editor.get(BASE + "?review=due").json()["count"] == 1
    assert editor.get(BASE + "overview/").json()["counts"]["reviewDue"] == 1
    past = (timezone.localdate() - dt.timedelta(days=5)).isoformat()
    t = act(editor, t, "edit", consentReviewDate=past)
    assert t["status"] == "published"  # reminder only (T7): never unpublished by date
