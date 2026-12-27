"""Exact wording corrections to the CMS drafts of form pages (Stage 4A-6).

What a run does (``manage.py correct_form_wording``; a DRY RUN unless --apply):
for each correction below, the page's current DRAFT must still hold the old
text exactly. It is then replaced by the new text as a new draft version in
the page history, with an audit entry. Nothing is published and nothing else
on the page changes.

The run is refused, and nothing is written, if a page is missing, is waiting
for review, or no longer holds the old text (someone edited it since): the
wording must then be corrected in the editor instead.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass

from django.db import transaction

from apps.audit import actions
from apps.audit.service import record

from .models import Page, PageRevision, checksum
from .sections import canonical_json, validate_document
from .services import add_revision

NOTE = "Corrected by the correct_form_wording command (Stage 4A-6)"
REASON = "form_wording_command"


class CorrectionRefused(Exception):
    """The correction cannot run; nothing was written."""


@dataclass(frozen=True)
class Correction:
    path: str
    form: str
    field: str
    key: str  # "label", "help" or "placeholder"
    old: str
    new: str
    why: str


CORRECTIONS = (
    Correction(
        "/enquiry/class",
        "class-enquiry",
        "message",
        "help",
        "Up to 1000 characters.",
        "Between 10 and 2000 characters.",
        "The Class Enquiry message must have 10 to 2,000 characters (the server's rule); "
        "Stage 4A-4 copied the help text of the shorter, optional enquiry message.",
    ),
)


@dataclass
class Change:
    page: Page
    correction: Correction
    document: dict


@dataclass
class Plan:
    changes: list[Change]

    @property
    def fingerprint(self) -> str:
        payload = [
            (c.page.path, c.page.lock_version, canonical_json(c.document)) for c in self.changes
        ]
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def _field_text(document: dict, form: str, field: str) -> dict | None:
    for section in document.get("sections", []):
        content = section.get("content", {})
        if section.get("type") == "form_section" and content.get("form") == form:
            return next((item for item in content["fieldText"] if item["field"] == field), None)
    return None


def plan() -> Plan:
    """What a real run would do. Reads only."""
    changes = []
    for correction in CORRECTIONS:
        page = Page.objects.filter(path=correction.path, kind=Page.Kind.FORM).first()
        if page is None:
            raise CorrectionRefused(f"{correction.path} does not exist. Nothing was changed.")
        if page.review_state == Page.Review.IN_REVIEW:
            raise CorrectionRefused(
                f"{page.path} is waiting for review. Finish or withdraw the review first."
            )
        document = deepcopy(page.draft_content)
        item = _field_text(document, correction.form, correction.field)
        current = item.get(correction.key) if item else None
        if current == correction.new:
            raise CorrectionRefused(f"{page.path} is already corrected. Nothing was changed.")
        if current != correction.old:
            raise CorrectionRefused(
                f"{page.path} no longer holds the text to correct (it was edited). "
                "Correct it in the editor instead. Nothing was changed."
            )
        item[correction.key] = correction.new
        cleaned, errors, _refs = validate_document(document, page.kind)
        if errors:
            raise CorrectionRefused(f"{page.path} would not be valid. Nothing was changed.")
        changes.append(Change(page, correction, cleaned))
    return Plan(changes)


def apply(fingerprint: str) -> list[Page]:
    """Carry out the reviewed plan. All or nothing; nothing is published."""
    with transaction.atomic():
        paths = [c.path for c in CORRECTIONS]
        list(Page.objects.select_for_update().filter(path__in=paths))  # no edits meanwhile
        reviewed = plan()
        if fingerprint != reviewed.fingerprint:
            raise CorrectionRefused(
                "This is not the plan that was reviewed (fingerprint differs). Nothing was changed."
            )
        written = []
        for change in reviewed.changes:
            page = change.page
            page.draft_content = change.document
            page.draft_checksum = checksum(change.document)
            page.lock_version += 1
            page.save()
            add_revision(page, PageRevision.Kind.SAVE, change.document, None, note=NOTE)
            record(
                actions.CONTENT_SAVED,
                target=page,
                reason=REASON,
                changed_fields=["sections.form"],
            )
            written.append(page)
        return written
