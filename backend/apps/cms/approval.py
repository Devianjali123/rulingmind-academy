"""Two-person approval (owner decision, 2026-12-21).

Whoever changed something cannot make it public themselves: another Publisher
or Super Admin has to. This covers pages, the website settings areas, and
publishing a batch or approving a fee.

The authors of a page or area are everyone who, since it was last published:
* saved a change to its content (approving or withdrawing wording only does
  not count: that is part of reviewing),
* restored an earlier version, or
* submitted it for review.

Nothing new is stored. The authors come from the version history, and from
the audit log for versions that the history no longer keeps. Old audit
entries that cannot tell a wording mark from a real change count as a change,
so the rule errs on the side of a second person.

Unpublishing stays a one-person action (decision D2).
"""

from __future__ import annotations

from rest_framework import status

from apps.adminconsole.api import RecordedRefusal
from apps.audit import actions
from apps.audit.models import AuditEvent

from . import wording
from .models import Page, PageRevision

#: Added to the audit entry of a publish that a second person approved.
SECOND_PERSON = "approved-by-second-person"
#: Added to the audit entry of a save that changed only wording marks.
WORDING_ONLY = "wording-only"

Kind = PageRevision.Kind

PAGE_ACTIONS = (actions.CONTENT_SAVED, actions.CONTENT_RESTORED, actions.CONTENT_SUBMITTED)
AREA_ACTIONS = (actions.SITE_SAVED, actions.SITE_RESTORED, actions.SITE_SUBMITTED)


def _from_versions(revisions) -> tuple[set[int], object]:
    """Authors in the kept versions, and when it was last published."""
    ordered = list(revisions.order_by("number"))
    last_publish = next((r for r in reversed(ordered) if r.kind == Kind.PUBLISH), None)
    if last_publish is not None:
        ordered = [r for r in ordered if r.number > last_publish.number]
        previous = last_publish.content
    else:
        previous = None
    found: set[int] = set()
    for revision in ordered:
        if revision.kind == Kind.IMPORT:
            previous = revision.content
            continue
        counts = revision.kind in (Kind.SUBMIT, Kind.RESTORE) or (
            revision.kind == Kind.SAVE
            and (previous is None or not wording.only_marks_changed(previous, revision.content))
        )
        if counts and revision.author_id is not None:
            found.add(revision.author_id)
        if revision.kind != Kind.SUBMIT:
            previous = revision.content
    return found, last_publish.created_at if last_publish else None


def _from_audit(target, action_names, since) -> set[int]:
    events = AuditEvent.objects.filter(
        target_type=target._meta.label_lower,
        target_id=str(target.pk),
        action__in=action_names,
        outcome=AuditEvent.Outcome.SUCCESS,
        actor__isnull=False,
    )
    if since is not None:
        events = events.filter(occurred_at__gt=since)
    return {
        actor
        for actor, fields in events.values_list("actor_id", "changed_fields")
        if WORDING_ONLY not in (fields or [])
    }


def authors(target) -> set[int]:
    """Ids of everyone who changed ``target`` (a Page or SiteArea) since it
    was last published."""
    names = PAGE_ACTIONS if isinstance(target, Page) else AREA_ACTIONS
    found, since = _from_versions(target.revisions.all())
    found |= _from_audit(target, names, since)
    if target.submitted_by_id is not None:
        found.add(target.submitted_by_id)
    return found


def state(target, user) -> dict:
    """What the console shows about publishing ``target`` for ``user``."""
    in_review = target.review_state == Page.Review.IN_REVIEW
    own = user.pk in authors(target) if target.has_unpublished_changes else False
    return {"inReview": in_review, "ownChanges": own}


def check(request, target, *, refused_action: str) -> None:
    """Refuse to publish unless it is in review and someone else made the
    changes. The refusal is written to the audit log (after the rollback)."""
    if target.review_state != Page.Review.IN_REVIEW:
        raise RecordedRefusal(
            status.HTTP_409_CONFLICT,
            "review_required",
            "Submit this for review first. Another Publisher or Super Admin then approves it.",
            audit={"action": refused_action, "target": target, "reason": "not_in_review"},
        )
    if request.user.pk in authors(target):
        raise RecordedRefusal(
            status.HTTP_403_FORBIDDEN,
            "own_changes",
            "You made changes to this, so another Publisher or Super Admin must approve it.",
            audit={"action": refused_action, "target": target, "reason": "own_changes"},
        )
