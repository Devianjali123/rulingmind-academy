"""Prepare the CMS pages of the six forms (Stage 4A-4).

What a run does (``manage.py prepare_form_pages``; a DRY RUN unless --apply):

1. Creates four new form pages as UNPUBLISHED drafts, one per new form:
   /enquiry/student, /enquiry/course, /enquiry/class and /callback-request.
2. Corrects the drafts of the two existing form pages:
   * /enquiry (Parent Enquiry): the old fixed board and subject choices are
     removed (the server now takes them from the academic records);
   * /contact (General Contact): the contact topics move into the new
     "Managed choices" list, keeping their order, wording and visibility.

Nothing is published and nothing else changes. Every change is a new draft
version in the page history and is recorded in the audit log, so it can be
reviewed, approved by a second person and published through the normal
workflow, or restored to an earlier version.

The new pages reuse the shared wording already in the /enquiry draft (form
messages, the privacy tick-box text and link, the class notice and the
"no guarantee" note). Their own wording below is plain and factual: field
names and neutral instructions only. NO consent wording is written here:
the note for students under 18 is left empty on the new pages until the
owner approves the child and guardian consent arrangements.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass, field

from django.db import transaction

from apps.audit import actions
from apps.audit.service import record
from apps.enquiries import choices

from . import wording
from .form_wording import FORM_FIELDS, MANAGED_LISTS, form_options
from .models import Page, PageRevision, checksum
from .sections import canonical_json, reference_errors, validate_document
from .services import add_revision

NOTE = "Prepared by the prepare_form_pages command (Stage 4A-4)"
PARENT_PATH, CONTACT_PATH = "/enquiry", "/contact"


class PreparationRefused(Exception):
    """The preparation cannot run; nothing was written."""


@dataclass(frozen=True)
class NewForm:
    path: str
    title: str
    form: str
    heading: str
    submit: str
    success_title: str
    groups: tuple[tuple[str, str], ...]  # (group, title)
    labels: dict  # field -> label (help/placeholder copied when the field exists elsewhere)


NEW_FORMS = (
    NewForm(
        "/enquiry/student",
        "Student enquiry",
        "student-enquiry",
        "Student enquiry",
        "Send enquiry",
        "Thank you. Your enquiry has been received.",
        (("student", "Student details"), ("guardian", "Parent/Guardian contact details")),
        {
            "student_name": "Student's name",
            "student_class": "Class",
            "programme": "Programme",
            "board": "Board",
            "subject": "Subject",
            "message": "Message",
            "guardian_name": "Parent/Guardian name",
            "guardian_mobile": "Parent/Guardian mobile number",
            "guardian_email": "Parent/Guardian email address",
        },
    ),
    NewForm(
        "/enquiry/course",
        "Course enquiry",
        "course-enquiry",
        "Course enquiry",
        "Send enquiry",
        "Thank you. Your enquiry has been received.",
        (("details", "Your details"), ("course", "Course details")),
        {
            "name": "Your name",
            "role": "I am",
            "mobile": "Mobile number",
            "email": "Email address",
            "course": "Course",
            "student_class": "Class",
            "programme": "Programme",
            "message": "Message",
        },
    ),
    NewForm(
        "/enquiry/class",
        "Class enquiry",
        "class-enquiry",
        "Class enquiry",
        "Send enquiry",
        "Thank you. Your enquiry has been received.",
        (("details", "Your details"), ("class", "Class details")),
        {
            "name": "Your name",
            "role": "I am",
            "mobile": "Mobile number",
            "email": "Email address",
            "student_class": "Class",
            "programme": "Programme",
            "board": "Board",
            "message": "Message",
        },
    ),
    NewForm(
        "/callback-request",
        "Callback request",
        "callback-request",
        "Request a callback",
        "Request a callback",
        "Thank you. Your callback request has been received.",
        (("details", "Your details"), ("call", "About the call")),
        {
            "name": "Your name",
            "mobile": "Mobile number",
            "preferred_time": "Preferred time for a call",
            "student_class": "Class",
            "programme": "Programme",
            "topic": "Topic",
        },
    ),
)

#: Help text, examples and choice wording are copied from the existing drafts
#: for the same field; these say which existing field matches a new one.
SAME_AS = {"guardian_name": "parent_name", "guardian_mobile": "mobile", "guardian_email": "email"}
#: The Class Enquiry message has the length of the General Contact message
#: (10 to 2000 characters), so its help text comes from there.
FROM_CONTACT = {("class-enquiry", "message")}


@dataclass
class Change:
    path: str
    action: str  # "create" or "correct"
    title: str
    document: dict
    summary: list[str] = field(default_factory=list)


@dataclass
class Plan:
    changes: list[Change]

    @property
    def fingerprint(self) -> str:
        payload = [(c.path, c.action, canonical_json(c.document)) for c in self.changes]
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def _form_section(document: dict, form: str) -> dict | None:
    for section in document.get("sections", []):
        if section.get("type") == "form_section" and section["content"].get("form") == form:
            return section
    return None


def _source(path: str, form: str) -> tuple[Page, dict]:
    page = Page.objects.filter(path=path, kind=Page.Kind.FORM).first()
    if page is None:
        raise PreparationRefused(f"The page {path} does not exist. Nothing was changed.")
    section = _form_section(page.draft_content, form)
    if section is None:
        raise PreparationRefused(f"The page {path} has no {form} form. Nothing was changed.")
    return page, section


def _field_text(sources: list[dict], form: NewForm) -> list[dict]:
    known = {}
    for content in sources:
        for item in content["fieldText"]:
            known.setdefault(item["field"], item)
    contact = {item["field"]: item for item in sources[-1]["fieldText"]}
    result = []
    for name in FORM_FIELDS[form.form]:
        source = contact if (form.form, name) in FROM_CONTACT else known
        existing = source.get(SAME_AS.get(name, name), {})
        result.append(
            {
                "id": name.replace("_", "-"),
                "visible": True,
                "field": name,
                "label": form.labels[name],
                "help": existing.get("help", ""),
                "placeholder": existing.get("placeholder", ""),
            }
        )
    return result


def _fixed_options(sources: list[dict], form: str) -> list[dict]:
    known = {}
    for content in sources:
        for item in content["options"]:
            known.setdefault((item["field"], item["value"]), item["label"])
    defaults = {("role", v): label for v, label in choices.ROLES}
    defaults |= {("student_class", str(n)): label for n, label in choices.CLASSES}
    return [
        {
            "id": f"{name}-{value}".replace("_", "-"),
            "visible": True,
            "field": name,
            "value": value,
            "label": known.get((name, value), defaults[(name, value)]),
        }
        for name, values in form_options(form).items()
        for value in values
    ]


def _starting_lists(form: str) -> dict[str, list[dict]]:
    return {
        name: [
            {"id": value.replace("_", "-"), "visible": True, "value": value, "label": label}
            for value, label in choices.STARTING_LISTS[(owner, field)]
        ]
        for name, (owner, field, _title) in MANAGED_LISTS.items()
        if owner == form
    }


def new_document(form: NewForm, parent: dict, contact: dict) -> dict:
    """A one-section page: the form, with draft wording."""
    source = parent["content"]
    content = {
        "form": form.form,
        "eyebrow": "",
        "heading": form.heading,
        "intro": "",
        "asideHeading": "",
        "asideText": "",
        "points": [],
        "asideLink": None,  # no side-panel link
        "formIntro": "",
        "minorNote": "",  # consent wording: waiting for the owner's decision
        "groups": [
            {"id": group, "visible": True, "group": group, "legend": title, "description": ""}
            for group, title in form.groups
        ],
        "fieldText": _field_text([source, contact["content"]], form),
        "options": _fixed_options([source, contact["content"]], form.form),
        **_starting_lists(form.form),
        "classNotice": source.get("classNotice", ""),
        "noGuarantee": source.get("noGuarantee", ""),
        "submitLabel": form.submit,
        "successTitle": form.success_title,
        "successText": "Your reference is {reference}. Please keep it if you contact the "
        "Academy about this request.",
        "successAgain": "Send another request",
        "messages": deepcopy(source["messages"]),
        "privacyLink": deepcopy(source["privacyLink"]),
    }
    # Same section settings as the Parent Enquiry form, text beside the form.
    section = {key: deepcopy(value) for key, value in parent.items() if key != "content"}
    section.update(id="form", visible=True, wording=wording.DRAFT, content=content)
    section["settings"] = {
        **section.get("settings", {}),
        "layout": "panel-left",
        "anchor": f"{form.form}-form",
    }
    return {
        "seo": {"title": form.title, "description": ""},
        "breadcrumbs": [
            {"id": "home", "visible": True, "label": "Home", "href": "/"},
            {"id": "current", "visible": True, "label": form.title},
        ],
        "sections": [section],
    }


def corrected_parent(document: dict) -> tuple[dict, list[str]]:
    result = deepcopy(document)
    section = _form_section(result, "enquiry")
    options = section["content"]["options"]
    removed = [o for o in options if o["field"] in ("board", "subject")]
    if not removed:
        return result, []
    section["content"]["options"] = [o for o in options if o["field"] not in ("board", "subject")]
    section["wording"] = wording.DRAFT
    return result, [
        "Removed the old fixed choices "
        + ", ".join(f"{o['field']}={o['value']}" for o in removed)
        + " (board and subject now come from the academic records)."
    ]


def corrected_contact(document: dict) -> tuple[dict, list[str]]:
    result = deepcopy(document)
    section = _form_section(result, "contact")
    content = section["content"]
    moving = [o for o in content["options"] if o["field"] == "category"]
    if not moving:
        return result, []
    content["options"] = [o for o in content["options"] if o["field"] != "category"]
    existing = {c["value"] for c in content.get("contactTopics", [])}
    content["contactTopics"] = [*content.get("contactTopics", [])] + [
        {
            "id": o["value"].replace("_", "-"),
            "visible": o["visible"],
            "value": o["value"],
            "label": o["label"],
        }
        for o in moving
        if o["value"] not in existing
    ]
    section["wording"] = wording.DRAFT
    return result, [
        "Moved the contact topics into the managed list Contact topics: "
        + ", ".join(o["value"] for o in moving)
        + " (order, wording and visibility kept)."
    ]


def _checked(change: Change, kind: str) -> Change:
    cleaned, errors, refs = validate_document(change.document, kind)
    errors = errors + reference_errors(refs)
    if errors:
        listed = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
        raise PreparationRefused(
            f"{change.path} would not be valid ({listed}). Nothing was changed."
        )
    change.document = cleaned
    return change


def plan() -> Plan:
    """What a real run would do. Reads only."""
    parent_page, parent = _source(PARENT_PATH, "enquiry")
    contact_page, contact = _source(CONTACT_PATH, "contact")
    taken = sorted(
        Page.objects.filter(path__in=[f.path for f in NEW_FORMS]).values_list("path", flat=True)
    )
    if taken:
        raise PreparationRefused(
            f"These pages already exist: {', '.join(taken)}. Nothing was changed."
        )
    for page in (parent_page, contact_page):
        if page.review_state == Page.Review.IN_REVIEW:
            raise PreparationRefused(
                f"{page.path} is waiting for review. Finish or withdraw the review first."
            )
    changes = [
        _checked(
            Change(
                f.path,
                "create",
                f.title,
                new_document(f, parent, contact),
                [f"New {f.form} form page, unpublished."],
            ),
            Page.Kind.FORM,
        )
        for f in NEW_FORMS
    ]
    for page, fix in ((parent_page, corrected_parent), (contact_page, corrected_contact)):
        document, summary = fix(page.draft_content)
        if summary:
            changes.append(
                _checked(Change(page.path, "correct", page.title, document, summary), page.kind)
            )
    return Plan(changes)


def apply(fingerprint: str) -> list[Page]:
    """Carry out the reviewed plan. All or nothing; nothing is published."""
    with transaction.atomic():
        reviewed = plan()
        if fingerprint != reviewed.fingerprint:
            raise PreparationRefused(
                "This is not the plan that was reviewed (fingerprint differs). Nothing was changed."
            )
        written = []
        for change in reviewed.changes:
            if change.action == "create":
                page = Page(
                    path=change.path,
                    kind=Page.Kind.FORM,
                    title=change.title,
                    is_system=False,
                    draft_content=change.document,
                    draft_checksum=checksum(change.document),
                )
                page.full_clean()
                page.save()
                add_revision(page, PageRevision.Kind.SAVE, change.document, None, note=NOTE)
                record(actions.PAGE_CREATED, target=page, reason="form_pages_command")
            else:
                page = Page.objects.select_for_update().get(path=change.path)
                page.draft_content = change.document
                page.draft_checksum = checksum(change.document)
                page.lock_version += 1
                page.save()
                add_revision(page, PageRevision.Kind.SAVE, change.document, None, note=NOTE)
                record(
                    actions.CONTENT_SAVED,
                    target=page,
                    reason="form_pages_command",
                    changed_fields=["sections.form"],
                )
            written.append(page)
        return written
