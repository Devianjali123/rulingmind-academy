"""Testimonial changes for the Admin Console (Stage 5-2).

Owner decisions T1-T9 (2026-12-22). Every change:

* runs in one transaction with the testimonial row locked (SELECT ... FOR
  UPDATE) and must name the ``lockVersion`` that was seen; an older number is
  refused (409 ``edit_conflict``) and the number goes up after each change.
  Recording a consent withdrawal is the one exception: it must never be
  blocked by someone else's edit, so it needs no version (it is still locked);
* adds one history entry (``TestimonialRevision``, add-only) and one audit
  entry. The audit entry names the testimonial reference, the changed field
  names and a reason code only: never names, wording or consent details;
* never deletes anything (T6).

Workflow: Draft → In review → Published → Unpublished. Editing and sending for
review happen in Draft or Unpublished. A testimonial in review goes back to
Draft to be changed. Publishing needs a second person: nobody who prepared or
changed it since it was last published may publish it (T1). Unpublishing is
one person. Archived is reachable from every state except Published; restoring
from the archive returns it to Draft, except after a consent withdrawal, which
nobody can reverse here (a new consent means a new testimonial).
"""

from __future__ import annotations

import re
from datetime import date

from django.db import transaction
from django.utils import timezone
from rest_framework import status

from apps.academics.models import Programme
from apps.accounts import roles
from apps.adminconsole.api import ApiError, RecordedRefusal
from apps.adminconsole.permissions import Denied
from apps.audit import actions
from apps.audit.service import record
from apps.enquiries.serializers import clean_text
from apps.media_library import services as media_services
from apps.media_library.models import MediaVersion
from apps.media_library.references import testimonial_photo_problem

from . import admin_api, claims, display
from .models import (
    FIRST_CLASS,
    LAST_CLASS,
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

NOTE_MAX = 500
WITHDRAWAL_NOTE_MAX = 300
SECOND_PERSON = "approved-by-second-person"

#: API name → (model field, kind, maximum length)
FIELDS = {
    "personName": ("person_name", "line", 120),
    "nameDisplay": ("name_display", NameDisplay, None),
    "displayLabel": ("display_label", "line", 80),
    "personRole": ("person_role", PersonRole, None),
    "classNumber": ("class_number", "class", None),
    "programme": ("programme", "programme", None),
    "text": ("text", "text", TEXT_MAX),
    "subjectIsMinor": ("subject_is_minor", "bool", None),
    "consentGivenBy": ("consent_given_by", ConsentGivenBy, None),
    "consentGiverName": ("consent_giver_name", "line", 120),
    "consentDate": ("consent_date", "date", None),
    "consentMethod": ("consent_method", ConsentMethod, None),
    "consentProofReference": ("consent_proof_reference", "line", 200),
    "consentScope": ("consent_scope", "line", 300),
    "consentReviewDate": ("consent_review_date", "reviewdate", None),
    # Stage 5-3 (M5): {"id", "version"} of a Media Library photo, or null.
    "photo": ("photo", "photo", None),
}
REQUIRED_ON_CREATE = ("personName", "nameDisplay", "personRole", "text")
CONTENT = {
    "personName",
    "nameDisplay",
    "displayLabel",
    "personRole",
    "classNumber",
    "programme",
    "text",
    "subjectIsMinor",
    "photo",
}
#: Restoring an earlier version brings back these only: never the consent
#: record and never the under-18 flag, which always stay as last recorded.
RESTORABLE = CONTENT - {"subjectIsMinor"}
WORDING_KEYS = {"personApprovedWording", "wordingNote"}
EDITABLE = (Status.DRAFT, Status.UNPUBLISHED)


# --- errors and small helpers ------------------------------------------------------------------


def _invalid(fields: dict[str, str], message: str = "Please check the highlighted fields."):
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        message,
        fields={name: [text] for name, text in fields.items()},
    )


def _need(request, perm: str) -> None:
    if not request.user.has_perm(perm):
        raise Denied("forbidden")


def _only(body: dict, allowed: set[str]) -> None:
    unknown = sorted(str(key)[:32] for key in body if key not in allowed)
    if unknown:
        raise _invalid({"unknown": "Unknown fields: " + ", ".join(unknown)})


def _lock_version(body: dict) -> int:
    value = body.get("lockVersion")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _invalid({"lockVersion": "Give the version of the testimonial you are changing."})
    return value


def _locked(reference: str, expected: int | None) -> Testimonial:
    t = admin_api.get_by_reference(reference, lock=True)
    if expected is not None and expected != t.lock_version:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "edit_conflict",
            "Someone else changed this testimonial. Nothing was saved. "
            "Reload it to see the latest version.",
            lockVersion=t.lock_version,
        )
    return t


def _state_error(code: str, message: str) -> ApiError:
    return ApiError(status.HTTP_409_CONFLICT, code, message)


def _note(body: dict, key: str, limit: int, errors: dict) -> str:
    value = body.get(key, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        errors[key] = "Not a valid value."
        return ""
    value = clean_text(value, multiline=True)
    if len(value) > limit:
        errors[key] = f"Use at most {limit} characters."
    return value


def _save(t: Testimonial, user, fields: list[str]) -> None:
    t.lock_version += 1
    t.updated_by = user
    t.save(update_fields=[*fields, "lock_version", "updated_by", "updated_at"])


def _history(t: Testimonial, user, action: str, *, note: str = "", approved: bool = False, **extra):
    last = t.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    TestimonialRevision.objects.create(
        testimonial=t,
        number=last + 1,
        action=action,
        snapshot=admin_api.snapshot(t),
        note=note,
        person_approved_wording=approved,
        created_by=user,
        created_by_name=(user.get_full_name() or user.email)[:150],
        **extra,
    )


def _audit(request, action: str, t: Testimonial, fields=(), reason: str = "") -> None:
    # The reference only (str(t)); field names, never their values.
    record(action, request=request, target=t, changed_fields=sorted(fields), reason=reason)


def _result(reference: str, user) -> dict:
    return admin_api.detail_payload(admin_api.get_by_reference(reference), user)


# --- checking the fields -----------------------------------------------------------------------


def _get(t: Testimonial, api: str):
    if api == "photo":
        if not t.photo_media_uid:
            return None
        return (t.photo_media_uid, t.photo_media_version)
    return getattr(t, FIELDS[api][0])


def _set(t: Testimonial, api: str, value) -> None:
    if api == "photo":
        t.photo_media_uid, t.photo_media_version = value or ("", None)
    else:
        setattr(t, FIELDS[api][0], value)


def _columns(api: str) -> list[str]:
    return ["photo_media_uid", "photo_media_version"] if api == "photo" else [FIELDS[api][0]]


def _clean_photo(value, errors: dict):
    """(uid, version) of an acceptable photo; the image stays locked until the
    transaction ends, so it cannot go to the recycle bin meanwhile."""
    if value in (None, {}):
        return None
    if not isinstance(value, dict) or set(value) != {"id", "version"}:
        errors["photo"] = "Choose a photo from the Media Library."
        return None
    problem, version = testimonial_photo_problem(value["id"], value["version"], lock=True)
    if problem:
        errors["photo"] = problem
        return None
    return (value["id"], version.number)


def _clean_value(api: str, value, errors: dict):
    field, kind, limit = FIELDS[api]
    if kind == "photo":
        return _clean_photo(value, errors)
    if kind in ("line", "text"):
        if value is None:
            value = ""
        if not isinstance(value, str):
            errors[api] = "Not a valid value."
            return None
        value = clean_text(value, multiline=kind == "text")
        if limit and len(value) > limit:
            errors[api] = f"Use at most {limit} characters (now {len(value)})."
        return value
    if isinstance(kind, type):  # a choice
        if value in (None, "") and kind in (ConsentGivenBy, ConsentMethod):
            return ""
        if value not in kind.values:
            errors[api] = "Choose one of the listed options."
        return value
    if kind == "bool":
        if not isinstance(value, bool):
            errors[api] = "Use true or false."
        return value
    if kind == "class":
        if value in (None, ""):
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            errors[api] = f"Use a class from {FIRST_CLASS} to {LAST_CLASS}."
            return None
        if not FIRST_CLASS <= value <= LAST_CLASS:
            errors[api] = f"Use a class from {FIRST_CLASS} to {LAST_CLASS}."
        return value
    if kind == "programme":
        if value in (None, ""):
            return None
        found = (
            Programme.objects.filter(key=value, is_active=True).first()
            if isinstance(value, str)
            else None
        )
        if found is None:
            errors[api] = "Choose a programme from the list."
        return found
    if kind in ("date", "reviewdate"):
        if value in (None, ""):
            return None
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            errors[api] = "Use a date written as YYYY-MM-DD."
            return None
        try:
            day = date.fromisoformat(value)
        except ValueError:
            errors[api] = "Use a real date."
            return None
        if kind == "date" and day > timezone.localdate():
            errors[api] = "The consent date cannot be in the future."
        return day
    raise AssertionError(kind)  # pragma: no cover


def clean_fields(body: dict, *, current: Testimonial | None) -> dict[str, object]:
    """Checked values by API name; raises 400 with every problem at once."""
    errors: dict[str, str] = {}
    values = {api: _clean_value(api, body[api], errors) for api in FIELDS if api in body}
    if current is None:
        for api in REQUIRED_ON_CREATE:
            if api not in body:
                errors.setdefault(api, "This is required.")
    for api in ("personName", "text"):
        if api in values and values[api] == "" and api not in errors:
            errors[api] = "This is required."

    def merged(api: str):
        if api in values:
            return values[api]
        return _get(current, api) if current is not None else None

    if (
        merged("nameDisplay") == NameDisplay.ANONYMOUS
        and not merged("displayLabel")
        and "displayLabel" not in errors
    ):
        errors["displayLabel"] = "Give the anonymous label the person chose."
    if merged("subjectIsMinor") and merged("photo") and "photo" not in errors:
        errors["photo"] = "No photographs of anyone under 18 (decision T3)."
    if merged("subjectIsMinor") and merged("consentGivenBy") == ConsentGivenBy.SELF:
        errors["consentGivenBy"] = "Under 18: consent must come from a parent or guardian."
    # Possible claims (T8) do not stop saving: they are flagged, and the
    # publishing reviewer must deal with them (see ``publish``).
    if errors:
        raise _invalid(errors)
    return values


def _wording_approval(body: dict, required: bool) -> tuple[bool, str]:
    """T5: after the first review request, the person must approve a change
    to their wording, and a note says what changed."""
    errors: dict[str, str] = {}
    note = _note(body, "wordingNote", NOTE_MAX, errors)
    approved = body.get("personApprovedWording", False)
    if not isinstance(approved, bool):
        errors["personApprovedWording"] = "Use true or false."
    if required:
        if approved is not True:
            errors.setdefault(
                "personApprovedWording",
                "Confirm that the person approved this change to their wording.",
            )
        if not note:
            errors.setdefault("wordingNote", "Say what was corrected and why.")
    if errors:
        raise _invalid(errors)
    return approved is True, note


# --- create and edit ---------------------------------------------------------------------------


def create(request, body: dict) -> dict:
    _need(request, roles.EDIT_TESTIMONIALS)
    _only(body, set(FIELDS))
    with transaction.atomic():
        values = clean_fields(body, current=None)
        t = Testimonial(created_by=request.user, updated_by=request.user)
        for api, value in values.items():
            _set(t, api, value)
        _prepare_photo(values)
        t.save()
        _history(t, request.user, RevisionAction.CREATED)
        _audit(request, actions.TESTIMONIAL_CREATED, t, values)
    return _result(t.reference, request.user)


def _changes(t: Testimonial, values: dict) -> dict:
    return {api: v for api, v in values.items() if _get(t, api) != v}


def _prepare_photo(changed: dict) -> None:
    """M5: make the square crop of a newly chosen photo (the original copies
    are kept unchanged)."""
    if changed.get("photo"):
        uid, number = changed["photo"]
        media_services.ensure_square(MediaVersion.objects.get(asset__uid=uid, number=number))


def edit(request, reference: str, body: dict) -> dict:
    _need(request, roles.EDIT_TESTIMONIALS)
    _only(body, set(FIELDS) | WORDING_KEYS | {"lockVersion"})
    expected = _lock_version(body)
    with transaction.atomic():
        t = _locked(reference, expected)
        values = clean_fields({k: v for k, v in body.items() if k in FIELDS}, current=t)
        changed = _changes(t, values)
        if not changed:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "no_change", "Nothing was changed.")
        if t.status == Status.ARCHIVED:
            raise _state_error("archived", "Restore it from the archive before changing it.")
        if t.status not in EDITABLE and set(changed) != {"consentReviewDate"}:
            raise _state_error(
                "not_editable",
                "Unpublish it first."
                if t.status == Status.PUBLISHED
                else "Return it to draft before changing it.",
            )
        wording = "text" in changed and admin_api.ever_submitted(t)
        approved, note = _wording_approval(body, wording)
        for api, value in changed.items():
            _set(t, api, value)
        _prepare_photo(changed)
        _save(t, request.user, [column for api in changed for column in _columns(api)])
        if wording:
            kind, audit = RevisionAction.WORDING_CORRECTED, actions.TESTIMONIAL_WORDING_CORRECTED
        elif CONTENT & set(changed):
            kind, audit = RevisionAction.EDITED, actions.TESTIMONIAL_EDITED
        else:
            kind, audit = RevisionAction.CONSENT_RECORDED, actions.TESTIMONIAL_EDITED
        _history(t, request.user, kind, note=note, approved=approved and wording)
        _audit(request, audit, t, changed)
    return _result(reference, request.user)


def preview(request, body: dict) -> dict:
    """How it would look, without saving; reports claims and length too."""
    _need(request, roles.EDIT_TESTIMONIALS)
    allowed = {
        "personName",
        "nameDisplay",
        "displayLabel",
        "personRole",
        "classNumber",
        "programme",
        "text",
    }
    _only(body, allowed)
    errors: dict[str, str] = {}
    values = {api: _clean_value(api, body[api], errors) for api in allowed if api in body}
    programme = values.get("programme")
    text = values.get("text") or ""
    return {
        "preview": display.preview(
            person_name=values.get("personName") or "",
            name_display=values.get("nameDisplay") or "",
            display_label=values.get("displayLabel") or "",
            person_role=values.get("personRole") or "",
            class_number=values.get("classNumber") if "classNumber" not in errors else None,
            programme_name=programme.name if programme else "",
            text=text,
        ),
        "textLength": len(text),
        "textMax": TEXT_MAX,
        "claims": claims.found_claims(text) + claims.found_claims(values.get("displayLabel") or ""),
        "claimsWarning": (
            claims.WARNING
            if claims.found_claims(text) or claims.found_claims(values.get("displayLabel") or "")
            else None
        ),
        "problems": {name: [message] for name, message in errors.items()},
    }


# --- workflow ----------------------------------------------------------------------------------


def _simple(body: dict, *, note: bool = False) -> tuple[int, str]:
    _only(body, {"lockVersion", *({"note"} if note else set())})
    expected = _lock_version(body)
    errors: dict[str, str] = {}
    text = _note(body, "note", NOTE_MAX, errors) if note else ""
    if errors:
        raise _invalid(errors)
    return expected, text


def submit(request, reference: str, body: dict) -> dict:
    _need(request, roles.EDIT_TESTIMONIALS)
    expected, _ = _simple(body)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status not in EDITABLE:
            raise _state_error(
                "not_submittable", "Only a draft or unpublished testimonial can be sent for review."
            )
        t.status = Status.IN_REVIEW
        _save(t, request.user, ["status"])
        _history(t, request.user, RevisionAction.SUBMITTED)
        _audit(request, actions.TESTIMONIAL_SUBMITTED, t, ["status"])
    return _result(reference, request.user)


def return_to_draft(request, reference: str, body: dict) -> dict:
    if not (
        request.user.has_perm(roles.EDIT_TESTIMONIALS)
        or request.user.has_perm(roles.PUBLISH_TESTIMONIALS)
    ):
        raise Denied("forbidden")
    expected, note = _simple(body, note=True)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status != Status.IN_REVIEW:
            raise _state_error("not_in_review", "Only a testimonial in review can be returned.")
        t.status = Status.DRAFT
        _save(t, request.user, ["status"])
        _history(t, request.user, RevisionAction.RETURNED, note=note)
        _audit(request, actions.TESTIMONIAL_RETURNED, t, ["status"])
    return _result(reference, request.user)


def _claims_review(body: dict) -> tuple[bool, str]:
    """The reviewer's T8 confirmation and reason, checked for form only."""
    errors: dict[str, str] = {}
    confirmed = body.get("confirmNoClaims", False)
    if confirmed is not True:
        errors["confirmNoClaims"] = (
            "Confirm that you reviewed the wording and that it contains no marks, "
            "ranks or achievement claims."
        )
    reason = _note(body, "claimReviewReason", NOTE_MAX, errors)
    if errors:
        raise _invalid(errors)
    return True, reason


def publish(request, reference: str, body: dict) -> dict:
    """In review → Published, by a second person who confirms, every time,
    that the wording has no mark, rank or achievement claim (T8); if the
    automatic check flagged words, they also explain why they are not one.
    A keyword match is not proof of a claim, and its absence is not proof
    there is none: the confirmation is always required."""
    _need(request, roles.PUBLISH_TESTIMONIALS)
    _only(body, {"lockVersion", "confirmNoClaims", "claimReviewReason"})
    expected = _lock_version(body)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status != Status.IN_REVIEW:
            raise RecordedRefusal(
                status.HTTP_409_CONFLICT,
                "review_required",
                "Send it for review first. Another Publisher or Super Admin then approves it.",
                audit={
                    "action": actions.TESTIMONIAL_PUBLISHED,
                    "target": t,
                    "reason": "not_in_review",
                },
            )
        if request.user.pk in admin_api.authors(t):
            raise RecordedRefusal(
                status.HTTP_403_FORBIDDEN,
                "own_changes",
                "You prepared or changed this testimonial, so another Publisher or "
                "Super Admin must approve and publish it.",
                audit={
                    "action": actions.TESTIMONIAL_PUBLISHED,
                    "target": t,
                    "reason": "own_changes",
                },
            )
        missing = admin_api.missing_consent(t)
        if missing or t.consent_withdrawn_at is not None:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "consent_incomplete",
                "All consent details are needed before publication: who gave consent and "
                "their name, the date, the method, where the proof is kept, and the scope.",
                missing=missing,
            )
        if t.subject_is_minor and t.consent_given_by != ConsentGivenBy.PARENT_GUARDIAN:
            raise _state_error(
                "guardian_consent_required",
                "Under 18: consent must come from a parent or guardian.",
            )
        confirmed, reason = _claims_review(body)
        flagged = claims.found_claims(t.text) + claims.found_claims(t.display_label)
        if flagged and not reason:
            raise _invalid(
                {
                    "claimReviewReason": (
                        f"{claims.WARNING} Found: {', '.join(flagged)}. Explain why this "
                        "wording is not a marks, ranks or achievement claim."
                    )
                }
            )
        t.status = Status.PUBLISHED
        t.published_at = timezone.now()
        t.published_by = request.user
        _save(t, request.user, ["status", "published_at", "published_by"])
        _history(
            t,
            request.user,
            RevisionAction.PUBLISHED,
            note=("Flagged: " + ", ".join(flagged))[:NOTE_MAX] if flagged else "",
            claims_confirmed=confirmed,
            claims_flagged=bool(flagged),
            claim_review_reason=reason if flagged else "",
        )
        # The reason text stays in the history only; the audit entry records
        # codes (the audit reason holds 64 characters and never free text).
        _audit(
            request,
            actions.TESTIMONIAL_PUBLISHED,
            t,
            ["status", "claimsConfirmed", *(["claimReviewReason"] if flagged else [])],
            reason=SECOND_PERSON + (";flag-explained" if flagged else ";no-claims-confirmed"),
        )
    return _result(reference, request.user)


def unpublish(request, reference: str, body: dict) -> dict:
    _need(request, roles.PUBLISH_TESTIMONIALS)
    expected, note = _simple(body, note=True)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status != Status.PUBLISHED:
            raise _state_error("not_published", "It is not published.")
        t.status = Status.UNPUBLISHED
        _save(t, request.user, ["status"])
        _history(t, request.user, RevisionAction.UNPUBLISHED, note=note)
        _audit(request, actions.TESTIMONIAL_UNPUBLISHED, t, ["status"])
    return _result(reference, request.user)


def archive(request, reference: str, body: dict) -> dict:
    _need(request, roles.EDIT_TESTIMONIALS)
    expected, note = _simple(body, note=True)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status == Status.PUBLISHED:
            raise _state_error("unpublish_first", "Unpublish it before archiving it.")
        if t.status == Status.ARCHIVED:
            raise _state_error("already_archived", "It is already archived.")
        t.status = Status.ARCHIVED
        _save(t, request.user, ["status"])
        _history(t, request.user, RevisionAction.ARCHIVED, note=note)
        _audit(request, actions.TESTIMONIAL_ARCHIVED, t, ["status"])
    return _result(reference, request.user)


def restore(request, reference: str, body: dict) -> dict:
    _need(request, roles.EDIT_TESTIMONIALS)
    expected, _ = _simple(body)
    with transaction.atomic():
        t = _locked(reference, expected)
        if t.status != Status.ARCHIVED:
            raise _state_error("not_archived", "It is not archived.")
        if t.consent_withdrawn_at is not None:
            raise _state_error(
                "consent_withdrawn",
                "Consent was withdrawn, so this testimonial cannot be restored. "
                "New consent needs a new testimonial.",
            )
        t.status = Status.DRAFT
        _save(t, request.user, ["status"])
        _history(t, request.user, RevisionAction.RESTORED)
        _audit(request, actions.TESTIMONIAL_RESTORED, t, ["status"])
    return _result(reference, request.user)


def withdraw_consent(request, reference: str, body: dict) -> dict:
    """T6: unpublished and archived at once; nothing is deleted. Needs no
    lockVersion, so another person's edit can never block it."""
    _need(request, roles.WITHDRAW_TESTIMONIAL_CONSENT)
    _only(body, {"note", "lockVersion"})
    errors: dict[str, str] = {}
    note = _note(body, "note", WITHDRAWAL_NOTE_MAX, errors)
    if errors:
        raise _invalid(errors)
    with transaction.atomic():
        t = _locked(reference, None)
        if t.consent_withdrawn_at is not None:
            raise _state_error("already_withdrawn", "Consent withdrawal is already recorded.")
        previous = t.status
        t.status = Status.ARCHIVED
        t.consent_withdrawn_at = timezone.now()
        t.consent_withdrawn_by = request.user
        t.consent_withdrawal_note = note
        _save(
            t,
            request.user,
            ["status", "consent_withdrawn_at", "consent_withdrawn_by", "consent_withdrawal_note"],
        )
        _history(t, request.user, RevisionAction.CONSENT_WITHDRAWN, note=f"Was {previous}.")
        _audit(
            request,
            actions.TESTIMONIAL_CONSENT_WITHDRAWN,
            t,
            ["status", "consent_withdrawn_at"],
            reason=f"was_{previous}",
        )
    return _result(reference, request.user)


def restore_revision(request, reference: str, number: int, body: dict) -> dict:
    """Bring back the content of an earlier version (not the consent record or
    the under-18 flag, which always stay as last recorded)."""
    _need(request, roles.EDIT_TESTIMONIALS)
    _only(body, WORDING_KEYS | {"lockVersion"})
    expected = _lock_version(body)
    with transaction.atomic():
        t = _locked(reference, expected)
        revision = t.revisions.filter(number=number).first()
        if revision is None:
            raise admin_api.not_found()
        latest = t.revisions.order_by("-number").values_list("number", flat=True).first()
        if not admin_api.restorable(t, revision, latest):
            raise _state_error(
                "not_restorable",
                "This version cannot be restored now. Only a draft or unpublished "
                "testimonial can go back to an earlier version.",
            )
        source = {api: revision.snapshot[api] for api in RESTORABLE if api in revision.snapshot}
        try:
            values = clean_fields(source, current=t)
        except ApiError:
            raise _state_error(
                "not_restorable",
                "That version no longer passes today's checks (for example a programme "
                "that was removed). Change the testimonial instead.",
            ) from None
        changed = _changes(t, values)
        if not changed:
            raise ApiError(
                status.HTTP_400_BAD_REQUEST, "no_change", "That version is the same as now."
            )
        wording = "text" in changed and admin_api.ever_submitted(t)
        approved, note = _wording_approval(body, wording)
        for api, value in changed.items():
            _set(t, api, value)
        _prepare_photo(changed)
        _save(t, request.user, [column for api in changed for column in _columns(api)])
        label = f"Restored from version {revision.number}."
        _history(
            t,
            request.user,
            RevisionAction.REVISION_RESTORED,
            note=f"{label} {note}".strip()[:NOTE_MAX],
            approved=approved and wording,
        )
        _audit(
            request,
            actions.TESTIMONIAL_REVISION_RESTORED,
            t,
            changed,
            reason=f"version_{revision.number}",
        )
    return _result(reference, request.user)
