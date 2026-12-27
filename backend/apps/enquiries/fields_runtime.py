"""The published field list of each form, at submission time (Form Field
Manager FM-2; owner decisions 2026-12-27).

Only the PUBLISHED version of a form page counts, found the same way as the
managed choice lists (apps.enquiries.choices.managed): the first published
form page holding the form. Drafts never affect a live form. Without a
published field list the form behaves exactly as built in code.

Additional answers are checked here with the existing rules of each type and
stored with a snapshot of their label, type and required flag, so a later
rename, reorder or switch-off never changes what a saved answer means. Empty
optional answers are not stored. Error messages never repeat the value.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework import serializers

#: The most an email address may hold (as the core email fields).
EMAIL_MAX = 254


@dataclass(frozen=True)
class Published:
    """What the published form page says about the form's fields."""

    field_set: str = ""
    #: Switched-on additional fields, in order.
    extras: tuple[dict, ...] = ()
    #: Optional core fields that are switched off.
    off_core: frozenset[str] = field(default_factory=frozenset)
    #: Every shown field (core and additional), in the published order.
    order: tuple[str, ...] = ()


NONE = Published()


def _from_items(items: list, field_set: str) -> Published:
    from apps.cms.form_fields import CORE

    if not items:
        return NONE
    return Published(
        field_set=field_set,
        extras=tuple(i for i in items if i.get("type") != CORE and _shown(i)),
        off_core=frozenset(i["field"] for i in items if i.get("type") == CORE and not _shown(i)),
        order=tuple(i["field"] for i in items if _shown(i)),
    )


def published_all() -> dict[str, Published]:
    """The published field list of every form that has one (one query)."""
    from apps.cms.form_wording import form_sections
    from apps.cms.models import Page

    found: dict[str, Published] = {}
    seen: set[str] = set()
    pages = (
        Page.objects.filter(kind=Page.Kind.FORM, published_revision__isnull=False)
        .select_related("published_revision")
        .order_by("id")
    )
    for page in pages:
        revision = page.published_revision
        for _index, content in form_sections(revision.content):
            form = content.get("form")
            if not isinstance(form, str) or form in seen:
                continue  # only the first published page of a form counts
            seen.add(form)
            result = _from_items(content.get("fields") or [], f"p{page.pk}-r{revision.number}")
            if result is not NONE:
                found[form] = result
    return found


def published(form: str) -> Published:
    """The published field list of ``form`` (``NONE`` while there is none)."""
    return published_all().get(form, NONE)


#: What visitors' browsers receive about an additional field: never drafts, never
#: switched-off fields or hidden choices.
PUBLIC_KEYS = ("field", "type", "group", "label", "help", "placeholder", "required",
               "minLength", "maxLength", "min", "max")  # fmt: skip


def public_fields() -> dict[str, dict]:
    """For GET /api/forms/options/ (only while the forms are on): the published
    order and additional fields of each form that has a field list."""
    result = {}
    for form, found in published_all().items():
        extras = []
        for item in found.extras:
            entry = {key: item.get(key) for key in PUBLIC_KEYS}
            if item.get("type") == "select":
                entry["choices"] = [
                    {"value": c.get("value", ""), "label": c.get("label", "")}
                    for c in item.get("choices") or []
                    if _shown(c)
                ]
            extras.append(entry)
        result[form] = {"fieldSet": found.field_set, "order": list(found.order), "extras": extras}
    return result


def _shown(item: dict) -> bool:
    return item.get("visible", True) is not False


def _text(value, item: dict, *, multiline: bool) -> str:
    from apps.cms.form_fields import LENGTH_LIMIT

    from .serializers import _LINK_PATTERN, MAX_LINKS_IN_MESSAGE, clean_text

    if not isinstance(value, str):
        raise serializers.ValidationError("Enter text.")
    text = clean_text(value, multiline=multiline)
    longest = item.get("maxLength") or LENGTH_LIMIT[item["type"]]
    shortest = item.get("minLength") or 0
    if text and len(text) < shortest:
        raise serializers.ValidationError(f"Write at least {shortest} characters.")
    if len(text) > longest:
        raise serializers.ValidationError(f"Use no more than {longest} characters.")
    if len(_LINK_PATTERN.findall(text)) > MAX_LINKS_IN_MESSAGE:
        raise serializers.ValidationError("Please include no more than two links.")
    return text


def _email(value) -> str:
    if not isinstance(value, str):
        raise serializers.ValidationError("Enter a valid email address.")
    text = value.strip().lower()
    if not text:
        return ""
    if len(text) > EMAIL_MAX:
        raise serializers.ValidationError("Enter a valid email address.")
    try:
        validate_email(text)
    except DjangoValidationError:
        raise serializers.ValidationError("Enter a valid email address.") from None
    return text


def _phone(value) -> str:
    from .serializers import normalise_mobile

    if not isinstance(value, str):
        raise serializers.ValidationError("Enter a valid 10-digit Indian mobile number.")
    return normalise_mobile(value, required=False)


def _number(value, item: dict):
    from apps.cms.form_fields import NUMBER_MAX, NUMBER_MIN

    if isinstance(value, str):
        value = value.strip()
        if value == "":
            return None
        if not value.isascii() or not value.isdigit() or len(value) > 6:
            raise serializers.ValidationError("Enter a whole number.")
        value = int(value)
    elif isinstance(value, bool) or not isinstance(value, int):
        raise serializers.ValidationError("Enter a whole number.")
    low = item.get("min") if item.get("min") is not None else NUMBER_MIN
    high = item.get("max") if item.get("max") is not None else NUMBER_MAX
    if not low <= value <= high:
        raise serializers.ValidationError(f"Enter a number from {low:,} to {high:,}.")
    return value


def _choice(value, item: dict) -> tuple[str, str]:
    if not isinstance(value, str):
        raise serializers.ValidationError("Select a valid option.")
    if value == "":
        return "", ""
    for choice in item.get("choices") or []:
        if choice.get("visible", True) and choice.get("value") == value:
            return value, choice.get("label", "")
    raise serializers.ValidationError("Select a valid option.")


def _value(raw, item: dict):
    """The cleaned answer of a non-drop-down field (None or "" when empty)."""
    kind = item["type"]
    if kind in ("text", "textarea"):
        return _text(raw, item, multiline=kind == "textarea")
    if kind == "email":
        return _email(raw)
    if kind == "phone":
        return _phone(raw)
    return _number(raw, item)


def check_answers(data: dict, found: Published) -> tuple[dict, dict]:
    """(answers to store, errors) for the switched-on additional fields.

    Keys that are not switched-on published fields are ignored, as the forms
    ignore any unknown field."""
    answers: dict[str, dict] = {}
    errors: dict[str, list[str]] = {}
    for item in found.extras:
        key, kind = item["field"], item["type"]
        raw = data.get(key)
        try:
            if raw is None:
                value, choice_label = None, ""
            elif kind == "select":
                value, choice_label = _choice(raw, item)
            else:
                value, choice_label = _value(raw, item), ""
        except serializers.ValidationError as error:
            errors[key] = [str(error.detail[0]) if error.detail else "Not a valid value."]
            continue
        if value in (None, ""):
            if item.get("required"):
                errors[key] = ["This field is required."]
            continue  # an empty optional answer is not stored
        answer = {
            "label": item.get("label", ""),
            "type": kind,
            "required": bool(item.get("required")),
            "value": value,
        }
        if kind == "select":
            answer["choiceLabel"] = choice_label
        answers[key] = answer
    return answers, errors
