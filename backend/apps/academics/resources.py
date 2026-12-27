"""The kinds of academic records: their fields, how a record is written as
JSON and how strictly typed JSON becomes a record again."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models
from rest_framework import status

from apps.adminconsole.api import ApiError

from . import models as m
from . import setup


@dataclass(frozen=True)
class Resource:
    model: type[models.Model]
    fields: tuple[str, ...]


COMMON = ("sort_order", "is_active")
RESOURCES = {
    "programmes": Resource(m.Programme, ("key", "name", "description", *COMMON)),
    "class-levels": Resource(m.ClassLevel, ("number", "name", "programme", *COMMON)),
    "boards": Resource(m.Board, ("key", "name", "short_name", "description", *COMMON)),
    "subjects": Resource(m.Subject, ("key", "name", "description", *COMMON)),
    "offerings": Resource(m.Offering, ("class_level", "board", "subject", "status", *COMMON)),
    "academic-years": Resource(
        m.AcademicYear, ("name", "starts_on", "ends_on", "is_current", *COMMON)
    ),
    "delivery-modes": Resource(m.DeliveryMode, ("key", "name", "description", *COMMON)),
    "courses": Resource(m.Course, ("key", "name", "description", "offerings", *COMMON)),
    "batches": Resource(
        m.Batch,
        (
            "name",
            "course",
            "academic_year",
            "delivery_mode",
            "starts_on",
            "ends_on",
            "capacity",
            "timetable",
            "status",
            "is_published",
            *COMMON,
        ),
    ),
    "fees": Resource(
        m.FeeItem,
        ("label", "course", "batch", "amount", "period", "notes", "is_approved", *COMMON),
    ),
}
READ_ONLY = {"id", "label", "currency", "createdAt", "updatedAt"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MAX_TIMES = 28
MAX_LINKS = 100
AMOUNT = re.compile(r"^\d{1,8}(?:\.\d{1,2})?$")


def camel(name: str, field: models.Field) -> str:
    head, *rest = name.split("_")
    key = head + "".join(part.title() for part in rest)
    if field.many_to_many:
        return f"{key.removesuffix('s')}Ids"
    return f"{key}Id" if field.is_relation else key


def links(obj, field: models.Field) -> list[int]:
    """Numbers of all records that ``obj`` points to with this field."""
    if not setup.ready():
        return []
    return sorted(item.pk for item in getattr(obj, field.name).all())


def _field(model, name) -> models.Field:
    return model._meta.get_field(name)


def row(resource: Resource, obj) -> dict:
    data = {"id": obj.pk}
    for name in resource.fields:
        field = _field(resource.model, name)
        if field.many_to_many:
            data[camel(name, field)] = links(obj, field)
            continue
        if field.attname in obj.get_deferred_fields():  # not in this database yet
            data[camel(name, field)] = field.get_default()
            continue
        value = getattr(obj, field.attname)
        if isinstance(value, date):
            value = value.isoformat()
        elif isinstance(value, Decimal):
            value = f"{value:.2f}"
        data[camel(name, field)] = value
    if hasattr(obj, "currency"):
        data["currency"] = obj.currency
    data["label"] = str(obj)
    data["createdAt"] = obj.created_at.isoformat()
    data["updatedAt"] = obj.updated_at.isoformat()
    return data


def timetable(value) -> list[dict]:
    """Days and times of a batch: [{"day", "startsAt", "endsAt"}], in order.

    An empty list means "not entered yet". Times may be left open (null)."""
    if not isinstance(value, list) or len(value) > MAX_TIMES:
        raise ValueError("Enter days and times.")
    found = []
    for entry in value:
        if not isinstance(entry, dict) or set(entry) != {"day", "startsAt", "endsAt"}:
            raise ValueError("Enter days and times.")
        day, start, end = entry["day"], entry["startsAt"], entry["endsAt"]
        if day not in DAYS:
            raise ValueError("Choose a day.")
        if any(t is not None and not (isinstance(t, str) and TIME.match(t)) for t in (start, end)):
            raise ValueError("Use a time like 17:30.")
        if end and not start:
            raise ValueError("Enter when it starts, too.")
        if end and end <= start:
            raise ValueError("The end must be after the start.")
        found.append({"day": day, "startsAt": start, "endsAt": end})
    found.sort(key=lambda entry: (DAYS.index(entry["day"]), entry["startsAt"] or ""))
    if any(one == two for one, two in zip(found, found[1:], strict=False)):
        raise ValueError("The same day and time is entered twice.")
    return found


def _linked(field: models.Field, value) -> list:
    if (
        not isinstance(value, list)
        or len(value) > MAX_LINKS
        or not all(type(pk) is int for pk in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError("Choose from the list.")
    # The lock keeps them from being removed until this is saved.
    found = field.related_model.objects.select_for_update().filter(pk__in=value).order_by("pk")
    found = list(found)
    if len(found) != len(value):
        raise ValueError("Choose records that exist.")
    return found


def _convert(field: models.Field, value):
    """Strictly typed JSON value -> model value. Raises ValueError(message)."""
    if field.many_to_many:
        return _linked(field, value)
    if isinstance(field, models.JSONField):
        return timetable(value)
    if value is None:
        if field.null:
            return None
        if isinstance(field, models.CharField) and field.blank:
            return ""
        raise ValueError("This is required.")
    if field.is_relation:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError("Choose a record.")
        target = field.related_model.objects.filter(pk=value).first()
        if target is None:
            raise ValueError("Choose a record that exists.")
        return target
    if isinstance(field, models.BooleanField):
        if not isinstance(value, bool):
            raise ValueError("Choose yes or no.")
        return value
    if isinstance(field, models.DateField):
        if not isinstance(value, str) or not DATE.match(value):
            raise ValueError("Use a date like 2027-06-01.")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValueError("Use a real date.") from None
    if isinstance(field, models.DecimalField):
        if not isinstance(value, str) or not AMOUNT.match(value):
            raise ValueError('Use an amount like "1500" or "1500.50".')
        try:
            return Decimal(value)
        except InvalidOperation:
            raise ValueError("Use a valid amount.") from None
    if isinstance(field, models.IntegerField):
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError("Enter a whole number.")
        return value
    if isinstance(field, models.CharField):
        if not isinstance(value, str):
            raise ValueError("Enter text.")
        value = value.strip()
        if "<" in value or any(ord(ch) < 32 for ch in value):
            raise ValueError("Use plain text only.")
        return value
    raise ValueError("This value is not supported.")


def apply(resource: Resource, obj, data: dict, *, creating: bool) -> list[str]:
    """Set the given fields on ``obj``; return changed camelCase names."""
    by_key = {camel(n, _field(resource.model, n)): n for n in resource.fields}
    errors: dict[str, list[str]] = {}
    unknown = sorted(set(data) - set(by_key) - READ_ONLY)
    for key in unknown:
        errors[str(key)[:60]] = ["This field cannot be set."]
    changed = []
    for key, name in by_key.items():
        if key not in data:
            continue
        field = _field(resource.model, name)
        try:
            value = _convert(field, data[key])
        except ValueError as exc:
            errors[key] = [str(exc)]
            continue
        if field.many_to_many:
            if creating or links(obj, field) != [item.pk for item in value]:
                obj.new_links = {**getattr(obj, "new_links", {}), name: value}
                changed.append(key)
            continue
        current = getattr(obj, name, None) if not field.is_relation else getattr(obj, field.attname)
        new = value.pk if field.is_relation and value is not None else value
        if creating or current != new:
            setattr(obj, name, value)
            changed.append(key)
    if not errors:
        try:
            obj.full_clean()
        except ValidationError as exc:
            for name, messages in exc.message_dict.items():
                if name == "__all__":
                    errors["nonField"] = messages
                else:
                    field = _field(resource.model, name)
                    errors[camel(name, field)] = messages
    if errors:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "invalid",
            "Please check the highlighted fields.",
            fields=errors,
        )
    return changed


def store(obj, **options) -> None:
    """Save the record and the links that ``apply`` prepared."""
    obj.save(**options)
    for name, items in obj.__dict__.pop("new_links", {}).items():
        getattr(obj, name).set(items)
