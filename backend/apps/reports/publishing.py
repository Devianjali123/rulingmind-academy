"""R5: publishing and review.

The current state comes from the pages and site-wide areas themselves; the
activity in a date range comes from the audit log, counted without names (the
names of who did what are in the admin activity report, for those who may see
them). Read-only.
"""

from __future__ import annotations

from collections import Counter

from django.db.models import Count
from django.utils import timezone

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import site_store
from apps.cms.models import Page
from apps.cms.site_areas import AREAS

from .filters import Filters, series

PAGE_STATES = ("published", "draft", "unpublished_changes", "in_review", "changes_requested")
KINDS = tuple(Page.Kind.values)

#: The steps of the workflow, as the audit log records them.
PAGE_ACTIONS = (
    actions.CONTENT_SUBMITTED,
    actions.CONTENT_REJECTED,
    actions.CONTENT_PUBLISHED,
    actions.CONTENT_UNPUBLISHED,
    actions.CONTENT_RESTORED,
    actions.CONTENT_PUBLISH_REFUSED,
)
SITE_ACTIONS = (
    actions.SITE_SUBMITTED,
    actions.SITE_REJECTED,
    actions.SITE_PUBLISHED,
    actions.SITE_RESTORED,
    actions.SITE_PUBLISH_REFUSED,
)
PUBLISHED = (actions.CONTENT_PUBLISHED, actions.SITE_PUBLISHED)
SUBMITTED = (actions.CONTENT_SUBMITTED, actions.SITE_SUBMITTED)


def _states(page: Page) -> list[str]:
    found = ["published" if page.published_revision_id else "draft"]
    if page.published_revision_id and page.has_unpublished_changes:
        found.append("unpublished_changes")
    if page.review_state != Page.Review.NONE:
        found.append(page.review_state)
    return found


def _waiting_days(moment) -> int | None:
    return (timezone.now() - moment).days if moment else None


def _pages(filters: Filters) -> list[Page]:
    pages = (
        Page.objects.select_related("class_level", "published_revision", "submitted_by")
        .defer("draft_content", "published_revision__content")
        .order_by("path")
    )
    if filters.kind:
        pages = pages.filter(kind=filters.kind)
    if filters.class_number:
        pages = pages.filter(class_level__number=filters.class_number)
    return [p for p in pages if not filters.status or filters.status in _states(p)]


def _areas(filters: Filters) -> list[dict]:
    if filters.kind or filters.class_number:
        return []  # site-wide areas belong to no page type and no class
    saved = {area.key: area for area in site_store.rows()}
    rows = []
    for spec in AREAS:
        area = saved.get(spec.key)
        row = site_store.summary(spec, area)
        states = ["published" if row["isPublished"] else "draft"]
        if row["isPublished"] and row["hasUnpublishedChanges"]:
            states.append("unpublished_changes")
        if row["reviewState"] != Page.Review.NONE:
            states.append(row["reviewState"])
        if filters.status and filters.status not in states:
            continue
        rows.append(
            {
                "key": spec.key,
                "title": spec.label,
                "isSaved": row["isSaved"],
                "states": states,
                "submittedAt": area.submitted_at.isoformat()
                if area and area.submitted_at
                else None,
                "submittedBy": area.submitted_by.email if area and area.submitted_by else None,
                "waitingDays": _waiting_days(area.submitted_at)
                if area and area.review_state == Page.Review.IN_REVIEW
                else None,
            }
        )
    return rows


def publishing(request, filters: Filters) -> dict:
    pages = _pages(filters)
    areas = _areas(filters)
    page_rows = [
        {
            "id": page.pk,
            "title": page.title,
            "path": page.path,
            "kind": page.kind,
            "classNumber": page.class_level.number if page.class_level_id else None,
            "isSystem": page.is_system,
            "states": _states(page),
            "publishedAt": page.published_at.isoformat() if page.published_at else None,
            "submittedAt": page.submitted_at.isoformat() if page.submitted_at else None,
            "submittedBy": page.submitted_by.email if page.submitted_by_id else None,
            "waitingDays": _waiting_days(page.submitted_at)
            if page.review_state == Page.Review.IN_REVIEW
            else None,
        }
        for page in pages
    ]

    # Activity in the date range, from the audit log, without names.
    events = AuditEvent.objects.filter(occurred_at__gte=filters.start, occurred_at__lt=filters.end)
    narrowed = bool(filters.kind or filters.class_number or filters.status)
    if narrowed:
        events = events.filter(
            action__in=PAGE_ACTIONS,
            target_type="cms.page",
            target_id__in=[str(p.pk) for p in pages],
        )
    else:
        events = events.filter(action__in=(*PAGE_ACTIONS, *SITE_ACTIONS))
    counted = Counter()
    for row in events.values("action", "outcome").annotate(n=Count("id")):
        counted[(row["action"], row["outcome"])] += row["n"]
    activity = [
        {
            "action": action,
            "label": actions.LABELS.get(action, action),
            "count": sum(n for (a, _), n in counted.items() if a == action),
            "denied": counted[(action, AuditEvent.Outcome.DENIED)],
        }
        for action in (*PAGE_ACTIONS, *(() if narrowed else SITE_ACTIONS))
    ]
    succeeded = events.filter(outcome=AuditEvent.Outcome.SUCCESS)
    return {
        "pages": page_rows,
        "areas": areas,
        "counts": {
            "pages": len(page_rows),
            "byState": {
                state: sum(state in row["states"] for row in page_rows) for state in PAGE_STATES
            },
            "byKind": dict(Counter(row["kind"] for row in page_rows)),
            "areas": len(areas),
            "areasByState": {
                state: sum(state in row["states"] for row in areas) for state in PAGE_STATES
            },
        },
        "waiting": sorted(
            (
                {"type": "page", "id": r["id"], "title": r["title"], **_when(r)}
                for r in page_rows
                if "in_review" in r["states"]
            ),
            key=lambda r: r["submittedAt"] or "",
        )
        + [
            {"type": "site", "key": r["key"], "title": r["title"], **_when(r)}
            for r in areas
            if "in_review" in r["states"]
        ],
        "activity": activity,
        "published": series(
            succeeded.filter(action__in=PUBLISHED).values_list("occurred_at", flat=True),
            filters.first_day,
            filters.last_day,
        ),
        "submitted": series(
            succeeded.filter(action__in=SUBMITTED).values_list("occurred_at", flat=True),
            filters.first_day,
            filters.last_day,
        ),
    }


def _when(row: dict) -> dict:
    return {
        "submittedAt": row["submittedAt"],
        "submittedBy": row["submittedBy"],
        "waitingDays": row["waitingDays"],
    }
