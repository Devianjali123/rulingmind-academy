"""Correct the length message of the six form-page drafts (Phase 2D, correction C2).

What a run does (``manage.py correct_form_messages``; a DRY RUN unless --apply):
the content export used to write the message for a too short or too long
message as "Use no more than {max} characters." (``messages.invalidMessageRange``),
because it asked a number-based function for a template. Every form-page draft
copied it. For each of the six pages the run replaces exactly that one text by
"Write between {min} and {max} characters.", the wording the website shows
today (frontend/src/content/forms.ts). Nothing else on the page changes.

Each change is a new DRAFT version in the page history with an audit entry.
Nothing is published, no form is switched on, no other page changes.

The run is refused, and nothing is written, if a page is missing, is published,
is waiting for review, is already corrected, or no longer holds the old text
(someone edited it), or if anything changed since the reviewed dry run (the
fingerprint covers every page's version number, checksum and new content).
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
from .sections import canonical_json, reference_errors, validate_document
from .services import add_revision

NOTE = "Corrected by the correct_form_messages command (Phase 2D C2)"
REASON = "form_messages_command"
KEY = "invalidMessageRange"
OLD = "Use no more than {max} characters."
NEW = "Write between {min} and {max} characters."
PAGES = (
    ("/contact", "contact"),
    ("/enquiry/student", "student-enquiry"),
    ("/enquiry", "enquiry"),
    ("/enquiry/course", "course-enquiry"),
    ("/enquiry/class", "class-enquiry"),
    ("/callback-request", "callback-request"),
)


class CorrectionRefused(Exception):
    """The correction cannot run; nothing was written."""


@dataclass
class Change:
    page: Page
    form: str
    old: str
    document: dict


@dataclass
class Plan:
    changes: list[Change]

    @property
    def fingerprint(self) -> str:
        payload = [
            (
                c.page.path,
                c.page.lock_version,
                c.page.draft_checksum,
                c.page.published_revision_id,
                canonical_json(c.document),
            )
            for c in self.changes
        ]
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def _messages(document: dict, form: str) -> dict | None:
    found = [
        section.get("content", {})
        for section in document.get("sections", [])
        if section.get("type") == "form_section" and section.get("content", {}).get("form") == form
    ]
    return found[0].get("messages") if len(found) == 1 else None


def plan() -> Plan:
    """What a real run would do. Reads only."""
    changes = []
    for path, form in PAGES:
        page = Page.objects.filter(path=path, kind=Page.Kind.FORM).first()
        if page is None:
            raise CorrectionRefused(f"{path} is not an existing form page. Nothing was changed.")
        if page.published_revision_id is not None:
            raise CorrectionRefused(
                f"{path} is published. Correct it in the editor and publish it through the "
                "normal review instead. Nothing was changed."
            )
        if page.review_state == Page.Review.IN_REVIEW:
            raise CorrectionRefused(
                f"{path} is waiting for review. Finish or withdraw the review first."
            )
        document = deepcopy(page.draft_content)
        messages = _messages(document, form)
        current = messages.get(KEY) if isinstance(messages, dict) else None
        if current == NEW:
            raise CorrectionRefused(f"{path} is already corrected. Nothing was changed.")
        if current != OLD:
            raise CorrectionRefused(
                f"{path} no longer holds the text to correct (it was edited). "
                "Correct it in the editor instead. Nothing was changed."
            )
        messages[KEY] = NEW
        cleaned, errors, refs = validate_document(document, page.kind)
        errors = errors + reference_errors(refs)
        if errors:
            listed = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
            raise CorrectionRefused(f"{path} would not be valid ({listed}). Nothing was changed.")
        changes.append(Change(page, form, current, cleaned))
    return Plan(changes)


def apply(fingerprint: str) -> list[Page]:
    """Carry out the reviewed plan. All or nothing; nothing is published."""
    with transaction.atomic():
        paths = [path for path, _form in PAGES]
        list(Page.objects.select_for_update().filter(path__in=paths))  # no edits meanwhile
        reviewed = plan()
        if fingerprint != reviewed.fingerprint:
            raise CorrectionRefused(
                "This is not the plan that was reviewed: a page changed since the dry run "
                "(fingerprint differs). Nothing was changed."
            )
        written = []
        for change in reviewed.changes:
            page = change.page
            page.draft_content = change.document
            page.draft_checksum = checksum(change.document)
            page.lock_version += 1
            page.save(
                update_fields=["draft_content", "draft_checksum", "lock_version", "updated_at"]
            )
            add_revision(page, PageRevision.Kind.SAVE, change.document, None, note=NOTE)
            record(
                actions.CONTENT_SAVED,
                target=page,
                reason=REASON,
                changed_fields=["sections.form"],
            )
            written.append(page)
        return written
