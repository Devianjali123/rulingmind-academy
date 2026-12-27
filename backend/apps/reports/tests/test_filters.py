"""The filter rules and chart periods on their own (no database)."""

from __future__ import annotations

import datetime as dt

from django.utils import timezone

from apps.reports import filters


def test_period_sizes():
    day = dt.date(2026, 1, 1)
    assert filters.bucket_size(day, day + dt.timedelta(days=30)) == "day"
    assert filters.bucket_size(day, day + dt.timedelta(days=89)) == "week"
    assert filters.bucket_size(day, day + dt.timedelta(days=364)) == "month"


def test_months_start_on_the_first_day_except_the_first():
    size, starts = filters.buckets(dt.date(2026, 1, 15), dt.date(2026, 12, 31))
    assert size == "month"
    assert starts[0] == dt.date(2026, 1, 15)
    assert starts[1:3] == [dt.date(2026, 2, 1), dt.date(2026, 3, 1)]
    assert len(starts) == 12


def test_every_event_lands_in_its_period():
    first, last = dt.date(2026, 3, 1), dt.date(2026, 5, 29)  # 90 days: weeks
    at = lambda d: timezone.make_aware(dt.datetime.combine(d, dt.time(12)))  # noqa: E731
    moments = [
        at(first),
        at(first + dt.timedelta(days=6)),
        at(first + dt.timedelta(days=7)),
        at(last),
    ]
    moments.append(at(last + dt.timedelta(days=1)))  # outside the range: not counted
    result = filters.series(moments, first, last)
    counts = [p["count"] for p in result["points"]]
    assert result["size"] == "week"
    assert counts[0] == 2 and counts[1] == 1 and counts[-1] == 1
    assert sum(counts) == 4


def test_only_supported_filters_are_read():
    found = filters.read({"class": "9", "status": "x", "kind": "class"}, statuses=("y",))
    assert found.applied == {}  # no academic filters for this report, "x" not allowed
    found = filters.read(
        {"class": "9", "board": "3", "kind": "class"}, academic=True, kinds=("class",)
    )
    assert found.applied == {"class": 9, "board": 3, "kind": "class"}
    found = filters.read({"actor": "4", "role": "viewer"}, people=False)
    assert found.applied == {}
