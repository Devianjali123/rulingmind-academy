"""Data behind the dashboard, Website Pages, Classes and Forms screens."""

from __future__ import annotations

import copy

import pytest

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page, PageRevision, checksum
from apps.cms.tests.test_public_api import live

from .helpers import (
    CMS,
    PAGES_URL,
    action,
    make_page,
    page_url,
    publish,
    save,
    valid_document,
)

pytestmark = pytest.mark.django_db
OVERVIEW_URL = f"{CMS}/overview/"
CLASSES_URL = f"{CMS}/classes/"
FORMS_URL = f"{CMS}/forms/"


@pytest.fixture
def imported():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher"))


@pytest.mark.parametrize("url", [OVERVIEW_URL, CLASSES_URL, FORMS_URL])
def test_who_can_read(url):
    assert AdminClient().get(url).status_code == 401
    for role in ("super_admin", "publisher", "editor", "viewer"):
        assert signed_in(make_admin(role)).get(url).status_code == 200
    assert not AuditEvent.objects.filter(action=actions.ACCESS_DENIED).exists()
    assert signed_in(make_admin("enquiry_manager")).get(url).status_code == 403
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count() == 1


@pytest.mark.parametrize("url", [OVERVIEW_URL, CLASSES_URL, FORMS_URL])
def test_screens_are_read_only(url, publisher):
    for method in ("post", "put", "patch"):
        assert publisher.send(method, url, {}).status_code == 405


def test_overview_is_accurate_when_empty(publisher):
    body = publisher.get(OVERVIEW_URL).json()
    assert set(body["counts"].values()) == {0}
    assert body["awaitingReview"] == body["recentlyEdited"] == []
    assert body["importedAt"] is None


def test_overview_after_import_claims_no_edits(imported, publisher):
    body = publisher.get(OVERVIEW_URL).json()
    assert body["counts"] == {
        "total": 23,
        "draft": 23,
        "published": 0,
        "unpublishedChanges": 0,
        "inReview": 0,
        "changesRequested": 0,
    }
    assert body["recentlyEdited"] == []
    assert body["importedAt"]


def test_overview_follows_the_workflow(publisher):
    first, second = make_page("/one"), make_page("/two")
    save(publisher, first, valid_document())
    save(publisher, second, valid_document())
    action(publisher, second, "submit")
    body = publisher.get(OVERVIEW_URL).json()
    assert [row["path"] for row in body["recentlyEdited"]] == ["/two", "/one"]
    assert body["recentlyEdited"][0]["editedBy"] == "publisher@example.test"
    assert [row["path"] for row in body["awaitingReview"]] == ["/two"]
    assert body["awaitingReview"][0]["submittedBy"] == "publisher@example.test"

    action(publisher, second, "reject", comment="Please check.")
    assert publisher.get(OVERVIEW_URL).json()["counts"]["changesRequested"] == 1

    assert publish(publisher, first).status_code == 200
    counts = publisher.get(OVERVIEW_URL).json()["counts"]
    assert (counts["total"], counts["draft"], counts["published"]) == (2, 1, 1)
    assert counts["unpublishedChanges"] == 0

    changed = valid_document()
    changed["seo"]["title"] = "Changed"
    save(publisher, first, changed)
    assert publisher.get(OVERVIEW_URL).json()["counts"]["unpublishedChanges"] == 1


def test_list_shows_all_23_pages(imported, publisher):
    rows = publisher.get(PAGES_URL).json()["results"]
    assert {row["path"] for row in rows} == set(importer.load_export()["rendered"])
    assert len(rows) == 23
    assert not any(row["isPublished"] for row in rows)
    assert all("content" not in row for row in rows)


def test_seven_classes_are_listed_equally(imported, publisher):
    rows = publisher.get(CLASSES_URL).json()["results"]
    assert [row["number"] for row in rows] == [6, 7, 8, 9, 10, 11, 12]
    assert [row["programme"] for row in rows] == ["Foundation"] * 3 + ["Excel"] * 2 + ["Aspire"] * 2
    assert len({tuple(sorted(row["page"])) for row in rows}) == 1
    assert {row["page"]["sectionCount"] for row in rows} == {4}
    assert len({row["page"]["id"] for row in rows}) == 7
    assert [row["page"]["path"] for row in rows] == [f"/class-{n}" for n in range(6, 13)]


def test_classes_without_a_page_are_still_listed(publisher):
    rows = publisher.get(CLASSES_URL).json()["results"]
    assert [row["name"] for row in rows] == [f"Class {n}" for n in range(6, 13)]
    assert all(row["page"] is None and row["programme"] is None for row in rows)


@pytest.mark.parametrize("number", range(6, 13))
def test_editing_one_class_never_changes_another(imported, publisher, number):
    def others():
        pages = Page.objects.exclude(path=f"/class-{number}").order_by("pk")
        return list(pages.values("pk", "draft_content", "draft_checksum", "lock_version"))

    before, revisions = others(), PageRevision.objects.count()
    page = Page.objects.get(path=f"/class-{number}")
    document = copy.deepcopy(page.draft_content)
    document["sections"][0]["content"]["intro"] = f"Only Class {number} changes."
    assert save(publisher, page, document).status_code == 200
    page.refresh_from_db()
    assert page.draft_content["sections"][0]["content"]["intro"] == f"Only Class {number} changes."
    assert others() == before
    assert PageRevision.objects.count() == revisions + 1


def test_record_lists_its_sections(imported, publisher):
    page = Page.objects.get(path="/")
    body = publisher.get(page_url(page)).json()
    assert len(body["sections"]) == 11
    assert [s["id"] for s in body["sections"] if not s["visible"]] == ["curriculum", "subjects"]
    assert all(s["typeLabel"] and s["heading"] for s in body["sections"])
    assert body["problems"] == []


# Forms screen (shortcut to the existing editor; fields and checks stay in code).

FORM_ORDER = [
    ("contact", "General Contact"),
    ("student-enquiry", "Student Enquiry"),
    ("enquiry", "Parent Enquiry"),
    ("course-enquiry", "Course Enquiry"),
    ("class-enquiry", "Class Enquiry"),
    ("callback-request", "Callback Request"),
]


def form_document(*forms: str) -> dict:
    document = copy.deepcopy(valid_document())
    document["sections"] += [
        {"id": f"form-{f}", "type": "form_section", "visible": True, "wording": "draft",
         "content": {"form": f}}
        for f in forms
    ]  # fmt: skip
    return document


def form_page(path: str, *forms: str) -> Page:
    return make_page(path, kind="form", content=form_document(*forms))


def set_draft(page: Page, document: dict) -> None:
    """Change the draft straight in the test database (minimal form sections are not complete
    enough to pass the editor's checks, and these tests are about the list, not the editor)."""
    page.refresh_from_db()
    page.draft_content = document
    page.draft_checksum = checksum(document)
    page.save()


def forms(client) -> dict:
    response = client.get(FORMS_URL)
    assert response.status_code == 200
    return response.json()


def test_six_forms_are_listed_in_order_even_without_pages(publisher):
    body = forms(publisher)
    assert [(row["form"], row["title"]) for row in body["results"]] == FORM_ORDER
    assert all(row["page"] is None and row["otherPages"] == 0 for row in body["results"])


def test_imported_website_gives_the_two_existing_form_pages(imported, publisher):
    rows = {row["form"]: row for row in forms(publisher)["results"]}
    assert rows["contact"]["page"]["path"] == "/contact"
    assert rows["enquiry"]["page"]["path"] == "/enquiry"
    for form in ("student-enquiry", "course-enquiry", "class-enquiry", "callback-request"):
        assert rows[form]["page"] is None
    page = rows["contact"]["page"]
    assert page["inDraft"] is True and page["inPublished"] is False
    assert page["isPublished"] is False and page["reviewState"] == "none"
    assert "content" not in page and "draftContent" not in page


def test_status_follows_the_page(publisher):
    page = form_page("/synthetic-form", "callback-request")
    row = forms(publisher)["results"][5]
    assert row["page"]["id"] == page.pk
    assert (row["page"]["isPublished"], row["page"]["inPublished"]) == (False, False)
    live(page)
    row = forms(publisher)["results"][5]["page"]
    assert row["isPublished"] is True and row["inPublished"] is True
    assert row["hasUnpublishedChanges"] is False
    changed = form_document("callback-request")
    changed["seo"]["title"] = "Changed"
    set_draft(page, changed)
    row = forms(publisher)["results"][5]["page"]
    assert row["hasUnpublishedChanges"] is True
    page.refresh_from_db()
    page.review_state = Page.Review.IN_REVIEW
    page.save(update_fields=["review_state"])
    assert forms(publisher)["results"][5]["page"]["reviewState"] == "in_review"


def test_the_page_chosen_is_the_one_the_forms_server_uses(publisher):
    """apps.enquiries.choices.managed: the first published form page that holds the form."""
    draft_only = form_page("/synthetic-a", "contact")
    published = form_page("/synthetic-b", "contact")
    live(published)
    later = form_page("/synthetic-c", "contact")
    live(later)
    row = forms(publisher)["results"][0]
    assert row["page"]["id"] == published.pk
    assert row["otherPages"] == 2
    assert draft_only.pk < published.pk < later.pk


def test_without_a_published_page_the_first_draft_is_shown(publisher):
    first = form_page("/synthetic-a", "class-enquiry")
    form_page("/synthetic-b", "class-enquiry")
    row = forms(publisher)["results"][4]
    assert row["page"]["id"] == first.pk and row["otherPages"] == 1


def test_a_form_only_in_the_published_version_is_still_found(publisher):
    page = form_page("/synthetic-a", "course-enquiry")
    live(page)
    set_draft(page, valid_document())
    row = forms(publisher)["results"][3]["page"]
    assert row["id"] == page.pk and (row["inDraft"], row["inPublished"]) == (False, True)


def test_other_page_kinds_are_ignored(publisher):
    make_page("/synthetic-standard", content=form_document("contact"))
    assert forms(publisher)["results"][0]["page"] is None


def test_forms_switch_is_reported_never_changed(settings, publisher):
    assert settings.ACADEMY_FORMS["ENABLED"] is False
    assert forms(publisher)["formsEnabled"] is False
    settings.ACADEMY_FORMS = {**settings.ACADEMY_FORMS, "ENABLED": True}
    assert forms(publisher)["formsEnabled"] is True


def test_reading_the_forms_screen_changes_nothing(publisher):
    form_page("/synthetic-a", "contact")
    roles = ("super_admin", "publisher", "editor", "viewer")
    clients = [signed_in(make_admin(role, f"forms-{role}@example.test")) for role in roles]
    events, revisions = AuditEvent.objects.count(), PageRevision.objects.count()
    pages = list(Page.objects.values())
    for client in clients:
        forms(client)
    assert AuditEvent.objects.count() == events
    assert PageRevision.objects.count() == revisions
    assert list(Page.objects.values()) == pages
