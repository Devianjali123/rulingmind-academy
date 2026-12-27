"""Bringing the lists on a class, board or subject page in line with the
academic records (Phase 3, Part B, Step B2).

Only works out a proposal: nothing is saved here. The editor shows every
change first and applies it to the unsaved draft; saving and publishing stay
separate steps.

What is changed: the list of subjects or boards in a section, and nothing
else. Items that stay keep all their text, links, images and tags. New items
start without any text, so that nothing is invented. A changed section's
wording becomes "draft" again.

What is listed: "Available" records, and "Planned" ones when asked. A
combination of subject and board is never more available than its board and
its subject in the class. Paused, not offered, not entered and hidden records
are never listed.
"""

from __future__ import annotations

from copy import deepcopy

from rest_framework import status

from apps.academics import models as academic
from apps.academics.rules import class_offer
from apps.adminconsole.api import ApiError

from . import wording
from .models import Page
from .sections import TYPES_BY_KEY

#: Sections that list academic records: section type -> {list field: reference field}.
LISTS = {
    "class_overview": {"subjects": "subject", "boards": "board"},
    "board_profile": {"subjects": "subject"},
    "board_cards": {"boards": "board"},
    "subject_cards": {"subjects": "subject"},
}
NOTE = "Updated from academic records"
RANK = [choice for choice, _label in academic.Availability.choices]


def _worst(*values: str | None) -> str:
    """The least available of the given statuses; None does not limit."""
    known = [value for value in values if value]
    return max(known, key=RANK.index) if known else academic.Availability.NOT_OFFERED


def wanted_records(page: Page, include_planned: bool) -> dict[str, list]:
    """{"subject" | "board": [(key, name)]}, in the order of the class.

    Only for pages of one class: its class page, and its board and subject pages."""
    level = page.class_level
    if level is None or page.kind not in (Page.Kind.CLASS, Page.Kind.BOARD, Page.Kind.SUBJECT):
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "no_class",
            "This page does not belong to one class, so it has no academic records to follow.",
        )
    shown = {academic.Availability.AVAILABLE}
    if include_planned:
        shown.add(academic.Availability.PLANNED)
    state = class_offer(level)
    boards = {row.board_id: row.status for row in state.boards}
    subjects = {row.subject_id: row.status for row in state.subjects}
    active_boards = {b.pk: b for b in academic.Board.objects.filter(is_active=True)}
    active_subjects = {s.pk: s for s in academic.Subject.objects.filter(is_active=True)}
    board_order = [row.board_id for row in state.boards]
    subject_order = [row.subject_id for row in state.subjects]

    def placed(order, pk):
        return (order.index(pk), 0) if pk in order else (len(order), pk)

    def cells(**match) -> list:
        """Combinations of this page's board or subject that count as shown."""
        return [
            cell
            for cell in state.cells
            if all(getattr(cell, name) == value for name, value in match.items())
            and _worst(cell.status, boards.get(cell.board_id), subjects.get(cell.subject_id))
            in shown
        ]

    def named(pks, records, order) -> list:
        found = [pk for pk in dict.fromkeys(pks) if pk in records]
        return [
            (records[pk].key, records[pk].name)
            for pk in sorted(found, key=lambda pk: placed(order, pk))
        ]

    class_subjects = named(
        [pk for pk, value in subjects.items() if value in shown], active_subjects, subject_order
    )
    class_boards = [pk for pk, value in boards.items() if value in shown]
    if page.kind == Page.Kind.CLASS:
        return {"subject": class_subjects, "board": named(class_boards, active_boards, board_order)}
    if page.kind == Page.Kind.BOARD:
        own = [cell.subject_id for cell in cells(board_id=page.board_id)]
        others = [pk for pk in class_boards if pk != page.board_id]
        return {
            "subject": named(own, active_subjects, subject_order),
            "board": named(others, active_boards, board_order),
        }
    if page.subject_id is None:
        raise ApiError(status.HTTP_409_CONFLICT, "no_class", "This page has no subject.")
    own = [cell.board_id for cell in cells(subject_id=page.subject_id)]
    return {"board": named(own, active_boards, board_order)}


def _new_item(field, reference: str, key: str, taken: set[str]) -> dict:
    """An item with nothing but its record: no text, no link, no image."""
    item_id, number = key[:36], 2
    while item_id in taken:
        item_id, number = f"{key[:36]}-{number}", number + 1
    taken.add(item_id)
    item = {"id": item_id, "visible": True}
    for name, spec in field.fields:
        item[name] = key if name == reference else spec.default()
    return item


def propose(page: Page, document, include_planned: bool) -> tuple[dict, list[dict]]:
    """(the document with updated lists, what changes). ``document``: the draft
    as it is in the editor, saved or not."""
    if not isinstance(document, dict) or not isinstance(document.get("sections"), list):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
    wanted = wanted_records(page, include_planned)
    names = {
        "subject": dict(academic.Subject.objects.values_list("key", "name")),
        "board": {
            key: short or name
            for key, short, name in academic.Board.objects.values_list("key", "short_name", "name")
        },
    }
    result, changes = deepcopy(document), []
    for section in result["sections"]:
        if not isinstance(section, dict) or not isinstance(section.get("content"), dict):
            continue
        lists = LISTS.get(section.get("type"), {})
        section_type = TYPES_BY_KEY.get(section.get("type"))
        for list_name, reference in lists.items():
            if reference not in wanted:
                continue
            field = dict(section_type.fields).get(list_name)
            items = section["content"].get(list_name)
            if field is None or not isinstance(items, list):
                continue
            items = [item for item in items if isinstance(item, dict)]
            order = [key for key, _name in wanted[reference]][: field.max_items]
            present = {item.get(reference): item for item in items}
            kept = {item.get("id") for item in items if item.get(reference) in order}
            new_items = [
                present.get(key) or _new_item(field, reference, key, kept) for key in order
            ]
            before = [item.get(reference) for item in items]
            if before == order:
                continue
            section["content"][list_name] = new_items
            section["wording"] = wording.DRAFT
            known = names[reference]

            def label(key, known=known):
                return known.get(key, str(key))

            changes.append(
                {
                    "sectionId": section.get("id"),
                    "section": section_type.label,
                    "heading": str(section["content"].get("heading") or ""),
                    "list": field.label,
                    "added": [label(key) for key in order if key not in before],
                    "removed": [label(key) for key in before if key not in order],
                    "now": [label(key) for key in order],
                    "reordered": [k for k in before if k in order]
                    != [k for k in order if k in before],
                }
            )
    return result, changes
