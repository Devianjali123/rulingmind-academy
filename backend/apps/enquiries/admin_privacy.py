"""Privacy requests on enquiries (Stage 4B-4; owner decisions P1-P10,
2026-12-22).

Workflow: record (unverified) -> verify (with an approved method) -> apply
the correction (verified; by a DIFFERENT person) -> completed. A request can
be declined, with an approved reason, while unverified or verified.

* Correctable fields (P1): name, mobile number, email address and student
  name, only where that form collects them, checked with the public form's
  own rules. A field the form requires can be corrected but never emptied;
  an optional one may be emptied (P2). Messages and every other field never
  change (P3).
* Answers to OPTIONAL additional fields (Form Field Manager FM-5, owner decision
  2026-12-27) may only be emptied, never rewritten: the label, type and required
  flag stay, the value goes, and the answer is marked as emptied. Required
  answers never change.
* Verification (P5) uses a contact detail ALREADY on the enquiry; neither
  method proves legal identity or parental authority.
* Old and new values are kept nowhere: not in the request, the history, the
  audit log or a log line (P10). Only the names of corrected fields are kept.
  Database backups taken earlier may still hold old values.
* At most one open (unverified or verified) request per enquiry (P9).
* Nothing is deleted, merged or expires. Retention: none approved.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status

from apps.adminconsole.api import ApiError, RecordedRefusal
from apps.audit import actions
from apps.audit.service import record

from . import admin_api
from .admin_actions import _conflict, _history, _invalid, _locked, _no_change, _only
from .models import (
    DeclineReason,
    EnquiryEventKind,
    Form,
    PrivacyChannel,
    PrivacyReason,
    PrivacyRequest,
    PrivacyRequester,
    PrivacyStatus,
    Submission,
    VerificationMethod,
)
from .serializers import (
    FORM_SERIALIZERS,
    _email_field,
    clean_text,
    normalise_mobile,
    validate_person_name,
)

NOTE_MAX = 500
VALUE_MAX = 300  # longer input is refused before it is cleaned
OPEN = (PrivacyStatus.UNVERIFIED, PrivacyStatus.VERIFIED)
RETENTION_MESSAGE = admin_api.RETENTION_MESSAGE

#: Stored field -> the public form's own field, for each form (P1).
CORRECTABLE_SOURCES: dict[str, dict[str, str]] = {
    Form.CONTACT: {"name": "name", "mobile": "mobile", "email": "email"},
    Form.STUDENT_ENQUIRY: {
        "name": "guardian_name",
        "mobile": "guardian_mobile",
        "email": "guardian_email",
        "student_name": "student_name",
    },
    Form.PARENT_ENQUIRY: {
        "name": "parent_name",
        "mobile": "mobile",
        "email": "email",
        "student_name": "student_name",
    },
    Form.COURSE_ENQUIRY: {"name": "name", "mobile": "mobile", "email": "email"},
    Form.CLASS_ENQUIRY: {"name": "name", "mobile": "mobile", "email": "email"},
    Form.CALLBACK_REQUEST: {"name": "name", "mobile": "mobile"},
}
CORRECTABLE = ("name", "mobile", "email", "student_name")
_SERIALIZER_FOR_FORM = {serializer.form: serializer for serializer in FORM_SERIALIZERS.values()}


def correctable_fields(form: str) -> list[dict]:
    """The fields of this form that may be corrected, with the form's own
    rule on whether each is required (read from the public form)."""
    form_fields = _SERIALIZER_FOR_FORM[form]().fields
    labels = dict(admin_api.FORM_FIELDS[form])
    return [
        {"field": field, "label": labels[field], "required": form_fields[source].required}
        for field, source in CORRECTABLE_SOURCES[form].items()
    ]


def _clean_value(field: str, value, required: bool) -> str:
    if not isinstance(value, str):
        raise serializers.ValidationError("Not a valid value.")
    if len(value) > VALUE_MAX:
        raise serializers.ValidationError("This is too long.")
    if field in ("name", "student_name"):
        return validate_person_name(value, required=required)
    if field == "mobile":
        return normalise_mobile(value, required=required)
    cleaned = _email_field(required=required).run_validation(value.strip())
    return (cleaned or "").strip().lower()


def emptiable_answers(submission: Submission) -> list[dict]:
    """Optional additional answers that still hold a value (FM-5): these may be emptied."""
    return [
        {"field": key, "label": answer.get("label") or key, "required": False, "emptyOnly": True}
        for key, answer in (submission.extra_answers or {}).items()
        if isinstance(answer, dict)
        and not answer.get("required")
        and not answer.get("emptied")
        and answer.get("value") not in (None, "")
    ]


def _emptied(answer: dict) -> dict:
    """The answer without its value: label, type and required flag stay."""
    kept = {k: answer[k] for k in ("label", "type", "required") if k in answer}
    if "choiceLabel" in answer:
        kept["choiceLabel"] = ""  # the shown choice would repeat the answer
    return {**kept, "value": "", "emptied": True}


def verification_methods(submission: Submission) -> list[dict]:
    """Only methods that use a contact detail already on the enquiry (P5)."""
    available = []
    if submission.email:
        available.append(VerificationMethod.EMAIL_ON_RECORD)
    if submission.mobile:
        available.append(VerificationMethod.MOBILE_ON_RECORD)
    return [{"value": m.value, "label": m.label} for m in available]


def _choices(enum) -> list[dict]:
    return [{"value": v, "label": label} for v, label in enum.choices]


def privacy_section(submission: Submission) -> dict:
    """The privacy part of the enquiry detail (authorised staff only)."""
    requests = submission.privacy_requests.select_related("source").order_by("recorded_at", "id")
    return {
        "requests": [_request_payload(r) for r in requests],
        "hasOpenRequest": any(r.status in OPEN for r in requests),
        "correctable": [*correctable_fields(submission.form), *emptiable_answers(submission)],
        "verificationMethods": verification_methods(submission),
        "choices": {
            "requester": _choices(PrivacyRequester),
            "channel": _choices(PrivacyChannel),
            "reason": _choices(PrivacyReason),
            "declineReason": _choices(DeclineReason),
        },
        "retention": RETENTION_MESSAGE,
    }


def _label(enum, value: str) -> str | None:
    return enum(value).label if value in enum.values else None


def _request_payload(r: PrivacyRequest) -> dict:
    def when(value):
        return value.isoformat() if value else None

    return {
        "id": r.pk,
        "status": r.status,
        "statusLabel": _label(PrivacyStatus, r.status),
        "requester": r.requester,
        "requesterLabel": _label(PrivacyRequester, r.requester),
        "channel": r.channel,
        "channelLabel": _label(PrivacyChannel, r.channel),
        "sourceReference": r.source.reference if r.source_id else None,
        "reason": r.reason,
        "reasonLabel": _label(PrivacyReason, r.reason),
        "note": r.note,
        "recordedBy": r.recorded_by_email or None,
        "recordedAt": when(r.recorded_at),
        "verificationMethod": r.verification_method or None,
        "verificationMethodLabel": _label(VerificationMethod, r.verification_method),
        "verifiedBy": r.verified_by_email or None,
        "verifiedAt": when(r.verified_at),
        "completedBy": r.completed_by_email or None,
        "completedAt": when(r.completed_at),
        "correctedFields": r.corrected_fields,
        "declineReason": r.decline_reason or None,
        "declineReasonLabel": _label(DeclineReason, r.decline_reason),
        "declinedBy": r.declined_by_email or None,
        "declinedAt": when(r.declined_at),
    }


def _audit(request, action: str, submission: Submission, reason: str = "", fields=()) -> None:
    record(action, request=request, target=submission, reason=reason, changed_fields=fields)


def _choice(body: dict, key: str, enum, message: str) -> str:
    value = body.get(key)
    if not isinstance(value, str) or value not in enum.values:
        raise _invalid({key: message})
    return value


def _state_conflict(r: PrivacyRequest) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "request_state",
        "This privacy request has changed meanwhile. Reload the enquiry to see its status.",
        requestStatus=r.status,
    )


def _locked_request(submission: Submission, request_id: int) -> PrivacyRequest:
    try:
        return PrivacyRequest.objects.select_for_update().get(pk=request_id, submission=submission)
    except PrivacyRequest.DoesNotExist:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.") from None


def _result(reference: str) -> dict:
    return admin_api.detail_payload(admin_api.get_by_reference(reference))


# --- record ------------------------------------------------------------------------------------


def record_request(request, reference: str, body: dict) -> dict:
    _only(body, {"requester", "channel", "sourceReference", "reason", "note"})
    requester = _choice(body, "requester", PrivacyRequester, "Choose who made the request.")
    channel = _choice(body, "channel", PrivacyChannel, "Choose how the request arrived.")
    reason = _choice(body, "reason", PrivacyReason, "Choose a reason.")
    note = body.get("note", "")
    if note is None:
        note = ""
    if not isinstance(note, str) or len(note) > NOTE_MAX * 2:
        raise _invalid({"note": f"Use no more than {NOTE_MAX} characters."})
    note = clean_text(note, multiline=True)
    if len(note) > NOTE_MAX:
        raise _invalid({"note": f"Use no more than {NOTE_MAX} characters."})
    source_ref = body.get("sourceReference")
    if channel == PrivacyChannel.GENERAL_CONTACT:
        if not isinstance(source_ref, str) or not admin_api.REFERENCE_PATTERN.match(
            source_ref.strip().upper()
        ):
            raise _invalid({"sourceReference": "Give the General Contact enquiry's reference."})
        source_ref = source_ref.strip().upper()
    elif source_ref not in (None, ""):
        raise _invalid({"sourceReference": "Only a General Contact enquiry can be the source."})
    with transaction.atomic():
        submission = _locked(reference, None)
        source = None
        if channel == PrivacyChannel.GENERAL_CONTACT:
            source = Submission.objects.filter(reference=source_ref, form=Form.CONTACT).first()
            if source is None:
                raise _invalid(
                    {"sourceReference": "No General Contact enquiry has this reference."}
                )
        if submission.privacy_requests.filter(status__in=OPEN).exists():
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "open_request_exists",
                "This enquiry already has an open privacy request. Finish or decline it first.",
            )
        PrivacyRequest.objects.create(
            submission=submission,
            requester=requester,
            channel=channel,
            source=source,
            reason=reason,
            note=note,
            recorded_by=request.user,
            recorded_by_email=request.user.email[:254],
        )
        _history(submission, request.user, EnquiryEventKind.PRIVACY_RECORDED, to_value=reason)
        _audit(request, actions.PRIVACY_REQUEST_RECORDED, submission, reason)
    return _result(reference)


# --- verify and decline -----------------------------------------------------------------------


def verify_request(request, reference: str, request_id: int, body: dict) -> dict:
    _only(body, {"method"})
    method = _choice(body, "method", VerificationMethod, "Choose how the request was verified.")
    with transaction.atomic():
        submission = _locked(reference, None)
        privacy = _locked_request(submission, request_id)
        if privacy.status != PrivacyStatus.UNVERIFIED:
            raise _state_conflict(privacy)
        if method not in {m["value"] for m in verification_methods(submission)}:
            raise _invalid(
                {"method": "This enquiry has no such contact detail on record to verify with."}
            )
        privacy.status = PrivacyStatus.VERIFIED
        privacy.verification_method = method
        privacy.verified_by = request.user
        privacy.verified_by_email = request.user.email[:254]
        privacy.verified_at = timezone.now()
        privacy.save()
        _history(submission, request.user, EnquiryEventKind.PRIVACY_VERIFIED, to_value=method)
        _audit(request, actions.PRIVACY_REQUEST_VERIFIED, submission, method)
    return _result(reference)


def decline_request(request, reference: str, request_id: int, body: dict) -> dict:
    _only(body, {"reason"})
    reason = _choice(body, "reason", DeclineReason, "Choose why the request is declined.")
    with transaction.atomic():
        submission = _locked(reference, None)
        privacy = _locked_request(submission, request_id)
        if privacy.status not in OPEN:
            raise _state_conflict(privacy)
        privacy.status = PrivacyStatus.DECLINED
        privacy.decline_reason = reason
        privacy.declined_by = request.user
        privacy.declined_by_email = request.user.email[:254]
        privacy.declined_at = timezone.now()
        privacy.save()
        _history(submission, request.user, EnquiryEventKind.PRIVACY_DECLINED, to_value=reason)
        _audit(request, actions.PRIVACY_REQUEST_DECLINED, submission, reason)
    return _result(reference)


# --- apply the correction ---------------------------------------------------------------------


def apply_correction(request, reference: str, request_id: int, body: dict) -> dict:
    _only(body, {"changes", "lockVersion"})
    changes = body.get("changes")
    if not isinstance(changes, dict) or not changes:
        raise _invalid({"changes": "Give at least one corrected detail."})
    expected = body.get("lockVersion")
    if isinstance(expected, bool) or not isinstance(expected, int) or expected < 1:
        raise _invalid({"lockVersion": "Give the version of the enquiry you are changing."})
    with transaction.atomic():
        submission = _locked(reference, None)
        privacy = _locked_request(submission, request_id)
        if privacy.status != PrivacyStatus.VERIFIED:
            if privacy.status == PrivacyStatus.UNVERIFIED:
                raise ApiError(
                    status.HTTP_409_CONFLICT,
                    "not_verified",
                    "Verify the privacy request before correcting any details.",
                )
            raise _state_conflict(privacy)
        if privacy.verified_by_id == request.user.pk:
            raise RecordedRefusal(
                status.HTTP_403_FORBIDDEN,
                "second_person_required",
                "You verified this request, so a different person must apply the correction.",
                audit={
                    "action": actions.PRIVACY_CORRECTION_REFUSED,
                    "reason": "same_person_verified",
                    "target": submission,
                },
            )
        if expected != submission.lock_version:
            raise _conflict(submission.lock_version)
        allowed = {f["field"]: f["required"] for f in correctable_fields(submission.form)}
        emptiable = {f["field"] for f in emptiable_answers(submission)}
        errors: dict[str, str] = {}
        cleaned: dict[str, str] = {}
        emptied: list[str] = []
        for field, value in changes.items():
            if field in emptiable:
                if value != "":
                    errors[field] = "An additional answer can only be emptied."
                else:
                    emptied.append(field)
                continue
            if field not in allowed:
                errors[str(field)[:32]] = "This detail cannot be corrected."
                continue
            try:
                cleaned[field] = _clean_value(field, value, allowed[field])
            except serializers.ValidationError as error:
                errors[field] = str(error.detail[0]) if error.detail else "Not a valid value."
        if errors:
            raise _invalid(errors)
        corrected = sorted(f for f, v in cleaned.items() if getattr(submission, f) != v)
        changed = sorted([*corrected, *emptied])
        if not changed:
            raise _no_change("These details are already recorded.")
        for field in corrected:
            setattr(submission, field, cleaned[field])
        updated = [*corrected, "lock_version"]
        if emptied:
            answers = dict(submission.extra_answers)
            for key in emptied:
                answers[key] = _emptied(answers[key])
            submission.extra_answers = answers
            updated.append("extra_answers")
        submission.lock_version += 1
        submission.save(update_fields=updated)
        privacy.status = PrivacyStatus.COMPLETED
        privacy.completed_by = request.user
        privacy.completed_by_email = request.user.email[:254]
        privacy.completed_at = timezone.now()
        privacy.corrected_fields = changed
        privacy.save()
        _history(submission, request.user, EnquiryEventKind.CORRECTED, fields=changed)
        _audit(request, actions.DETAILS_CORRECTED, submission, "privacy_request", changed)
    return _result(reference)
