"""R9: testimonials and consent (Stage 5-6). Read-only.

Counts, and one row per testimonial that names it only by its reference
(``TST-XXXXXXXX``). Never the person's name, the shown name, the words, who
gave consent, the proof reference, the scope, notes or the history: a report
can be printed and exported, and those stay on the testimonial's own screen,
for the roles that may see them.

* Consent complete: every one of the six consent details (T2), and no
  withdrawal. Withdrawn is counted apart (T6).
* Review reminder: the consent review date is within
  ``REVIEW_REMINDER_DAYS`` days or past, as on the Testimonials screen. A
  reminder only: nothing expires (T7).
* Possible claim: the automatic check found words that could be a marks, rank
  or achievement claim (T8). A flag, not a decision.
* Photos: shown (on an eligible testimonial, and still an acceptable photo),
  protected (the testimonial is archived or its consent withdrawn: never shown
  again), or a problem (no longer an acceptable photo, so it is left out).
* Missing for publication: for testimonials not published and not archived,
  what publishing would still need.
* Pages: how many website pages (their draft or live version) include it, and
  whether it is shown there now.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.media_library.references import testimonial_photo_problem
from apps.testimonials import claims
from apps.testimonials.admin_api import CONSENT_REQUIRED, REVIEW_REMINDER_DAYS
from apps.testimonials.cms import page_uses
from apps.testimonials.models import ConsentGivenBy, Status, Testimonial

from .filters import Filters

FLAGS = (
    "consent_complete",
    "consent_incomplete",
    "consent_withdrawn",
    "review_due",
    "possible_claim",
    "has_photo",
    "on_pages",
)
STATES = (*Status.values, *FLAGS)
LIMIT = 200
#: What publishing needs (T2, T3, T8), in the order of the publish screen.
REQUIREMENTS = (*CONSENT_REQUIRED.values(), "guardianConsent", "claimExplanation")
NOT_YET_PUBLISHED = (Status.DRAFT, Status.IN_REVIEW, Status.UNPUBLISHED)


def _missing(t: Testimonial, flagged: bool) -> list[str]:
    if t.status not in NOT_YET_PUBLISHED:
        return []
    missing = [api for field, api in CONSENT_REQUIRED.items() if getattr(t, field) in ("", None)]
    if t.subject_is_minor and t.consent_given_by != ConsentGivenBy.PARENT_GUARDIAN:
        missing.append("guardianConsent")
    if flagged:
        missing.append("claimExplanation")  # asked of the second person when publishing
    return missing


def _photo(t: Testimonial, eligible: bool) -> str | None:
    if not t.photo_media_uid:
        return None
    if t.consent_withdrawn_at is not None or t.status == Status.ARCHIVED:
        return "protected"
    problem, _version = testimonial_photo_problem(t.photo_media_uid, t.photo_media_version)
    if problem:
        return "problem"
    return "shown" if eligible else "not_shown"


def testimonials(request, filters: Filters, *, everything: bool = False) -> dict:
    """The screen lists the first ``LIMIT`` testimonials; an export asks for every one."""
    limit = None if everything else LIMIT
    today = timezone.localdate()
    soon = today + timedelta(days=REVIEW_REMINDER_DAYS)
    uses = page_uses()
    rows = []
    for t in Testimonial.objects.order_by("-created_at", "-id"):
        withdrawn = t.consent_withdrawn_at is not None
        complete = not withdrawn and all(
            getattr(t, field) not in ("", None) for field in CONSENT_REQUIRED
        )
        eligible = t.status == Status.PUBLISHED and complete
        flagged = bool(claims.found_claims(t.text) or claims.found_claims(t.display_label))
        due = (
            t.consent_review_date is not None
            and t.status != Status.ARCHIVED
            and t.consent_review_date <= soon
        )
        pages = uses.get(t.reference, {"pages": 0, "live": 0})
        states = [t.status]
        states.append(
            "consent_withdrawn"
            if withdrawn
            else "consent_complete"
            if complete
            else "consent_incomplete"
        )
        if due:
            states.append("review_due")
        if flagged:
            states.append("possible_claim")
        if t.photo_media_uid:
            states.append("has_photo")
        if pages["pages"]:
            states.append("on_pages")
        rows.append(
            {
                "reference": t.reference,
                "status": t.status,
                "states": states,
                "reviewOverdue": due and t.consent_review_date < today,
                "photo": _photo(t, eligible),
                "missing": _missing(t, flagged),
                "pages": pages["pages"],
                "livePages": pages["live"],
                "shownNow": eligible,
                "updatedAt": t.updated_at.isoformat(),
            }
        )
    shown = [r for r in rows if not filters.status or filters.status in r["states"]]
    count = {state: sum(state in r["states"] for r in rows) for state in STATES}
    photos = [r["photo"] for r in rows if r["photo"]]
    waiting = [r for r in rows if r["status"] in NOT_YET_PUBLISHED]
    return {
        "counts": {
            "total": len(rows),
            "byStatus": {value: count[value] for value in Status.values},
            "consentComplete": count["consent_complete"],
            "consentIncomplete": count["consent_incomplete"],
            "consentWithdrawn": count["consent_withdrawn"],
            "reviewDue": count["review_due"],
            "reviewOverdue": sum(r["reviewOverdue"] for r in rows),
            "possibleClaims": count["possible_claim"],
            "photos": {
                "total": len(photos),
                "shown": photos.count("shown"),
                "notShown": photos.count("not_shown"),
                "protected": photos.count("protected"),
                "problem": photos.count("problem"),
            },
            "notYetPublished": len(waiting),
            "readyToPublish": sum(
                not [m for m in r["missing"] if m != "claimExplanation"] for r in waiting
            ),
            "missing": {name: sum(name in r["missing"] for r in waiting) for name in REQUIREMENTS},
            "pages": {
                "testimonialsOnPages": count["on_pages"],
                "onLivePages": sum(bool(r["livePages"]) for r in rows),
                "onPagesNotShown": sum(bool(r["pages"]) and not r["shownNow"] for r in rows),
            },
        },
        "reviewReminderDays": REVIEW_REMINDER_DAYS,
        "testimonials": shown[:limit],
        "shown": len(shown[:limit]),
        "matching": len(shown),
    }
