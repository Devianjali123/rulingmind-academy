"""Page API: permissions, drafts, locking, review, publishing, revisions, audit."""

from __future__ import annotations

import json

import pytest

from apps.academics.models import ClassLevel
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import services
from apps.cms.models import Page, PageRevision

from .helpers import (
    PAGES_URL,
    SECRET_WORDING,
    TYPES_URL,
    action,
    delete_page,
    make_page,
    page_url,
    publish,
    save,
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


def audit_text() -> str:
    return json.dumps(list(AuditEvent.objects.values()), default=str)


# --- access ---------------------------------------------------------------


def test_anonymous_and_csrf():
    page = make_page()
    anonymous = AdminClient()
    assert anonymous.get(PAGES_URL).status_code == 401
    assert anonymous.get(TYPES_URL).status_code == 401
    client = signed_in(make_admin("editor"))
    response = client.send("put", page_url(page, "draft/"), {"lockVersion": 1}, csrf=False)
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


@pytest.mark.parametrize(
    ("role", "can_read"),
    [
        ("super_admin", True),
        ("publisher", True),
        ("editor", True),
        ("viewer", True),
        ("enquiry_manager", False),
    ],
)
def test_who_can_read(role, can_read):
    make_page()
    client = signed_in(make_admin(role))
    expected = 200 if can_read else 403
    assert client.get(PAGES_URL).status_code == expected
    assert client.get(TYPES_URL).status_code == expected


def test_viewer_cannot_change_anything():
    page = make_page()
    client = signed_in(make_admin("viewer"))
    assert save(client, page, valid_document()).status_code == 403
    assert action(client, page, "submit").status_code == 403
    assert action(client, page, "publish").status_code == 403
    assert client.post(PAGES_URL, {"path": "/new", "title": "New"}).status_code == 403
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count() == 4


def test_editor_cannot_publish_reject_or_unpublish(editor):
    page = make_page(path="/custom", kind="custom")
    assert save(editor, page, valid_document()).status_code == 200
    assert action(editor, page, "publish").status_code == 403
    assert action(editor, page, "reject", comment="No").status_code == 403
    assert editor.post(page_url(page, "unpublish/")).status_code == 403


# --- section library --------------------------------------------------------


def test_section_types_endpoint(editor):
    body = editor.get(TYPES_URL).json()
    assert len(body["sectionTypes"]) == 21  # Testimonials added in Stage 5-6
    assert "compass" in body["icons"] and "grid" in body["patterns"]
    assert body["limits"] == {"sections": 30, "documentBytes": 204800}


# --- drafts -----------------------------------------------------------------


def test_save_draft_creates_revision_and_audits_names_only(editor):
    page = make_page()
    document = valid_document()
    document["sections"][1]["content"]["heading"] = SECRET_WORDING
    response = save(editor, page, document)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["saved"] is True
    assert body["page"]["lockVersion"] == 2
    assert body["page"]["hasUnpublishedChanges"] is True
    assert body["page"]["content"]["sections"][1]["content"]["heading"] == SECRET_WORDING
    revision = PageRevision.objects.get(page=page)
    assert (revision.number, revision.kind) == (1, "save")
    event = AuditEvent.objects.get(action=actions.CONTENT_SAVED)
    assert event.target_type == "cms.page" and event.target_id == str(page.pk)
    assert set(event.changed_fields) == {
        "seo",
        "breadcrumbs",
        "section:hero",
        "section:intro",
        "section-added:hero",
        "section-added:intro",
    }
    assert SECRET_WORDING not in audit_text()


def test_identical_save_is_a_no_op(editor):
    page = make_page()
    save(editor, page, valid_document())
    response = save(editor, page, valid_document())
    assert response.json()["saved"] is False
    assert PageRevision.objects.filter(page=page).count() == 1
    assert AuditEvent.objects.filter(action=actions.CONTENT_SAVED).count() == 1


def test_stale_lock_version_is_a_conflict(editor, publisher):
    page = make_page()
    assert save(editor, page, valid_document(), lock=1).status_code == 200
    document = valid_document()
    document["seo"]["title"] = "Someone else"
    response = save(publisher, page, document, lock=1)
    assert response.status_code == 409
    assert response.json()["code"] == "edit_conflict"
    assert response.json()["lockVersion"] == 2
    page.refresh_from_db()
    assert page.draft_content["seo"]["title"] == "Test page"  # never overwritten
    for bad in ("2", True, 0, 99):
        assert save(editor, page, document, lock=bad).status_code == 409


def test_invalid_draft_is_refused_with_locations(editor):
    page = make_page()
    document = valid_document()
    document["sections"][0]["content"]["title"] = "<script>x</script>"
    response = save(editor, page, document)
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_content"
    assert response.json()["errors"][0]["path"] == "sections[0].content.title"
    page.refresh_from_db()
    assert page.lock_version == 1 and not PageRevision.objects.exists()


def test_missing_draft_content_is_refused(editor):
    page = make_page()
    response = editor.send("put", page_url(page, "draft/"), {"lockVersion": 1})
    assert response.status_code == 400


# --- review and publishing ---------------------------------------------------


def test_editor_submits_publisher_requests_changes_then_publishes(editor, publisher):
    page = make_page()
    save(editor, page, valid_document())
    response = action(editor, page, "submit", note="Ready")
    assert response.status_code == 200
    assert response.json()["review"]["state"] == "in_review"
    assert action(editor, page, "submit").json()["code"] == "already_submitted"

    assert action(publisher, page, "reject").status_code == 400  # comment required
    response = action(publisher, page, "reject", comment="Please shorten the title.")
    assert response.json()["review"] == {
        **response.json()["review"],
        "state": "changes_requested",
        "comment": "Please shorten the title.",
    }
    document = valid_document()
    document["sections"][0]["content"]["title"] = "Shorter"
    save(editor, page, document)
    action(editor, page, "submit")
    response = publish(publisher, page, note="Approved")
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["isPublished"] is True
    assert body["hasUnpublishedChanges"] is False
    assert body["review"]["state"] == "none"
    page.refresh_from_db()
    assert page.published_revision.kind == "publish"
    assert page.published_revision.content == page.draft_content
    assert action(publisher, page, "publish").json()["code"] == "nothing_to_publish"
    assert list(
        AuditEvent.objects.filter(target_type="cms.page")
        .order_by("id")
        .values_list("action", flat=True)
    ) == [
        actions.CONTENT_SAVED,
        actions.CONTENT_SUBMITTED,
        actions.CONTENT_REJECTED,
        actions.CONTENT_SAVED,
        actions.CONTENT_SUBMITTED,
        actions.CONTENT_PUBLISHED,
    ]


def test_publisher_may_publish_own_edits(publisher):
    page = make_page()
    save(publisher, page, valid_document())
    assert publish(publisher, page).status_code == 200


def test_saving_during_review_returns_page_to_draft(editor):
    page = make_page()
    save(editor, page, valid_document())
    action(editor, page, "submit")
    document = valid_document()
    document["seo"]["description"] = "Changed after submitting."
    assert save(editor, page, document).json()["page"]["review"]["state"] == "none"


def test_publish_refused_while_shared_data_is_missing(publisher):
    page = make_page()
    document = valid_document()
    document["sections"].append(
        {
            "id": "classes",
            "type": "class_selector",
            "content": {"classes": [{"id": "c10", "classLevel": 10}]},
        }
    )
    assert save(publisher, page, document).status_code == 200  # drafts may reference it
    detail = publisher.get(page_url(page)).json()
    assert detail["problems"][0]["path"] == "sections[2].content.classes[0].classLevel"
    response = publish(publisher, page)
    assert response.status_code == 400
    assert response.json()["errors"][0]["path"] == "sections[2].content.classes[0].classLevel"
    page.refresh_from_db()
    assert page.published_revision is None
    ClassLevel.objects.create(number=10, name="Class 10")
    assert publish(publisher, page).status_code == 200


def test_publish_signal_fires_after_commit(publisher, django_capture_on_commit_callbacks):
    received = []

    def listener(sender, page, **kwargs):
        received.append(page.pk)

    services.page_published.connect(listener)
    try:
        page = make_page()
        save(publisher, page, valid_document())
        with django_capture_on_commit_callbacks(execute=True):
            assert publish(publisher, page).status_code == 200
    finally:
        services.page_published.disconnect(listener)
    assert received == [page.pk]


def test_core_pages_cannot_be_unpublished_or_deleted(publisher, super_admin):
    page = make_page(path="/about", system=True)
    save(publisher, page, valid_document())
    publish(publisher, page)
    response = unpublish(publisher, page)
    assert response.status_code == 409 and response.json()["code"] == "system_page"
    response = delete_page(super_admin, page)
    assert response.status_code == 409 and response.json()["code"] == "system_page"
    page.refresh_from_db()
    assert page.published_revision is not None


def test_hidden_section_on_core_page(publisher):
    page = make_page(path="/about", system=True)
    document = valid_document()
    document["sections"][1]["visible"] = False
    response = save(publisher, page, document)
    assert response.json()["page"]["content"]["sections"][1]["visible"] is False


def test_custom_page_unpublish(publisher):
    page = make_page(path="/open-day", kind="custom")
    save(publisher, page, valid_document())
    publish(publisher, page)
    response = unpublish(publisher, page)
    assert response.status_code == 200
    assert response.json()["isPublished"] is False
    assert unpublish(publisher, page).json()["code"] == "not_published"


# --- custom pages (Super Admin only) --------------------------------------------


def test_only_super_admin_creates_custom_pages(publisher, super_admin):
    assert publisher.post(PAGES_URL, {"path": "/open-day", "title": "Open day"}).status_code == 403
    response = super_admin.post(PAGES_URL, {"path": "/open-day", "title": "Open day"})
    assert response.status_code == 201, response.content
    body = response.json()
    assert (body["kind"], body["isSystem"], body["isPublished"]) == ("custom", False, False)
    # The search title starts as the page name, so the first save is valid.
    assert body["content"] == {
        "seo": {"title": "Open day", "description": ""},
        "breadcrumbs": [],
        "sections": [],
    }
    assert AuditEvent.objects.filter(action=actions.PAGE_CREATED).count() == 1


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/about",
        "/class-7",
        "/class-10/cbse",
        "/subjects/science",
        "/admin",
        "/admin/x",
        "/api/x",
        "/_next",
        "/media/x",
        "/Open-Day",
        "/open-day/",
        "open-day",
        "/open day",
        "//evil",
        42,
        None,
    ],
)
def test_reserved_or_invalid_paths(super_admin, path):
    response = super_admin.post(PAGES_URL, {"path": path, "title": "Page"})
    assert response.status_code == 400, path
    assert "path" in response.json()["fields"]


def test_duplicate_path_and_title_rules(super_admin):
    super_admin.post(PAGES_URL, {"path": "/open-day", "title": "Open day"})
    assert super_admin.post(PAGES_URL, {"path": "/open-day", "title": "x"}).status_code == 409
    response = super_admin.post(PAGES_URL, {"path": "/other", "title": "<b>x</b>"})
    assert response.status_code == 400


def test_rename_and_move_custom_page(super_admin):
    page = make_page(path="/open-day", kind="custom")
    response = super_admin.patch(
        page_url(page), {"lockVersion": 1, "title": "Open evening", "path": "/open-evening"}
    )
    assert response.status_code == 200
    assert (response.json()["title"], response.json()["path"]) == ("Open evening", "/open-evening")
    event = AuditEvent.objects.get(action=actions.PAGE_UPDATED)
    assert sorted(event.changed_fields) == ["path", "title"]
    system = make_page(path="/about", system=True)
    response = super_admin.patch(page_url(system), {"lockVersion": 1, "path": "/about-us"})
    assert response.status_code == 409 and response.json()["code"] == "path_locked"


def test_delete_rules(super_admin, publisher):
    draft_only = make_page(path="/draft-only", kind="custom")
    save(super_admin, draft_only, valid_document())
    assert delete_page(publisher, draft_only).status_code == 403
    assert delete_page(super_admin, draft_only).status_code == 204
    assert not Page.objects.filter(pk=draft_only.pk).exists()
    assert AuditEvent.objects.filter(action=actions.PAGE_DELETED).count() == 1

    was_live = make_page(path="/was-live", kind="custom")
    save(super_admin, was_live, valid_document())
    publish(super_admin, was_live)
    unpublish(super_admin, was_live)
    response = delete_page(super_admin, was_live)
    assert response.status_code == 409 and response.json()["code"] == "was_published"


# --- revisions ----------------------------------------------------------------


def test_revision_history_and_restore(editor, publisher):
    page = make_page()
    first = valid_document()
    save(editor, page, first)
    second = valid_document()
    second["seo"]["title"] = "Second title"
    save(editor, page, second)
    publish(publisher, page)
    listing = editor.get(page_url(page, "revisions/")).json()["results"]
    assert [(r["number"], r["kind"], r["isLive"]) for r in listing] == [
        (3, "publish", True),
        (2, "save", False),
        (1, "save", False),
    ]
    assert "content" not in listing[0]
    detail = editor.get(page_url(page, "revisions/1/")).json()
    assert detail["content"]["seo"]["title"] == "Test page"
    assert editor.get(page_url(page, "revisions/99/")).status_code == 404

    response = action(editor, page, "revisions/1/restore")
    assert response.status_code == 200
    assert response.json()["content"]["seo"]["title"] == "Test page"
    assert response.json()["hasUnpublishedChanges"] is True
    restored = PageRevision.objects.get(page=page, number=4)
    assert (restored.kind, restored.restored_from) == ("restore", 1)
    assert AuditEvent.objects.filter(action=actions.CONTENT_RESTORED).count() == 1


def test_revision_retention_keeps_published_and_newest_drafts(publisher, monkeypatch):
    monkeypatch.setattr(services, "DRAFT_REVISIONS_KEPT", 3)
    page = make_page()
    for n in range(4):
        document = valid_document()
        document["seo"]["title"] = f"Version {n}"
        save(publisher, page, document)
    publish(publisher, page)  # revision 5
    for n in range(4, 9):
        document = valid_document()
        document["seo"]["title"] = f"Version {n}"
        save(publisher, page, document)  # revisions 6-10
    kept = list(
        PageRevision.objects.filter(page=page).order_by("number").values_list("number", "kind")
    )
    assert kept == [(5, "publish"), (8, "save"), (9, "save"), (10, "save")]


def test_revisions_are_append_only():
    page = make_page()
    revision = services.add_revision(page, "save", valid_document(), None)
    revision.note = "changed"
    with pytest.raises(RuntimeError):
        revision.save()
