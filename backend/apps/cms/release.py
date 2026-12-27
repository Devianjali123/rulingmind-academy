"""What must be right before a page may be published.

* Problems: invalid content, missing shared records or images, or nothing to
  show. They block publishing.
* Wording: every section that visitors would see needs its wording approved,
  one section at a time (owner's decision for Stage 8). Publishing never
  approves anything. Hidden sections are not shown to visitors, so they do
  not block; showing one later needs a new publication, which checks again.
* Links to unpublished pages are only a warning.
"""

from __future__ import annotations

from . import links, wording
from .form_fields import published_field_problems
from .form_wording import published_choice_problems
from .models import Page
from .sections import TYPES_BY_KEY, reference_errors, validate_document

NOTHING_SHOWN = "Add at least one section that is shown."


def blockers(page: Page, *, lock: bool = False) -> tuple[dict, list[dict], list[dict]]:
    """(normalised draft, problems, visible sections with draft wording)."""
    cleaned, errors, refs = validate_document(page.draft_content, page.kind)
    problems = errors + reference_errors(refs, lock=lock)
    live = page.published_revision.content if page.published_revision_id else None
    problems += published_choice_problems(cleaned, live)
    problems += published_field_problems(cleaned, live)
    if not any(section["visible"] for section in cleaned["sections"]):
        problems.append({"path": "sections", "message": NOTHING_SHOWN})
    unapproved = [
        {
            "id": section["id"],
            "path": f"sections[{index}].wording",
            "title": section["content"].get("heading")
            or section["content"].get("title")
            or TYPES_BY_KEY[section["type"]].label,
        }
        for index, section in enumerate(cleaned["sections"])
        if section["visible"] and section["wording"] != wording.APPROVED
    ]
    return cleaned, problems, unapproved


def checks(page: Page) -> dict:
    """Everything the review screen needs to know. Reads only."""
    cleaned, problems, unapproved = blockers(page)
    return {
        "lockVersion": page.lock_version,
        "problems": problems,
        "unapproved": unapproved,
        "unpublishedLinks": links.unpublished_targets(page, cleaned),
        "linkedFrom": links.links_to(page),
        "wasPublished": was_published(page),
    }


def was_published(page: Page) -> bool:
    return (
        page.published_revision_id is not None
        or page.revisions.filter(kind=page.revisions.model.Kind.PUBLISH).exists()
    )
