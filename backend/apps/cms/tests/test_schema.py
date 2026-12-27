"""Section library and content validation (no HTML, safe links, limits)."""

from __future__ import annotations

import json

import pytest

from apps.academics.models import Board, ClassLevel
from apps.cms import sections
from apps.cms.fields import check_href

from .helpers import complete_form, valid_document


def validate(document, kind="standard"):
    return sections.validate_document(document, kind)


def paths(errors):
    return {error["path"] for error in errors}


def test_valid_document_is_normalised_with_explicit_defaults():
    cleaned, errors, refs = validate(valid_document())
    assert errors == []
    assert refs == set()
    hero = cleaned["sections"][0]
    assert hero["settings"] == {
        "layout": "artwork",
        "tone": "auto",
        "spacing": "auto",
        "anchor": "",
        "joined": False,
    }
    assert hero["content"]["eyebrow"] == ""
    assert hero["content"]["pattern"] == "grid"
    assert hero["content"]["image"] == {"illustration": "", "alt": ""}
    assert hero["content"]["links"][0] == {
        "id": "go",
        "visible": True,
        "label": "Programmes",
        "href": "/programmes",
        "newTab": False,
    }
    # Spaces between formatted pieces are kept.
    body = cleaned["sections"][1]["content"]["body"][0]["children"]
    assert body == [{"text": "Hello "}, {"text": "world", "bold": True}]
    # Validation is stable: cleaning the cleaned document changes nothing.
    again, errors, _ = validate(cleaned)
    assert errors == [] and again == cleaned


@pytest.mark.parametrize(
    "text",
    [
        "<script>alert(1)</script>",
        "Hello <b>bold</b>",
        "<img src=x onerror=alert(1)>",
        "</p>",
        "<!--x-->",
    ],
)
def test_html_is_rejected_in_plain_text(text):
    document = valid_document()
    document["sections"][0]["content"]["title"] = text
    _, errors, _ = validate(document)
    assert "sections[0].content.title" in paths(errors)


def test_plain_text_with_angle_bracket_maths_is_allowed():
    document = valid_document()
    document["sections"][0]["content"]["title"] = "Marks 3 < 5 and 7 > 2"
    _, errors, _ = validate(document)
    assert errors == []


def test_html_and_unknown_marks_are_rejected_in_formatted_text():
    document = valid_document()
    document["sections"][1]["content"]["body"] = [
        {"type": "paragraph", "children": [{"text": "<em>x</em>"}]},
        {"type": "paragraph", "children": [{"text": "x", "underline": True}]},
        {"type": "html", "children": []},
        {
            "type": "list",
            "ordered": False,
            "items": [[{"text": "ok", "href": "javascript:alert(1)"}]],
        },
    ]
    _, errors, _ = validate(document)
    found = paths(errors)
    assert "sections[1].content.body[0].children[0]" in found
    assert "sections[1].content.body[1].children[0]" in found
    assert "sections[1].content.body[2]" in found
    assert "sections[1].content.body[3].items[0][0].href" in found


@pytest.mark.parametrize(
    "href",
    [
        "/about",
        "/class-10/cbse",
        "/class-10#boards",
        "/",
        "#faq",
        "https://learn.rulingmind.com",
        "https://example.org/path?q=1",
        "mailto:someone@example.org",
        "tel:+919876543210",
    ],
)
def test_allowed_links(href):
    assert check_href(href) is None


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        "data:text/html,hi",
        "vbscript:x",
        "http://example.org",
        "//evil.example",
        "/admin",
        "/admin/users",
        "/api/admin/users",
        "/_next/static/x.js",
        "/About",
        "/about/",
        "/about us",
        "https://user:pass@example.org",
        "mailto:a@example.org,b@example.org",
        "mailto:a@example.org?bcc=b@example.org",
        "tel:call-me",
        "ftp://example.org",
        "about",
        "",
        "https://exa mple.org",
    ],
)
def test_rejected_links(href):
    assert check_href(href) is not None


def test_structure_rules():
    document = valid_document()
    document["sections"].append(dict(document["sections"][0], id="hero-two"))  # hero not first
    document["sections"].append(dict(document["sections"][1]))  # duplicate id
    document["sections"].append({"id": "x", "type": "not-a-type", "content": {}})
    document["sections"][1]["extra"] = 1
    document["sections"][1]["content"]["colour"] = "red"
    document["sections"][1]["wording"] = "final"
    document["sections"][1]["settings"] = {"tone": "pink", "anchor": "Bad Anchor"}
    document["unexpected"] = True
    _, errors, _ = validate(document)
    found = paths(errors)
    assert {
        "sections[2].type",
        "sections[3].id",
        "sections[4].type",
        "sections[1].extra",
        "sections[1].content.colour",
        "sections[1].wording",
        "sections[1].settings.tone",
        "sections[1].settings.anchor",
        "unexpected",
    } <= found


def test_section_types_restricted_by_page_kind():
    document = valid_document()
    document["sections"].append(
        {"id": "form", "type": "form_section", "content": complete_form("enquiry")}
    )
    _, errors, _ = validate(document, "standard")
    assert "sections[2].type" in paths(errors)
    _, errors, _ = validate(document, "form")
    assert errors == []


def test_form_wording_only_for_fields_that_exist_in_code():
    content = complete_form("contact")
    n = len(content["fieldText"])
    content["fieldText"].append({"id": "aadhaar", "field": "aadhaar", "label": "Aadhaar"})
    document = {
        "seo": {"title": "Enquiry"},
        "sections": [
            {
                "id": "form",
                "type": "form_section",
                "content": content,
            }
        ],
    }
    _, errors, _ = validate(document, "form")
    assert paths(errors) == {f"sections[0].content.fieldText[{n}].field"}


def test_item_ids_and_visibility():
    document = valid_document()
    links = document["sections"][0]["content"]["links"]
    links.append({"id": "go", "label": "Again", "href": "/faq"})
    links.append({"id": "Bad Id", "label": "x", "href": "/faq", "visible": "yes"})
    _, errors, _ = validate(document)
    found = paths(errors)
    assert "sections[0].content.links[1].id" in found
    assert "sections[0].content.links[2].id" in found
    assert "sections[0].content.links[2].visible" in found


def test_limits():
    document = valid_document()
    document["sections"] = [
        {"id": f"s{n}", "type": "text_block", "content": {}}
        for n in range(sections.MAX_SECTIONS + 1)
    ]
    _, errors, _ = validate(document)
    assert "sections" in paths(errors)

    document = valid_document()
    document["sections"].append(
        {
            "id": "cards",
            "type": "card_grid",
            "content": {"cards": [{"id": f"c{n}", "title": "Card"} for n in range(25)]},
        }
    )
    _, errors, _ = validate(document)
    assert "sections[2].content.cards" in paths(errors)

    document = valid_document()
    document["sections"] = [
        {
            "id": f"s{n}",
            "type": "faq_list",
            "content": {
                "groups": [
                    {
                        "id": f"g{g}",
                        "questions": [
                            {
                                "id": f"q{q}",
                                "question": "Question?",
                                "answer": [
                                    {"type": "paragraph", "children": [{"text": "x" * 1900}]}
                                ],
                            }
                            for q in range(8)
                        ],
                    }
                    for g in range(4)
                ]
            },
        }
        for n in range(8)
    ]
    _, errors, _ = validate(document)
    assert "" in paths(errors)  # whole page over 200 KB


def test_required_fields_and_types():
    document = valid_document()
    document["seo"]["title"] = ""
    document["sections"][0]["content"]["title"] = 42
    document["sections"][0]["content"]["pattern"] = "stripes"
    document["sections"][0]["content"]["image"] = {"illustration": "unicorn", "alt": ""}
    document["sections"][0]["visible"] = "no"
    _, errors, _ = validate(document)
    assert {
        "seo.title",
        "sections[0].content.title",
        "sections[0].content.pattern",
        "sections[0].content.image.illustration",
        "sections[0].visible",
    } <= paths(errors)


def test_library_describes_every_type_as_json():
    library = sections.library()
    assert len(library) == len(sections.TYPES) == 21  # Testimonials (Stage 5-6)
    assert {entry["key"] for entry in library} >= {
        "hero",
        "cta_band",
        "card_grid",
        "faq_list",
        "class_overview",
        "board_profile",
        "form_section",
        "legal_document",
        "student_portal",
    }
    json.dumps(library)  # serialisable for the Admin Console
    student_portal = next(e for e in library if e["key"] == "student_portal")
    # The portal address is a Super Admin setting, never page content.
    assert "href" not in {field["name"] for field in student_portal["fields"]}


@pytest.mark.django_db
def test_references_must_exist_and_be_active():
    document = valid_document()
    document["sections"].append(
        {
            "id": "classes",
            "type": "class_selector",
            "content": {"classes": [{"id": "c10", "classLevel": 10}]},
        }
    )
    document["sections"].append(
        {
            "id": "boards",
            "type": "board_cards",
            "content": {"boards": [{"id": "b", "board": "cbse"}]},
        }
    )
    _, errors, refs = validate(document)
    assert errors == []
    problems = sections.reference_errors(refs)
    assert paths(problems) == {
        "sections[2].content.classes[0].classLevel",
        "sections[3].content.boards[0].board",
    }
    ClassLevel.objects.create(number=10, name="Class 10")
    Board.objects.create(key="cbse", name="Test board", is_active=False)
    assert paths(sections.reference_errors(refs)) == {"sections[3].content.boards[0].board"}
    Board.objects.filter(key="cbse").update(is_active=True)
    assert sections.reference_errors(refs) == []


def test_class_references_are_limited_to_classes_6_to_12():
    document = valid_document()
    document["sections"].append(
        {
            "id": "classes",
            "type": "class_selector",
            "content": {"classes": [{"id": "a", "classLevel": 5}, {"id": "b", "classLevel": "10"}]},
        }
    )
    _, errors, _ = validate(document)
    assert paths(errors) == {
        "sections[2].content.classes[0].classLevel",
        "sections[2].content.classes[1].classLevel",
    }
