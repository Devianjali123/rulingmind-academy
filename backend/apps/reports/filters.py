"""Report filters, read strictly from the query string.

A value that is not valid is ignored, never guessed. Every report returns the
filters it actually applied, so the screen can show exactly what was used.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.utils import timezone

from apps.academics.models import FIRST_CLASS, LAST_CLASS

#: Ready-made date ranges. The audit log keeps events for one year.
PERIODS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
DEFAULT_PERIOD = "30d"
MAX_DAYS = 365
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass
class Filters:
    applied: dict = field(default_factory=dict)
    first_day: dt.date | None = None
    last_day: dt.date | None = None
    class_number: int | None = None
    programme: int | None = None
    board: int | None = None
    subject: int | None = None
    status: str | None = None
    kind: str | None = None
    actor: int | None = None
    role: str | None = None

    @property
    def start(self) -> dt.datetime | None:
        """Midnight at the start of the first day, in the site's time zone."""
        return _midnight(self.first_day) if self.first_day else None

    @property
    def end(self) -> dt.datetime | None:
        """Midnight after the last day (not included)."""
        return _midnight(self.last_day + dt.timedelta(days=1)) if self.last_day else None


def _midnight(day: dt.date) -> dt.datetime:
    return timezone.make_aware(dt.datetime.combine(day, dt.time.min))


def _id(value) -> int | None:
    if not isinstance(value, str) or not value.isdigit() or len(value) > 12:
        return None
    number = int(value)
    return number if number > 0 else None


def _date(value) -> dt.date | None:
    if not isinstance(value, str) or not DATE.match(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def _dates(params, found: Filters) -> None:
    today = timezone.localdate()
    first, last = _date(params.get("from")), _date(params.get("to"))
    if first and last and first <= last <= today:
        first = max(first, last - dt.timedelta(days=MAX_DAYS - 1))
        found.applied["from"], found.applied["to"] = first.isoformat(), last.isoformat()
    else:
        period = params.get("period")
        period = period if period in PERIODS else DEFAULT_PERIOD
        last, first = today, today - dt.timedelta(days=PERIODS[period] - 1)
        found.applied["period"] = period
    found.first_day, found.last_day = first, last


def read(
    params,
    *,
    dates: bool = False,
    academic: bool = False,
    statuses: Iterable[str] = (),
    kinds: Iterable[str] = (),
    people: bool = False,
    roles_by_key: Iterable[str] = (),
) -> Filters:
    """Only the filters that a report supports are read.

    ``people``: the person and role filters, for those who may see everyone's
    activity. Ids are checked for their form here; a report ignores an id
    that names nothing (it then matches nothing, and says so)."""
    found = Filters()
    if dates:
        _dates(params, found)
    if academic:
        number = _id(params.get("class"))
        if number is not None and FIRST_CLASS <= number <= LAST_CLASS:
            found.class_number = found.applied["class"] = number
        for name in ("programme", "board", "subject"):
            value = _id(params.get(name))
            if value is not None:
                setattr(found, name, value)
                found.applied[name] = value
    status = params.get("status")
    if status in set(statuses):
        found.status = found.applied["status"] = status
    kind = params.get("kind")
    if kind in set(kinds):
        found.kind = found.applied["kind"] = kind
    if people:
        actor = _id(params.get("actor"))
        if actor is not None:
            found.actor = found.applied["actor"] = actor
        role = params.get("role")
        if role in set(roles_by_key):
            found.role = found.applied["role"] = role
    return found


def bucket_size(first: dt.date, last: dt.date) -> str:
    days = (last - first).days + 1
    return "day" if days <= 31 else "week" if days <= 120 else "month"


def buckets(first: dt.date, last: dt.date) -> tuple[str, list[dt.date]]:
    """Starts of the periods a chart shows, so that every period is listed."""
    size = bucket_size(first, last)
    starts = []
    if size == "month":
        day = first.replace(day=1)
        while day <= last:
            starts.append(max(day, first))
            day = (day.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    else:
        step = dt.timedelta(days=1 if size == "day" else 7)
        day = first
        while day <= last:
            starts.append(day)
            day += step
    return size, starts


def series(moments: Iterable[dt.datetime], first: dt.date, last: dt.date) -> dict:
    """Counts per period. The counts are of real events; an empty period is 0."""
    size, starts = buckets(first, last)
    counts = [0] * len(starts)
    for moment in moments:
        day = timezone.localtime(moment).date()
        if day < first or day > last:
            continue
        # The last start that is on or before the day.
        low, high = 0, len(starts) - 1
        while low < high:
            middle = (low + high + 1) // 2
            if starts[middle] <= day:
                low = middle
            else:
                high = middle - 1
        counts[low] += 1
    return {
        "size": size,
        "points": [
            {"start": start.isoformat(), "count": count}
            for start, count in zip(starts, counts, strict=True)
        ],
    }
