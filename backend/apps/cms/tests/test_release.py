"""Stage 8: review list, section approval, publishing checks, links, versions,
new pages and deletion. Synthetic pages in the guarded test database only."""

from __future__ import annotations

import copy
import json

import pytest

from apps.academics.models import ClassLevel
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page, PageRevision, SiteArea
from apps.media_library.tests.helpers import document_with, upload

from .helpers import (
    CMS,
    PAGES_URL,
    SECRET_WORDING,
    action,
    approve_all,
    delete_page,
    in_review,
    make_page,
    page_url,
    publish,
    save,
    second_reviewer,
    unpublish,
    valid_document,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher"))


@pytest.fixture
def super_admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def website():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


def linking_document(href="/open-day", *, title="Test title"):
    document = valid_document()
    document["sections"][0]["content"]["title"] = title
    document["sections"][0]["content"]["links"][0]["href"] = href
    return document


def stored_pages(**exclude) -> str:
    """Everything stored about the pages and their versions, as text."""
    pages = list(Page.objects.exclude(**exclude).order_by("pk").values())
    versions = list(PageRevision.objects.filter(page__in=[p["id"] for p in pages]).values())
    return json.dumps([pages, versions], default=str, sort_keys=True)


def approve(client, page, section, approved=True, lock=None):
    page.refresh_from_db()
    return client.post(
        page_url(page, "wording/"),
        {"lockVersion": lock or page.lock_version, "section": section, "approved": approved},
    )


# --- permissions -----------------------------------------------------------------

MANAGE, PUBLISH, EDIT, VIEW = (
    {"super_admin"},
    {"super_admin", "publisher"},
    {"super_admin", "publisher", "editor"},
    {"super_admin", "publisher", "editor", "viewer"},
)


@pytest.mark.parametrize(
    "role", ["super_admin", "publisher", "editor", "viewer", "enquiry_manager"]
)
def test_every_role_on_every_action(role):
    page = make_page("/open-day", "custom", content=valid_document())
    PageRevision.objects.create(page=page, number=1, kind="save", content={}, checksum="x")
    client = signed_in(make_admin(role))
    url = lambda suffix: page_url(page, suffix)  # noqa: E731
    # Refused by permission (403), or let through to the next check (anything else).
    answers = {
        "reviews": (client.get(f"{CMS}/reviews/"), VIEW),
        "checks": (client.get(url("checks/")), VIEW),
        "version preview": (client.get(url("revisions/1/preview/")), VIEW),
        "wording": (client.post(url("wording/"), {}), PUBLISH),
        "publish": (client.post(url("publish/"), {}), PUBLISH),
        "unpublish": (client.post(url("unpublish/"), {}), PUBLISH),
        "create": (client.post(PAGES_URL, {}), MANAGE),
        "rename": (client.patch(url(""), {}), MANAGE),
        "delete": (client.post(url("delete/"), {}), MANAGE),
    }
    allowed = {name for name, (response, _) in answers.items() if response.status_code != 403}
    assert allowed == {name for name, (_, roles) in answers.items() if role in roles}
    page.refresh_from_db()
    assert page.lock_version == 1 and page.published_revision is None


def test_nothing_without_signing_in(client):
    page = make_page()
    for suffix in ("checks/", "revisions/1/preview/"):
        assert client.get(page_url(page, suffix)).status_code == 401
    for suffix in ("wording/", "publish/", "unpublish/", "delete/"):
        assert client.post(page_url(page, suffix)).status_code in (401, 403)


# --- two people at once -------------------------------------------------------------


@pytest.mark.parametrize("lock", [None, 99, "1", True])
def test_every_change_must_name_the_version_it_started_from(super_admin, lock):
    page = make_page("/open-day", "custom")
    save(super_admin, page, valid_document())
    approve_all(page)
    before = stored_pages()
    body = {"lockVersion": lock, "confirmedLinks": [], "path": page.path}
    for suffix in ("submit/", "publish/", "unpublish/", "delete/", "revisions/1/restore/"):
        response = super_admin.post(page_url(page, suffix), body)
        assert (response.status_code, response.json()["code"]) == (409, "edit_conflict"), suffix
    response = super_admin.patch(page_url(page), {"lockVersion": lock, "title": "New"})
    assert response.json()["code"] == "edit_conflict"
    assert approve(super_admin, page, "hero", False, lock="x").json()["code"] == "edit_conflict"
    assert stored_pages() == before


# --- wording approval, one section at a time ----------------------------------------


def test_each_section_is_approved_separately_before_publishing(editor, publisher):
    page = make_page()
    save(editor, page, valid_document())
    action(editor, page, "submit", note="Please check")
    assert [s["id"] for s in editor.get(page_url(page, "checks/")).json()["unapproved"]] == [
        "hero",
        "intro",
    ]
    assert approve(editor, page, "hero").status_code == 403
    for left in (["intro"], []):
        assert action(publisher, page, "publish").json()["code"] == "wording_not_approved"
        section = "hero" if left else "intro"
        body = approve(publisher, page, section).json()
        assert body["review"]["state"] == "in_review"  # approving keeps the review
        waiting = publisher.get(page_url(page, "checks/")).json()["unapproved"]
        assert [s["id"] for s in waiting] == left
    page.refresh_from_db()
    assert page.published_revision is None  # approving never publishes
    assert action(publisher, page, "publish").status_code == 200
    fields = AuditEvent.objects.filter(action=actions.CONTENT_SAVED).values_list(
        "changed_fields", flat=True
    )
    assert "wording:hero" in fields[1] and "wording:intro" in fields[0]


def test_withdrawing_and_unknown_sections(publisher):
    page = make_page()
    save(publisher, page, valid_document())
    approve(publisher, page, "hero")
    assert approve(publisher, page, "hero", False).status_code == 200
    page.refresh_from_db()
    assert page.draft_content["sections"][0]["wording"] == "draft"
    notes = list(page.revisions.order_by("-number").values_list("note", flat=True)[:2])
    assert notes == ["Wording approval withdrawn: Test title", "Wording approved: Test title"]
    assert approve(publisher, page, "nothing").status_code == 404
    bad = {"lockVersion": page.lock_version, "section": "hero", "approved": "yes"}
    assert publisher.post(page_url(page, "wording/"), bad).status_code == 400


def test_hidden_sections_do_not_block_but_block_again_once_shown(publisher):
    page = make_page()
    document = valid_document()
    document["sections"][0]["wording"] = "approved"
    document["sections"][1]["visible"] = False
    save(publisher, page, document)
    in_review(page)
    assert action(second_reviewer(), page, "publish").status_code == 200
    document["sections"][1]["visible"] = True
    save(publisher, page, document)
    assert action(second_reviewer(), page, "publish").json()["code"] == "wording_not_approved"


def test_a_page_that_shows_nothing_cannot_be_published(publisher):
    page = make_page()
    document = valid_document()
    for section in document["sections"]:
        section.update(visible=False, wording="approved")
    save(publisher, page, document)
    response = action(publisher, page, "publish")
    assert response.status_code == 400 and response.json()["errors"][0]["path"] == "sections"


# --- review list ----------------------------------------------------------------------


def test_review_list(editor, publisher):
    first, second, _third = make_page("/one"), make_page("/two"), make_page("/three")
    for page in (first, second):
        save(editor, page, valid_document())
        action(editor, page, "submit", note=f"Note for {page.path}")
    action(publisher, second, "reject", comment="Shorter, please.")
    rows = publisher.get(f"{CMS}/reviews/").json()["results"]
    assert [(r["path"], r["reviewState"], r["note"], r["comment"]) for r in rows] == [
        ("/one", "in_review", "Note for /one", ""),
        ("/two", "changes_requested", "Note for /two", "Shorter, please."),
    ]
    assert rows[0]["submittedBy"] == "editor@example.test"
    assert rows[0]["unapprovedCount"] == 2
    assert "content" not in rows[0]


# --- links --------------------------------------------------------------------------


def test_links_are_found_in_every_place(super_admin):
    target = make_page("/class-9", "class")
    button = linking_document("/class-9#boards", title="Button page")
    text = valid_document()
    text["sections"][1]["content"]["body"][0]["children"][1]["href"] = "/class-9"
    tiles = valid_document()
    tiles["sections"][1] = {
        "id": "tiles",
        "type": "class_selector",
        "content": {"heading": "Tiles", "classes": [{"id": "c9", "classLevel": 9}]},
    }
    crumbs = valid_document()
    crumbs["breadcrumbs"][0]["href"] = "/class-9"
    near_miss = linking_document("/class-9/extra")
    for path, document in {
        "/a-button": button,
        "/b-text": text,
        "/c-tiles": tiles,
        "/d-crumbs": crumbs,
        "/e-other": near_miss,
        "/class-9": button,  # a page's links to itself do not count
    }.items():
        page = target if path == "/class-9" else make_page(path)
        assert save(super_admin, page, document).status_code == 200
    items = [{"id": "nine", "label": "Class 9", "href": "/class-9"}]
    SiteArea.objects.create(key="header", lock_version=1, draft_content={"menu": {"items": items}})
    found = super_admin.get(page_url(target, "checks/")).json()["linkedFrom"]
    assert [(f["title"], f["draft"]) for f in found] == [
        ("Page /a-button", ["Button page"]),
        ("Page /b-text", ["Heading"]),
        ("Page /c-tiles", ["Tiles"]),
        ("Page /d-crumbs", ["Breadcrumbs"]),
        ("Header menu", ["Class 9"]),
    ]


def test_links_to_unpublished_pages_warn_but_do_not_block(publisher):
    make_page("/known")
    live = make_page("/live")
    save(publisher, live, linking_document("#intro"))
    publish(publisher, live)
    page = make_page()
    document = linking_document("/known")
    links = document["sections"][0]["content"]["links"]
    links += [
        {"id": "b", "label": "Live", "href": "/live"},
        {"id": "c", "label": "Nowhere", "href": "/nowhere"},
        {"id": "d", "label": "Hidden", "href": "/hidden-link", "visible": False},
    ]
    document["breadcrumbs"] = []
    save(publisher, page, document)
    assert publisher.get(page_url(page, "checks/")).json()["unpublishedLinks"] == [
        {"path": "/known", "title": "Page /known"},
        {"path": "/nowhere", "title": None},
    ]
    assert publish(publisher, page).status_code == 200


def test_unpublishing_needs_exactly_the_links_that_were_shown(publisher):
    page, other, late = make_page("/open-day", "custom"), make_page("/other"), make_page("/late")
    save(publisher, page, valid_document())
    publish(publisher, page)
    save(publisher, other, linking_document())
    publish(publisher, other)
    save(publisher, other, linking_document("/elsewhere"))  # still linked from the live version

    response = action(publisher, page, "unpublish")
    assert (response.status_code, response.json()["code"]) == (409, "links_not_confirmed")
    link = response.json()["linkedFrom"][0]
    assert (link["path"], link["draft"], link["live"]) == ("/other", [], ["Test title"])
    assert unpublish(publisher, page).json()["code"] == "links_not_confirmed"

    save(publisher, late, linking_document())  # somebody adds a link meanwhile
    assert unpublish(publisher, page, link["key"]).json()["code"] == "links_not_confirmed"
    page.refresh_from_db()
    assert page.published_revision is not None
    response = unpublish(publisher, page, link["key"], f"page:{late.pk}")
    assert response.status_code == 200 and response.json()["isPublished"] is False
    assert page.revisions.filter(kind="publish").count() == 1  # the history stays


# --- new pages ------------------------------------------------------------------------


def test_every_page_can_be_the_start_of_an_independent_copy(website, super_admin):
    """All 23 pages, and none of them changes."""
    originals = list(Page.objects.order_by("pk"))
    before = stored_pages(kind="custom")
    for n, source in enumerate(originals):
        body = {"title": f"Copy {n}", "path": f"/copy-{n}", "copyFrom": source.pk}
        response = super_admin.post(PAGES_URL, body)
        assert response.status_code == 201, (source.path, response.content)
        data = response.json()
        assert data["kind"] == "custom" and not data["isSystem"] and not data["isPublished"]
        kept = [s["id"] for s in data["content"]["sections"]]
        fixed = {"form_section", "class_overview", "board_profile"}
        assert kept == [s["id"] for s in source.draft_content["sections"] if s["type"] not in fixed]
        assert len(data["leftOut"]) == len(source.draft_content["sections"]) - len(kept)
        assert {s["wording"] for s in data["content"]["sections"]} == {"draft"}
        assert data["content"]["seo"] == {"title": f"Copy {n}", "description": ""}
        assert f'"{source.path}#' not in json.dumps(data["content"])
        assert data["problems"] == []
    assert stored_pages(kind="custom") == before

    # Changing the copy never changes the original, and the other way round.
    nine = Page.objects.get(path="/class-9")
    copied = Page.objects.get(title=f"Copy {originals.index(nine)}")
    changed = copy.deepcopy(copied.draft_content)
    changed["sections"][0]["content"]["title"] = "Only in the copy"
    assert save(super_admin, copied, changed).status_code == 200
    assert stored_pages(kind="custom") == before
    copied.refresh_from_db()
    mine = copied.draft_content
    changed = copy.deepcopy(nine.draft_content)
    changed["sections"][0]["content"]["title"] = "Only in the original"
    assert save(super_admin, nine, changed).status_code == 200
    copied.refresh_from_db()
    assert copied.draft_content == mine
    assert Page.objects.filter(published_revision__isnull=False).count() == 0
    assert ClassLevel.objects.count() == 7


def test_new_pages_start_their_history_and_are_audited(super_admin):
    empty = super_admin.post(PAGES_URL, {"title": "Open day", "path": "/open-day"}).json()
    source = make_page("/about", system=True, content=None)
    save(super_admin, source, linking_document("/about#intro", title=SECRET_WORDING))
    body = {"title": "Second", "path": "/second", "copyFrom": source.pk}
    copied = super_admin.post(PAGES_URL, body).json()
    assert (empty["leftOut"], copied["leftOut"]) == ([], [])
    assert empty["content"]["seo"]["title"] == "Open day"  # so that the first save works
    notes = [Page.objects.get(pk=page["id"]).revisions.get().note for page in (empty, copied)]
    assert notes == ["New page", "New page, copied from Page /about"]
    assert copied["content"]["sections"][0]["content"]["links"][0]["href"] == "#intro"
    assert copied["content"]["breadcrumbs"][-1]["label"] == "Second"
    events = AuditEvent.objects.filter(action=actions.PAGE_CREATED)
    assert [e.changed_fields for e in events.order_by("id")] == [[], ["copied-from:/about"]]
    assert SECRET_WORDING not in json.dumps(list(AuditEvent.objects.values()), default=str)


def test_wrong_starting_points(super_admin):
    body = {"title": "Open day", "path": "/open-day"}
    assert super_admin.post(PAGES_URL, {**body, "copyFrom": 9999}).status_code == 404
    for wrong in ("1", True, [1]):
        assert super_admin.post(PAGES_URL, {**body, "copyFrom": wrong}).status_code == 400
    assert not Page.objects.exists()


def test_a_copy_uses_the_same_uploaded_image(super_admin):
    image, source = upload(super_admin), make_page()
    save(super_admin, source, document_with(image))
    body = {"title": "Copy", "path": "/copy", "copyFrom": source.pk}
    copied = super_admin.post(PAGES_URL, body).json()
    assert copied["images"][image["id"]]["name"] == image["name"]
    assert len(super_admin.get(f"/api/admin/media/{image['id']}/").json()["uses"]) == 2


# --- deleting -------------------------------------------------------------------------


def test_deleting_is_protected_at_every_step(super_admin, publisher):
    page, other = make_page("/open-day", "custom"), make_page("/other")
    save(super_admin, page, valid_document())
    save(super_admin, other, linking_document())
    response = delete_page(super_admin, page)
    assert (response.status_code, response.json()["code"]) == (409, "linked")
    assert response.json()["linkedFrom"][0]["path"] == "/other"
    save(super_admin, other, linking_document("/elsewhere"))
    for typed in ("", "open-day", "/Open-Day", "/other"):
        response = delete_page(super_admin, page, typed)
        assert response.status_code == 400 and "path" in response.json()["fields"]
    assert delete_page(publisher, page).status_code == 403
    assert Page.objects.filter(pk=page.pk).exists()
    assert delete_page(super_admin, page).status_code == 204
    assert not PageRevision.objects.filter(page_id=page.pk).exists()
    assert Page.objects.get().path == "/other"
    assert (
        super_admin.client.delete(page_url(other), HTTP_X_CSRFTOKEN=super_admin.token).status_code
        == 405
    )


def test_the_23_core_pages_cannot_be_deleted_moved_or_unpublished(website, super_admin):
    before = stored_pages()
    for page in Page.objects.all():
        assert delete_page(super_admin, page).json()["code"] == "system_page"
        assert unpublish(super_admin, page).json()["code"] == "system_page"
        body = {"lockVersion": page.lock_version, "path": "/somewhere-else"}
        assert super_admin.patch(page_url(page), body).json()["code"] == "path_locked"
    assert stored_pages() == before


def test_address_is_fixed_after_publishing(super_admin):
    page = make_page("/open-day", "custom")
    save(super_admin, page, valid_document())
    publish(super_admin, page)
    unpublish(super_admin, page)
    page.refresh_from_db()
    body = {"lockVersion": page.lock_version, "path": "/new-address"}
    assert super_admin.patch(page_url(page), body).json()["code"] == "path_locked"
    body = {"lockVersion": page.lock_version, "title": "New name", "path": page.path}
    assert super_admin.patch(page_url(page), body).json()["title"] == "New name"


# --- versions -------------------------------------------------------------------------


def test_an_earlier_version_can_be_previewed(editor, publisher):
    page = make_page()
    save(editor, page, linking_document(title="First words"))
    publish(publisher, page)
    save(editor, page, linking_document(title="Second words"))
    before = stored_pages()
    data = editor.get(page_url(page, "revisions/2/preview/")).json()
    assert data["content"]["sections"][0]["content"]["title"] == "First words"
    assert data["version"]["number"] == 2 and data["version"]["isLive"] is True
    assert set(data["shared"]) == {"programmes", "classes", "boards", "subjects", "testimonials"}
    assert editor.get(page_url(page, "revisions/99/preview/")).status_code == 404
    assert editor.get(page_url(page, "revisions/1/")).json()["images"] == {}
    assert stored_pages() == before


# --- classes --------------------------------------------------------------------------


def test_publishing_one_class_leaves_the_other_22_pages_alone(website, publisher):
    """In the test database only: the real pages are never published by tests."""
    nine = Page.objects.get(path="/class-9")
    before = stored_pages(path="/class-9")
    sections = [section["id"] for section in nine.draft_content["sections"]]
    assert action(publisher, nine, "publish").json()["code"] == "wording_not_approved"
    for section in sections:
        assert approve(publisher, nine, section).status_code == 200
    in_review(nine)
    # Imported text, and wording approvals only: the Publisher changed nothing.
    assert action(publisher, nine, "publish").status_code == 200
    assert stored_pages(path="/class-9") == before
    live = Page.objects.filter(published_revision__isnull=False)
    assert [page.path for page in live] == ["/class-9"]
