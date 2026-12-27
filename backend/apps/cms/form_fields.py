"""Field lists of the six public forms (Form Field Manager FM-1; owner
decisions 2026-12-27, reversing decision 21 / D6 with every safeguard kept).

Each form section may hold a ``fields`` list. Without one (the key is left
out of the document) the form is exactly as built in code. With one:

* every core field (the form's own fields in code, ``FORM_FIELDS``) is
  listed once, in its own form part. Its wording stays under "Field
  wording"; its type and server rules stay in code. Only its order within
  the part may change, and an optional one may be switched off;
* additional fields (key ``x_...``) have one of six fixed types with safe
  limits, at most ``MAX_EXTRA`` per form (switched-off ones included, as a
  published field is never removed), and switched-on text fields share a
  total of ``MAX_TEXT_TOTAL`` characters (owner decision S-A). No custom patterns;
* fields asking for information the academy does not collect are refused,
  and the Student Enquiry form never asks for the student's phone, email or
  address (child privacy);
* once published, an additional field can be switched off but not removed,
  and its key, type and choice values never change (``published_field_problems``).

Only a Super Admin may change a field list (owner decision P-A,
``apps.cms.services``); publishing a newly collected or newly required field
needs the publisher's privacy-notice confirmation (``newly_collected``).
The forms server and the public forms use only the PUBLISHED list
(apps.enquiries.fields_runtime, FM-2/FM-3); the Admin field manager edits the
draft list (apps.cms.form_field_manager, FM-4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .fields import Bool, Choice, Field, Items, Text

# apps.cms.form_wording imports this module; its names are read when used.

#: form -> core field -> its form part (as in frontend/src/components/forms/definitions.ts).
CORE_PARTS: dict[str, dict[str, str]] = {
    "contact": {
        "name": "details",
        "role": "details",
        "email": "details",
        "mobile": "details",
        "category": "message",
        "message": "message",
    },
    "student-enquiry": {
        "student_name": "student",
        "student_class": "student",
        "programme": "student",
        "board": "student",
        "subject": "student",
        "message": "student",
        "guardian_name": "guardian",
        "guardian_mobile": "guardian",
        "guardian_email": "guardian",
    },
    "enquiry": {
        "parent_name": "parent",
        "mobile": "parent",
        "email": "parent",
        "student_name": "student",
        "student_class": "student",
        "programme": "student",
        "board": "student",
        "subject": "student",
        "message": "student",
    },
    "course-enquiry": {
        "name": "details",
        "role": "details",
        "mobile": "details",
        "email": "details",
        "course": "course",
        "student_class": "course",
        "programme": "course",
        "message": "course",
    },
    "class-enquiry": {
        "name": "details",
        "role": "details",
        "mobile": "details",
        "email": "details",
        "student_class": "class",
        "programme": "class",
        "board": "class",
        "message": "class",
    },
    "callback-request": {
        "name": "details",
        "mobile": "details",
        "preferred_time": "call",
        "student_class": "call",
        "programme": "call",
        "topic": "call",
    },
}
#: The class decides the programme and the board/subject choices: always shown.
ALWAYS_SHOWN = {"student_class", "programme"}

CORE = "core"
TYPES = ("text", "email", "phone", "number", "select", "textarea")
TYPE_LABELS = {
    "text": "Short text",
    "email": "Email address",
    "phone": "Mobile number",
    "number": "Whole number",
    "select": "Drop-down",
    "textarea": "Long text",
}
MAX_EXTRA = 8
#: Owner decision S-A (2026-12-27): switched-on additional short and long text fields may
#: together allow at most this many characters, so a full form stays within the 8 KB
#: request limit (apps.enquiries.protection.MAX_BODY_BYTES, unchanged).
MAX_TEXT_TOTAL = 1500
MAX_CHOICES = 20
#: type -> the longest answer allowed (and the default when none is set).
LENGTH_LIMIT = {"text": 200, "textarea": 2000}
NUMBER_MIN, NUMBER_MAX = 0, 999_999
EXTRA_KEY = re.compile(r"^x_[a-z0-9_]{1,30}$")
EXTRA_KEY_HELP = (
    "Starts with x_, then lowercase letters, numbers and _ (up to 30). It is saved "
    "with each answer and cannot change after publishing."
)

#: Information the academy does not collect through its forms.
BLOCKED = re.compile(
    r"date of birth|birth ?date|birthday|\bdob\b|\ba+dh?aa?r\b|\bpan\b|passport|"
    r"pass ?word|pass ?code|\botp\b|one[- ]time|\bupi\b|card number|credit card|"
    r"debit card|\bcvv\b|\bbank\b|account number|\bifsc\b|health|medical|disabilit|"
    r"religio|\bcaste\b"
)
BLOCKED_HELP = (
    "Forms do not ask for this kind of information (for example date of birth, ID "
    "numbers, passwords, payment or bank details, health, religion or caste)."
)
#: Student Enquiry (child privacy): no contact details or address of the student.
STUDENT_CONTACT = re.compile(
    r"address|pin ?code|post ?code|postal|street|locality|location|\bcity\b|\btown\b|"
    r"village|district|\bhouse\b|phone|mobile|e-?mail|whats ?app|contact number|telephone"
)
STUDENT_CONTACT_HELP = (
    "The Student Enquiry form never asks for a student's phone, email or address."
)
NOT_FOR_TYPE = "This setting is not used by this type of field."
CHOICE_HELP = (
    "Lowercase letters, numbers and _ only, starting with a letter. It is saved with "
    "each answer and cannot change after publishing: hide the choice instead."
)


@dataclass(frozen=True)
class Whole(Field):
    """A whole number from 0 to 999,999, or empty."""

    kind = "number"

    def clean(self, value, path, errors, refs):
        if value in (None, ""):
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            errors.add(path, "Enter a whole number.")
            return None
        if not NUMBER_MIN <= value <= NUMBER_MAX:
            errors.add(path, f"Use a number from {NUMBER_MIN} to {NUMBER_MAX:,}.")
            return None
        return value


ENTRY = Items(
    "Form fields",
    fields=(
        ("field", Text("Field", True, max_length=40, help=EXTRA_KEY_HELP, locked_once_set=True)),
        ("type", Choice("Type", True, choices=(CORE, *TYPES))),
        ("group", Text("Form part", True, max_length=40)),
        ("label", Text("Label", max_length=120)),
        ("help", Text("Help text", max_length=300)),
        ("placeholder", Text("Example or prompt", max_length=120)),
        ("required", Bool("Required")),
        ("minLength", Whole("Shortest answer")),
        ("maxLength", Whole("Longest answer")),
        ("min", Whole("Smallest number")),
        ("max", Whole("Largest number")),
        (
            "choices",
            Items(
                "Choices",
                fields=(
                    (
                        "value",
                        Text(
                            "Saved value",
                            True,
                            max_length=40,
                            help=CHOICE_HELP,
                            locked_once_set=True,
                        ),
                    ),
                    ("label", Text("Text shown", True, max_length=120)),
                ),
                max_items=MAX_CHOICES,
                item_label="Choice",
            ),
        ),
    ),
    max_items=40,  # a hard cap; check_fields gives the clearer limits
    item_label="Field",
)


@dataclass(frozen=True)
class FormFieldList(Field):
    """The ``fields`` list of a form section. Left out of the page editor's
    descriptions (apps.cms.library): only a Super Admin changes it."""

    kind = "formFields"

    def describe(self):
        return {**super().describe(), "itemLabel": "Field", "maxItems": ENTRY.max_items}

    def default(self):
        return []

    def clean(self, value, path, errors, refs):
        return ENTRY.clean(value, path, errors, refs)


FIELD_LIST = FormFieldList(
    "Form fields",
    help="Order, additional fields and which optional fields are shown. "
    "Only a Super Admin changes this, on the Forms screen.",
)


def optional_core(form: str) -> set[str]:
    """Core fields of ``form`` that the server does not require (so they may
    be switched off), read from the form serializers so the two cannot drift."""
    from apps.enquiries.serializers import FORM_SERIALIZERS

    from .form_wording import FORM_FIELDS

    declared = FORM_SERIALIZERS[form]().fields
    return {
        name
        for name in FORM_FIELDS[form]
        if name in declared and not declared[name].required and name not in ALWAYS_SHOWN
    }


def _check_core(item: dict, form: str, at: str, errors, optional: set[str]) -> None:
    if item["type"] != CORE:
        errors.add(f"{at}.type", "This field is set by the academy's rules; its type stays.")
    if item["group"] and item["group"] != CORE_PARTS[form][item["field"]]:
        errors.add(f"{at}.group", "This field stays in its own part of the form.")
    for name in ("label", "help", "placeholder"):
        if item[name]:
            errors.add(f"{at}.{name}", "Edit the wording of this field under Field wording.")
    if item["required"]:
        errors.add(f"{at}.required", "This field is set by the academy's rules.")
    for name in ("minLength", "maxLength", "min", "max"):
        if item[name] is not None:
            errors.add(f"{at}.{name}", "This field is set by the academy's rules.")
    if item["choices"]:
        errors.add(f"{at}.choices", "This field is set by the academy's rules.")
    if not item["visible"] and item["field"] not in optional:
        errors.add(f"{at}.visible", "The form needs this field, so it cannot be switched off.")


def longest_answer(item: dict) -> int:
    """The longest answer a text field allows: its own limit, or its type's."""
    limit = LENGTH_LIMIT[item["type"]]
    longest = item.get("maxLength")
    return longest if isinstance(longest, int) and 1 <= longest <= limit else limit


def _check_limits(item: dict, at: str, errors) -> None:
    kind = item["type"]
    if kind in LENGTH_LIMIT:
        limit = LENGTH_LIMIT[kind]
        longest = item["maxLength"]
        if longest is not None and not 1 <= longest <= limit:
            errors.add(f"{at}.maxLength", f"Use a length from 1 to {limit:,}.")
            longest = None
        shortest = item["minLength"]
        if shortest is not None and shortest > (longest or limit):
            errors.add(f"{at}.minLength", "The shortest answer cannot be longer than the longest.")
    else:
        for name in ("minLength", "maxLength"):
            if item[name] is not None:
                errors.add(f"{at}.{name}", NOT_FOR_TYPE)
    if kind == "number":
        if item["min"] is not None and item["max"] is not None and item["min"] > item["max"]:
            errors.add(f"{at}.min", "The smallest number cannot be larger than the largest.")
    else:
        for name in ("min", "max"):
            if item[name] is not None:
                errors.add(f"{at}.{name}", NOT_FOR_TYPE)
    if kind == "select":
        _check_choices(item, at, errors)
    elif item["choices"]:
        errors.add(f"{at}.choices", NOT_FOR_TYPE)


def _check_choices(item: dict, at: str, errors) -> None:
    from .form_wording import CHOICE_VALUE

    seen: set[str] = set()
    shown = False
    for n, choice in enumerate(item["choices"]):
        value = choice["value"]
        if not value:
            continue  # already reported as required
        if not CHOICE_VALUE.match(value):
            errors.add(f"{at}.choices[{n}].value", CHOICE_HELP)
        elif value in seen:
            errors.add(f"{at}.choices[{n}].value", "This value is used twice.")
        seen.add(value)
        shown = shown or choice["visible"]
    if not shown:
        errors.add(f"{at}.choices", "Show at least one choice.")


def _words(item: dict) -> str:
    parts = [item["field"].replace("_", " "), item["label"], item["help"], item["placeholder"]]
    parts += [choice["label"] for choice in item["choices"]]
    return " ".join(parts).lower()


def _check_extra(item: dict, form: str, at: str, errors) -> None:
    from .form_wording import FORM_GROUPS

    key = item["field"]
    if item["type"] == CORE or not EXTRA_KEY.match(key):
        errors.add(f"{at}.field", f"This form has no such field. {EXTRA_KEY_HELP}")
        return
    if item["group"] and item["group"] not in FORM_GROUPS[form]:
        errors.add(f"{at}.group", "This form has no such part.")
    if not item["label"]:
        errors.add(f"{at}.label", "This is required.")
    _check_limits(item, at, errors)
    words = _words(item)
    if BLOCKED.search(words):
        errors.add(f"{at}.label", BLOCKED_HELP)
    if form == "student-enquiry" and (
        item["type"] in ("email", "phone") or STUDENT_CONTACT.search(words)
    ):
        errors.add(f"{at}.type", STUDENT_CONTACT_HELP)


def check_fields(content: dict, form: str, at: str, errors) -> None:
    """Every core field once, in its part; additional fields within the limits."""
    items = content.get("fields") or []
    if not items or form not in CORE_PARTS:
        return
    core = CORE_PARTS[form]
    optional = optional_core(form)
    seen: set[str] = set()
    extra = 0
    text_total = 0
    for n, item in enumerate(items):
        where = f"{at}.fields[{n}]"
        key = item["field"]
        if not key or not item["type"]:
            continue  # already reported as required
        if key in seen:
            errors.add(f"{where}.field", "This field is listed twice.")
            continue
        seen.add(key)
        if key in core:
            _check_core(item, form, where, errors, optional)
        else:
            extra += 1
            _check_extra(item, form, where, errors)
            if item["visible"] and item["type"] in LENGTH_LIMIT:
                text_total += longest_answer(item)
    for name in core:
        if name not in seen:
            errors.add(f"{at}.fields", f"The field {name} is missing from the list.")
    if text_total > MAX_TEXT_TOTAL:
        errors.add(
            f"{at}.fields",
            f"Switched-on text fields may allow at most {MAX_TEXT_TOTAL:,} characters in total "
            f"(now {text_total:,}). Lower their longest answers.",
        )
    if extra > MAX_EXTRA:
        errors.add(
            f"{at}.fields",
            f"Use at most {MAX_EXTRA} additional fields (switched-off ones count too).",
        )


# --- comparing versions -----------------------------------------------------------------------


def form_sections(document: dict):
    from .form_wording import form_sections as sections

    return sections(document)


def field_lists(document: dict | None) -> list[list]:
    """The field list of every form section; an absent list counts as empty."""
    return [content.get("fields") or [] for _i, content in form_sections(document or {})]


def fields_changed(before: dict | None, after: dict | None) -> bool:
    return field_lists(before) != field_lists(after)


def _extras(document: dict | None) -> dict[str, dict]:
    return {
        item["field"]: item
        for items in field_lists(document)
        for item in items
        if item.get("type") != CORE and item.get("field")
    }


def _fields_path(document: dict) -> str:
    first = next((i for i, _c in form_sections(document)), None)
    return f"sections[{first}].content.fields" if first is not None else "sections"


def published_field_problems(draft: dict, published: dict | None) -> list[dict]:
    """A published additional field stays (it may be switched off), with the
    same type and every published choice value: answers already refer to them."""
    if not published:
        return []
    live, kept = _extras(published), _extras(draft)
    path = _fields_path(draft)
    problems = []
    for key, item in sorted(live.items()):
        now = kept.get(key)
        if now is None:
            message = f"The published field {key} cannot be removed: switch it off instead."
            problems.append({"path": path, "message": message})
            continue
        if now.get("type") != item.get("type"):
            message = f"The type of the published field {key} cannot change."
            problems.append({"path": path, "message": message})
        values = {choice.get("value") for choice in now.get("choices") or []}
        for choice in item.get("choices") or []:
            if choice.get("value") not in values:
                message = (
                    f"The published choice {choice.get('value')} of {key} cannot be removed "
                    "or changed: hide it instead."
                )
                problems.append({"path": path, "message": message})
    return problems


def newly_collected(published: dict | None, draft: dict) -> list[dict]:
    """Additional fields that publishing ``draft`` would start collecting, or
    start requiring: the privacy notice must cover them."""
    live = {key: item for key, item in _extras(published).items() if item.get("visible", True)}
    path = _fields_path(draft)
    found = []
    for key, item in _extras(draft).items():
        if not item.get("visible", True):
            continue
        before = live.get(key)
        label = item.get("label") or key
        if before is None:
            found.append({"path": path, "message": f"New information collected: {label}"})
        elif item.get("required") and not before.get("required"):
            found.append({"path": path, "message": f"Now required: {label}"})
    return found
