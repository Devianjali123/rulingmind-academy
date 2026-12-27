"""R5 with made-up pages and audit events in the guarded test database."""

from __future__ import annotations

import datetime as dt

import pytest
from django.utils import timezone

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.models import Page
from apps.cms.site_areas import AREAS
from apps.cms.tests.helpers import make_page

from .helpers import client_for, level, report

pytestmark = pytest.mark.django_db


def get(role="viewer", **params):
    response = report(client_for(role), "publishing", **params)
    assert response.status_code == 200, response.content
    return response.json()


def event(action, page=None, *, days_ago=0, outcome=AuditEvent.Outcome.SUCCESS):
    return AuditEvent.objects.create(
        action=action,
        outcome=outcome,
        occurred_at=timezone.now() - dt.timedelta(days=days_ago),
        target_type="cms.page" if page else "cms.sitearea",
        target_id=str(page.pk) if page else "details",
        target_label="made-up",
    )


def test_current_state_of_pages_and_settings():
    make_page("/report-a")
    waiting = make_page("/report-b")
    waiting.review_state = Page.Review.IN_REVIEW
    waiting.submitted_at = timezone.now() - dt.timedelta(days=3)
    waiting.save()
    sent_back = make_page("/report-c")
    sent_back.review_state = Page.Review.CHANGES_REQUESTED
    sent_back.save()

    body = get()
    assert body["counts"]["pages"] == 3
    assert body["counts"]["byState"] == {
        "published": 0,
        "draft": 3,
        "unpublished_changes": 0,
        "in_review": 1,
        "changes_requested": 1,
    }
    assert [w["title"] for w in body["waiting"]] == [waiting.title]
    assert body["waiting"][0]["waitingDays"] == 3
    # Every site-wide area is listed, saved or not.
    assert [a["key"] for a in body["areas"]] == [spec.key for spec in AREAS]
    assert all(a["isSaved"] is False for a in body["areas"])


def test_activity_counts_come_from_the_audit_log_in_the_date_range():
    page = make_page("/report-a")
    event(actions.CONTENT_SUBMITTED, page, days_ago=1)
    event(actions.CONTENT_PUBLISHED, page, days_ago=1)
    event(actions.CONTENT_PUBLISH_REFUSED, page, days_ago=2, outcome=AuditEvent.Outcome.DENIED)
    event(actions.SITE_PUBLISHED, days_ago=5)
    event(actions.CONTENT_PUBLISHED, page, days_ago=40)  # outside the 30 days

    body = get()
    assert body["filters"] == {"period": "30d"}
    counts = {a["action"]: a for a in body["activity"]}
    assert counts[actions.CONTENT_PUBLISHED]["count"] == 1
    assert counts[actions.CONTENT_PUBLISH_REFUSED]["denied"] == 1
    assert counts[actions.SITE_PUBLISHED]["count"] == 1
    assert sum(p["count"] for p in body["published"]["points"]) == 2
    assert body["published"]["size"] == "day" and len(body["published"]["points"]) == 30

    year = get(period="1y")
    assert {a["action"]: a["count"] for a in year["activity"]}[actions.CONTENT_PUBLISHED] == 2
    assert year["published"]["size"] == "month"
    # No names in this report: who did what is in the admin activity report.
    assert "actor" not in str(body["activity"])


def test_page_type_and_class_filters():
    nine = level(9)
    class_page = make_page("/report-class-9", "class")
    class_page.class_level = nine
    class_page.save()
    other = make_page("/report-other")
    event(actions.CONTENT_PUBLISHED, class_page)
    event(actions.CONTENT_PUBLISHED, other)
    event(actions.SITE_PUBLISHED)

    body = get(kind="class")
    assert [p["path"] for p in body["pages"]] == ["/report-class-9"]
    assert body["areas"] == []  # settings belong to no page type
    assert {a["action"]: a["count"] for a in body["activity"]}[actions.CONTENT_PUBLISHED] == 1
    assert actions.SITE_PUBLISHED not in {a["action"] for a in body["activity"]}
    assert [p["classNumber"] for p in get(**{"class": 9})["pages"]] == [9]


def test_custom_dates():
    today = timezone.localdate()
    body = get(**{"from": (today - dt.timedelta(days=9)).isoformat(), "to": today.isoformat()})
    assert len(body["published"]["points"]) == 10
    assert "period" not in body["filters"]
    # More than a year is shortened to one year; the end must not be in the future.
    long = get(**{"from": "2000-01-01", "to": today.isoformat()})
    assert long["filters"]["from"] == (today - dt.timedelta(days=364)).isoformat()
    later = (today + dt.timedelta(days=1)).isoformat()
    assert get(**{"from": today.isoformat(), "to": later})["filters"] == {"period": "30d"}
    backwards = get(**{"from": today.isoformat(), "to": "2020-01-01"})
    assert backwards["filters"] == {"period": "30d"}
