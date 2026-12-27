"""Testimonials for the Admin Console (Stage 5-2): reading.

* Every endpoint needs a full Admin Console sign-in with MFA and
  ``testimonials.view_testimonial`` (Super Admin, Publisher, Editor, Viewer);
  Enquiry Managers get 403 (decision T1).
* Search terms travel only in a POST body, never in an address.
* The list carries no consent details. The consent giver's name and the proof
  reference are shown only to people who can edit or publish testimonials;
  a Viewer sees whether consent is complete, not those details (T3: no
  unnecessary personal information).
* Nothing here changes anything, and nothing here is public: the public read
  API is Stage 2D.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status

from apps.academics.models import Programme
from apps.accounts import roles
from apps.adminconsole.api import ApiError
from apps.media_library.models import MediaAsset

from . import claims, display
from .models import (
    TEXT_MAX,
    ConsentGivenBy,
    ConsentMethod,
    NameDisplay,
    PersonRole,
    RevisionAction,
    Status,
    Testimonial,
    TestimonialRevision,
)

PAGE_SIZE = 25
SEARCH_MIN, SEARCH_MAX = 2, 100
#: A consent review date this close (or past) is shown as a reminder (T7).
#: Reminder only: nothing expires or changes automatically.
REVIEW_REMINDER_DAYS = 30
REFERENCE_RE = re.compile(r"^TST-[A-HJ-NP-Z2-9]{8}$")
SORTS = {
    "newest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "updated": ("-updated_at", "-id"),
}
FILTER_KEYS = {"status", "role", "class", "programme", "consent", "minor", "review", "sort", "page"}
SEARCH_KEY = "q"

#: The consent details that publication needs (decision T2).
CONSENT_REQUIRED = {
    "consent_given_by": "consentGivenBy",
    "consent_giver_name": "consentGiverName",
    "consent_date": "consentDate",
    "consent_method": "consentMethod",
    "consent_proof_reference": "consentProofReference",
    "consent_scope": "consentScope",
}
#: Hidden from accounts that cannot edit or publish testimonials.
PRIVATE_CONSENT = ("consentGiverName", "consentProofReference")
#: History actions that make someone an author for the two-person rule.
AUTHOR_ACTIONS = (
    RevisionAction.CREATED,
    RevisionAction.EDITED,
    RevisionAction.WORDING_CORRECTED,
    RevisionAction.CONSENT_RECORDED,
    RevisionAction.SUBMITTED,
    RevisionAction.RESTORED,
    RevisionAction.REVISION_RESTORED,
)


def not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")


def get_by_reference(reference: str, *, lock: bool = False) -> Testimonial:
    if not isinstance(reference, str) or not REFERENCE_RE.match(reference):
        raise not_found()
    qs = Testimonial.objects.select_related(
        "programme", "created_by", "published_by", "consent_withdrawn_by"
    )
    if lock:
        qs = Testimonial.objects.select_for_update()
    try:
        return qs.get(reference=reference)
    except Testimonial.DoesNotExist:
        raise not_found() from None


def can_see_private(user) -> bool:
    return user.has_perm(roles.EDIT_TESTIMONIALS) or user.has_perm(roles.PUBLISH_TESTIMONIALS)


def _name(user) -> str | None:
    if user is None:
        return None
    return user.get_full_name() or user.email


# --- facts about one testimonial ---------------------------------------------------------------


def missing_consent(t: Testimonial) -> list[str]:
    return [api for field, api in CONSENT_REQUIRED.items() if getattr(t, field) in ("", None)]


def review_due(t: Testimonial, today: date | None = None) -> bool:
    if t.consent_review_date is None or t.status == Status.ARCHIVED:
        return False
    today = today or timezone.localdate()
    return t.consent_review_date <= today + timedelta(days=REVIEW_REMINDER_DAYS)


def ever_submitted(t: Testimonial) -> bool:
    """After the first review request the wording is the person's verbatim
    text: changing it needs their approval and a note (T5)."""
    return t.revisions.filter(action=RevisionAction.SUBMITTED).exists()


def original_text(t: Testimonial) -> str | None:
    first = (
        t.revisions.filter(action=RevisionAction.SUBMITTED).order_by("number").only("snapshot")
    ).first()
    return first.snapshot.get("text") if first else None


def authors(t: Testimonial) -> set[int]:
    """Everyone who prepared or changed it since it was last published."""
    revisions = t.revisions.all()
    last = revisions.filter(action=RevisionAction.PUBLISHED).order_by("-number").first()
    if last is not None:
        revisions = revisions.filter(number__gt=last.number)
    return set(
        revisions.filter(action__in=AUTHOR_ACTIONS, created_by__isnull=False).values_list(
            "created_by_id", flat=True
        )
    )


def workflow(t: Testimonial, user) -> dict:
    """What ``user`` may do with ``t`` now (the server checks again on every
    request; this only drives the screens)."""
    edit = user.has_perm(roles.EDIT_TESTIMONIALS)
    publish = user.has_perm(roles.PUBLISH_TESTIMONIALS)
    withdraw = user.has_perm(roles.WITHDRAW_TESTIMONIAL_CONSENT)
    state = t.status
    in_review = state == Status.IN_REVIEW
    own = user.pk in authors(t) if in_review else False
    withdrawn = t.consent_withdrawn_at is not None
    return {
        "canEdit": edit and state in (Status.DRAFT, Status.UNPUBLISHED),
        "canEditReviewDate": edit and state != Status.ARCHIVED,
        "canSubmit": edit and state in (Status.DRAFT, Status.UNPUBLISHED),
        "canReturn": (edit or publish) and in_review,
        "canPublish": publish and in_review and not own and not missing_consent(t),
        "canUnpublish": publish and state == Status.PUBLISHED,
        "canArchive": edit and state not in (Status.PUBLISHED, Status.ARCHIVED),
        "canRestore": edit and state == Status.ARCHIVED and not withdrawn,
        "canWithdrawConsent": withdraw and not withdrawn,
        "ownChanges": own,
        # In review and this person cannot approve it: someone else must.
        "waitingForAnotherPerson": in_review and (own or not publish),
    }


def snapshot(t: Testimonial) -> dict:
    """The fields as they are now, for the history (internal only)."""
    return {
        "status": t.status,
        "personName": t.person_name,
        "nameDisplay": t.name_display,
        "displayLabel": t.display_label,
        "personRole": t.person_role,
        "classNumber": t.class_number,
        "programme": t.programme.key if t.programme_id else None,
        "text": t.text,
        "photo": (
            {"id": t.photo_media_uid, "version": t.photo_media_version}
            if t.photo_media_uid
            else None
        ),
        "subjectIsMinor": t.subject_is_minor,
        "consentGivenBy": t.consent_given_by,
        "consentGiverName": t.consent_giver_name,
        "consentDate": t.consent_date.isoformat() if t.consent_date else None,
        "consentMethod": t.consent_method,
        "consentProofReference": t.consent_proof_reference,
        "consentScope": t.consent_scope,
        "consentReviewDate": (t.consent_review_date.isoformat() if t.consent_review_date else None),
        "consentWithdrawn": t.consent_withdrawn_at is not None,
    }


def photo_payload(t: Testimonial) -> dict | None:
    """The chosen photo (M5): the original and its square crop, by address
    in the Admin Console only (nothing here is public)."""
    if not t.photo_media_uid:
        return None
    asset = MediaAsset.objects.filter(uid=t.photo_media_uid).first()
    version = (
        asset.versions.filter(number=t.photo_media_version).first() if asset is not None else None
    )
    base = f"/api/admin/media/{t.photo_media_uid}/file/{t.photo_media_version}/"
    return {
        "id": t.photo_media_uid,
        "version": t.photo_media_version,
        "name": asset.name if asset else None,
        "altText": asset.alt_text if asset else "",
        "width": version.width if version else None,
        "height": version.height if version else None,
        "inBin": bool(asset and asset.binned_at),
        "files": {
            "square": base + "square/",
            "squareSmall": base + "squaresm/",
            "original": base + "large/",
        },
    }


def _preview(t: Testimonial) -> dict:
    return display.preview(
        person_name=t.person_name,
        name_display=t.name_display,
        display_label=t.display_label,
        person_role=t.person_role,
        class_number=t.class_number,
        programme_name=t.programme.name if t.programme_id else "",
        text=t.text,
    )


def detail_payload(t: Testimonial, user) -> dict:
    private = can_see_private(user)
    consent = {
        "subjectIsMinor": t.subject_is_minor,
        "givenBy": t.consent_given_by,
        "giverName": t.consent_giver_name if private else None,
        "date": t.consent_date.isoformat() if t.consent_date else None,
        "method": t.consent_method,
        "proofReference": t.consent_proof_reference if private else None,
        "scope": t.consent_scope,
        "reviewDate": t.consent_review_date.isoformat() if t.consent_review_date else None,
        "reviewDue": review_due(t),
        "complete": not missing_consent(t),
        "missing": missing_consent(t),
        "privateDetailsHidden": not private,
        "withdrawn": (
            {
                "at": t.consent_withdrawn_at.isoformat(),
                "by": _name(t.consent_withdrawn_by),
                "note": t.consent_withdrawal_note if private else None,
            }
            if t.consent_withdrawn_at
            else None
        ),
    }
    return {
        "reference": t.reference,
        "status": t.status,
        "lockVersion": t.lock_version,
        "personName": t.person_name,
        "nameDisplay": t.name_display,
        "displayLabel": t.display_label,
        "personRole": t.person_role,
        "classNumber": t.class_number,
        "programme": (
            {"key": t.programme.key, "name": t.programme.name} if t.programme_id else None
        ),
        "text": t.text,
        "photo": photo_payload(t),
        "textLength": len(t.text),
        "originalText": original_text(t),
        "wordingLocked": ever_submitted(t),
        "claims": claims.found_claims(t.text) + claims.found_claims(t.display_label),
        "claimsWarning": (
            claims.WARNING
            if claims.found_claims(t.text) or claims.found_claims(t.display_label)
            else None
        ),
        # What publishing needs from the second person (T8), every time.
        "publishNeeds": {
            "confirmNoClaims": True,
            "claimReviewReason": bool(
                claims.found_claims(t.text) or claims.found_claims(t.display_label)
            ),
        },
        "consent": consent,
        "preview": _preview(t),
        "workflow": workflow(t, user),
        "createdAt": t.created_at.isoformat(),
        "createdBy": _name(t.created_by),
        "updatedAt": t.updated_at.isoformat(),
        "publishedAt": t.published_at.isoformat() if t.published_at else None,
        "publishedBy": _name(t.published_by),
    }


# --- history -----------------------------------------------------------------------------------


def restorable(t: Testimonial, revision: TestimonialRevision, latest: int) -> bool:
    return (
        revision.number < latest
        and t.status in (Status.DRAFT, Status.UNPUBLISHED)
        and t.consent_withdrawn_at is None
        and "text" in revision.snapshot
    )


def history_payload(t: Testimonial, user) -> dict:
    private = can_see_private(user)
    entries = list(t.revisions.order_by("-number"))
    latest = entries[0].number if entries else 0
    edit = user.has_perm(roles.EDIT_TESTIMONIALS)

    def shown(snap: dict) -> dict:
        snap = dict(snap)
        if not private:
            for key in PRIVATE_CONSENT:
                snap[key] = None
        return snap

    return {
        "reference": t.reference,
        "lockVersion": t.lock_version,
        "entries": [
            {
                "number": r.number,
                "action": r.action,
                "actionLabel": RevisionAction(r.action).label,
                "at": r.created_at.isoformat(),
                "by": r.created_by_name or None,
                "note": r.note,
                "personApprovedWording": r.person_approved_wording,
                "claimsConfirmed": r.claims_confirmed,
                "claimsFlagged": r.claims_flagged,
                "claimReviewReason": r.claim_review_reason,
                "snapshot": shown(r.snapshot),
                "restorable": edit and restorable(t, r, latest),
            }
            for r in entries
        ],
    }


# --- the list ----------------------------------------------------------------------------------


def _invalid(fields: dict[str, str]) -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the filters.",
        fields={name: [message] for name, message in fields.items()},
    )


def parse_query(params: dict, *, allow_search: bool) -> dict:
    """Check every filter; refuse anything unknown or malformed (400)."""
    if not allow_search and SEARCH_KEY in params:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "search_not_allowed_in_address",
            "Search terms cannot be sent in the address. Use the search request instead.",
        )
    allowed = FILTER_KEYS | ({SEARCH_KEY} if allow_search else set())
    errors: dict[str, str] = {}
    unknown = sorted(str(key)[:32] for key in params if key not in allowed)
    if unknown:
        errors["unknown"] = "Unknown filters: " + ", ".join(unknown)

    def text(name: str) -> str:
        value = params.get(name, "")
        if value is None:
            return ""
        if not isinstance(value, str):
            errors[name] = "Not a valid value."
            return ""
        return value.strip()

    def choice(name: str, values, message: str) -> str:
        value = text(name)
        if value and value not in values:
            errors[name] = message
        return value

    query = {
        "status": choice("status", Status.values, "Not a known status."),
        "role": choice("role", PersonRole.values, "Not a known role."),
        "consent": choice(
            "consent",
            ("complete", "incomplete", "withdrawn"),
            "Use complete, incomplete or withdrawn.",
        ),
        "minor": choice("minor", ("yes", "no"), "Use yes or no."),
        "review": choice("review", ("due",), "Use due."),
        "sort": choice("sort", SORTS, "Use newest, oldest or updated.") or "newest",
        "programme": text("programme")[:40],
    }
    klass = text("class")
    if klass and not (klass.isdigit() and 6 <= int(klass) <= 12):
        errors["class"] = "Use a class from 6 to 12."
    query["class"] = int(klass) if klass.isdigit() and not errors.get("class") else None
    page = params.get("page", 1)
    if isinstance(page, str) and page.isdigit() and len(page) <= 6:
        page = int(page)
    if isinstance(page, bool) or not isinstance(page, int) or page < 1:
        errors["page"] = "Use a page number from 1."
        page = 1
    query["page"] = page
    query["q"] = ""
    if allow_search:
        q = text(SEARCH_KEY)
        if q and not SEARCH_MIN <= len(q) <= SEARCH_MAX:
            errors[SEARCH_KEY] = f"Search with {SEARCH_MIN} to {SEARCH_MAX} characters."
        query["q"] = q
    if errors:
        raise _invalid(errors)
    return query


def _complete() -> Q:
    q = Q(consent_withdrawn_at__isnull=True) & Q(consent_date__isnull=False)
    for field in CONSENT_REQUIRED:
        if field != "consent_date":
            q &= ~Q(**{field: ""})
    return q


def filtered(query: dict):
    qs = Testimonial.objects.select_related("programme")
    if query["status"]:
        qs = qs.filter(status=query["status"])
    if query["role"]:
        qs = qs.filter(person_role=query["role"])
    if query["class"]:
        qs = qs.filter(class_number=query["class"])
    if query["programme"]:
        qs = qs.filter(programme__key=query["programme"])
    if query["consent"] == "complete":
        qs = qs.filter(_complete())
    elif query["consent"] == "incomplete":
        qs = qs.filter(consent_withdrawn_at__isnull=True).exclude(_complete())
    elif query["consent"] == "withdrawn":
        qs = qs.filter(consent_withdrawn_at__isnull=False)
    if query["minor"]:
        qs = qs.filter(subject_is_minor=query["minor"] == "yes")
    if query["review"] == "due":
        qs = qs.exclude(status=Status.ARCHIVED).filter(
            consent_review_date__lte=timezone.localdate() + timedelta(days=REVIEW_REMINDER_DAYS)
        )
    if query["q"]:
        q = query["q"]
        qs = qs.filter(
            Q(reference__iexact=q)
            | Q(person_name__icontains=q)
            | Q(display_label__icontains=q)
            | Q(text__icontains=q)
        )
    return qs.order_by(*SORTS[query["sort"]])


def _row(t: Testimonial) -> dict:
    return {
        "reference": t.reference,
        "displayName": display.display_name(t.person_name, t.name_display, t.display_label),
        "personRole": t.person_role,
        "classNumber": t.class_number,
        "programme": t.programme.name if t.programme_id else None,
        "status": t.status,
        "subjectIsMinor": t.subject_is_minor,
        "consentComplete": not missing_consent(t),
        "consentWithdrawn": t.consent_withdrawn_at is not None,
        "reviewDue": review_due(t),
        "hasPhoto": bool(t.photo_media_uid),
        "possibleClaim": bool(claims.found_claims(t.text) or claims.found_claims(t.display_label)),
        "updatedAt": t.updated_at.isoformat(),
    }


def list_payload(query: dict) -> dict:
    qs = filtered(query)
    total = qs.count()
    pages = max(1, -(-total // PAGE_SIZE))
    page = min(query["page"], pages)
    start = (page - 1) * PAGE_SIZE
    return {
        "results": [_row(t) for t in qs[start : start + PAGE_SIZE]],
        "count": total,
        "page": page,
        "pages": pages,
        "pageSize": PAGE_SIZE,
    }


# --- overview ----------------------------------------------------------------------------------


def _choices(choices) -> list[dict]:
    return [{"value": value, "label": label} for value, label in choices.choices]


def overview_payload(user) -> dict:
    counts = dict(
        Testimonial.objects.values_list("status").annotate(n=Count("id")).values_list("status", "n")
    )
    live = Testimonial.objects.exclude(status=Status.ARCHIVED)
    return {
        "counts": {
            "total": sum(counts.values()),
            **{value: counts.get(value, 0) for value in Status.values},
            "consentIncomplete": live.exclude(_complete()).count(),
            "consentWithdrawn": Testimonial.objects.filter(
                consent_withdrawn_at__isnull=False
            ).count(),
            "reviewDue": live.filter(
                consent_review_date__lte=timezone.localdate() + timedelta(days=REVIEW_REMINDER_DAYS)
            ).count(),
        },
        "programmes": [
            {"key": p.key, "name": p.name}
            for p in Programme.objects.filter(is_active=True).order_by("sort_order", "id")
        ],
        "choices": {
            "status": _choices(Status),
            "nameDisplay": _choices(NameDisplay),
            "personRole": _choices(PersonRole),
            "consentGivenBy": _choices(ConsentGivenBy),
            "consentMethod": _choices(ConsentMethod),
        },
        "limits": {"textMax": TEXT_MAX, "reviewReminderDays": REVIEW_REMINDER_DAYS},
        "permissions": {
            "edit": user.has_perm(roles.EDIT_TESTIMONIALS),
            "publish": user.has_perm(roles.PUBLISH_TESTIMONIALS),
            "withdrawConsent": user.has_perm(roles.WITHDRAW_TESTIMONIAL_CONSENT),
            "seePrivateConsent": can_see_private(user),
        },
        "notice": "No retention period approved. Nothing is deleted automatically.",
    }
