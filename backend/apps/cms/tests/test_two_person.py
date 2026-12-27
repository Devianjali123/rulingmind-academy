"""Two-person approval for pages and website settings (owner decision 2026-12-21).

Made-up pages and accounts in the guarded test database only."""

from __future__ import annotations

import json

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import approval
from apps.cms.models import Page, PageRevision

from .helpers import (
    SECRET_WORDING,
    action,
    approve_all,
    in_review,
    make_page,
    page_url,
    save,
    unpublish,
    valid_document,
)
from .test_site_areas import act, content, draft, get, links_of

pytestmark = pytest.mark.django_db


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


@pytest.fixture
def first():
    return signed_in(make_admin("publisher", "first-publisher@example.test"))


@pytest.fixture
def second():
    return signed_in(make_admin("publisher", "second-publisher@example.test"))


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


def edited(client, text="Changed title", path="/test-page"):
    """A page with approved wording, changed by ``client``."""
    page = make_page(path)
    document = valid_document()
    document["sections"][0]["content"]["title"] = text
    assert save(client, page, document).status_code == 200
    approve_all(page)  # straight in the test database, so nobody becomes an author
    return page


def submit(client, page):
    response = action(client, page, "submit")
    assert response.status_code == 200, response.content
    return response


def refused(action_name):
    return AuditEvent.objects.filter(action=action_name, outcome=AuditEvent.Outcome.DENIED)


# --- pages ----------------------------------------------------------------------------


def test_publishing_needs_a_review_first(first, second):
    page = edited(first)
    response = action(second, page, "publish")
    assert response.status_code == 409 and response.json()["code"] == "review_required"
    event = refused(actions.CONTENT_PUBLISH_REFUSED).get()
    assert event.reason == "not_in_review" and event.target_id == str(page.pk)
    page.refresh_from_db()
    assert page.published_revision_id is None


def test_the_author_never_publishes_their_own_changes(first, second):
    page = edited(first)
    submit(first, page)
    detail = first.get(page_url(page)).json()
    assert detail["approval"] == {"inReview": True, "ownChanges": True}
    response = action(first, page, "publish")
    assert response.status_code == 403 and response.json()["code"] == "own_changes"
    assert "another Publisher or Super Admin" in response.json()["message"]
    assert refused(actions.CONTENT_PUBLISH_REFUSED).get().reason == "own_changes"
    page.refresh_from_db()
    assert page.published_revision_id is None and page.review_state == Page.Review.IN_REVIEW

    assert second.get(page_url(page)).json()["approval"]["ownChanges"] is False
    assert action(second, page, "publish").status_code == 200
    page.refresh_from_db()
    assert page.published_by.email == "second-publisher@example.test"
    published = AuditEvent.objects.get(action=actions.CONTENT_PUBLISHED)
    assert approval.SECOND_PERSON in published.changed_fields
    assert published.actor.email == "second-publisher@example.test"


def test_submitting_and_restoring_count_as_changes(editor, first, second, admin):
    page = edited(editor)
    submit(first, page)  # the Publisher submitted the Editor's work
    assert action(first, page, "publish").json()["code"] == "own_changes"
    assert action(second, page, "publish").status_code == 200

    page = edited(editor, "Another title", "/second-page")
    number = page.revisions.order_by("number").first().number
    page.refresh_from_db()
    restored = second.post(
        page_url(page, f"revisions/{number}/restore/"), {"lockVersion": page.lock_version}
    )
    assert restored.status_code == 200
    approve_all(page)
    in_review(page)
    assert action(second, page, "publish").json()["code"] == "own_changes"
    assert action(admin, page, "publish").status_code == 200


def test_everyone_who_changed_it_is_excluded(editor, first, second, admin):
    page = edited(editor)
    document = Page.objects.get(pk=page.pk).draft_content
    document["sections"][1]["content"]["heading"] = "Changed heading"
    assert save(first, page, document).status_code == 200
    approve_all(page)
    submit(editor, page)
    assert action(first, page, "publish").json()["code"] == "own_changes"
    assert action(second, page, "publish").status_code == 200
    assert action(admin, page, "publish").json()["code"] == "nothing_to_publish"


def test_approving_wording_is_reviewing_not_authoring(editor, first):
    page = make_page()
    assert save(editor, page, valid_document()).status_code == 200
    submit(editor, page)
    page.refresh_from_db()
    for section in ("hero", "intro"):
        body = {"lockVersion": page.lock_version, "section": section, "approved": True}
        assert first.post(page_url(page, "wording/"), body).status_code == 200
        page.refresh_from_db()
    assert page.review_state == Page.Review.IN_REVIEW
    assert first.get(page_url(page)).json()["approval"]["ownChanges"] is False
    assert action(first, page, "publish").status_code == 200
    saved = AuditEvent.objects.filter(
        action=actions.CONTENT_SAVED, actor__email="first-publisher@example.test"
    )
    assert all(approval.WORDING_ONLY in event.changed_fields for event in saved)


def test_a_reviewer_who_edits_becomes_an_author(editor, first, second):
    page = edited(editor)
    submit(editor, page)
    document = Page.objects.get(pk=page.pk).draft_content
    document["sections"][0]["content"]["title"] = "Fixed by the reviewer"
    assert save(first, page, document).status_code == 200
    page.refresh_from_db()
    assert page.review_state == Page.Review.NONE  # the submitted version changed
    approve_all(page)
    submit(editor, page)
    assert action(first, page, "publish").json()["code"] == "own_changes"
    assert action(second, page, "publish").status_code == 200


def test_requesting_changes_then_approving(editor, first):
    page = edited(editor)
    submit(editor, page)
    rejected = action(first, page, "reject", comment="Please shorten the title.")
    assert rejected.status_code == 200
    assert rejected.json()["review"]["state"] == "changes_requested"
    assert action(first, page, "publish").json()["code"] == "review_required"
    document = Page.objects.get(pk=page.pk).draft_content
    document["sections"][0]["content"]["title"] = "Short"
    assert save(editor, page, document).status_code == 200
    approve_all(page)
    submit(editor, page)
    assert action(first, page, "publish").status_code == 200
    assert AuditEvent.objects.filter(action=actions.CONTENT_REJECTED).count() == 1


def test_only_changes_since_the_last_publish_count(first, second):
    page = edited(first)
    submit(first, page)
    assert action(second, page, "publish").status_code == 200
    document = Page.objects.get(pk=page.pk).draft_content
    document["sections"][0]["content"]["title"] = "Second round"
    assert save(second, page, document).status_code == 200
    approve_all(page)
    submit(second, page)
    assert first.get(page_url(page)).json()["approval"]["ownChanges"] is False
    assert action(first, page, "publish").status_code == 200


def test_trimmed_versions_are_covered_by_the_audit_log(first, second):
    page = edited(first)
    PageRevision.objects.filter(page=page).delete()  # as if the history had been trimmed
    in_review(page)
    assert action(first, page, "publish").json()["code"] == "own_changes"
    assert action(second, page, "publish").status_code == 200


def test_unpublishing_stays_a_one_person_action(first, second):
    page = edited(first)
    submit(first, page)
    assert action(second, page, "publish").status_code == 200
    assert unpublish(first, page).status_code == 200  # decision D2
    assert AuditEvent.objects.filter(
        action=actions.CONTENT_UNPUBLISHED, actor__email="first-publisher@example.test"
    ).exists()


def test_the_review_list_says_who_may_review(editor, first, second):
    page = edited(first)
    submit(first, page)
    mine = first.get("/api/admin/cms/reviews/").json()["results"]
    theirs = second.get("/api/admin/cms/reviews/").json()["results"]
    assert [(row["id"], row["ownChanges"]) for row in mine] == [(page.pk, True)]
    assert [(row["id"], row["ownChanges"]) for row in theirs] == [(page.pk, False)]


def test_checking_changes_nothing(editor, first):
    page = edited(editor)
    submit(editor, page)
    before = list(PageRevision.objects.filter(page=page).values())
    page.refresh_from_db()
    checksum, lock = page.draft_checksum, page.lock_version
    for _ in range(3):
        first.get(page_url(page))
        approval.authors(Page.objects.get(pk=page.pk))
    assert list(PageRevision.objects.filter(page=page).values()) == before
    page.refresh_from_db()
    assert (page.draft_checksum, page.lock_version) == (checksum, lock)


def test_refusals_never_log_content(first):
    page = edited(first, SECRET_WORDING)
    submit(first, page)
    action(first, page, "publish", note=SECRET_WORDING)
    logged = json.dumps(list(AuditEvent.objects.values()), default=str)
    assert SECRET_WORDING not in logged and "127.0.0.1" not in logged


# --- website settings -------------------------------------------------------------------


@pytest.mark.parametrize("key", ["details", "contact", "legal"])
def test_super_admin_areas_are_approved_by_another_person(key, admin, first):
    """Decision D1: only a Super Admin edits; a different Publisher or Super
    Admin approves and publishes."""
    row = get(first, key)
    assert (row["mayEdit"], row["mayPublish"]) == (False, True)
    assert draft(first, key).status_code == 403
    assert draft(admin, key).status_code == 200
    assert act(admin, key, "submit").status_code == 200
    refusal = act(admin, key, "publish", confirmedLinks=links_of(admin, key))
    assert refusal.status_code == 403 and refusal.json()["code"] == "own_changes"
    assert get(admin, key)["approval"] == {"inReview": True, "ownChanges": True}
    assert get(first, key)["approval"] == {"inReview": True, "ownChanges": False}
    response = act(first, key, "publish", confirmedLinks=links_of(first, key))
    assert response.status_code == 200, response.content
    assert get(admin, key)["isPublished"] is True
    assert refused(actions.SITE_PUBLISH_REFUSED).get().reason == "own_changes"
    event = AuditEvent.objects.get(action=actions.SITE_PUBLISHED)
    assert approval.SECOND_PERSON in event.changed_fields


def test_a_publisher_may_send_super_admin_settings_back(admin, first):
    assert draft(admin, "legal").status_code == 200
    assert act(admin, "legal", "submit").status_code == 200
    assert act(first, "legal", "reject", comment="Please check.").status_code == 200
    assert get(admin, "legal")["reviewState"] == "changes_requested"
    assert (
        first.post(
            "/api/admin/cms/site/legal/revisions/1/restore/",
            {"lockVersion": get(first, "legal")["lockVersion"]},
        ).status_code
        == 403
    )  # restoring is editing: Super Admin only


def test_a_second_super_admin_may_publish(admin):
    other = signed_in(make_admin("super_admin", "second-admin@example.test"))
    value = content("footer")
    assert draft(admin, "footer", value).status_code == 200
    assert act(admin, "footer", "submit").status_code == 200
    assert (
        act(other, "footer", "publish", confirmedLinks=links_of(other, "footer")).status_code == 200
    )


def test_settings_review_list_says_who_may_review(admin, first):
    draft(admin, "header")
    act(admin, "header", "submit")
    mine = admin.get("/api/admin/cms/reviews/").json()["areas"]
    theirs = first.get("/api/admin/cms/reviews/").json()["areas"]
    assert [(row["key"], row["ownChanges"]) for row in mine] == [("header", True)]
    assert [(row["key"], row["ownChanges"]) for row in theirs] == [("header", False)]
