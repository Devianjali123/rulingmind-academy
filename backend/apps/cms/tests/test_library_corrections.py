"""Stage 1 corrections: the library can hold everything the 23 pages show."""

from __future__ import annotations

import pytest
from django.conf import settings

from apps.cms import sections
from apps.cms.form_wording import FORM_FIELDS, describe_forms
from apps.cms.library import TYPES
from apps.enquiries.serializers import FORM_SERIALIZERS

from .helpers import complete_form
from .test_schema import paths, validate


def page(*items, kind="standard"):
    return validate({"seo": {"title": "Page"}, "sections": list(items)}, kind)


def section(type_key, content, section_id="one", **extra):
    return {"id": section_id, "type": type_key, "content": content, **extra}


# --- forms ---------------------------------------------------------------------


def test_form_field_names_match_the_real_forms():
    """The CMS knows exactly the six forms of the API, with their real fields."""
    assert set(FORM_FIELDS) == set(FORM_SERIALIZERS)
    privacy = {"privacy_acknowledged"}  # the tick box; its text is in "messages"
    for form, serializer in FORM_SERIALIZERS.items():
        fields = set(serializer().fields) - privacy
        assert set(FORM_FIELDS[form]) - {"programme"} == fields, form  # programme: display-only
        assert ("programme" in FORM_FIELDS[form]) == ("student_class" in fields), form


def test_form_choices_match_what_the_server_accepts():
    described = describe_forms()
    for form, serializer in FORM_SERIALIZERS.items():
        fields = serializer().fields
        for field, values in described[form]["options"].items():
            assert values == [str(value) for value in fields[field].choices], (form, field)
        # Managed choices are exactly the serializer's CMS-checked fields.
        assert described[form]["managed"] == [m[2] for m in serializer.managed_fields], form
        # Board, subject and course are never worded in the CMS.
        assert not {"board", "subject", "course"} & set(described[form]["options"])
    classes = described["enquiry"]["options"]["student_class"]
    assert classes == ["6", "7", "8", "9", "10", "11", "12"]


def test_form_wording_is_checked_against_the_form():
    content = complete_form("contact")
    g, f, o = (len(content[name]) for name in ("groups", "fieldText", "options"))
    content["groups"].append({"id": "x", "group": "parent", "legend": "Wrong form"})
    content["fieldText"] += [
        {"id": "x", "field": "email", "label": "Again"},
        {"id": "y", "field": "parentName", "label": "Old name"},
    ]
    content["options"] += [
        {"id": "x", "field": "role", "value": "teacher", "label": "Teacher"},
        {"id": "y", "field": "email", "value": "x", "label": "x"},
        {"id": "z", "field": "role", "value": "other", "label": "Again"},
    ]
    _, errors, _ = page(section("form_section", content), kind="form")
    at = "sections[0].content"
    assert paths(errors) == {
        f"{at}.groups[{g}].group",
        f"{at}.fieldText[{f}].field",
        f"{at}.fieldText[{f + 1}].field",
        f"{at}.options[{o}].value",
        f"{at}.options[{o + 1}].field",
        f"{at}.options[{o + 2}].value",
    }


@pytest.mark.parametrize(
    ("text", "valid"),
    [
        ("Your reference is {reference}.", True),
        ("Thank you.", False),  # the visitor would never see the reference
        ("Your reference is {refrence}.", False),
        ("", False),  # Phase 2D C2: the form needs a success text
    ],
)
def test_success_text_keeps_the_reference(text, valid):
    content = {**complete_form("enquiry"), "successText": text}
    _, errors, _ = page(section("form_section", content), kind="form")
    assert (errors == []) is valid


# --- layouts and images ------------------------------------------------------------


def test_every_type_has_a_layout_for_every_page_it_can_be_used_on():
    for section_type in TYPES:
        for kind in section_type.kinds or sections.PAGE_KINDS:
            assert section_type.layouts_for(kind), (section_type.key, kind)
        keys = [layout.key for layout in section_type.layouts]
        assert len(keys) == len(set(keys))


@pytest.mark.parametrize(
    ("kind", "default"),
    [("home", "home"), ("class", "class"), ("board", "board"), ("legal", "legal")]
    + [(kind, "artwork") for kind in ("standard", "subject", "form", "custom")],
)
def test_default_banner_layout_per_page(kind, default):
    cleaned, errors, _ = page(section("hero", {"title": "T"}), kind=kind)
    assert errors == []
    assert cleaned["sections"][0]["settings"]["layout"] == default


def test_layout_must_belong_to_the_section_and_page():
    for type_key, content, layout in (
        ("card_grid", {}, "orbit"),
        ("hero", {"title": "T"}, "class"),  # only on class pages
        ("card_grid", {}, ["cards"]),
    ):
        _, errors, _ = page(section(type_key, content, settings={"layout": layout}))
        assert paths(errors) == {"sections[0].settings.layout"}
    cleaned, errors, _ = page(section("card_grid", {}, settings={"layout": "badges"}))
    assert errors == [] and cleaned["sections"][0]["settings"]["layout"] == "badges"


def test_joined_sections():
    first = section("hero", {"title": "T"}, "hero")
    _, errors, _ = page({**first, "settings": {"joined": True}})
    assert paths(errors) == {"sections[0].settings.joined"}
    cleaned, errors, _ = page(first, section("card_grid", {}, settings={"joined": True}))
    assert errors == [] and cleaned["sections"][1]["settings"]["joined"] is True


CARD_LISTS = [
    ("card_grid", "cards", {"title": "Card"}, "standard"),
    ("steps", "steps", {"title": "Step"}, "standard"),
    ("programme_overview", "programmes", {"programme": "p"}, "standard"),
    ("programme_overview", "classes", {"classLevel": 6}, "standard"),
    ("class_selector", "classes", {"classLevel": 6}, "standard"),
    ("class_overview", "subjects", {"subject": "s"}, "class"),
    ("class_overview", "boards", {"board": "b"}, "class"),
    ("board_cards", "boards", {"board": "b"}, "standard"),
    ("subject_cards", "subjects", {"subject": "s"}, "standard"),
    ("board_profile", "subjects", {"subject": "s"}, "board"),
]


@pytest.mark.parametrize(("type_key", "field", "item", "kind"), CARD_LISTS)
def test_card_images_are_optional(type_key, field, item, kind):
    image = {"illustration": "science", "alt": "Drawing"}
    content = {field: [{"id": "a", **item}, {"id": "b", **item, "image": image}]}
    cleaned, errors, _ = page(section(type_key, content), kind=kind)
    assert errors == []
    cards = cleaned["sections"][0]["content"][field]
    assert cards[0]["image"] == {"illustration": "", "alt": ""}
    assert cards[1]["image"] == image


# --- classes 6-12 ---------------------------------------------------------------------


def test_every_class_has_the_same_fields():
    content = {"classes": [{"id": f"class-{n}", "classLevel": n} for n in range(6, 13)]}
    cleaned, errors, refs = page(section("class_selector", content))
    assert errors == []
    cards = cleaned["sections"][0]["content"]["classes"]
    assert [card["classLevel"] for card in cards] == [6, 7, 8, 9, 10, 11, 12]
    shapes = [{k: v for k, v in c.items() if k not in ("id", "classLevel")} for c in cards]
    assert all(shape == shapes[0] for shape in shapes)
    assert {value for kind, value, _ in refs if kind == "class"} == set(range(6, 13))


# --- statuses, links, icons and placeholders --------------------------------------------


def test_statuses_icons_links_and_labels_are_kept():
    items = (
        section(
            "fact_list",
            {
                "awaitingLabel": "Awaiting",
                "facts": [{"id": "a", "label": "Fees", "value": "Later", "status": "awaiting"}],
            },
            "facts",
        ),
        section(
            "steps",
            {"steps": [{"id": "a", "title": "Go", "link": {"label": "FAQ", "href": "/faq"}}]},
            "steps",
        ),
        section(
            "faq_list",
            {
                "groups": [
                    {
                        "id": "fees",
                        "icon": "clipboard",
                        "questions": [
                            {
                                "id": "q",
                                "question": "Q?",
                                "answer": [{"type": "paragraph", "children": [{"text": "A"}]}],
                                "status": "awaiting",
                            }
                        ],
                    }
                ]
            },
            "faq",
        ),
    )
    cleaned, errors, _ = page(*items)
    assert errors == []
    facts, steps, faq = (item["content"] for item in cleaned["sections"])
    assert facts["facts"][0]["status"] == "awaiting"
    assert steps["steps"][0]["link"]["href"] == "/faq"
    assert faq["groups"][0]["icon"] == "clipboard"
    assert faq["groups"][0]["questions"][0]["status"] == "awaiting"


def test_contact_placeholders_and_confirmed_details():
    waiting = {"id": "phone", "label": "Phone", "placeholder": "Published later."}
    cleaned, errors, _ = page(section("contact_details", {"details": [waiting]}))
    assert errors == []
    detail = cleaned["sections"][0]["content"]["details"][0]
    assert (detail["status"], detail["placeholder"]) == ("awaiting", "Published later.")
    _, errors, _ = page(
        section("contact_details", {"details": [{**waiting, "status": "confirmed"}]}),
        section("location", {"status": "confirmed"}, "place"),
    )
    assert paths(errors) == {
        "sections[0].content.details[0].value",
        "sections[1].content.address",
    }


@pytest.mark.django_db
def test_notice_version_must_match_the_forms_to_publish():
    current = settings.ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]
    for version, problems in ((current, set()), ("other", {"sections[0].content.version"})):
        _, errors, refs = page(section("legal_document", {"version": version}), kind="legal")
        assert errors == []
        assert paths(sections.reference_errors(refs)) == problems


@pytest.mark.parametrize("bad", [[], {}, 1, None])
def test_malformed_section_type_is_refused_not_a_crash(bad):
    _, errors, _ = page({"id": "one", "type": bad, "content": {}})
    assert paths(errors) == {"sections[0].type"}
