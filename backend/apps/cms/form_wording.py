"""Wording and managed choices of the six public forms (decision 21; Stage 4A-4).

Fields, validation and security stay in code (apps.enquiries and the
website's form components). Editors change the words, and only these lists
of choices (owner decision D6):

* fixed choices (class, "I am"): wording only, in ``options``;
* managed choices: one list per drop-down (``contactTopics``,
  ``callbackTimes``, ``callbackTopics``), each used by one form only;
  editors add, rename, reorder and hide them. A choice's saved
  value never changes once published: it can be hidden, not removed
  (``published_choice_problems``). The server accepts only the visible
  choices of the PUBLISHED page (apps.enquiries.choices);
* board, subject and course: never worded here. They come from the verified
  academic records (Academic screens), plus "Not sure yet".

Form Field Manager (FM-1, owner decisions 2026-12-27): decision 21 / D6 is
reversed for an optional ``fields`` list per form, with every safeguard kept.
Its rules are in apps.cms.form_fields; a Super Admin changes it.

The names here are the real ones used by the forms; tests compare them with
the form API so that they cannot drift apart.
"""

from __future__ import annotations

import re

from .fields import Choice, Field, Group, Items, Text
from .form_fields import FIELD_LIST, check_fields

#: Every labelled field of each form, in the order shown. "programme" is
#: display-only: the server works it out from the class.
FORM_FIELDS = {
    "contact": ("name", "role", "email", "mobile", "category", "message"),
    "student-enquiry": (
        "student_name",
        "student_class",
        "programme",
        "board",
        "subject",
        "message",
        "guardian_name",
        "guardian_mobile",
        "guardian_email",
    ),
    "enquiry": (
        "parent_name",
        "mobile",
        "email",
        "student_name",
        "student_class",
        "programme",
        "board",
        "subject",
        "message",
    ),
    "course-enquiry": (
        "name",
        "role",
        "mobile",
        "email",
        "course",
        "student_class",
        "programme",
        "message",
    ),
    "class-enquiry": (
        "name",
        "role",
        "mobile",
        "email",
        "student_class",
        "programme",
        "board",
        "message",
    ),
    "callback-request": ("name", "mobile", "preferred_time", "student_class", "programme", "topic"),
}
FORM_GROUPS = {
    "contact": ("details", "message"),
    "student-enquiry": ("student", "guardian"),
    "enquiry": ("parent", "student"),
    "course-enquiry": ("details", "course"),
    "class-enquiry": ("details", "class"),
    "callback-request": ("details", "call"),
}
#: Choices fixed in code; only their wording is edited (``options``).
FIXED_CHOICE_FIELDS = {"student_class", "role"}
#: Choices managed in the CMS: list name -> (form, drop-down field, title).
MANAGED_LISTS = {
    "contactTopics": ("contact", "category", "Contact topics"),
    "callbackTimes": ("callback-request", "preferred_time", "Callback times"),
    "callbackTopics": ("callback-request", "topic", "Callback topics"),
}
#: The managed drop-downs of each form, in list order.
MANAGED_FIELDS: dict[str, tuple[str, ...]] = {}
for _form, _field, _title in MANAGED_LISTS.values():
    MANAGED_FIELDS[_form] = (*MANAGED_FIELDS.get(_form, ()), _field)
FORM_TITLES = {
    "contact": "General Contact",
    "student-enquiry": "Student Enquiry",
    "enquiry": "Parent Enquiry",
    "course-enquiry": "Course Enquiry",
    "class-enquiry": "Class Enquiry",
    "callback-request": "Callback Request",
}


def list_for(form: str, field: str) -> str:
    """The managed list holding ``field`` of ``form``."""
    return next(name for name, (f, d, _t) in MANAGED_LISTS.items() if (f, d) == (form, field))


#: Contact topics that must always be offered (data-protection requests).
REQUIRED_CHOICES = {("contact", "category", "privacy")}
CHOICE_VALUE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
CHOICE_VALUE_HELP = (
    "Lowercase letters, numbers and _ only, starting with a letter. It is saved with "
    "each submission and cannot change after publishing: hide the choice instead."
)


def form_options(form: str) -> dict[str, tuple[str, ...]]:
    """Fixed choices of a form whose wording is editable, per field."""
    from apps.enquiries import choices

    fields = set(FORM_FIELDS.get(form, ()))
    result = {}
    if "role" in fields:
        result["role"] = tuple(value for value, _label in choices.ROLES)
    if "student_class" in fields:
        result["student_class"] = tuple(str(number) for number, _label in choices.CLASSES)
    return result


def describe_forms() -> dict:
    """For the Admin Console: what wording each form needs."""
    return {
        form: {
            "fields": list(names),
            "groups": list(FORM_GROUPS[form]),
            "options": {field: list(values) for field, values in form_options(form).items()},
            "managed": list(MANAGED_FIELDS.get(form, ())),
        }
        for form, names in FORM_FIELDS.items()
    }


def _message(label: str, max_length: int = 300, **kwargs) -> Text:
    return Text(label, max_length=max_length, multiline=True, **kwargs)


#: Every message the two forms can show. Placeholders in {braces} are filled
#: in by the form.
MESSAGES = Group(
    "Form messages",
    fields=(
        ("required", Text("Word for a required field", max_length=40)),
        ("optional", Text("Word for an optional field", max_length=40)),
        ("errorSummary", _message("Heading above the errors")),
        ("submitting", Text("Button text while sending", max_length=60)),
        ("loadingTitle", _message("Title while the form loads")),
        ("loadingText", _message("Text while the form loads")),
        ("closedTitle", _message("Title while forms are closed")),
        ("closedText", _message("Text while forms are closed", 600)),
        ("unavailableTitle", _message("Title when the form is unavailable")),
        ("unavailableText", _message("Text when the form is unavailable", 600)),
        ("errorInvalid", _message("Some fields need correcting")),
        ("errorRejected", _message("Submission not accepted")),
        ("errorRateLimited", _message("Too many submissions")),
        ("errorForbidden", _message("Security check failed")),
        ("errorTooLarge", _message("Message too long to send")),
        ("errorDisabled", _message("Sent while forms are closed")),
        ("errorGeneral", _message("Something went wrong")),
        ("errorNetwork", _message("Server could not be reached")),
        ("invalidName", _message("Name is not valid")),
        ("invalidMobile", _message("Mobile number is not valid")),
        ("invalidEmail", _message("Email address is not valid")),
        ("invalidChoice", _message("Nothing selected")),
        (
            "invalidMessageRange",
            _message(
                "Message too short or too long",
                tokens=("min", "max"),
                needs_tokens=True,
                help="Must contain {min} and {max}; the form fills in the lengths.",
            ),
        ),
        (
            "invalidMessageMax",
            _message(
                "Message too long",
                tokens=("max",),
                needs_tokens=True,
                help="Must contain {max}; the form fills in the length.",
            ),
        ),
        ("privacyLabel", _message("Privacy tick-box text", 600)),
        ("privacyLinkLabel", Text("Privacy link text", max_length=120)),
        ("privacyRequired", _message("Privacy box not ticked")),
        ("spamFieldLabel", _message("Label of the hidden anti-spam field")),
    ),
)

#: Wording fields of the "Form" section, after the headings.
FORM_TEXT: tuple[tuple[str, Field], ...] = (
    ("formIntro", _message("Text above the form", 600)),
    ("minorNote", _message("Note for students under 18", 600)),
    (
        "groups",
        Items(
            "Form parts",
            fields=(
                ("group", Text("Part", True, max_length=40, fixed=True)),
                ("legend", Text("Title", True, max_length=120)),
                ("description", _message("Description")),
            ),
            max_items=4,
            item_label="Part",
        ),
    ),
    (
        "fieldText",
        Items(
            "Field wording",
            fields=(
                ("field", Text("Field", True, max_length=40, fixed=True)),
                ("label", Text("Label", True, max_length=120)),
                ("help", Text("Help text", max_length=300)),
                ("placeholder", Text("Example or prompt", max_length=120)),
            ),
            max_items=16,
            item_label="Field",
        ),
    ),
    # Left out of the document when empty: the form exactly as in code.
    ("fields", FIELD_LIST),
    (
        "options",
        Items(
            "Drop-down choices",
            fields=(
                ("field", Text("Field", True, max_length=40, fixed=True)),
                ("value", Text("Saved value", True, max_length=40, fixed=True)),
                ("label", Text("Text shown", True, max_length=120)),
            ),
            max_items=40,
            item_label="Choice",
        ),
    ),
    *(
        (
            name,
            Items(
                title,
                help=f"{FORM_TITLES[form]} form only. Add, rename, reorder or hide choices; "
                "a published choice can be hidden but not removed.",
                fields=(
                    (
                        "value",
                        Text(
                            "Saved value",
                            True,
                            max_length=40,
                            help=CHOICE_VALUE_HELP,
                            locked_once_set=True,
                        ),
                    ),
                    ("label", Text("Text shown", True, max_length=120)),
                ),
                max_items=20,
                item_label="Choice",
            ),
        )
        for name, (form, _field, title) in MANAGED_LISTS.items()
    ),
    (
        "classNotice",
        _message("Notice after a class is chosen", tokens=("class", "programme", "range")),
    ),
    ("noGuarantee", _message("Note beside the button", 600)),
    ("submitLabel", Text("Submit button text", max_length=60)),
    ("successTitle", Text("Success title", max_length=160)),
    (
        "successText",
        _message(
            "Success text",
            600,
            tokens=("reference",),
            needs_tokens=True,
            help="Must contain {reference}, so people always see their reference number.",
        ),
    ),
    ("successAgain", Text("Button to send another", max_length=60)),
    ("messages", MESSAGES),
)

FORM = Choice("Form", True, choices=tuple(FORM_FIELDS), fixed=True)


#: Messages the public form may show empty; every other one is needed
#: (keep in step with frontend/src/lib/cms/formWording.ts).
OPTIONAL_MESSAGES = {"loadingText", "closedText", "unavailableText", "privacyLinkLabel"}
NEEDED_TEXT = {
    "submitLabel": "the submit button",
    "successTitle": "the success title",
    "successText": "the success text",
    "successAgain": "the button to send another",
}


def _check_complete(content: dict, form: str, at: str, errors) -> None:
    """Phase 2D C2 (owner decision): the form's own parts, the wording of
    every field and every fixed choice (Class 6-12, "I am") are always there
    and always shown, so no required part, field or class can be left out;
    and every text the public form needs, the privacy confirmation included,
    is filled in."""
    present = {item["group"]: item for item in content["groups"] if item["group"]}
    for group in FORM_GROUPS[form]:
        item = present.get(group)
        if item is None:
            errors.add(f"{at}.groups", f"The part {group} of this form is missing.")
        elif not item["visible"]:
            n = content["groups"].index(item)
            errors.add(f"{at}.groups[{n}].visible", "A part of the form cannot be hidden.")
    labelled = {item["field"]: item for item in content["fieldText"] if item["field"]}
    for field in FORM_FIELDS[form]:
        item = labelled.get(field)
        if item is None:
            errors.add(f"{at}.fieldText", f"The wording of the field {field} is missing.")
        elif not item["visible"]:
            n = content["fieldText"].index(item)
            errors.add(f"{at}.fieldText[{n}].visible", "A field of the form cannot be hidden.")
    choices = {(item["field"], item["value"]): item for item in content["options"]}
    for field, values in form_options(form).items():
        for value in values:
            item = choices.get((field, value))
            if item is None:
                errors.add(
                    f"{at}.options", f"The wording of the choice {field}={value} is missing."
                )
            elif not item["visible"]:
                n = content["options"].index(item)
                errors.add(
                    f"{at}.options[{n}].visible",
                    "Every class from 6 to 12 and every fixed choice stays shown.",
                )
    messages = content.get("messages") or {}
    for name, _spec in MESSAGES.fields:
        if name not in OPTIONAL_MESSAGES and not messages.get(name):
            errors.add(f"{at}.messages.{name}", "The form needs this text.")
    link = content.get("privacyLink") or {}
    if not link.get("href"):
        errors.add(f"{at}.privacyLink.href", "The privacy confirmation needs its link.")
    if not (messages.get("privacyLinkLabel") or link.get("label")):
        errors.add(f"{at}.privacyLink.label", "The privacy confirmation needs its link text.")
    for name, what in NEEDED_TEXT.items():
        if not content.get(name):
            errors.add(f"{at}.{name}", f"The form needs {what}.")


def check_form(content: dict, at: str, errors) -> None:
    """Only wording for things that exist in code, each at most once, and all
    of it (``_check_complete``); managed lists only on their own form, with
    valid, unique values and at least one visible choice each."""
    form = content["form"]
    if form not in FORM_FIELDS:
        return  # already reported as a missing choice
    options = form_options(form)
    _check_complete(content, form, at, errors)
    checks = (
        ("groups", "group", FORM_GROUPS[form], "This form has no such part."),
        ("fieldText", "field", FORM_FIELDS[form], "This form has no such field."),
    )
    for name, key, allowed, message in checks:
        seen = set()
        for n, item in enumerate(content[name]):
            value = item[key]
            if not value:
                continue
            if value not in allowed:
                errors.add(f"{at}.{name}[{n}].{key}", message)
            elif value in seen:
                errors.add(f"{at}.{name}[{n}].{key}", "This is listed twice.")
            seen.add(value)
    seen = set()
    for n, item in enumerate(content["options"]):
        pair = (item["field"], item["value"])
        if not all(pair):
            continue
        if item["field"] not in options:
            errors.add(f"{at}.options[{n}].field", "This field has no choices.")
        elif item["value"] not in options[item["field"]]:
            errors.add(f"{at}.options[{n}].value", "The form does not accept this choice.")
        elif pair in seen:
            errors.add(f"{at}.options[{n}].value", "This is listed twice.")
        seen.add(pair)

    for name, (owner, field, title) in MANAGED_LISTS.items():
        items = content.get(name, [])
        if owner != form:
            if items:
                errors.add(f"{at}.{name}", f"Only the {FORM_TITLES[owner]} form uses this list.")
            continue
        seen = set()
        shown = set()
        for n, item in enumerate(items):
            value = item["value"]
            if not value:
                continue
            if not CHOICE_VALUE.match(value):
                errors.add(f"{at}.{name}[{n}].value", CHOICE_VALUE_HELP)
            elif value in seen:
                errors.add(f"{at}.{name}[{n}].value", "This value is used twice.")
            seen.add(value)
            if item["visible"]:
                shown.add(value)
        if not shown:
            errors.add(f"{at}.{name}", f"Show at least one choice in {title}.")
        for required_form, required_field, value in REQUIRED_CHOICES:
            if (required_form, required_field) == (owner, field) and value not in shown:
                errors.add(
                    f"{at}.{name}",
                    f"The {value} choice must stay shown: people use it for "
                    "data-protection requests.",
                )
    check_fields(content, form, at, errors)


def form_sections(document: dict):
    """(index, content) of every form section of a page document."""
    for index, section in enumerate(document.get("sections", [])):
        if section.get("type") == "form_section":
            yield index, section.get("content", {})


def published_choice_problems(draft: dict, published: dict | None) -> list[dict]:
    """A choice value that has been published must stay in the draft (it may
    be hidden): submissions already carry it, so it can never be reused or
    lost. Empty when nothing was published yet."""
    if not published:
        return []

    def values(document):
        return {
            (index, name, item.get("value"))
            for index, content in form_sections(document)
            for name in MANAGED_LISTS
            for item in content.get(name, [])
        }

    live = {(name, value) for _i, name, value in values(published)}
    kept = {(name, value) for _i, name, value in values(draft)}
    first = next((i for i, _c in form_sections(draft)), None)
    return [
        {
            "path": f"sections[{first}].content.{name}" if first is not None else "sections",
            "message": f"The published choice {value} cannot be removed or changed: "
            "hide it instead.",
        }
        for name, value in sorted(live - kept)
    ]
