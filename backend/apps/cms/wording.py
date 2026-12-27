"""Wording approval: separate from page review and publishing.

Each section is marked "draft" or "approved" wording. Only a Super Admin or
a Publisher may approve wording (apps.accounts.roles.can_approve_wording).
Publishing never approves wording, and approving wording never publishes.

When someone else (an Editor) saves a page:
* an approved section whose content they did not touch stays approved;
* an approved section whose content they changed goes back to "draft";
* marking anything else as approved is refused (and audited).

Order, visibility and layout are not wording, so changing only those keeps
the approval.
"""

from __future__ import annotations

from copy import deepcopy

from apps.accounts.roles import can_approve_wording
from apps.adminconsole.permissions import Denied

APPROVED, DRAFT = "approved", "draft"


def _by_id(document: dict) -> dict[str, dict]:
    return {section["id"]: section for section in document.get("sections", [])}


def _same_wording(old: dict, new: dict) -> bool:
    return old["type"] == new["type"] and old["content"] == new["content"]


def apply_rule(user, before: dict, after: dict, *, restoring: bool = False) -> dict:
    """Return ``after`` with the wording marks this user is allowed to set.

    ``before`` and ``after`` are normalised documents. While restoring an old
    version nothing is refused: marks that this user could not set become
    "draft", because the old approval may since have been withdrawn.
    """
    if can_approve_wording(user):
        return after
    result = deepcopy(after)
    previous = _by_id(before)
    for section in result["sections"]:
        if section["wording"] != APPROVED:
            continue
        old = previous.get(section["id"])
        was_approved = old is not None and old["wording"] == APPROVED
        if was_approved and _same_wording(old, section):
            continue
        if not was_approved and not restoring:
            raise Denied(
                "forbidden",
                "Only a Super Admin or Publisher can mark wording as approved.",
            )
        section["wording"] = DRAFT
    return result


def changed_marks(before: dict, after: dict) -> list[str]:
    """Names for the audit log: wording:<section id>."""
    previous = _by_id(before)
    return [
        f"wording:{section['id']}"
        for section in after.get("sections", [])
        if section["wording"] != previous.get(section["id"], {}).get("wording", DRAFT)
    ]


def only_marks_changed(before: dict, after: dict) -> bool:
    """True when nothing but the wording marks differs."""

    def without_marks(document):
        copy = deepcopy(document)
        for section in copy.get("sections", []):
            section.pop("wording", None)
        return copy

    return without_marks(before) == without_marks(after)
