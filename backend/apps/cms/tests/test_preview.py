"""The page preview: the saved draft for administrators only, and it changes nothing."""

from __future__ import annotations

import pytest

from apps.academics.models import Board, ClassLevel, Programme, Subject
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page, PageRevision

from .helpers import action, in_review, make_page, page_url, save, valid_document

pytestmark = pytest.mark.django_db


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def import_website():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


def stored() -> tuple[list, list]:
    """Everything the preview must leave alone."""
    return list(Page.objects.order_by("pk").values()), list(
        PageRevision.objects.order_by("pk").values()
    )


# --- access ---------------------------------------------------------------


def test_not_without_signing_in():
    assert AdminClient().get(page_url(make_page(), "preview/")).status_code == 401


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("super_admin", 200),
        ("publisher", 200),
        ("editor", 200),
        ("viewer", 200),
        ("enquiry_manager", 403),
    ],
)
def test_who_can_preview(role, expected):
    page = make_page(content=valid_document())
    response = signed_in(make_admin(role)).get(page_url(page, "preview/"))
    assert response.status_code == expected
    assert ("content" in response.json()) is (expected == 200)


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_it_can_only_be_read(editor, method):
    page = make_page(content=valid_document())
    before = stored()
    assert editor.send(method, page_url(page, "preview/"), {"content": {}}).status_code == 405
    assert stored() == before


def test_unknown_page(editor):
    assert editor.get("/api/admin/cms/pages/999999/preview/").status_code == 404


def test_answers_are_never_kept_by_browsers(editor):
    response = editor.get(page_url(make_page(), "preview/"))
    assert "no-store" in response.headers["Cache-Control"]


# --- content --------------------------------------------------------------


def test_it_shows_the_saved_draft(editor):
    page = make_page(content=valid_document())
    document = valid_document()
    document["sections"][1]["content"]["heading"] = "Saved a moment ago"
    document["sections"][0]["visible"] = False
    assert save(editor, page, document).status_code == 200
    page.refresh_from_db()
    data = editor.get(page_url(page, "preview/")).json()
    assert data["content"] == page.draft_content
    assert data["content"]["sections"][1]["content"]["heading"] == "Saved a moment ago"
    assert data["content"]["sections"][0]["visible"] is False
    assert data["isPublished"] is False


def test_a_published_page_shows_its_draft_and_stays_as_it_is(editor):
    page = make_page(content=valid_document())
    assert save(editor, page, valid_document()).status_code == 200
    publisher = signed_in(make_admin("publisher"))
    document = Page.objects.get(pk=page.pk).draft_content
    for section in document["sections"]:
        section["wording"] = "approved"
    assert save(publisher, page, document).status_code == 200
    in_review(page)
    # Approving wording is reviewing: the Publisher may publish the Editor's changes.
    assert action(publisher, page, "publish").status_code == 200
    page.refresh_from_db()
    live = page.published_revision.content

    document["sections"][1]["content"]["heading"] = "Not public yet"
    assert save(editor, page, document).status_code == 200
    before = stored()
    data = editor.get(page_url(page, "preview/")).json()
    assert data["content"]["sections"][1]["content"]["heading"] == "Not public yet"
    page.refresh_from_db()
    assert page.published_revision.content == live
    assert stored() == before


def test_names_come_from_the_academic_records(editor):
    import_website()
    data = editor.get(page_url(make_page(), "preview/")).json()["shared"]
    assert data["classes"] == {
        str(item.number): {
            "name": item.name,
            "programme": item.programme.key if item.programme else None,
        }
        for item in ClassLevel.objects.select_related("programme")
    }
    assert sorted(data["classes"], key=int) == ["6", "7", "8", "9", "10", "11", "12"]
    assert data["programmes"] == {p.key: {"name": p.name} for p in Programme.objects.all()}
    assert set(data["boards"]) == set(Board.objects.values_list("key", flat=True))
    assert set(data["subjects"]) == set(Subject.objects.values_list("key", flat=True))


# --- the whole website ----------------------------------------------------


def test_previewing_every_page_changes_nothing(editor):
    import_website()
    before, events = stored(), AuditEvent.objects.count()
    pages = Page.objects.all()
    assert len(pages) == 23
    for page in pages:
        assert editor.get(page_url(page, "preview/")).json()["content"] == page.draft_content
    assert stored() == before
    assert AuditEvent.objects.count() == events


def test_each_class_shows_only_its_own_draft(editor):
    import_website()
    pages = {page.class_level.number: page for page in Page.objects.filter(kind="class")}
    assert sorted(pages) == [6, 7, 8, 9, 10, 11, 12]
    for number, page in pages.items():
        document = page.draft_content
        document["sections"][0]["content"]["intro"] = f"Only class {number}"
        assert save(editor, page, document).status_code == 200
    for number, page in pages.items():
        data = editor.get(page_url(page, "preview/")).json()
        assert data["classLevel"] == number
        assert data["content"]["sections"][0]["content"]["intro"] == f"Only class {number}"
