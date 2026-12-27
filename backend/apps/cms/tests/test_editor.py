"""What the page editor relies on: every imported field can be edited and saved."""

from __future__ import annotations

import copy

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms import importer
from apps.cms.models import Page, PageRevision

from .helpers import TYPES_URL, action, page_url, put, save

pytestmark = pytest.mark.django_db
MARK = "Z"


@pytest.fixture
def imported():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


def edit_all(spec: dict, value, edited: list, fixed: list, at: str):
    """Change every value the editor offers, exactly as described by the API."""
    kind = spec["kind"]
    # The editor shows these read-only: fixed ones always, a saved choice value
    # once it has been typed.
    if spec.get("fixed") or kind == "reference" or (spec.get("lockedOnceSet") and value):
        fixed.append(at)
        return value
    if kind in ("group", "link", "image"):
        if kind == "link" and not value["href"]:
            value = {"label": "", "href": "/about", "newTab": False}
        return {
            f["name"]: edit_all(f, value[f["name"]], edited, fixed, f"{at}.{f['name']}")
            for f in spec["fields"]
        }
    if kind == "items":
        assert all(set(i) == {"id", "visible"} | {f["name"] for f in spec["fields"]} for i in value)
        return [
            {
                "id": item["id"],
                "visible": item["visible"],
                **{
                    f["name"]: edit_all(f, item[f["name"]], edited, fixed, f"{at}[{n}].{f['name']}")
                    for f in spec["fields"]
                },
            }
            for n, item in enumerate(value)
        ]
    edited.append(at)
    if kind in ("text", "textarea"):
        return (value + MARK) if len(value) < spec["maxLength"] else value[:-1] + MARK
    if kind == "richtext":
        return [*value, {"type": "paragraph", "children": [{"text": MARK, "italic": True}]}]
    if kind == "href":
        return "/teaching-method" if value != "/teaching-method" else "/about"
    if kind == "boolean":
        return not value
    if kind == "choice":
        # "confirmed" needs an approved value as well, so the other order is used.
        return next(c for c in reversed(spec["choices"]) if c != value)
    raise AssertionError(f"The editor has no control for {kind} at {at}")


def library(client) -> dict:
    body = client.get(TYPES_URL).json()
    return {**body, "types": {t["key"]: t for t in body["sectionTypes"]}}


def edit_document(lib: dict, document: dict) -> tuple[dict, list, list]:
    edited, fixed = [], []
    result = {
        "seo": edit_all(lib["seo"], document["seo"], edited, fixed, "seo"),
        "breadcrumbs": edit_all(
            lib["breadcrumbs"], document["breadcrumbs"], edited, fixed, "breadcrumbs"
        ),
        "sections": [],
    }
    for n, section in enumerate(document["sections"]):
        spec = {"kind": "group", "fields": lib["types"][section["type"]]["fields"]}
        content = edit_all(spec, section["content"], edited, fixed, f"sections[{n}].content")
        result["sections"].append({**section, "content": content})
    return result, edited, fixed


def test_every_field_of_all_23_pages_can_be_edited_and_saved(imported):
    client = signed_in(make_admin("editor"))
    lib = library(client)
    originals = {p.path: copy.deepcopy(p.draft_content) for p in Page.objects.all()}
    assert len(originals) == 23
    for path, original in originals.items():
        page = Page.objects.get(path=path)
        document, edited, fixed = edit_document(lib, original)
        assert len(edited) > 20, path
        response = save(client, page, document)
        assert response.status_code == 200, (path, response.json())
        page.refresh_from_db()
        assert page.draft_content["seo"] == document["seo"]
        for before, sent, after in zip(
            original["sections"], document["sections"], page.draft_content["sections"], strict=True
        ):
            assert after["content"] == sent["content"], path
            assert (after["id"], after["type"]) == (before["id"], before["type"])
            assert after["settings"] == before["settings"]
            assert after["visible"] == before["visible"]
        # The imported original stays in the history, unchanged; nothing is live.
        first, latest = page.revisions.order_by("number")
        assert (first.kind, latest.kind) == (PageRevision.Kind.IMPORT, PageRevision.Kind.SAVE)
        assert first.content == original
        assert page.published_revision_id is None


def test_only_names_used_by_code_or_shared_records_are_fixed(imported):
    lib = library(signed_in(make_admin("editor")))
    names = set()
    for page in Page.objects.all():
        _document, _edited, fixed = edit_document(lib, page.draft_content)
        names |= {at.rsplit(".", 1)[1] for at in fixed}
    shared = {"programme", "classLevel", "board", "subject"}
    assert names == shared | {"form", "group", "field", "value"}


def test_all_seven_classes_offer_the_same_fields(imported):
    """Same sections and controls for each class, and saving one leaves six alone."""
    client = signed_in(make_admin("editor"))
    lib = library(client)
    pages = list(Page.objects.filter(kind="class").order_by("pk"))
    assert len(pages) == 7
    assert len({tuple(s["type"] for s in p.draft_content["sections"]) for p in pages}) == 1
    for page in pages:
        others = Page.objects.exclude(pk=page.pk).order_by("pk")
        before = list(others.values("pk", "draft_content", "draft_checksum", "lock_version"))
        document, _edited, _fixed = edit_document(lib, page.draft_content)
        assert save(client, page, document).status_code == 200
        after = list(others.values("pk", "draft_content", "draft_checksum", "lock_version"))
        assert after == before


def test_references_have_readable_names(imported):
    names = library(signed_in(make_admin("viewer")))["references"]
    assert names["class"] == {str(n): f"Class {n}" for n in range(6, 13)}
    assert set(names["programme"].values()) == {"Foundation", "Excel", "Aspire"}
    assert len(names["board"]) == 3 and all(names["board"].values())


@pytest.mark.parametrize(
    ("role", "status"),
    [
        ("super_admin", 200),
        ("publisher", 200),
        ("editor", 200),
        ("viewer", 403),
        ("enquiry_manager", 403),
    ],
)
def test_who_may_save(imported, role, status):
    page = Page.objects.get(path="/class-9")
    document = copy.deepcopy(page.draft_content)
    document["seo"]["title"] = "Changed"
    assert save(signed_in(make_admin(role)), page, document).status_code == status
    page.refresh_from_db()
    assert (page.draft_content["seo"]["title"] == "Changed") is (status == 200)
    assert page.revisions.count() == (2 if status == 200 else 1)


def test_second_editor_gets_a_conflict_and_nothing_is_lost(imported):
    first, second = signed_in(make_admin("editor")), signed_in(make_admin("publisher"))
    page = Page.objects.get(path="/class-6")
    started, document = page.lock_version, copy.deepcopy(page.draft_content)
    document["seo"]["title"] = "First"
    assert save(first, page, document, lock=started).status_code == 200
    document["seo"]["title"] = "Second"
    response = put(second, page_url(page, "draft/"), {"lockVersion": started, "content": document})
    assert (response.status_code, response.json()["code"]) == (409, "edit_conflict")
    page.refresh_from_db()
    assert page.draft_content["seo"]["title"] == "First"


def test_editor_may_submit_but_not_approve_or_publish(imported):
    client = signed_in(make_admin("editor"))
    page = Page.objects.get(path="/about")
    document = copy.deepcopy(page.draft_content)
    document["sections"][0]["wording"] = "approved"
    assert save(client, page, document).status_code == 403
    assert action(client, page, "publish").status_code == 403
    assert action(client, page, "reject", comment="No").status_code == 403
    assert action(client, page, "submit").status_code == 200
