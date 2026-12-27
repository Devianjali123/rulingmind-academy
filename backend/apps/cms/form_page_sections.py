"""Complete the CMS drafts of the four newer form pages (Phase 2D, correction C1).

What a run does (``manage.py complete_form_pages``; a DRY RUN unless --apply):
the drafts of /enquiry/student, /enquiry/course, /enquiry/class and
/callback-request hold only their form section (Stage 4A-4), so with the
public CMS switch on they have no banner and therefore no main heading (h1).
For each page the run

1. adds a banner (``hero``) BEFORE the form: its title is the page's main heading;
2. fills four empty fields of the EXISTING form section: the eyebrow, the side
   panel heading, the side panel points and the side panel link; every other
   field of the form section stays exactly as it is;
3. adds a closing band (``cta_band``) AFTER the form.

All wording is the present website's (``frontend/src/content/pages/forms.ts``,
which reuses the /enquiry side panel without its "users" point and the /enquiry
closing band), taken from the content export, marked *draft*. No new wording,
no consent, guardian, privacy or legal wording is written; the privacy link is
the one /enquiry already has.

Each change is a new DRAFT version in the page history with an audit entry.
Nothing is published, no form is switched on, no other page changes.

A real run is refused, and nothing is written, if a page is missing, is not a
form page, is waiting for review, or no longer has the shape the dry run
expects (someone edited it), or if anything changed since the reviewed dry run
(the fingerprint covers every page's version number, checksum and new content).
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import dataclass

from django.db import transaction

from apps.audit import actions
from apps.audit.service import record

from . import importer, wording
from .models import Page, PageRevision, checksum
from .sections import canonical_json, reference_errors, validate_document
from .services import add_revision

NOTE = "Completed by the complete_form_pages command (Phase 2D C1)"
REASON = "form_page_sections_command"
FILLED = ("eyebrow", "asideHeading", "points", "asideLink")
EMPTY_LINKS = (None, {"label": "", "href": "", "newTab": False})  # as saved, and as cleaned


class CompletionRefused(Exception):
    """The completion cannot run; nothing was written."""


@dataclass(frozen=True)
class FormPage:
    """One page, exactly as ``formPage(...)`` in frontend/src/content/pages/forms.ts."""

    path: str
    form: str
    title: str
    hero_title: str
    heading: str
    intro: str
    illustration: str
    highlights: tuple[str, ...]

    @property
    def eyebrow(self) -> str:
        return "Contact" if self.form == "callback-request" else "Enquiry"


PAGES = (
    FormPage(
        "/enquiry/student",
        "student-enquiry",
        "Student enquiry",
        "Send a student enquiry",
        "Student enquiry",
        "Ask about any class from 6 to 12. The form asks for the contact details of a parent "
        "or guardian, not the student's own.",
        "admissions",
        ("Classes 6–12", "Parent or guardian contact", "No place reserved"),
    ),
    FormPage(
        "/enquiry/course",
        "course-enquiry",
        "Course enquiry",
        "Ask about a course",
        "Course enquiry",
        "If you are not sure which course, choose “Not sure yet”.",
        "programmes",
        ("Classes 6–12", "No place reserved"),
    ),
    FormPage(
        "/enquiry/class",
        "class-enquiry",
        "Class enquiry",
        "Ask about a class",
        "Class enquiry",
        "Any class from 6 to 12: Foundation, Excel and Aspire.",
        "teaching",
        ("Classes 6–12", "No place reserved"),
    ),
    FormPage(
        "/callback-request",
        "callback-request",
        "Callback request",
        "Callback request",
        "Request a callback",
        "Leave a name, a mobile number and the time of day you prefer for a call.",
        "contact",
        ("Classes 6–12", "No place reserved"),
    ),
)


@dataclass
class Change:
    page: Page
    spec: FormPage
    before: dict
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


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("–", "-")).strip("-")


def website_parts(data: dict | None = None) -> tuple[dict, dict, dict]:
    """The /enquiry banner, form section and closing band of the content export."""
    data = data or importer.load_export()
    enquiry = next((p for p in data["pages"] if p["path"] == "/enquiry"), None)
    sections = enquiry["content"]["sections"] if enquiry else []
    if [s.get("type") for s in sections] != ["hero", "form_section", "cta_band"]:
        raise CompletionRefused(
            "The /enquiry page of the content export does not have the expected banner, "
            "form and closing band. Nothing was changed."
        )
    return tuple(deepcopy(s) for s in sections)  # type: ignore[return-value]


def new_sections(spec: FormPage, parts: tuple[dict, dict, dict]) -> tuple[dict, dict, dict]:
    """The banner, the four side-panel fields and the closing band of one page."""
    hero_src, form_src, cta_src = parts
    hero = {
        "id": "hero",
        "type": "hero",
        "visible": True,
        "wording": wording.DRAFT,
        "settings": deepcopy(hero_src["settings"]),
        "content": {
            "eyebrow": spec.eyebrow,
            "title": spec.hero_title,
            "intro": spec.intro,
            "image": {"illustration": spec.illustration, "alt": ""},
            "pattern": hero_src["content"]["pattern"],
            "highlights": [
                {"id": _slug(text), "visible": True, "text": text} for text in spec.highlights
            ],
            "links": [
                {
                    "id": "go-to-the-form",
                    "visible": True,
                    "label": "Go to the form",
                    "href": f"#{spec.form}-form",
                },
                {
                    "id": "see-the-programmes",
                    "visible": True,
                    "label": "See the programmes",
                    "href": "/programmes",
                },
            ],
        },
    }
    source = form_src["content"]
    aside = {
        "eyebrow": spec.eyebrow,
        "asideHeading": source["asideHeading"],
        # "For parents and guardians" (icon users) belongs to the Parent Enquiry only.
        "points": [deepcopy(p) for p in source["points"] if p["icon"] != "users"],
        "asideLink": deepcopy(source["asideLink"]),
    }
    cta = deepcopy(cta_src)
    cta["wording"] = wording.DRAFT
    return hero, aside, cta


def _form_section(document: dict, form: str) -> dict | None:
    for section in document.get("sections", []):
        if section.get("type") == "form_section" and section.get("content", {}).get("form") == form:
            return section
    return None


def _side_panel_empty(content: dict) -> bool:
    return (
        content.get("eyebrow") == ""
        and content.get("asideHeading") == ""
        and content.get("points") == []
        and content.get("asideLink") in EMPTY_LINKS
    )


def plan(data: dict | None = None) -> Plan:
    """What a real run would do. Reads only."""
    parts = website_parts(data)
    changes = []
    for spec in PAGES:
        page = Page.objects.filter(path=spec.path).first()
        if page is None or page.kind != Page.Kind.FORM:
            raise CompletionRefused(
                f"{spec.path} is not an existing form page. Nothing was changed."
            )
        if page.review_state == Page.Review.IN_REVIEW:
            raise CompletionRefused(
                f"{page.path} is waiting for review. Finish or withdraw the review first."
            )
        before = deepcopy(page.draft_content)
        sections = before.get("sections", [])
        form = _form_section(before, spec.form)
        if [s.get("type") for s in sections] == ["hero", "form_section", "cta_band"] and form:
            raise CompletionRefused(f"{page.path} is already completed. Nothing was changed.")
        if (
            len(sections) != 1
            or form is None
            or form.get("id") != "form"
            or form["content"].get("heading") != spec.heading
            or not _side_panel_empty(form["content"])
        ):
            raise CompletionRefused(
                f"{page.path} no longer has the shape this correction expects (it was edited). "
                "Complete it in the editor instead. Nothing was changed."
            )
        hero, aside, cta = new_sections(spec, parts)
        document = deepcopy(before)
        filled = deepcopy(form)
        filled["content"].update(aside)
        document["sections"] = [hero, filled, cta]
        cleaned, errors, refs = validate_document(document, page.kind)
        errors = errors + reference_errors(refs)
        if errors:
            listed = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
            raise CompletionRefused(
                f"{page.path} would not be valid ({listed}). Nothing was changed."
            )
        changes.append(Change(page, spec, before, cleaned))
    return Plan(changes)


def apply(fingerprint: str) -> list[Page]:
    """Carry out the reviewed plan. All or nothing; nothing is published."""
    with transaction.atomic():
        paths = [spec.path for spec in PAGES]
        list(Page.objects.select_for_update().filter(path__in=paths))  # no edits meanwhile
        reviewed = plan()
        if fingerprint != reviewed.fingerprint:
            raise CompletionRefused(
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
                changed_fields=["sections.hero", "sections.form", "sections.cta"],
            )
            written.append(page)
        return written
