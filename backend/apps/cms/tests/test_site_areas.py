"""The six site-wide areas: who may do what, drafts, review, publishing,
versions, checks and what never happens by itself. Made-up values only."""

from __future__ import annotations

import copy
import json

import pytest
from django.contrib.auth.models import Permission
from django.db import connection

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import site_store
from apps.cms.models import Page, SiteArea, SiteAreaRevision
from apps.cms.site_areas import AREAS, portal_problem

from .helpers import (
    CMS,
    SECRET_WORDING,
    delete_page,
    make_page,
    page_url,
    publish,
    put,
    save,
    second_reviewer,
    unpublish,
    valid_document,
)

pytestmark = pytest.mark.django_db
SITE = f"{CMS}/site/"
OPEN, SUPER = ("header", "footer", "search"), ("details", "contact", "legal")


def link(item_id, label, href, **extra):
    return {"id": item_id, "label": label, "href": href, **extra}


CONTENT = {
    "header": {
        "menu": {
            "items": [
                link("home", "Home", "/"),
                {
                    "id": "more",
                    "label": "More",
                    "links": [
                        link("one", "One", "/one", description="A test line"),
                        link("two", "Two", "/two", visible=False),
                    ],
                },
            ]
        }
    },
    "footer": {
        "about": {"description": "Test description"},
        "columns": {
            "columns": [{"id": "c", "heading": "Test", "links": [link("one", "One", "/one")]}]
        },
        "portal": {"linkText": "Test portal"},
        "bottom": {"copyright": "Test line", "legalLinks": [link("t", "Terms", "/terms")]},
    },
    "details": {
        "names": {"siteName": "Test site", "tagline": "Test tagline"},
        "logos": {},
        "portal": {"label": "Test login", "address": "https://learn.rulingmind.com"},
    },
    "contact": {
        "details": {
            "items": [
                {
                    "id": "p",
                    "type": "phone",
                    "label": "Test phone",
                    "value": "+91 00000 00000",
                    "confirmed": True,
                    "onContactPage": True,
                    "inFooter": True,
                }
            ]
        }
    },
    "search": {
        "defaults": {"titleEnding": "| Test", "description": "Test", "shareImage": {}},
        "exceptions": {"pages": [{"id": "x", "page": "/one", "hideFromSearch": True}]},
    },
    "legal": {
        "statements": {"position": "A test. We are not a school."},
        "privacyContact": {},
        "pages": {"privacyPolicy": "/privacy-policy", "terms": "/terms"},
    },
}


def content(key):
    return copy.deepcopy(CONTENT[key])


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher"))


def get(client, key):
    return client.get(f"{SITE}{key}/").json()


def draft(client, key, value=None, lock=None):
    lock = get(client, key)["lockVersion"] if lock is None else lock
    body = {"lockVersion": lock, "content": content(key) if value is None else value}
    return put(client, f"{SITE}{key}/draft/", body)


def act(client, key, name, **data):
    body = {"lockVersion": get(client, key)["lockVersion"], **data}
    return client.post(f"{SITE}{key}/{name}/", body)


def links_of(client, key):
    return [item["path"] for item in get(client, key)["checks"]["unpublishedLinks"]]


def go_live(client, key, value=None):
    """``client`` saves and submits; a second Publisher publishes."""
    saved = draft(client, key, value)
    assert saved.status_code == 200, saved.content
    if get(client, key)["reviewState"] != "in_review":
        assert act(client, key, "submit").status_code == 200
    reviewer = second_reviewer()
    response = act(reviewer, key, "publish", confirmedLinks=links_of(reviewer, key))
    assert response.status_code == 200, response.content
    return response.json()


# --- nothing is filled in -----------------------------------------------------


def test_areas_start_empty_and_are_the_same_six(admin):
    body = admin.get(SITE).json()
    assert body["setUp"] is True
    assert [row["key"] for row in body["results"]] == [
        "header",
        "footer",
        "details",
        "contact",
        "search",
        "legal",
    ]
    assert not any(row["isSaved"] or row["isPublished"] for row in body["results"])
    assert get(admin, "contact")["content"] == {"details": {"items": []}}
    values = json.dumps([get(admin, area.key)["content"] for area in AREAS])
    assert "rulingmind" not in values.lower() and "@" not in values
    assert not SiteArea.objects.exists()
    assert admin.get(f"{SITE}unknown/").status_code == 404
    assert admin.get(f"{SITE}header/revisions/").json()["results"] == []


# --- roles --------------------------------------------------------------------


@pytest.mark.parametrize("key", OPEN + SUPER)
@pytest.mark.parametrize("role", ["super_admin", "publisher", "editor", "viewer"])
def test_who_may_change_and_publish(admin, role, key):
    client = signed_in(make_admin(role, email=f"{role}-x@example.test"))
    may_edit = role == "super_admin" or (key in OPEN and role != "viewer")
    # Decision D1: a Publisher also approves the areas that only a Super Admin edits.
    may_publish = role in ("super_admin", "publisher")
    row = get(client, key)
    assert (row["mayEdit"], row["mayPublish"]) == (may_edit, may_publish)
    assert draft(client, key).status_code == (200 if may_edit else 403)
    if not may_edit:
        draft(admin, key)
    assert act(client, key, "submit").status_code == (200 if may_edit else 403)
    if not may_edit:
        act(admin, key, "submit")
    response = act(client, key, "publish", confirmedLinks=links_of(client, key))
    if may_publish and may_edit:  # they made the changes: a second person publishes
        assert response.status_code == 403 and response.json()["code"] == "own_changes"
        response = act(
            admin if role != "super_admin" else second_reviewer(),
            key,
            "publish",
            confirmedLinks=links_of(client, key),
        )
        assert response.status_code == 200, response.content
    else:
        assert response.status_code == (200 if may_publish else 403)
    assert get(client, key)["isPublished"] is may_publish
    if not may_publish:
        assert act(client, key, "reject", comment="x").status_code == 403
    assert client.post(
        f"{SITE}{key}/revisions/1/restore/", {"lockVersion": get(client, key)["lockVersion"]}
    ).status_code == (200 if may_edit else 403)


def test_enquiry_manager_and_visitors_see_nothing(admin, client):
    draft(admin, "contact")
    manager = signed_in(make_admin("enquiry_manager"))
    for path in ("", "contact/", "contact/revisions/", "contact/revisions/1/"):
        assert manager.get(f"{SITE}{path}").status_code == 403
        assert client.get(f"{SITE}{path}").status_code == 401


def test_super_admin_areas_stay_so_even_with_the_settings_permission():
    user = make_admin("publisher")
    user.user_permissions.add(Permission.objects.get(codename="manage_settings"))
    client = signed_in(user)
    for key in SUPER:
        assert draft(client, key).status_code == 403
    assert not SiteArea.objects.exists()


# --- drafts, conflicts, review ------------------------------------------------


def test_saving_never_publishes_and_conflicts_are_refused(editor):
    first = draft(editor, "header").json()
    assert first["saved"] is True and first["area"]["lockVersion"] == 1
    assert (first["area"]["isPublished"], first["area"]["isSaved"]) == (False, True)
    assert draft(editor, "header").json()["saved"] is False
    other = content("header")
    other["menu"]["items"].pop()
    for lock in (0, 2, None, "1", True):
        body = {"lockVersion": lock, "content": other}
        response = put(editor, f"{SITE}header/draft/", body)
        assert response.status_code == 409, lock
        assert response.json()["code"] == "edit_conflict"
    assert len(get(editor, "header")["content"]["menu"]["items"]) == 2
    assert SiteAreaRevision.objects.count() == 1


def test_review_round(editor, publisher):
    assert act(editor, "header", "submit").json()["code"] == "nothing_saved"
    draft(editor, "header")
    assert act(publisher, "header", "reject", comment="x").json()["code"] == "not_in_review"
    assert act(editor, "header", "submit", note="Please look").status_code == 200
    assert act(editor, "header", "submit").json()["code"] == "already_submitted"
    queue = publisher.get(f"{CMS}/reviews/").json()["areas"]
    assert [(row["key"], row["note"], row["submittedBy"]) for row in queue] == [
        ("header", "Please look", "editor@example.test")
    ]
    assert publisher.get(f"{CMS}/overview/").json()["areasInReview"] == 1
    assert act(publisher, "header", "reject").status_code == 400
    assert act(publisher, "header", "reject", comment="Shorter").status_code == 200
    assert get(editor, "header")["review"]["comment"] == "Shorter"
    act(editor, "header", "submit")
    changed = content("header")
    changed["menu"]["items"][0]["label"] = "Start"
    draft(editor, "header", changed)
    assert get(editor, "header")["review"]["state"] == "none"


def test_publish_restore_and_history(admin):
    first = go_live(admin, "footer")
    assert first["isPublished"] and not first["hasUnpublishedChanges"]
    again = act(admin, "footer", "publish", confirmedLinks=links_of(admin, "footer"))
    assert again.json()["code"] == "nothing_to_publish"
    changed = content("footer")
    changed["bottom"]["copyright"] = "Second line"
    draft(admin, "footer", changed)
    live = SiteArea.objects.get().published_revision
    assert live.content["bottom"]["copyright"] == "Test line"
    go_live(admin, "footer", changed)
    versions = admin.get(f"{SITE}footer/revisions/").json()["results"]
    assert [(row["kind"], row["isLive"]) for row in versions] == [
        ("publish", True),
        ("submit", False),
        ("save", False),
        ("publish", False),
        ("submit", False),
        ("save", False),
    ]
    old = admin.get(f"{SITE}footer/revisions/3/").json()
    assert old["content"]["bottom"]["copyright"] == "Test line"
    response = admin.post(
        f"{SITE}footer/revisions/3/restore/",
        {"lockVersion": get(admin, "footer")["lockVersion"]},
    )
    body = response.json()
    assert body["content"]["bottom"]["copyright"] == "Test line"
    assert body["hasUnpublishedChanges"] is True
    assert SiteArea.objects.get().published_revision.number == 6
    with pytest.raises(RuntimeError):
        live.save()


def test_published_versions_are_never_trimmed(admin, monkeypatch):
    monkeypatch.setattr(site_store, "VERSIONS_KEPT", 2)
    go_live(admin, "details")
    for n in range(4):
        value = content("details")
        value["names"]["tagline"] = f"Test {n}"
        draft(admin, "details", value)
    kinds = [row["kind"] for row in admin.get(f"{SITE}details/revisions/").json()["results"]]
    assert kinds == ["save", "save", "publish"]


# --- links to unpublished pages -----------------------------------------------


def test_links_to_unpublished_pages_need_confirmation(publisher):
    make_page("/one")
    draft(publisher, "header")
    found = get(publisher, "header")["checks"]["unpublishedLinks"]
    assert found == [{"path": "/", "title": None}, {"path": "/one", "title": "Page /one"}]
    for given in (None, [], ["/"], ["/", "/one", "/two"], "x"):
        response = act(publisher, "header", "publish", confirmedLinks=given)
        assert response.status_code == 409, given
        assert response.json()["code"] == "links_not_confirmed"
        assert response.json()["unpublishedLinks"] == found
    assert not SiteArea.objects.get().published_revision_id
    # Right links, but they made the changes: a second person publishes.
    response = act(publisher, "header", "publish", confirmedLinks=["/one", "/"])
    assert response.json()["code"] == "review_required"
    assert act(publisher, "header", "submit").status_code == 200
    response = act(publisher, "header", "publish", confirmedLinks=["/one", "/"])
    assert response.json()["code"] == "own_changes"
    assert (
        act(second_reviewer(), "header", "publish", confirmedLinks=["/one", "/"]).status_code == 200
    )


def test_pages_know_the_areas_that_link_to_them(admin):
    page = make_page("/one", "custom")
    save(admin, page, valid_document())
    publish(admin, page)
    go_live(admin, "header")
    changed = content("header")
    changed["menu"]["items"].pop()
    draft(admin, "header", changed)
    draft(admin, "search")
    found = admin.get(page_url(page, "checks/")).json()["linkedFrom"]
    assert [(f["key"], f["title"], f["draft"], f["live"]) for f in found] == [
        ("site:header", "Header menu", [], ["One"]),
        ("site:search", "Search engines", ["Single pages"], []),
    ]
    assert unpublish(admin, page).status_code == 409
    assert unpublish(admin, page, "site:header", "site:search").status_code == 200
    never = make_page("/terms", "custom")
    draft(admin, "legal")
    assert delete_page(admin, never).status_code == 409
    assert Page.objects.filter(pk=never.pk).exists()


# --- rules of each area -------------------------------------------------------


def refused(client, key, change):
    value = content(key)
    change(value)
    response = draft(client, key, value)
    assert response.status_code == 400, response.content
    return [error["path"] for error in response.json()["errors"]]


def test_header_rules(admin):
    def item(**values):
        return lambda c: c["menu"]["items"].__setitem__(0, {"id": "a", "label": "A", **values})

    both = item(href="/a", links=[link("b", "B", "/b")])
    assert refused(admin, "header", both) == ["menu.items[0].href"]
    assert refused(admin, "header", item()) == ["menu.items[0].href"]
    assert refused(admin, "header", item(href="javascript:alert(1)")) == ["menu.items[0].href"]
    assert refused(admin, "header", item(href="/admin")) == ["menu.items[0].href"]
    assert refused(admin, "header", item(href="/a", label="<b>")) == ["menu.items[0].label"]
    deep = item(links=[link("b", "B", "/b", links=[])])
    assert refused(admin, "header", deep) == ["menu.items[0].links[0].links"]
    many = [link(f"i{n}", "A", "/a") for n in range(13)]
    assert refused(admin, "header", lambda c: c["menu"].update(items=many)) == ["menu.items"]
    assert refused(admin, "header", lambda c: c.update(extra={})) == ["extra"]
    assert not SiteAreaRevision.objects.exists()


def test_a_menu_that_shows_nothing_is_not_published(admin):
    value = content("header")
    value["menu"]["items"][1]["links"][0]["visible"] = False
    draft(admin, "header", value)
    checks = get(admin, "header")["checks"]
    assert [p["path"] for p in checks["problems"]] == ["menu.items[1].links"]
    assert act(admin, "header", "publish", confirmedLinks=["/"]).status_code == 400
    for item in value["menu"]["items"]:
        item["visible"] = False
    draft(admin, "header", value)
    assert get(admin, "header")["checks"]["problems"][0]["path"] == "menu.items"


def test_a_wide_menu_is_mentioned(admin):
    value = {"menu": {"items": [link(f"i{n}", "Menu text", "/") for n in range(8)]}}
    draft(admin, "header", value)
    assert "too wide" in get(admin, "header")["checks"]["notices"][0]


@pytest.mark.parametrize(
    ("values", "path"),
    [
        ({"type": "phone", "value": "call us"}, "value"),
        ({"type": "whatsapp", "value": "0000000000"}, "value"),
        ({"type": "email", "value": "not-an-address"}, "value"),
        ({"type": "phone", "value": "+91 0000\n00000"}, "value"),
        ({"type": "phone", "value": "", "confirmed": True}, "value"),
        ({"type": "phone", "value": "+91 00000 00000", "link": "https://x.test"}, "link"),
        ({"type": "social", "value": "Test", "link": "/about"}, "link"),
        ({"type": "social", "value": "Test", "confirmed": True}, "link"),
        ({"type": "fax", "value": "1"}, "type"),
        ({"type": "hours", "value": "<script>"}, "value"),
    ],
)
def test_contact_rules(admin, values, path):
    def change(value):
        value["details"]["items"] = [{"id": "a", "label": "Test", **values}]

    assert refused(admin, "contact", change) == [f"details.items[0].{path}"]


def test_unconfirmed_contact_details_cannot_be_shown(admin):
    value = content("contact")
    value["details"]["items"][0].update(confirmed=False, onContactPage=False, inFooter=False)
    assert draft(admin, "contact", value).status_code == 200
    checks = get(admin, "contact")["checks"]
    assert [p["path"] for p in checks["problems"]] == ["details.items[0].confirmed"]
    assert act(admin, "contact", "publish", confirmedLinks=[]).status_code == 400
    value["details"]["items"][0]["visible"] = False
    go_live(admin, "contact", value)


@pytest.mark.parametrize(
    "address",
    [
        "http://learn.rulingmind.com",
        "https://learn.rulingmind.com.evil.example",
        "https://evil.example/learn.rulingmind.com",
        "https://user:pw@learn.rulingmind.com",
        "https://learn.rulingmind.com:8443",
        "https://learn.rulingmind.com:x",
        "https://learn.rulingmind.com/?next=https://evil.example",
        "https://LEARN.rulingmind.com@evil.example",
        "https://learn.rulingmind.com\\@evil.example",
        "javascript:alert(1)",
    ],
)
def test_student_login_stays_on_the_approved_domain(admin, address):
    change = lambda value: value["portal"].update(address=address)  # noqa: E731
    assert refused(admin, "details", change) == ["portal.address"]


def test_student_login_accepts_the_approved_domain():
    for address in ("https://learn.rulingmind.com", "https://learn.rulingmind.com/login/index.php"):
        assert portal_problem(address) is None


def test_search_and_legal_rules(admin):
    def pages(*addresses):
        items = [{"id": f"p{n}", "page": address} for n, address in enumerate(addresses)]
        return lambda value: value["exceptions"].update(pages=items)

    assert refused(admin, "search", pages("https://x.test")) == ["exceptions.pages[0].page"]
    assert refused(admin, "search", pages("/one", "/one")) == ["exceptions.pages[1].page"]
    change = lambda value: value["pages"].update(terms="https://x.test")  # noqa: E731
    assert refused(admin, "legal", change) == ["pages.terms"]
    change = lambda value: value["privacyContact"].update(confirmed=True)  # noqa: E731
    assert refused(admin, "legal", change) == ["privacyContact.name"]
    value = content("legal")
    value["statements"]["position"] = "A test."
    value["privacyContact"]["name"] = "Test role"
    draft(admin, "legal", value)
    assert len(get(admin, "legal")["checks"]["notices"]) == 2


def test_search_lists_every_page_and_its_texts(admin):
    page = make_page("/one")
    save(admin, page, valid_document())
    rows = get(admin, "search")["pages"]
    assert rows == [
        {
            "id": page.pk,
            "path": "/one",
            "title": "Page /one",
            "seoTitle": "Test page",
            "seoDescription": "A synthetic test page.",
        }
    ]
    assert "pages" not in get(admin, "header")


# --- preview ------------------------------------------------------------------


def test_preview_shows_published_areas_and_one_chosen_draft(admin):
    page = make_page("/one")
    url = page_url(page, "preview/")
    assert set(admin.get(url).json()["site"].values()) == {None}
    go_live(admin, "footer")
    changed = content("footer")
    changed["bottom"]["copyright"] = "New line"
    draft(admin, "footer", changed)
    draft(admin, "header")

    def line(query=""):
        return admin.get(url + query).json()["site"]["footer"]["bottom"]["copyright"]

    assert line() == "Test line"
    assert line("?area=footer") == "New line"
    assert line("?area=footer&areaVersion=1") == "Test line"
    # Never published: the draft is all there is to show.
    assert admin.get(url).json()["site"]["header"] is not None
    assert admin.get(f"{url}?area=nothing").status_code == 404
    assert admin.get(f"{url}?area=footer&areaVersion=99").status_code == 404
    assert admin.get(f"{url}?area=footer&areaVersion=x").status_code == 400


# --- audit and setup ----------------------------------------------------------


def test_audit_names_fields_but_never_content(admin):
    value = content("contact")
    value["details"]["items"][0]["label"] = SECRET_WORDING
    draft(admin, "contact", value)
    act(admin, "contact", "submit", note=SECRET_WORDING)
    act(admin, "contact", "reject", comment=SECRET_WORDING)
    act(admin, "contact", "submit", note=SECRET_WORDING)
    refused = act(admin, "contact", "publish", confirmedLinks=[], note=SECRET_WORDING)
    assert refused.json()["code"] == "own_changes"
    act(second_reviewer(), "contact", "publish", confirmedLinks=[], note=SECRET_WORDING)
    admin.post(
        f"{SITE}contact/revisions/1/restore/",
        {"lockVersion": get(admin, "contact")["lockVersion"]},
    )
    events = AuditEvent.objects.filter(action__startswith="cms.site_").order_by("pk")
    assert [(e.action, e.target_label) for e in events] == [
        (action, "Contact details")
        for action in (
            actions.SITE_SAVED,
            actions.SITE_SUBMITTED,
            actions.SITE_REJECTED,
            actions.SITE_SUBMITTED,
            actions.SITE_PUBLISH_REFUSED,
            actions.SITE_PUBLISHED,
            actions.SITE_RESTORED,
        )
    ]
    assert events[0].changed_fields == ["details.items", "items-added:details"]
    logged = json.dumps(list(AuditEvent.objects.values()), default=str)
    assert SECRET_WORDING not in logged and "00000" not in logged


def test_before_the_migration_everything_else_keeps_working(admin, monkeypatch):
    page = make_page("/one", "custom")
    monkeypatch.setattr(site_store, "ready", lambda: False)
    assert admin.get(SITE).json()["setUp"] is False
    assert get(admin, "header")["setUp"] is False
    assert draft(admin, "header").json()["code"] == "not_set_up"
    for path in ("/reviews/", "/overview/", "/pages/"):
        assert admin.get(f"{CMS}{path}").status_code == 200
    assert admin.get(page_url(page, "preview/")).status_code == 200
    assert admin.get("/api/admin/media/").status_code == 200
    assert delete_page(admin, page).status_code == 204


def test_ready_looks_at_the_real_tables(monkeypatch):
    monkeypatch.setattr(site_store, "_ready", False)
    monkeypatch.setattr(connection.introspection, "table_names", lambda: ["cms_page"])
    assert site_store.ready() is False
    monkeypatch.undo()
    assert site_store.ready() is True


def test_old_endpoints_are_gone(admin):
    assert admin.get(f"{CMS}/menus/").status_code == 404
    assert admin.get(f"{CMS}/settings/").status_code == 404


# --- legal document on custom pages -------------------------------------------


def legal_section():
    body = [{"type": "paragraph", "children": [{"text": "Test text"}]}]
    return {
        "id": "policy",
        "type": "legal_document",
        "content": {
            "heading": "Test policy",
            "version": "1.0",
            "sections": [{"id": "a", "heading": "Part", "body": body}],
        },
    }


@pytest.mark.parametrize(("kind", "allowed"), [("custom", True), ("standard", False)])
def test_legal_documents_on_custom_pages(admin, kind, allowed):
    page = make_page("/test-policy", kind)
    document = valid_document()
    document["sections"].append(legal_section())
    assert save(admin, page, document).status_code == (200 if allowed else 400)
    if allowed:
        # Its version has nothing to do with the forms' notice.
        assert admin.get(page_url(page, "checks/")).json()["problems"] == []
