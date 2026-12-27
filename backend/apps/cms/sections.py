"""Section library and page-document validation.

A page document is
    {"seo": {"title", "description"},
     "breadcrumbs": [{"label", "href"}],
     "sections": [{"id", "type", "visible", "wording", "settings", "content"}]}

* ``type`` names a section type from apps.cms.library; everything in
  ``content`` is editable data.
* ``settings.layout`` picks one of the type's existing designs.
  ``settings.joined`` keeps a section in the same band as the one above it.
* ``visible`` hides a section without deleting it. Core pages cannot be
  unpublished, but their sections can be hidden.
* ``wording`` is "approved" or "draft" (proposed wording awaiting the owner's
  approval). It is separate from the review/approval status of the page.
* list order is display order; every card/item has its own ``id`` and
  ``visible`` switch.

``validate_document`` returns the normalised document (optional values filled
with explicit empty defaults) plus a list of errors with their locations.
``reference_errors`` checks references to shared academic data, images and
testimonials against the database; publishing is refused while any reference
is missing or inactive, or names a testimonial that is not published now.
"""

from __future__ import annotations

import json
import re

from django.conf import settings

from .fields import Errors, Group, Href, Items, Text
from .form_wording import check_form
from .library import TYPES, TYPES_BY_KEY, library

__all__ = ["TYPES", "TYPES_BY_KEY", "library", "validate_document", "reference_errors"]

MAX_SECTIONS = 30
MAX_DOCUMENT_BYTES = 200 * 1024
SECTION_ID = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
ANCHOR = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
WORDING = ("approved", "draft")
DUPLICATE_TESTIMONIAL = "This testimonial is already in this section."
TONES = ("auto", "light", "muted", "navy")
SPACING = ("auto", "compact", "normal", "spacious")
PAGE_KINDS = ("home", "standard", "class", "board", "subject", "legal", "form", "custom")

SEO = Group(
    "Search and sharing",
    fields=(
        ("title", Text("Page title", True, max_length=120)),
        ("description", Text("Page description", max_length=320, multiline=True)),
    ),
)
BREADCRUMBS = Items(
    "Breadcrumbs",
    fields=(("label", Text("Label", True, max_length=80)), ("href", Href("Link"))),
    max_items=6,
    item_label="Breadcrumb",
)


def empty_document() -> dict:
    return {"seo": {"title": "", "description": ""}, "breadcrumbs": [], "sections": []}


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def validate_document(document, page_kind: str) -> tuple[dict, list[dict], set]:
    """Return (normalised document, errors, references)."""
    errors = Errors()
    refs: set = set()
    if not isinstance(document, dict):
        errors.add("", "The page content is not valid.")
        return empty_document(), errors.items, refs
    for unknown in sorted(set(document) - {"seo", "breadcrumbs", "sections"}):
        errors.add(unknown, "This is not part of a page.")
    result = {
        "seo": SEO.clean(document.get("seo"), "seo", errors, refs),
        "breadcrumbs": BREADCRUMBS.clean(document.get("breadcrumbs"), "breadcrumbs", errors, refs),
        "sections": [],
    }
    sections = document.get("sections", [])
    if not isinstance(sections, list):
        errors.add("sections", "The sections are not valid.")
        sections = []
    if len(sections) > MAX_SECTIONS:
        errors.add("sections", f"Use {MAX_SECTIONS} sections or fewer.")
        sections = sections[:MAX_SECTIONS]
    seen_ids: set[str] = set()
    seen_types: set[str] = set()
    for index, section in enumerate(sections):
        cleaned = _section(section, index, page_kind, seen_ids, seen_types, errors, refs)
        if cleaned is not None:
            result["sections"].append(cleaned)
    if len(canonical_json(result).encode()) > MAX_DOCUMENT_BYTES:
        errors.add("", "The page is too large. Split it or remove some content.")
    return result, errors.items, refs


def _section(section, index, page_kind, seen_ids, seen_types, errors, refs):
    at = f"sections[{index}]"
    if not isinstance(section, dict):
        errors.add(at, "This section is not valid.")
        return None
    for unknown in sorted(
        set(section) - {"id", "type", "visible", "wording", "settings", "content"}
    ):
        errors.add(f"{at}.{unknown}", "This is not part of a section.")
    type_key = section.get("type")
    section_type = TYPES_BY_KEY.get(type_key) if isinstance(type_key, str) else None
    if section_type is None:
        errors.add(f"{at}.type", "Choose a section type from the library.")
        return None
    section_id = section.get("id")
    if not isinstance(section_id, str) or not SECTION_ID.match(section_id):
        errors.add(f"{at}.id", "Each section needs a short id (lowercase letters, numbers, -).")
    elif section_id in seen_ids:
        errors.add(f"{at}.id", "Each section id must be unique on the page.")
    else:
        seen_ids.add(section_id)
    if section_type.kinds and page_kind not in section_type.kinds:
        errors.add(f"{at}.type", f"{section_type.label} sections cannot be used on this page.")
    if section_type.unique:
        if section_type.key in seen_types:
            errors.add(f"{at}.type", f"Only one {section_type.label} section is allowed.")
        seen_types.add(section_type.key)
    if section_type.key == "hero" and index != 0:
        errors.add(f"{at}.type", "The page banner must be the first section.")
    visible = section.get("visible", True)
    if not isinstance(visible, bool):
        errors.add(f"{at}.visible", "Choose shown or hidden.")
        visible = True
    wording = section.get("wording", "draft")
    if wording not in WORDING:
        errors.add(f"{at}.wording", "Wording must be approved or draft.")
        wording = "draft"
    content = section_type.schema.clean(section.get("content"), f"{at}.content", errors, refs)
    if section_type.key == "form_section" and not content.get("fields"):
        # No field list (FM-1): the form exactly as in code; existing pages stay unchanged.
        content.pop("fields", None)
    _check_content(section_type.key, content, f"{at}.content", errors, refs, page_kind)
    return {
        "id": section_id if isinstance(section_id, str) else "",
        "type": section_type.key,
        "visible": visible,
        "wording": wording,
        "settings": _settings(
            section.get("settings"), f"{at}.settings", errors, section_type, index, page_kind
        ),
        "content": content,
    }


def _check_content(type_key: str, content: dict, at: str, errors, refs, page_kind) -> None:
    """Rules that involve more than one field."""
    if type_key == "form_section":
        check_form(content, at, errors)
    elif type_key == "contact_details":
        for n, item in enumerate(content["details"]):
            if item["status"] == "confirmed" and not item["value"]:
                errors.add(f"{at}.details[{n}].value", "A confirmed detail needs its value.")
    elif type_key == "location":
        if content["status"] == "confirmed" and not content["address"]:
            errors.add(f"{at}.address", "A confirmed location needs its address.")
    elif type_key == "testimonials":
        seen = set()
        for n, item in enumerate(content["testimonials"]):
            reference = item["testimonial"]
            if reference and reference in seen:
                errors.add(f"{at}.testimonials[{n}].testimonial", DUPLICATE_TESTIMONIAL)
            seen.add(reference)
    elif type_key == "legal_document" and content["version"] and page_kind == "legal":
        # A custom page, for example a refund policy, has its own version numbers.
        refs.add(("notice-version", content["version"], f"{at}.version"))


def _settings(value, at, errors, section_type, index, page_kind) -> dict:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        errors.add(at, "The section settings are not valid.")
        value = {}
    for unknown in sorted(set(value) - {"layout", "tone", "spacing", "anchor", "joined"}):
        errors.add(f"{at}.{unknown}", "This is not a section setting.")
    layouts = section_type.layouts_for(page_kind)
    default_layout = layouts[0] if layouts else ""
    layout = value.get("layout") or default_layout
    if layout not in layouts:
        errors.add(f"{at}.layout", "Choose one of the layouts for this section.")
        layout = default_layout
    joined = value.get("joined", False)
    if not isinstance(joined, bool):
        errors.add(f"{at}.joined", "Choose yes or no.")
        joined = False
    elif joined and index == 0:
        errors.add(f"{at}.joined", "The first section has nothing above it to join.")
        joined = False
    tone = value.get("tone", "auto")
    if tone not in TONES:
        errors.add(f"{at}.tone", "Choose one of the listed backgrounds.")
        tone = "auto"
    spacing = value.get("spacing", "auto")
    if spacing not in SPACING:
        errors.add(f"{at}.spacing", "Choose one of the listed spacing options.")
        spacing = "auto"
    anchor = value.get("anchor", "") or ""
    if anchor and (not isinstance(anchor, str) or not ANCHOR.match(anchor)):
        errors.add(f"{at}.anchor", "Anchors use lowercase letters, numbers and -.")
        anchor = ""
    return {
        "layout": layout,
        "tone": tone,
        "spacing": spacing,
        "anchor": anchor,
        "joined": joined,
    }


def reference_errors(refs: set, *, lock: bool = False) -> list[dict]:
    """Every reference must point to an existing, active shared record.

    ``lock`` holds the images until the transaction ends."""
    from apps.academics.models import Board, ClassLevel, Programme, Subject
    from apps.media_library.references import reference_problems
    from apps.testimonials.cms import problems as testimonial_problems

    lookups = {
        "programme": (Programme, "key"),
        "class": (ClassLevel, "number"),
        "board": (Board, "key"),
        "subject": (Subject, "key"),
    }
    problems = reference_problems(refs, lock=lock)
    # Only testimonials that are published now, with complete consent (Stage 5-6).
    problems += testimonial_problems(refs, lock=lock)
    for target, (model, field_name) in lookups.items():
        wanted = {value for kind, value, _ in refs if kind == target}
        if not wanted:
            continue
        found = set(
            model.objects.filter(**{f"{field_name}__in": wanted}, is_active=True).values_list(
                field_name, flat=True
            )
        )
        for kind, value, path in sorted(refs, key=lambda ref: ref[2]):
            if kind == target and value not in found:
                problems.append(
                    {"path": path, "message": f"This {target} is not set up in Academic records."}
                )
    current = settings.ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]
    for kind, value, path in sorted(refs, key=lambda ref: ref[2]):
        if kind == "notice-version" and value != current:
            problems.append(
                {"path": path, "message": "This is not the notice version the forms use."}
            )
    return problems
