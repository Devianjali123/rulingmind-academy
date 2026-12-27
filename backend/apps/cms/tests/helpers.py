"""Shared helpers for CMS tests (synthetic data in the guarded test database)."""

from __future__ import annotations

import copy

from apps.accounts.models import User
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.models import Page, checksum
from apps.cms.sections import empty_document

CMS = "/api/admin/cms"
PAGES_URL = f"{CMS}/pages/"
TYPES_URL = f"{CMS}/section-types/"

#: Distinctive wording so tests can prove it never reaches the audit log.
SECRET_WORDING = "Distinctive test wording 7Q2X"


FORM_PAGES = {
    "contact": "/contact",
    "enquiry": "/enquiry",
    "student-enquiry": "/enquiry/student",
    "course-enquiry": "/enquiry/course",
    "class-enquiry": "/enquiry/class",
    "callback-request": "/callback-request",
}


def complete_form(form: str) -> dict:
    """The full wording of one form section, as exported from the website
    (Phase 2D C2: a form section must hold all of its parts, fields, fixed
    choices and texts)."""
    from apps.cms import importer

    data = importer.load_export()
    path = FORM_PAGES[form]
    if path in data["newForms"]:
        return copy.deepcopy(data["newForms"][path])
    page = next(p for p in data["pages"] if p["path"] == path)
    found = next(s for s in page["content"]["sections"] if s["type"] == "form_section")
    return copy.deepcopy(found["content"])


def valid_document() -> dict:
    return copy.deepcopy(
        {
            "seo": {"title": "Test page", "description": "A synthetic test page."},
            "breadcrumbs": [
                {"id": "home", "label": "Home", "href": "/"},
                {"id": "here", "label": "Test"},
            ],
            "sections": [
                {
                    "id": "hero",
                    "type": "hero",
                    "visible": True,
                    "wording": "draft",
                    "content": {
                        "title": "Test title",
                        "links": [{"id": "go", "label": "Programmes", "href": "/programmes"}],
                    },
                },
                {
                    "id": "intro",
                    "type": "text_block",
                    "visible": True,
                    "wording": "draft",
                    "content": {
                        "heading": "Heading",
                        "body": [
                            {
                                "type": "paragraph",
                                "children": [{"text": "Hello "}, {"text": "world", "bold": True}],
                            }
                        ],
                    },
                },
            ],
        }
    )


def make_page(path="/test-page", kind="standard", *, system=False, content=None) -> Page:
    document = content if content is not None else empty_document()
    return Page.objects.create(
        path=path,
        kind=kind,
        title=f"Page {path}",
        is_system=system,
        draft_content=document,
        draft_checksum=checksum(document),
    )


def page_url(page, suffix="") -> str:
    return f"{PAGES_URL}{page.pk}/{suffix}"


def put(client, url, data):
    return client.send("put", url, data)


def delete(client, url):
    """DELETE with the CSRF token (204 responses have no JSON body to track)."""
    return client.client.delete(url, HTTP_X_CSRFTOKEN=client.token)


def save(client, page, document, lock=None):
    page.refresh_from_db()
    return put(
        client,
        page_url(page, "draft/"),
        {"lockVersion": page.lock_version if lock is None else lock, "content": document},
    )


def action(client, page, name, **data):
    page.refresh_from_db()
    return client.post(page_url(page, f"{name}/"), {"lockVersion": page.lock_version, **data})


def approve_all(page) -> None:
    """Mark every section as approved wording, straight in the test database."""
    page.refresh_from_db()
    for section in page.draft_content["sections"]:
        section["wording"] = "approved"
    page.draft_checksum = checksum(page.draft_content)
    page.save()


def in_review(target) -> None:
    """Put a page or area in review, straight in the test database, as if its
    author had submitted it (submitting checks the content first)."""
    target.refresh_from_db()
    target.review_state = Page.Review.IN_REVIEW
    target.save(update_fields=["review_state"])


_REVIEWERS: dict[int, object] = {}


def second_reviewer():
    """A signed-in Publisher who changed nothing: the second person of the
    two-person rule. One account and one sign-in per test."""
    email = "second-reviewer@example.test"
    user = User.objects.filter(email=email).first() or make_admin("publisher", email)
    if user.pk not in _REVIEWERS:
        _REVIEWERS[user.pk] = signed_in(user)
    return _REVIEWERS[user.pk]


def publish(client, page, **data):
    """Publish a page whose wording has been approved: it goes into review,
    and a second Publisher publishes it (``client`` made the changes)."""
    approve_all(page)
    in_review(page)
    return action(second_reviewer(), page, "publish", **data)


def unpublish(client, page, *links):
    return action(client, page, "unpublish", confirmedLinks=list(links))


def delete_page(client, page, path=None):
    """Answers 204 without a body when it worked."""
    page.refresh_from_db()
    return client.client.post(
        page_url(page, "delete/"),
        {"lockVersion": page.lock_version, "path": path if path is not None else page.path},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.token,
    )
