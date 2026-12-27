"""Adding, duplicating, moving, hiding and deleting sections and cards."""

from __future__ import annotations

import copy

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page

from .helpers import SECRET_WORDING, TYPES_URL, page_url, save

pytestmark = pytest.mark.django_db
CLASSES = range(6, 13)


@pytest.fixture
def imported():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def get(path) -> Page:
    return Page.objects.get(path=path)


def last_parts() -> list[str]:
    return (
        AuditEvent.objects.filter(action=actions.CONTENT_SAVED).latest("occurred_at").changed_fields
    )


def new_card(card_id="new-card", title=SECRET_WORDING) -> dict:
    return {"id": card_id, "visible": True, "title": title}


def stored(client, page, document) -> dict:
    response = save(client, page, document)
    assert response.status_code == 200, response.json()
    page.refresh_from_db()
    return page.draft_content


def test_section_changes_are_kept_and_audited(imported, editor):
    page = get("/about")
    original = copy.deepcopy(page.draft_content)
    document = copy.deepcopy(original)

    added = {"id": "extra-text", "type": "text_block", "content": {"heading": SECRET_WORDING}}
    document["sections"].insert(2, added)
    content = stored(editor, page, document)
    assert content["sections"][2]["content"]["heading"] == SECRET_WORDING
    assert content["sections"][2]["wording"] == "draft"
    assert last_parts() == ["section-added:extra-text", "section:extra-text"]

    twin = {**copy.deepcopy(content["sections"][3]), "id": "twin-1"}
    content["sections"].insert(4, twin)
    content = stored(editor, page, content)
    first, second = content["sections"][3], content["sections"][4]
    assert first["content"] == second["content"] and first["settings"] == second["settings"]

    sections = content["sections"]
    sections[1], sections[2] = sections[2], sections[1]
    content = stored(editor, page, content)
    assert content["sections"][1]["id"] == "extra-text"
    assert last_parts() == ["section-order"]

    content["sections"][1]["visible"] = False
    content = stored(editor, page, content)
    assert "section-hidden:extra-text" in last_parts()
    content["sections"][1]["visible"] = True
    content["sections"][1]["settings"].update(tone="navy", layout="centred")
    content = stored(editor, page, content)
    assert {"section-shown:extra-text", "section-design:extra-text"} <= set(last_parts())
    assert content["sections"][1]["settings"]["tone"] == "navy"

    content["sections"] = [
        s for s in content["sections"] if s["id"] not in ("extra-text", "twin-1")
    ]
    assert stored(editor, page, content) == original
    assert {"section-deleted:extra-text", "section-deleted:twin-1"} <= set(last_parts())
    assert SECRET_WORDING not in str(list(AuditEvent.objects.values_list("changed_fields")))
    assert page.published_revision_id is None


def test_card_changes_are_kept_and_audited(imported, editor):
    page = get("/")
    document = copy.deepcopy(page.draft_content)
    index, section = next(
        (n, s) for n, s in enumerate(document["sections"]) if s["type"] == "card_grid"
    )
    original = copy.deepcopy(section["content"]["cards"])

    def change(cards, *expected) -> list[dict]:
        document["sections"][index]["content"]["cards"] = cards
        result = stored(editor, page, document)
        names = {name for name in last_parts() if name.startswith("items-")}
        assert names == {f"items-{name}:{section['id']}" for name in expected}
        return result["sections"][index]["content"]["cards"]

    cards = change([*original, new_card()], "added")
    assert cards[-1]["title"] == SECRET_WORDING
    cards = change([cards[0], {**cards[0], "id": "copy-1"}, *cards[1:]], "added")
    assert {**cards[1], "id": ""} == {**cards[0], "id": ""}
    cards = change([cards[-1], *cards[:-1]], "moved")
    cards[0]["visible"] = False
    cards = change(cards, "hidden")
    cards[0]["visible"] = True
    cards = change(cards, "shown")
    assert (
        change([c for c in cards if c["id"] not in ("new-card", "copy-1")], "deleted") == original
    )


def test_empty_list_can_receive_items_and_be_emptied(imported, editor):
    page = get("/about")
    document = copy.deepcopy(page.draft_content)
    grid = next(s for s in document["sections"] if s["type"] == "card_grid")
    cards, grid["content"]["cards"] = grid["content"]["cards"], []
    document = stored(editor, page, document)
    grid = next(s for s in document["sections"] if s["type"] == "card_grid")
    assert grid["content"]["cards"] == []
    grid["content"]["cards"] = cards
    document = stored(editor, page, document)
    assert (
        next(s for s in document["sections"] if s["id"] == grid["id"])["content"]["cards"] == cards
    )


@pytest.mark.parametrize("number", CLASSES)
def test_changing_one_class_structure_leaves_the_others_alone(imported, editor, number):
    others = Page.objects.exclude(path=f"/class-{number}").order_by("pk")
    fields = ("pk", "draft_content", "draft_checksum", "lock_version")
    before = list(others.values(*fields))
    page = get(f"/class-{number}")
    document = copy.deepcopy(page.draft_content)
    document["sections"][1], document["sections"][2] = (
        document["sections"][2],
        document["sections"][1],
    )
    document["sections"].append({**copy.deepcopy(document["sections"][3]), "id": "copy-cta"})
    document["sections"][3]["visible"] = False
    links = document["sections"][0]["content"]["links"]
    links.append({**links[0], "id": "copy-link"})
    content = stored(editor, page, document)
    assert len(content["sections"]) == 5 and content["sections"][3]["visible"] is False
    del content["sections"][4]
    assert len(stored(editor, page, content)["sections"]) == 4
    assert list(others.values(*fields)) == before


def test_deleted_section_can_be_brought_back_from_history(imported, editor):
    page = get("/class-8")
    original = copy.deepcopy(page.draft_content)
    document = copy.deepcopy(original)
    del document["sections"][1]
    stored(editor, page, document)
    response = editor.post(
        page_url(page, "revisions/1/restore/"), {"lockVersion": page.lock_version}
    )
    assert response.status_code == 200
    page.refresh_from_db()
    assert page.draft_content == original and page.published_revision_id is None
    assert [r.kind for r in page.revisions.order_by("number")] == ["import", "save", "restore"]


def test_copy_cannot_carry_an_approval_by_an_editor(imported, editor):
    page = get("/about")
    document = copy.deepcopy(page.draft_content)
    copied = {**copy.deepcopy(document["sections"][1]), "id": "copy-1", "wording": "approved"}
    document["sections"].append(copied)
    assert save(editor, page, document).status_code == 403


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.append({**copy.deepcopy(s[0]), "id": "second-banner"}),  # unique
        lambda s: s.insert(0, s.pop(1)),  # the banner stays first
        lambda s: s.append(copy.deepcopy(s[1])),  # same id twice
        lambda s: s.append({"id": "form-1", "type": "form_section", "content": {}}),  # wrong page
        lambda s: s[1]["settings"].update(layout="no-such-layout"),
        lambda s: s[1]["settings"].update(tone="pink"),
        lambda s: s.extend({"id": f"t-{n}", "type": "text_block"} for n in range(30)),  # too many
    ],
)
def test_rules_are_enforced_by_the_backend(imported, editor, change):
    page = get("/about")
    document = copy.deepcopy(page.draft_content)
    change(document["sections"])
    response = save(editor, page, document)
    assert response.status_code == 400 and response.json()["code"] == "invalid_content"
    page.refresh_from_db()
    assert page.lock_version == 1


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
def test_who_may_change_sections_and_restore(imported, role, status):
    client, page = signed_in(make_admin(role)), get("/class-9")
    document = copy.deepcopy(page.draft_content)
    document["sections"].pop()
    assert save(client, page, document).status_code == status
    page.refresh_from_db()
    assert len(page.draft_content["sections"]) == (3 if status == 200 else 4)
    restored = client.post(
        page_url(page, "revisions/1/restore/"), {"lockVersion": page.lock_version}
    )
    assert restored.status_code == status


def test_library_tells_the_editor_what_can_be_added(imported, editor):
    body = editor.get(TYPES_URL).json()
    types = {t["key"]: t for t in body["sectionTypes"]}
    assert types["hero"]["unique"] and types["form_section"]["locked"]
    assert types["class_overview"]["pageKinds"] == ["class"]
    assert all(t["layouts"] for t in types.values())
    assert body["tones"] and body["spacing"] and body["limits"]["sections"] == 30
