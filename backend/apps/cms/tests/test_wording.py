"""Wording approval: Super Admin and Publisher only, separate from publishing."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission

from apps.accounts import roles
from apps.adminconsole.tests.helpers import SESSION_URL, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import action, make_page, page_url, save, valid_document

pytestmark = pytest.mark.django_db


def document(intro="draft", heading="Heading", **section):
    result = valid_document()
    result["sections"][1].update(wording=intro, **section)
    result["sections"][1]["content"]["heading"] = heading
    return result


def marks(page):
    page.refresh_from_db()
    return [section["wording"] for section in page.draft_content["sections"]]


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher"))


@pytest.fixture
def approved_page(publisher):
    page = make_page()
    assert save(publisher, page, document("approved")).status_code == 200
    return page


@pytest.mark.parametrize("role", ["super_admin", "publisher"])
def test_super_admin_and_publisher_can_approve(role):
    client = signed_in(make_admin(role))
    page = make_page()
    save(client, page, document())
    assert save(client, page, document("approved")).status_code == 200
    assert marks(page) == ["draft", "approved"]
    event = AuditEvent.objects.filter(action=actions.CONTENT_SAVED).first()
    assert "wording:intro" in event.changed_fields


def test_editor_cannot_approve_own_wording(editor):
    page = make_page()
    assert save(editor, page, document("approved")).status_code == 403  # a new section
    save(editor, page, document())
    for attempt in (document("approved"), document("approved", "Changed as well")):
        response = save(editor, page, attempt)
        assert response.status_code == 403
        assert "Publisher" in response.json()["message"]
    assert marks(page) == ["draft", "draft"]
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count() == 3


def test_publish_permission_alone_does_not_allow_approval():
    user = make_admin("editor")
    user.user_permissions.add(Permission.objects.get(codename="publish_content"))
    client = signed_in(user)
    page = make_page()
    assert save(client, page, document("approved")).status_code == 403
    assert save(client, page, document()).status_code == 200
    assert action(client, page, "publish").json()["code"] == "wording_not_approved"
    assert (
        client.post(
            page_url(page, "wording/"), {"lockVersion": 2, "section": "intro", "approved": True}
        ).status_code
        == 403
    )


def test_editor_change_returns_approved_wording_to_draft(editor, approved_page):
    response = save(editor, approved_page, document("approved", "New heading"))
    assert response.status_code == 200
    assert response.json()["page"]["content"]["sections"][1]["wording"] == "draft"
    assert marks(approved_page) == ["draft", "draft"]


def test_editor_keeps_approval_of_sections_they_did_not_reword(editor, approved_page):
    other = document("approved", visible=False)  # hidden, not reworded
    other["sections"][0]["content"]["title"] = "New title"
    assert save(editor, approved_page, other).status_code == 200
    assert marks(approved_page) == ["draft", "approved"]


def test_removing_and_adding_back_does_not_recover_approval(editor, approved_page):
    without = document()
    del without["sections"][1]
    assert save(editor, approved_page, without).status_code == 200
    assert save(editor, approved_page, document("approved")).status_code == 403


def test_editor_restore_cannot_bring_back_a_withdrawn_approval(editor, publisher, approved_page):
    save(publisher, approved_page, document())  # approval withdrawn
    assert action(editor, approved_page, "revisions/1/restore").status_code == 200
    assert marks(approved_page) == ["draft", "draft"]
    assert action(publisher, approved_page, "revisions/1/restore").status_code == 200
    assert marks(approved_page) == ["draft", "approved"]


def test_publishing_does_not_approve_and_approving_does_not_publish(publisher):
    page = make_page()
    save(publisher, page, document("approved"))
    response = action(publisher, page, "publish")
    assert response.status_code == 409
    assert response.json()["errors"] == [
        {"path": "sections[0].wording", "message": "Not approved yet: Test title"}
    ]
    page.refresh_from_db()
    assert page.published_revision is None
    assert marks(page) == ["draft", "approved"]


def test_approving_wording_during_review_keeps_the_review(editor, publisher):
    page = make_page()
    save(editor, page, document())
    action(editor, page, "submit")
    response = save(publisher, page, document("approved"))
    assert response.json()["page"]["review"]["state"] == "in_review"
    response = save(publisher, page, document("approved", "Reworded"))
    assert response.json()["page"]["review"]["state"] == "none"


FLAGS = {
    "manageUsers": {"super_admin"},
    "viewAllAudit": {"super_admin"},
    "viewCms": {"super_admin", "publisher", "editor", "viewer"},
    "editContent": {"super_admin", "publisher", "editor"},
    "approveWording": {"super_admin", "publisher"},
    "publishContent": {"super_admin", "publisher"},
    "managePages": {"super_admin"},
    "manageNavigation": {"super_admin", "publisher"},
    "manageSettings": {"super_admin"},
    "viewAcademics": {"super_admin", "publisher", "editor", "viewer"},
    "manageAcademics": {"super_admin", "publisher"},
    "manageMedia": {"super_admin", "publisher", "editor"},
    "binMedia": {"super_admin", "publisher"},
    "purgeMedia": {"super_admin"},
    "exportReports": {"super_admin", "publisher"},
    "viewEnquiries": {"super_admin", "enquiry_manager"},
    "changeEnquiries": {"super_admin", "enquiry_manager"},
    "viewTestimonials": {"super_admin", "publisher", "editor", "viewer"},
    "editTestimonials": {"super_admin", "publisher", "editor"},
    "publishTestimonials": {"super_admin", "publisher"},
    "withdrawTestimonialConsent": {"super_admin", "publisher", "editor"},
}


@pytest.mark.parametrize("role", [role.key for role in roles.ROLES])
def test_session_permission_flags(role):
    client = signed_in(make_admin(role))
    flags = client.get(SESSION_URL).json()["user"]["permissions"]
    assert flags == {name: role in allowed for name, allowed in FLAGS.items()}
