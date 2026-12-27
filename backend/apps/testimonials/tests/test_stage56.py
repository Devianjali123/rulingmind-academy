"""Stage 5-6: the CMS "Testimonials" section.

Synthetic data only, in the protected test database; every row made here is
removed after its test. Nothing touches the development database.
"""

from __future__ import annotations

import copy
import json

import pytest
from django.utils import timezone

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.models import Page
from apps.cms.tests.helpers import (
    TYPES_URL,
    action,
    approve_all,
    in_review,
    make_page,
    page_url,
    publish,
    save,
    second_reviewer,
    valid_document,
)
from apps.media_library.tests.helpers import picture, upload
from apps.testimonials import cms
from apps.testimonials.models import Status, Testimonial

pytestmark = pytest.mark.django_db

T_BASE = "/api/admin/testimonials/"
TEXT = "Synthetic words: the weekly lessons were clear and patient."
PERSON = "Synthetic Person Example"
PRIVATE = (
    PERSON,
    "Synthetic Consent Giver",
    "Synthetic proof folder 4K",
    "Synthetic scope 9Z",
    "Synthetic withdrawal note",
)


def make(status=Status.PUBLISHED, *, withdrawn=False, **extra) -> Testimonial:
    """A testimonial straight in the test database, with complete consent."""
    fields = {
        "person_name": PERSON,
        "name_display": "initials",
        "person_role": "student",
        "class_number": 9,
        "text": TEXT,
        "status": Status.ARCHIVED if withdrawn else status,
        "consent_given_by": "self",
        "consent_giver_name": "Synthetic Consent Giver",
        "consent_date": "2026-12-01",
        "consent_method": "email",
        "consent_proof_reference": "Synthetic proof folder 4K",
        "consent_scope": "Synthetic scope 9Z",
        **extra,
    }
    if fields["status"] == Status.PUBLISHED:
        fields["published_at"] = timezone.now()
    if withdrawn:
        fields["consent_withdrawn_at"] = timezone.now()
        fields["consent_withdrawal_note"] = "Synthetic withdrawal note"
    return Testimonial.objects.create(**fields)


def section(*references, visible=True, hidden_items=(), layout="cards") -> dict:
    return {
        "id": "voices",
        "type": "testimonials",
        "visible": visible,
        "wording": "draft",
        "settings": {"layout": layout},
        "content": {
            "heading": "What families say",
            "testimonials": [
                {"id": f"t{n}", "visible": n not in hidden_items, "testimonial": reference}
                for n, reference in enumerate(references)
            ],
        },
    }


def document(*references, **options) -> dict:
    found = valid_document()
    found["sections"].append(section(*references, **options))
    return found


def errors_of(response) -> list[dict]:
    return response.json().get("errors", [])


def at(n=0) -> str:
    return f"sections[2].content.testimonials[{n}].testimonial"


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher", "first-publisher@example.test"))


# --- the section library and the list of choices -------------------------------------------------


def test_the_library_offers_the_section_and_only_testimonials_that_may_be_shown(editor):
    shown = make()
    for status in (Status.DRAFT, Status.IN_REVIEW, Status.UNPUBLISHED, Status.ARCHIVED):
        make(status)
    make(withdrawn=True)
    body = editor.get(TYPES_URL).json()
    entry = next(e for e in body["sectionTypes"] if e["key"] == "testimonials")
    assert [layout["key"] for layout in entry["layouts"]] == ["cards", "quotes"]
    assert "legal" not in entry["pageKinds"] and "form" not in entry["pageKinds"]
    items = next(f for f in entry["fields"] if f["name"] == "testimonials")
    assert items["required"] and items["maxItems"] == 12
    assert items["fields"][0]["target"] == "testimonial"
    choices = body["references"]["testimonial"]
    assert list(choices) == [shown.reference]
    label = choices[shown.reference]
    assert label.startswith("S. P. E. · Student, Class 9 — “Synthetic words")
    assert not any(secret in json.dumps(body) for secret in PRIVATE)


@pytest.mark.parametrize("role", ["super_admin", "publisher", "editor", "viewer"])
def test_roles_that_may_open_pages_see_the_choices(role):
    t = make()
    names = signed_in(make_admin(role)).get(TYPES_URL).json()["references"]["testimonial"]
    assert list(names) == [t.reference]


def test_an_enquiry_manager_gets_nothing(editor):
    t = make()
    page = make_page()
    assert save(editor, page, document(t.reference)).status_code == 200
    manager = signed_in(make_admin("enquiry_manager"))
    assert manager.get(TYPES_URL).status_code == 403
    assert manager.get(page_url(page, "preview/")).status_code == 403
    assert manager.get(page_url(page)).status_code == 403


def test_the_section_is_not_allowed_on_legal_or_form_pages(editor):
    t = make()
    for kind in ("legal", "form"):
        page = make_page(f"/test-{kind}", kind)
        response = save(editor, page, document(t.reference))
        assert response.status_code == 400
        assert "sections[2].type" in {e["path"] for e in errors_of(response)}


# --- who may add it, and what may be added -------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "code"),
    [
        ("super_admin", 200),
        ("publisher", 200),
        ("editor", 200),
        ("viewer", 403),
        ("enquiry_manager", 403),
    ],
)
def test_who_may_add_the_section(role, code):
    t = make()
    page = make_page()
    assert save(signed_in(make_admin(role)), page, document(t.reference)).status_code == code
    page.refresh_from_db()
    assert (len(page.draft_content["sections"]) == 3) is (code == 200)


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (Status.DRAFT, "is draft"),
        (Status.IN_REVIEW, "is in review"),
        (Status.UNPUBLISHED, "is unpublished"),
        (Status.ARCHIVED, "is archived"),
        ("withdrawn", "Consent for this testimonial was withdrawn"),
    ],
)
def test_only_published_testimonials_can_be_added(editor, status, words):
    t = make(withdrawn=True) if status == "withdrawn" else make(status)
    page = make_page()
    response = save(editor, page, document(t.reference))
    assert response.status_code == 400
    [problem] = [e for e in errors_of(response) if e["path"] == at()]
    assert words in problem["message"]
    page.refresh_from_db()
    assert page.draft_content["sections"] == []  # nothing saved


@pytest.mark.parametrize("value", ["TST-ABCDEFGH", "tst-abcdefgh", "TST-0000OOOO", 7, None, ""])
def test_unknown_or_malformed_references_are_refused(editor, value):
    response = save(editor, make_page(), document(value))
    assert response.status_code == 400
    assert at() in {e["path"] for e in errors_of(response)}


def test_the_same_testimonial_twice_and_an_empty_section_are_refused(editor):
    t = make()
    twice = save(editor, make_page(), document(t.reference, t.reference))
    assert twice.status_code == 400
    assert {"path": at(1), "message": "This testimonial is already in this section."} in errors_of(
        twice
    )
    empty = save(editor, make_page("/empty"), document())
    assert empty.status_code == 400
    assert "sections[2].content.testimonials" in {e["path"] for e in errors_of(empty)}


def test_at_most_twelve_testimonials(editor):
    references = [make().reference for _ in range(13)]
    response = save(editor, make_page(), document(*references))
    assert response.status_code == 400
    assert "sections[2].content.testimonials" in {e["path"] for e in errors_of(response)}
    assert save(editor, make_page("/twelve"), document(*references[:12])).status_code == 200


def test_order_and_visibility_are_kept(editor):
    first, second, third = make(), make(), make()
    page = make_page()
    stored = document(third.reference, first.reference, second.reference, hidden_items=(1,))
    assert save(editor, page, stored).status_code == 200
    page.refresh_from_db()
    items = page.draft_content["sections"][2]["content"]["testimonials"]
    assert [i["testimonial"] for i in items] == [third.reference, first.reference, second.reference]
    assert [i["visible"] for i in items] == [True, False, True]


# --- what a page shows ---------------------------------------------------------------------------


def test_the_preview_shows_only_what_visitors_would_see(editor):
    shown = make(name_display="first_name_initial")
    labelled = make(name_display="anonymous", display_label="A parent from Hyderabad")
    page = make_page()
    assert save(editor, page, document(shown.reference, labelled.reference)).status_code == 200
    body = editor.get(page_url(page, "preview/")).json()
    found = body["shared"]["testimonials"]
    assert found[shown.reference] == {
        "displayName": "Synthetic E.",
        "caption": "Student, Class 9",
        "text": TEXT,
        "photo": None,
    }
    assert found[labelled.reference]["displayName"] == "A parent from Hyderabad"
    assert not any(secret in json.dumps(body) for secret in PRIVATE)


def test_initials_never_reveal_the_full_name(editor):
    t = make()  # initials
    page = make_page()
    save(editor, page, document(t.reference))
    body = json.dumps(editor.get(page_url(page, "preview/")).json())
    assert "S. P. E." in body and "Synthetic Person" not in body


def test_a_photo_is_shown_by_id_and_version_only(editor):
    image = upload(
        editor,
        picture((600, 500), color=(90, 60, 40)),
        name="Person photo",
        showsPeople="true",
        consentConfirmed="true",
        altText="Synthetic description",
    )
    t = make(photo_media_uid=image["id"], photo_media_version=image["current"]["number"])
    page = make_page()
    save(editor, page, document(t.reference))
    found = editor.get(page_url(page, "preview/")).json()["shared"]["testimonials"]
    assert found[t.reference]["photo"] == {
        "id": image["id"],
        "version": image["current"]["number"],
        "altText": "Synthetic description",
    }


def test_no_testimonial_data_without_the_permission_to_view_testimonials():
    t = make()

    class NoTestimonials:
        def has_perm(self, perm):
            return perm != "testimonials.view_testimonial"

    from apps.cms.views import reference_names, shared_records

    assert reference_names(NoTestimonials())["testimonial"] == {}
    content = document(t.reference)
    assert shared_records(content, "standard", NoTestimonials())["testimonials"] == {}
    assert shared_records(content, "standard", None)["testimonials"] == {}


# --- consent withdrawal and unpublishing -------------------------------------------------------


def test_withdrawal_removes_it_at_once_and_blocks_publishing_until_removed(editor):
    t = make()
    page = make_page()
    assert save(editor, page, document(t.reference)).status_code == 200
    withdrawn = editor.post(f"{T_BASE}{t.reference}/withdraw-consent/", {"note": "Synthetic."})
    assert withdrawn.status_code == 200, withdrawn.content
    preview = editor.get(page_url(page, "preview/")).json()
    assert preview["shared"]["testimonials"] == {}
    assert {"path": at(), "message": cms.WITHDRAWN} in preview["problems"]
    # The rest of the page can still be saved: the withdrawal never blocks anyone.
    changed = document(t.reference)
    changed["sections"][0]["content"]["title"] = "Another title"
    assert save(editor, page, changed).status_code == 200
    refused = publish(editor, page)
    assert refused.status_code == 400
    assert {"path": at(), "message": cms.WITHDRAWN} in errors_of(refused)
    page.refresh_from_db()
    assert page.published_revision_id is None
    # Removed from the page, it publishes.
    without = valid_document()
    without["sections"][0]["content"]["title"] = "Another title"
    assert save(editor, page, without).status_code == 200
    assert publish(editor, page).status_code == 200


def test_a_hidden_item_or_hidden_section_with_a_withdrawn_testimonial_still_blocks(editor):
    t, other = make(), make()
    for n, options in enumerate(({"hidden_items": (0,)}, {"visible": False})):
        page = make_page(f"/hidden-{n}")
        assert (
            save(editor, page, document(t.reference, other.reference, **options)).status_code == 200
        )
    editor.post(f"{T_BASE}{t.reference}/withdraw-consent/", {"note": ""})
    for page in Page.objects.filter(path__startswith="/hidden-"):
        response = publish(editor, page)
        assert response.status_code == 400
        assert at() in {e["path"] for e in errors_of(response)}


def test_a_live_page_stops_showing_a_testimonial_when_it_is_unpublished_or_withdrawn(
    editor, publisher
):
    kept, unpublished, withdrawn = make(), make(), make()
    page = make_page()
    stored = document(kept.reference, unpublished.reference, withdrawn.reference)
    assert save(editor, page, stored).status_code == 200
    assert publish(editor, page).status_code == 200
    page.refresh_from_db()
    live = page.published_revision.content
    references = [kept.reference, unpublished.reference, withdrawn.reference]
    assert set(cms.page_payloads(references)) == set(references)

    response = publisher.post(
        f"{T_BASE}{unpublished.reference}/unpublish/",
        {"lockVersion": unpublished.lock_version, "note": ""},
    )
    assert response.status_code == 200, response.content
    editor.post(f"{T_BASE}{withdrawn.reference}/withdraw-consent/", {"note": ""})
    page.refresh_from_db()
    assert page.published_revision.content == live  # the page itself is unchanged
    assert set(cms.page_payloads(references)) == {kept.reference}
    uses = cms.page_uses()
    assert uses[kept.reference] == {"pages": 1, "live": 1}
    assert uses[withdrawn.reference] == {"pages": 1, "live": 1}


def test_restoring_an_old_page_version_cannot_bring_back_a_withdrawn_testimonial(editor):
    t = make()
    page = make_page()
    assert save(editor, page, document(t.reference)).status_code == 200  # version 1
    assert save(editor, page, valid_document()).status_code == 200  # version 2, without it
    editor.post(f"{T_BASE}{t.reference}/withdraw-consent/", {"note": ""})
    response = action(editor, page, "revisions/1/restore")
    assert response.status_code == 400
    assert {"path": at(), "message": cms.WITHDRAWN} in errors_of(response)
    page.refresh_from_db()
    assert len(page.draft_content["sections"]) == 2


def test_a_withdrawn_testimonial_stays_withdrawn(editor, publisher):
    t = make()
    editor.post(f"{T_BASE}{t.reference}/withdraw-consent/", {"note": ""})
    t.refresh_from_db()
    for name in ("restore", "submit", "publish"):
        response = publisher.post(
            f"{T_BASE}{t.reference}/{name}/",
            {"lockVersion": t.lock_version, "confirmNoClaims": True},
        )
        assert response.status_code in (400, 403, 409)
    t.refresh_from_db()
    assert t.status == Status.ARCHIVED and t.consent_withdrawn_at is not None
    assert save(editor, make_page(), document(t.reference)).status_code == 400


# --- two-person publishing and the audit log ----------------------------------------------------


def test_page_publishing_still_needs_a_second_person(publisher):
    t = make()
    page = make_page()
    assert save(publisher, page, document(t.reference)).status_code == 200
    approve_all(page)
    in_review(page)
    own = action(publisher, page, "publish")
    assert own.status_code == 403 and own.json()["code"] == "own_changes"
    assert action(second_reviewer(), page, "publish").status_code == 200


def test_the_audit_log_holds_no_testimonial_words_or_names(editor):
    t = make()
    page = make_page()
    save(editor, page, document(t.reference))
    publish(editor, page)
    events = AuditEvent.objects.filter(
        action__in=[actions.CONTENT_SAVED, actions.CONTENT_PUBLISHED]
    )
    assert events.count() == 2
    dumped = json.dumps([list(e.changed_fields) + [e.reason, e.target_label] for e in events])
    assert TEXT not in dumped and "S. P. E." not in dumped
    assert not any(secret in dumped for secret in PRIVATE)


def test_nothing_is_written_when_only_reading(editor):
    t = make()
    page = make_page()
    save(editor, page, document(t.reference))
    before = (
        Testimonial.objects.get(pk=t.pk).lock_version,
        Page.objects.get(pk=page.pk).lock_version,
    )
    editor.get(page_url(page, "preview/"))
    editor.get(TYPES_URL)
    cms.page_uses()
    after = (
        Testimonial.objects.get(pk=t.pk).lock_version,
        Page.objects.get(pk=page.pk).lock_version,
    )
    assert before == after


def test_a_document_copy_is_not_changed_by_validation(editor):
    t = make()
    stored = document(t.reference)
    kept = copy.deepcopy(stored)
    save(editor, make_page(), stored)
    assert stored == kept
