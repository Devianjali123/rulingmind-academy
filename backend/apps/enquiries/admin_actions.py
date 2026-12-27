"""Enquiry handling actions for the Admin Console (Stage 4B-3).

Status, assignment, add-only notes and manual duplicate links. Each action:

* runs in one transaction with the enquiry row locked (SELECT ... FOR UPDATE),
  so two people can never overwrite each other's work;
* changes of status, assignee or duplicate link must name the ``lockVersion``
  that was seen; an older number is refused (409 ``edit_conflict``) and the
  number goes up by one after every successful change. Adding a note changes
  nothing that could be overwritten, so it needs no version and does not
  change it;
* writes one history entry (EnquiryEvent) and one audit entry. History values
  are a status key, a staff email or an enquiry reference only; the audit
  entry has the reference, the changed field names and a short reason, never
  names, contact details, messages or note text;
* never deletes, merges or exports anything (owner decisions E6, E8, E9).

Duplicate links stay one level deep: an enquiry can be marked as a duplicate
only of an original (one that is not itself marked), and an enquiry that
others are marked against cannot itself be marked. With both rows locked
this also makes a circular link impossible, even with simultaneous requests.
"""

from __future__ import annotations

from django.db import transaction
from rest_framework import status

from apps.accounts import roles
from apps.accounts.models import User
from apps.adminconsole.api import ApiError
from apps.audit import actions
from apps.audit.service import record

from . import admin_api
from .models import EnquiryEvent, EnquiryEventKind, EnquiryNote, Submission, SubmissionStatus
from .serializers import clean_text

#: The longest public message (General Contact) is 2,000 characters.
NOTE_MAX = 2000


# --- input checks ------------------------------------------------------------------------------


def _invalid(fields: dict[str, str]) -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the highlighted fields.",
        fields={name: [message] for name, message in fields.items()},
    )


def _only(body: dict, allowed: set[str]) -> None:
    unknown = sorted(str(key)[:32] for key in body if key not in allowed)
    if unknown:
        raise _invalid({"unknown": "Unknown fields: " + ", ".join(unknown)})


def _lock_version(body: dict) -> int:
    value = body.get("lockVersion")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _invalid({"lockVersion": "Give the version of the enquiry you are changing."})
    return value


def _conflict(current: int) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "edit_conflict",
        "Someone else changed this enquiry. Nothing was saved. "
        "Reload it to see the latest version.",
        lockVersion=current,
    )


def _no_change(message: str) -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "no_change", message)


def _locked(reference: str, expected: int | None) -> Submission:
    """The enquiry, locked until the transaction ends; checks the version."""
    if not isinstance(reference, str) or not admin_api.REFERENCE_PATTERN.match(reference):
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    try:
        submission = Submission.objects.select_for_update().get(reference=reference)
    except Submission.DoesNotExist:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.") from None
    if expected is not None and expected != submission.lock_version:
        raise _conflict(submission.lock_version)
    return submission


def _history(submission: Submission, actor: User, kind: str, **values) -> None:
    EnquiryEvent.objects.create(
        submission=submission, actor=actor, actor_email=actor.email[:254], kind=kind, **values
    )


def _audit(request, action: str, submission: Submission, field: str, reason: str = "") -> None:
    record(
        action,
        request=request,
        target=submission,  # label = the reference only
        changed_fields=[field],
        reason=reason,
    )


def _save_change(submission: Submission, *fields: str) -> None:
    submission.lock_version += 1
    submission.save(update_fields=[*fields, "lock_version"])


def _result(reference: str) -> dict:
    return admin_api.detail_payload(admin_api.get_by_reference(reference))


# --- status ------------------------------------------------------------------------------------


def change_status(request, reference: str, body: dict) -> dict:
    _only(body, {"status", "lockVersion"})
    new = body.get("status")
    if not isinstance(new, str) or new not in SubmissionStatus.values:
        raise _invalid({"status": "Choose New, In progress or Closed."})
    expected = _lock_version(body)
    with transaction.atomic():
        submission = _locked(reference, expected)
        old = submission.status
        if new == old:
            raise _no_change("The enquiry already has this status.")
        submission.status = new
        _save_change(submission, "status")
        _history(
            submission,
            request.user,
            EnquiryEventKind.STATUS_CHANGED,
            from_value=old,
            to_value=new,
            fields=["status"],
        )
        _audit(request, actions.ENQUIRY_STATUS_CHANGED, submission, "status", f"{old}_to_{new}")
    return _result(reference)


# --- assignment --------------------------------------------------------------------------------


def _assignee(value) -> User | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _invalid({"assignee": "Choose a staff member, or nobody."})
    user = admin_api.assignable_staff().filter(pk=value).first()
    role = roles.role_of(user) if user is not None else None
    if role is None or roles.VIEW_ENQUIRIES not in role.permissions:
        # Inactive, unknown, or a role without enquiry access: all refused alike.
        raise _invalid({"assignee": "This account cannot be given enquiries."})
    return user


def change_assignee(request, reference: str, body: dict) -> dict:
    _only(body, {"assignee", "lockVersion"})
    if "assignee" not in body:
        raise _invalid({"assignee": "Choose a staff member, or nobody."})
    expected = _lock_version(body)
    new = _assignee(body["assignee"])
    with transaction.atomic():
        submission = _locked(reference, expected)
        old = User.objects.filter(pk=submission.assigned_to_id).first()
        if (old.pk if old else None) == (new.pk if new else None):
            raise _no_change("The enquiry is already assigned this way.")
        submission.assigned_to = new
        _save_change(submission, "assigned_to")
        if new is None:
            kind, reason = EnquiryEventKind.UNASSIGNED, "unassigned"
        else:
            kind, reason = EnquiryEventKind.ASSIGNED, "reassigned" if old else "assigned"
        _history(
            submission,
            request.user,
            kind,
            from_value=old.email[:64] if old else "",
            to_value=new.email[:64] if new else "",
            fields=["assigned_to"],
        )
        _audit(request, actions.ENQUIRY_ASSIGNED, submission, "assigned_to", reason)
    return _result(reference)


# --- notes -------------------------------------------------------------------------------------


def add_note(request, reference: str, body: dict) -> dict:
    _only(body, {"body"})
    text = body.get("body")
    if not isinstance(text, str):
        raise _invalid({"body": "Write the note."})
    if len(text) > NOTE_MAX * 2:  # before cleaning, so huge input is not processed
        raise _invalid({"body": f"Use no more than {NOTE_MAX} characters."})
    text = clean_text(text, multiline=True)
    if not text:
        raise _invalid({"body": "Write the note."})
    if len(text) > NOTE_MAX:
        raise _invalid({"body": f"Use no more than {NOTE_MAX} characters."})
    with transaction.atomic():
        submission = _locked(reference, None)
        EnquiryNote.objects.create(
            submission=submission,
            author=request.user,
            author_email=request.user.email[:254],
            body=text,
        )
        _history(submission, request.user, EnquiryEventKind.NOTE_ADDED, fields=["notes"])
        _audit(request, actions.ENQUIRY_NOTE_ADDED, submission, "notes")
    return _result(reference)


# --- duplicates --------------------------------------------------------------------------------


def change_duplicate(request, reference: str, body: dict) -> dict:
    _only(body, {"duplicateOf", "lockVersion"})
    if "duplicateOf" not in body:
        raise _invalid({"duplicateOf": "Give the reference of the original enquiry, or nothing."})
    target_ref = body["duplicateOf"]
    if target_ref is not None:
        if not isinstance(target_ref, str):
            raise _invalid({"duplicateOf": "Give an enquiry reference."})
        target_ref = target_ref.strip().upper()
        if not admin_api.REFERENCE_PATTERN.match(target_ref):
            raise _invalid({"duplicateOf": "Give an enquiry reference, for example CLS-7K3QX9PA."})
        if target_ref == reference:
            raise _invalid({"duplicateOf": "An enquiry cannot be a duplicate of itself."})
    expected = _lock_version(body)
    with transaction.atomic():
        target = None
        if target_ref is not None:
            # Lock both rows, always in the same order, so simultaneous links
            # between the same enquiries wait for each other.
            pair = list(
                Submission.objects.select_for_update()
                .filter(reference__in=[reference, target_ref])
                .order_by("pk")
            )
            target = next((s for s in pair if s.reference == target_ref), None)
            if target is None:
                raise _invalid({"duplicateOf": "No enquiry has this reference."})
        submission = _locked(reference, expected)
        old = (
            Submission.objects.filter(pk=submission.duplicate_of_id)
            .values_list("reference", flat=True)
            .first()
        )
        if old == target_ref:
            raise _no_change(
                "The enquiry is already marked this way."
                if target_ref
                else "The enquiry is not marked as a duplicate."
            )
        if target is not None:
            if target.duplicate_of_id == submission.pk:
                raise _invalid(
                    {"duplicateOf": "That enquiry is marked as a duplicate of this one (circular)."}
                )
            if target.duplicate_of_id is not None:
                raise _invalid(
                    {
                        "duplicateOf": "That enquiry is itself marked as a duplicate. "
                        "Choose the original enquiry instead."
                    }
                )
            if Submission.objects.filter(duplicate_of=submission).exists():
                raise _invalid(
                    {
                        "duplicateOf": "Other enquiries are marked as duplicates of this one. "
                        "Clear or move those marks first."
                    }
                )
        submission.duplicate_of = target
        _save_change(submission, "duplicate_of")
        if target is None:
            _history(
                submission,
                request.user,
                EnquiryEventKind.DUPLICATE_CLEARED,
                from_value=old or "",
                fields=["duplicate_of"],
            )
            _audit(request, actions.ENQUIRY_DUPLICATE_CLEARED, submission, "duplicate_of")
        else:
            _history(
                submission,
                request.user,
                EnquiryEventKind.MARKED_DUPLICATE,
                from_value=old or "",
                to_value=target.reference,
                fields=["duplicate_of"],
            )
            _audit(
                request,
                actions.ENQUIRY_DUPLICATE_MARKED,
                submission,
                "duplicate_of",
                "corrected" if old else "marked",
            )
    return _result(reference)
