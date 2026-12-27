"""Phase 2D-1: the public read API (pages and site-wide areas).

Synthetic data only, in the protected test database. Pages and areas are put
live straight in the test database, as publishing them would.
"""

from __future__ import annotations

import copy
import json

import pytest
from django.db import ProgrammingError
from django.test import Client
from django.utils import timezone

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.cms import public
from apps.cms.models import Page, PageRevision, SiteArea, SiteAreaRevision, checksum
from apps.cms.tests.helpers import make_page, valid_document
from apps.testimonials.models import Status, Testimonial

pytestmark = pytest.mark.django_db

SITE = "/api/public/site/"
PAGES = "/api/public/pages/"
PORTAL = "https://learn.rulingmind.com"
SECRET = "Distinctive draft wording 5W1Q"


def live(page: Page, document: dict | None = None) -> Page:
    """Publish ``document`` (or the draft) as the page's live version."""
    page.refresh_from_db()
    content = copy.deepcopy(document if document is not None else page.draft_content)
    top = page.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    page.published_revision = PageRevision.objects.create(
        page=page,
        number=top + 1,
        kind=PageRevision.Kind.PUBLISH,
        content=content,
        checksum=checksum(content),
    )
    page.published_at = timezone.now()
    page.save()
    return page


def area_live(key: str, content: dict, draft: dict | None = None) -> SiteArea:
    area, _ = SiteArea.objects.get_or_create(key=key)
    area.draft_content = draft if draft is not None else content
    top = area.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    area.published_revision = SiteAreaRevision.objects.create(
        area=area, number=top + 1, kind="publish", content=content, checksum=checksum(content)
    )
    area.save()
    return area


def link(label, href, **extra):
    return {
        "id": label.lower(),
        "visible": True,
        "label": label,
        "href": href,
        "newTab": False,
        **extra,
    }


HEADER = {
    "menu": {
        "items": [
            {**link("Home", "/"), "links": []},
            {**link("About", "/about"), "links": []},
            {
                **link("Classes", ""),
                "links": [
                    link("Class 6", "/class-6", description="Foundation"),
                    link("Class 7", "/class-7"),
                ],
            },
            {**link("Unpublished group", ""), "links": [link("Nowhere", "/nowhere")]},
            {**link("Hidden", "/"), "visible": False, "links": []},
            {**link("Portal", PORTAL), "links": []},
        ]
    }
}
FOOTER = {
    "about": {"description": "Synthetic footer description."},
    "columns": {
        "columns": [
            {
                "id": "c1",
                "visible": True,
                "heading": "Explore",
                "links": [link("Home", "/"), link("Nowhere", "/nowhere")],
            },
            {
                "id": "c2",
                "visible": True,
                "heading": "Empty after",
                "links": [link("Nowhere", "/nowhere")],
            },
            {
                "id": "c3",
                "visible": False,
                "heading": "Hidden column",
                "links": [link("Home", "/")],
            },
        ]
    },
    "portal": {"linkText": "Learning portal"},
    "bottom": {
        "copyright": "Synthetic copyright",
        "legalLinks": [link("Privacy", "/privacy-policy")],
    },
}
DETAILS = {
    "names": {"siteName": "Synthetic Academy", "tagline": "Synthetic tagline"},
    "logos": {"onDark": {}, "onLight": {}, "icon": {}},
    "portal": {"label": "Student Login", "address": PORTAL},
}
CONTACT = {
    "details": {
        "items": [
            {
                "id": "p",
                "visible": True,
                "type": "phone",
                "label": "Phone",
                "value": "+91 00000 00000",
                "link": "",
                "confirmed": True,
                "onContactPage": True,
                "inFooter": True,
            },
            {
                "id": "e",
                "visible": True,
                "type": "email",
                "label": "Email",
                "value": "unconfirmed@example.test",
                "link": "",
                "confirmed": False,
                "onContactPage": True,
                "inFooter": True,
            },
            {
                "id": "h",
                "visible": False,
                "type": "hours",
                "label": "Hours",
                "value": "Hidden hours",
                "link": "",
                "confirmed": True,
                "onContactPage": True,
                "inFooter": True,
            },
        ]
    }
}
LEGAL = {
    "statements": {"position": "Synthetic: not a school.", "boardNote": "Synthetic board note."},
    "privacyContact": {
        "name": "Synthetic Privacy Role",
        "email": "privacy@example.test",
        "address": "",
        "confirmed": False,
    },
    "pages": {"privacyPolicy": "/privacy-policy", "terms": "/terms"},
}
SEARCH = {
    "defaults": {
        "titleEnding": "| Synthetic",
        "description": "Synthetic default.",
        "shareImage": {"media": None},
    },
    "exceptions": {"pages": [{"id": "x", "visible": True, "page": "/", "hideFromSearch": True}]},
}


def site_live():
    for key, content in (
        ("header", HEADER),
        ("footer", FOOTER),
        ("details", DETAILS),
        ("contact", CONTACT),
        ("legal", LEGAL),
        ("search", SEARCH),
    ):
        area_live(key, copy.deepcopy(content))


def get(url, client=None, **params):
    return (client or Client()).get(url, params)


def page_json(path, client=None, **params):
    return get(PAGES, client, path=path, **params)


# --- pages: only what is published ------------------------------------------------------------


def test_missing_unpublished_and_malformed_paths_give_the_same_not_found():
    make_page("/draft-only", content=valid_document())
    answers = [
        page_json("/no-such-page"),
        page_json("/draft-only"),
        page_json("../etc/passwd"),
        page_json("/Upper"),
        page_json("/x/"),
        page_json("/" + "a" * 250),
        get(PAGES),
    ]
    assert {r.status_code for r in answers} == {404}
    assert {r.content for r in answers} == {b'{"status":"not_found"}'}
    for response in answers:
        assert response["Cache-Control"] == "no-store"
        assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_a_published_page_sends_its_published_version_never_the_draft():
    page = live(make_page("/test-page", content=valid_document()))
    newer = valid_document()
    newer["sections"][1]["content"]["heading"] = SECRET
    page.draft_content = newer
    page.save()
    response = page_json("/test-page", draft="1", preview="1", version="1", revision="1")
    assert response.status_code == 200
    body = response.json()
    assert SECRET not in json.dumps(body)
    assert body["content"]["sections"][1]["content"]["heading"] == "Heading"
    assert set(body) == {"path", "kind", "classLevel", "board", "content", "shared"}
    assert set(body["content"]) == {"seo", "breadcrumbs", "sections"}
    assert body["content"]["seo"] == {"title": "Test page", "description": "A synthetic test page."}


def test_no_internal_details_leave():
    admin = make_admin("super_admin", "author-name@example.test")
    page = live(make_page("/test-page", content=valid_document()))
    page.title = "Internal console name 8K"
    page.review_comment = "Internal review comment 3J"
    page.updated_by = admin
    page.save()
    text = page_json("/test-page").content.decode()
    for private in (
        "Internal console name 8K",
        "Internal review comment 3J",
        "author-name@example.test",
        '"wording"',
        "lockVersion",
        "reviewState",
        "publishedAt",
        '"number"',
    ):
        assert private not in text
    for section in json.loads(text)["content"]["sections"]:
        assert set(section) <= {"id", "type", "visible", "settings", "content"}


def test_hidden_sections_and_items_are_removed_not_just_marked():
    document = valid_document()
    document["sections"][1]["visible"] = False
    document["sections"][1]["content"]["heading"] = "Hidden section words 2P"
    document["sections"][0]["content"]["links"].append(
        {"id": "secret", "visible": False, "label": "Hidden link words 4T", "href": "/"}
    )
    document["breadcrumbs"].append(
        {"id": "b", "visible": False, "label": "Hidden crumb 6R", "href": "/"}
    )
    live(make_page("/test-page", content=document))
    text = page_json("/test-page").content.decode()
    assert "Hidden section words 2P" not in text
    assert "Hidden link words 4T" not in text
    assert "Hidden crumb 6R" not in text
    assert [s["id"] for s in json.loads(text)["content"]["sections"]] == ["hero"]


def test_links_to_unpublished_pages_lose_their_address_in_page_content():
    document = valid_document()
    body = document["sections"][1]["content"]["body"][0]["children"]
    body.append({"text": " inline", "href": "/programmes#top"})
    body.append({"text": " outside", "href": "https://example.org/"})
    live(make_page("/test-page", content=document))
    sections = page_json("/test-page").json()["content"]["sections"]
    assert sections[0]["content"]["links"][0]["href"] == ""  # /programmes is not published
    assert sections[0]["content"]["links"][0]["label"] == "Programmes"
    children = sections[1]["content"]["body"][0]["children"]
    assert children[-2]["href"] == "" and children[-1]["href"] == "https://example.org/"
    live(make_page("/programmes", content=valid_document()))
    sections = page_json("/test-page").json()["content"]["sections"]
    assert sections[0]["content"]["links"][0]["href"] == "/programmes"
    assert sections[1]["content"]["body"][0]["children"][-2]["href"] == "/programmes#top"


def test_unpublishing_removes_the_page_at_once():
    page = live(make_page("/test-page", content=valid_document()))
    assert page_json("/test-page").status_code == 200
    page.published_revision = None
    page.save()
    assert page_json("/test-page").status_code == 404


def test_a_signed_in_administrator_gets_exactly_what_a_visitor_gets():
    page = live(make_page("/test-page", content=valid_document()))
    page.draft_content = {**valid_document(), "seo": {"title": SECRET, "description": ""}}
    page.save()
    admin = signed_in(make_admin("super_admin"))
    as_admin = admin.client.get(PAGES, {"path": "/test-page"})
    assert as_admin.content == page_json("/test-page").content
    assert SECRET not in as_admin.content.decode()


def test_no_cookies_no_writes_and_no_audit_events():
    live(make_page("/test-page", content=valid_document()))
    site_live()
    before = (AuditEvent.objects.count(), Page.objects.get(path="/test-page").updated_at)
    client = Client()
    for response in (client.get(SITE), page_json("/test-page", client)):
        assert response.status_code == 200
        assert not response.cookies
        assert "Set-Cookie" not in response
        assert response["Cache-Control"] == "no-store"
        assert response["X-Robots-Tag"] == "noindex, nofollow"
        assert response["X-Content-Type-Options"] == "nosniff"
    assert (AuditEvent.objects.count(), Page.objects.get(path="/test-page").updated_at) == before


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_reading_only(method):
    live(make_page("/test-page", content=valid_document()))
    for url in (SITE, f"{PAGES}?path=/test-page", "/api/public/media/" + "a" * 32 + "/1/thumb/"):
        response = getattr(Client(), method)(url)
        assert response.status_code == 405
        assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_private_admin_apis_stay_closed_to_visitors():
    page = live(make_page("/test-page", content=valid_document()))
    for url in (
        f"/api/admin/cms/pages/{page.pk}/",
        f"/api/admin/cms/pages/{page.pk}/preview/",
        "/api/admin/cms/site/header/",
        "/api/admin/testimonials/",
    ):
        assert Client().get(url).status_code in (401, 403)


def test_shared_names_only_no_fees_or_batches():
    live(make_page("/test-page", content=valid_document()))
    shared = page_json("/test-page").json()["shared"]
    assert set(shared) == {"programmes", "classes", "boards", "subjects", "testimonials"}
    text = json.dumps(shared).lower()
    assert "fee" not in text and "batch" not in text and "amount" not in text


# --- testimonials --------------------------------------------------------------------------------


def make_testimonial(status=Status.PUBLISHED, **extra) -> Testimonial:
    fields = {
        "person_name": "Synthetic Person Example",
        "name_display": "initials",
        "person_role": "student",
        "class_number": 9,
        "text": "Synthetic words of a testimonial.",
        "status": status,
        "consent_given_by": "self",
        "consent_giver_name": "Synthetic Consent Giver",
        "consent_date": "2026-12-01",
        "consent_method": "email",
        "consent_proof_reference": "Synthetic proof folder 4K",
        "consent_scope": "Synthetic scope 9Z",
        **extra,
    }
    if status == Status.PUBLISHED:
        fields["published_at"] = timezone.now()
    return Testimonial.objects.create(**fields)


def with_testimonials(*references, hidden=()) -> dict:
    document = valid_document()
    document["sections"].append(
        {
            "id": "voices",
            "type": "testimonials",
            "visible": True,
            "wording": "approved",
            "settings": {"layout": "cards"},
            "content": {
                "heading": "Voices",
                "testimonials": [
                    {"id": f"t{n}", "visible": n not in hidden, "testimonial": ref}
                    for n, ref in enumerate(references)
                ],
            },
        }
    )
    return document


def test_only_testimonials_that_may_be_shown_now_with_nothing_private():
    shown, hidden, draft = make_testimonial(), make_testimonial(), make_testimonial(Status.DRAFT)
    live(
        make_page(
            "/test-page",
            content=with_testimonials(
                shown.reference, hidden.reference, draft.reference, hidden=(1,)
            ),
        )
    )
    body = page_json("/test-page").json()
    # Named by place on the page, never by the Admin Console reference.
    (section,) = [s for s in body["content"]["sections"] if s["type"] == "testimonials"]
    items = section["content"]["testimonials"]
    assert [item["testimonial"] for item in items] == ["t1", "t2"]
    assert list(body["shared"]["testimonials"]) == ["t1"]
    assert body["shared"]["testimonials"]["t1"] == {
        "displayName": "S. P. E.",
        "caption": "Student, Class 9",
        "text": "Synthetic words of a testimonial.",
        "photo": None,
    }
    text = json.dumps(body)
    assert "TST-" not in text
    for private in (
        shown.reference,
        hidden.reference,
        draft.reference,
        "Synthetic Person Example",
        "Synthetic Consent Giver",
        "Synthetic proof folder 4K",
        "Synthetic scope 9Z",
        "consent",
        "email",
    ):
        assert private not in text


def test_withdrawal_and_unpublishing_remove_a_testimonial_on_the_next_request():
    one, two = make_testimonial(), make_testimonial()
    live(make_page("/test-page", content=with_testimonials(one.reference, two.reference)))
    assert set(page_json("/test-page").json()["shared"]["testimonials"]) == {"t1", "t2"}
    Testimonial.objects.filter(pk=one.pk).update(
        status=Status.ARCHIVED,
        consent_withdrawn_at=timezone.now(),
        consent_withdrawal_note="Synthetic",
    )
    Testimonial.objects.filter(pk=two.pk).update(status=Status.UNPUBLISHED)
    assert page_json("/test-page").json()["shared"]["testimonials"] == {}


def test_a_database_without_the_testimonial_tables_shows_none(monkeypatch):
    one = make_testimonial()
    live(make_page("/test-page", content=with_testimonials(one.reference)))

    def missing(refs):
        if refs:  # the real function asks the database only for references
            raise ProgrammingError(1146, "Table doesn't exist")
        return {}

    monkeypatch.setattr(public.testimonial_cms, "page_payloads", missing)
    response = page_json("/test-page")
    assert response.status_code == 200
    assert response.json()["shared"]["testimonials"] == {}


# --- site-wide areas -----------------------------------------------------------------------------


def test_nothing_published_means_not_ready_and_no_fallback():
    SiteArea.objects.create(key="header", draft_content=copy.deepcopy(HEADER))
    body = get(SITE).json()
    assert body["ready"] is False
    assert body["missing"] == ["header", "footer", "details"]
    assert body["header"] is None and body["footer"] is None and body["details"] is None
    assert body["pages"] == []


def test_published_areas_through_allow_lists():
    for path in ("/", "/about", "/class-6", "/privacy-policy"):
        live(make_page(path, content=valid_document()))
    site_live()
    body = get(SITE).json()
    assert body["ready"] is True and body["missing"] == []
    assert body["pages"] == ["/", "/about", "/class-6", "/privacy-policy"]
    items = body["header"]["menu"]["items"]
    assert [i["label"] for i in items] == ["Home", "About", "Classes", "Portal"]
    assert [x["label"] for x in items[2]["links"]] == ["Class 6"]  # /class-7 is not published
    assert items[2]["links"][0]["description"] == "Foundation"
    columns = body["footer"]["columns"]["columns"]
    assert [c["heading"] for c in columns] == ["Explore"]
    assert [x["label"] for x in columns[0]["links"]] == ["Home"]
    assert body["details"]["portal"] == {"label": "Student Login", "address": PORTAL}
    assert body["details"]["logos"] == {"onDark": {}, "onLight": {}, "icon": {}}
    contacts = body["contact"]["details"]["items"]
    assert [c["label"] for c in contacts] == ["Phone"]
    assert body["legal"]["privacyContact"] == {
        "name": "",
        "email": "",
        "address": "",
        "confirmed": False,
    }
    assert body["legal"]["pages"] == {"privacyPolicy": "/privacy-policy", "terms": ""}
    assert body["search"] == {
        "defaults": {"titleEnding": "| Synthetic", "description": "Synthetic default."}
    }
    text = json.dumps(body)
    for private in (
        "unconfirmed@example.test",
        "Hidden hours",
        "Hidden column",
        "Synthetic Privacy Role",
        "shareImage",
        "hideFromSearch",
        "Nowhere",
        "Unpublished group",
    ):
        assert private not in text


def test_the_published_version_not_the_draft_of_an_area():
    site_live()
    draft = copy.deepcopy(FOOTER)
    draft["about"]["description"] = SECRET
    area_live("footer", copy.deepcopy(FOOTER), draft=draft)
    assert SECRET not in get(SITE).content.decode()


def test_a_confirmed_privacy_contact_is_sent():
    site_live()
    legal = copy.deepcopy(LEGAL)
    legal["privacyContact"]["confirmed"] = True
    area_live("legal", legal)
    assert get(SITE).json()["legal"]["privacyContact"]["name"] == "Synthetic Privacy Role"


@pytest.mark.parametrize("address", ["https://example.org", "http://learn.rulingmind.com", ""])
def test_student_login_never_points_anywhere_else(address):
    site_live()
    details = copy.deepcopy(DETAILS)
    details["portal"]["address"] = address
    area_live("details", details)
    body = get(SITE).json()
    assert body["details"] is None and body["ready"] is False and "details" in body["missing"]
