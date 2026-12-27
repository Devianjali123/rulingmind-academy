"""Enquiry handling for the Admin Console (Stage 4B-2): reading only.

Owner decisions E1-E14 (2026-12-22) applied here:

* only accounts holding ``enquiries.view_submission`` (Super Admin, Enquiry
  Manager) reach these endpoints; the check is on the server for every
  request (``required_perm``);
* the list never carries mobile numbers, email addresses, messages, student
  names, notes or history (E10); those are on the detail only;
* search terms are accepted only in a POST body, never in the address (E14);
* possible duplicates are found by exact mobile or email match and only
  shown, never merged (E6);
* every detail view is written to the audit log with the reference only:
  no field values, search terms or IP addresses (E11);
* nothing here changes, deletes or exports an enquiry (E8, E9).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from django.db.models import BooleanField, Count, Exists, ExpressionWrapper, OuterRef, Q
from django.utils import timezone
from rest_framework import serializers, status

from apps.accounts import roles
from apps.accounts.models import User
from apps.adminconsole.api import ApiError

from .models import (
    ContactCategory,
    ContactRole,
    EnquiryEventKind,
    Form,
    Programme,
    Submission,
    SubmissionStatus,
)
from .serializers import normalise_mobile

#: Shown exactly until the owner approves a retention policy (decision E7).
RETENTION_MESSAGE = "No retention period approved. Nothing is deleted automatically."
PAGE_SIZE = 25
SEARCH_MIN, SEARCH_MAX = 2, 100
POSSIBLE_DUPLICATES_SHOWN = 20
REFERENCE_PATTERN = re.compile(r"^[A-Z]{3}-[A-Z2-9]{8}$")
SORTS = {"newest": ("-created_at", "-id"), "oldest": ("created_at", "id")}
FILTER_KEYS = {"form", "status", "assigned", "duplicates", "from", "to", "sort", "page"}
SEARCH_KEY = "q"


# --- who may be assigned -----------------------------------------------------------------------


def enquiry_role_names() -> list[str]:
    return [role.name for role in roles.ROLES if roles.VIEW_ENQUIRIES in role.permissions]


def assignable_staff():
    """Active staff accounts whose role may view enquiries (decision E4)."""
    return (
        User.objects.filter(
            is_active=True,
            is_staff=True,
            role=User.Role.STAFF,
            groups__name__in=enquiry_role_names(),
        )
        .distinct()
        .order_by("first_name", "last_name", "email")
    )


def staff_payload(user: User | None, *, email: bool = False) -> dict | None:
    if user is None:
        return None
    body = {"id": user.pk, "name": user.get_full_name() or user.email}
    if email:
        body["email"] = user.email
    return body


# --- duplicates --------------------------------------------------------------------------------


def _same(field: str):
    return (
        Submission.objects.filter(**{field: OuterRef(field)})
        .exclude(**{field: ""})
        .exclude(pk=OuterRef("pk"))
    )


def with_duplicate_flag(qs):
    return qs.annotate(
        possible_duplicate=ExpressionWrapper(
            Q(Exists(_same("mobile"))) | Q(Exists(_same("email"))), output_field=BooleanField()
        ),
    )


def possible_duplicates_of(submission: Submission):
    match = Q()
    if submission.mobile:
        match |= Q(mobile=submission.mobile)
    if submission.email:
        match |= Q(email=submission.email)
    if not match:
        return Submission.objects.none()
    return Submission.objects.filter(match).exclude(pk=submission.pk).order_by("-created_at", "-id")


# --- the list query ----------------------------------------------------------------------------


def _invalid(fields: dict[str, str]) -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the filters.",
        fields={name: [message] for name, message in fields.items()},
    )


def _date(value, name: str, errors: dict) -> date | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        errors[name] = "Use a date written as YYYY-MM-DD."
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        errors[name] = "Use a real date."
        return None


def _day_start(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min))


def parse_query(params: dict, *, user: User, allow_search: bool) -> dict:
    """Check every filter; refuse anything unknown or malformed (400)."""
    allowed = FILTER_KEYS | ({SEARCH_KEY} if allow_search else set())
    if not allow_search and SEARCH_KEY in params:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "search_not_allowed_in_address",
            "Search terms cannot be sent in the address. Use the search request instead.",
        )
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

    query: dict = {}
    form = text("form")
    if form and form not in Form.values:
        errors["form"] = "Not a known form."
    query["form"] = form
    state = text("status")
    if state and state not in SubmissionStatus.values:
        errors["status"] = "Not a known status."
    query["status"] = state
    assigned = text("assigned")
    if assigned in ("", "me", "none"):
        query["assigned"] = assigned
    elif assigned.isdigit() and int(assigned) > 0 and len(assigned) <= 10:
        query["assigned"] = int(assigned)
    else:
        errors["assigned"] = "Use me, none or a staff account number."
    duplicates = text("duplicates")
    if duplicates and duplicates not in ("possible", "marked"):
        errors["duplicates"] = "Use possible or marked."
    query["duplicates"] = duplicates
    start, end = _date(params.get("from"), "from", errors), _date(params.get("to"), "to", errors)
    if start and end and end < start:
        errors["to"] = "The end date is before the start date."
    query["from"], query["to"] = start, end
    sort = text("sort") or "newest"
    if sort not in SORTS:
        errors["sort"] = "Use newest or oldest."
    query["sort"] = sort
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
    query["user"] = user
    return query


def _search(q: str) -> Q:
    """Reference, name, mobile number or email address (exact for contacts)."""
    match = Q(reference__icontains=q) | Q(name__icontains=q)
    try:
        match |= Q(mobile=normalise_mobile(q, required=False))
    except serializers.ValidationError:
        pass
    if "@" in q:
        match |= Q(email=q)
    return match


def filtered(query: dict):
    qs = with_duplicate_flag(Submission.objects.select_related("assigned_to", "duplicate_of"))
    if query["form"]:
        qs = qs.filter(form=query["form"])
    if query["status"]:
        qs = qs.filter(status=query["status"])
    assigned = query["assigned"]
    if assigned == "me":
        qs = qs.filter(assigned_to=query["user"])
    elif assigned == "none":
        qs = qs.filter(assigned_to__isnull=True)
    elif assigned:
        qs = qs.filter(assigned_to_id=assigned)
    if query["duplicates"] == "possible":
        qs = qs.filter(possible_duplicate=True)
    elif query["duplicates"] == "marked":
        qs = qs.filter(duplicate_of__isnull=False)
    if query["from"]:
        qs = qs.filter(created_at__gte=_day_start(query["from"]))
    if query["to"]:
        qs = qs.filter(created_at__lt=_day_start(query["to"] + timedelta(days=1)))
    if query["q"]:
        qs = qs.filter(_search(query["q"]))
    return qs.order_by(*SORTS[query["sort"]])


def list_payload(query: dict) -> dict:
    qs = filtered(query)
    total = qs.count()
    pages = max(1, -(-total // PAGE_SIZE))
    if query["page"] > pages:
        raise _invalid({"page": f"There are only {pages} page(s)."})
    start = (query["page"] - 1) * PAGE_SIZE
    return {
        "results": [row_payload(s) for s in qs[start : start + PAGE_SIZE]],
        "page": query["page"],
        "pages": pages,
        "pageSize": PAGE_SIZE,
        "total": total,
        "sort": query["sort"],
    }


def is_privacy_request(submission: Submission) -> bool:
    return submission.form == Form.CONTACT and submission.topic == ContactCategory.PRIVACY


def row_payload(s: Submission) -> dict:
    """One list row. No mobile, email, message, student name, notes or history."""
    return {
        "reference": s.reference,
        "form": s.form,
        "formLabel": Form(s.form).label,
        "name": s.name,
        "studentClass": s.student_class,
        "status": s.status,
        "statusLabel": SubmissionStatus(s.status).label,
        "assignedTo": staff_payload(s.assigned_to),
        "receivedAt": s.created_at.isoformat(),
        "possibleDuplicate": bool(getattr(s, "possible_duplicate", False)),
        "duplicateOf": s.duplicate_of.reference if s.duplicate_of_id else None,
        "privacyRequest": is_privacy_request(s),
    }


# --- the overview ------------------------------------------------------------------------------


def overview_payload(user: User) -> dict:
    by_status = dict(
        Submission.objects.values_list("status").annotate(n=Count("id")).values_list("status", "n")
    )
    by_form = dict(
        Submission.objects.values_list("form").annotate(n=Count("id")).values_list("form", "n")
    )
    return {
        "total": Submission.objects.count(),
        "byStatus": [
            {"status": value, "label": label, "count": by_status.get(value, 0)}
            for value, label in SubmissionStatus.choices
        ],
        # Both include closed enquiries (owner decision 2026-12-22); the
        # active (new + in progress) and closed parts are given as well.
        "unassigned": _split(Submission.objects.filter(assigned_to__isnull=True)),
        "assignedToMe": _split(Submission.objects.filter(assigned_to=user)),
        "byForm": [
            {"form": value, "label": label, "count": by_form.get(value, 0)}
            for value, label in Form.choices
        ],
        "staff": [staff_payload(u) for u in assignable_staff()],
        "forms": [{"value": v, "label": label} for v, label in Form.choices],
        "statuses": [{"value": v, "label": label} for v, label in SubmissionStatus.choices],
        "retention": {"approved": False, "message": RETENTION_MESSAGE},
    }


def _split(qs) -> dict:
    closed = qs.filter(status=SubmissionStatus.CLOSED).count()
    total = qs.count()
    return {"total": total, "active": total - closed, "closed": closed}


# --- the detail --------------------------------------------------------------------------------

_GUARDIAN = "Parent or guardian name"
#: (field, label) in the order each form asks for them; only these are shown.
FORM_FIELDS: dict[str, tuple[tuple[str, str], ...]] = {
    Form.CONTACT: (
        ("name", "Name"),
        ("role", "I am"),
        ("email", "Email address"),
        ("mobile", "Mobile number"),
        ("topic", "Topic"),
        ("message", "Message"),
    ),
    Form.STUDENT_ENQUIRY: (
        ("student_name", "Student name"),
        ("student_class", "Class"),
        ("programme", "Programme"),
        ("board", "Board"),
        ("subject", "Subject"),
        ("message", "Message"),
        ("name", _GUARDIAN),
        ("mobile", "Parent or guardian mobile number"),
        ("email", "Parent or guardian email address"),
    ),
    Form.PARENT_ENQUIRY: (
        ("name", _GUARDIAN),
        ("mobile", "Mobile number"),
        ("email", "Email address"),
        ("student_name", "Student name"),
        ("student_class", "Class"),
        ("programme", "Programme"),
        ("board", "Board"),
        ("subject", "Subject"),
        ("message", "Message"),
    ),
    Form.COURSE_ENQUIRY: (
        ("name", "Name"),
        ("role", "I am"),
        ("mobile", "Mobile number"),
        ("email", "Email address"),
        ("course", "Course"),
        ("student_class", "Class"),
        ("programme", "Programme"),
        ("message", "Message"),
    ),
    Form.CLASS_ENQUIRY: (
        ("name", "Name"),
        ("role", "I am"),
        ("mobile", "Mobile number"),
        ("email", "Email address"),
        ("student_class", "Class"),
        ("programme", "Programme"),
        ("board", "Board"),
        ("message", "Message"),
    ),
    Form.CALLBACK_REQUEST: (
        ("name", "Name"),
        ("mobile", "Mobile number"),
        ("preferred_time", "Preferred time"),
        ("student_class", "Class"),
        ("programme", "Programme"),
        ("topic", "Topic"),
    ),
}


def _label_key(s: Submission, field: str) -> str:
    """Where the label shown to the person was recorded (choice_labels key):
    General Contact records its topic under the form's own name, "category"."""
    return "category" if field == "topic" and s.form == Form.CONTACT else field


def _display(s: Submission, field: str, value) -> str | None:
    if value in ("", None):
        return None
    if field == "student_class":
        return f"Class {value}"
    if field == "programme":
        return Programme(value).label if value in Programme.values else str(value)
    if field == "role":
        return ContactRole(value).label if value in ContactRole.values else str(value)
    labels = s.choice_labels if isinstance(s.choice_labels, dict) else {}
    if labels.get(_label_key(s, field)):
        return str(labels[_label_key(s, field)])
    if field == "topic" and s.form == Form.CONTACT and value in ContactCategory.values:
        return ContactCategory(value).label
    return None


def field_payload(s: Submission) -> list[dict]:
    rows = []
    for field, label in FORM_FIELDS[s.form]:
        value = getattr(s, field)
        rows.append(
            {
                "key": field,
                "label": label,
                "value": "" if value is None else value,
                "display": _display(s, field, value),
            }
        )
    return rows


def _brief(s: Submission) -> dict:
    return {
        "reference": s.reference,
        "formLabel": Form(s.form).label,
        "status": s.status,
        "statusLabel": SubmissionStatus(s.status).label,
        "receivedAt": s.created_at.isoformat(),
    }


FIELD_SET = re.compile(r"^p(\d{1,9})-r(\d{1,9})$")


def _sent_order(s: Submission) -> list[str]:
    """The field order of the published version the enquiry was sent with (MySQL keeps
    the keys of a JSON object in its own order, not the order they were sent in).
    Published versions are always kept (apps.cms.services.prune_revisions)."""
    from apps.cms.form_wording import form_sections
    from apps.cms.models import PageRevision

    from .serializers import CMS_FORM

    found = FIELD_SET.match(s.field_set or "")
    if not found:
        return []
    content = (
        PageRevision.objects.filter(page_id=int(found[1]), number=int(found[2]))
        .values_list("content", flat=True)
        .first()
    )
    for _index, section in form_sections(content or {}):
        if section.get("form") == CMS_FORM.get(s.form):
            return [i.get("field") for i in section.get("fields") or [] if isinstance(i, dict)]
    return []


def additional_answers(s: Submission) -> list[dict]:
    """Answers to the form's additional fields (Form Field Manager FM-5), as sent: with
    the label, type and required flag saved WITH each answer, so a later rename,
    reorder or switch-off of the field never changes what an answer means. An answer
    emptied by a privacy request keeps its label and type, never its value. In the
    order of the form they were sent with (else by key)."""
    stored = s.extra_answers or {}
    if not stored:
        return []
    order = {key: n for n, key in enumerate(_sent_order(s))}
    found = []
    for key in sorted(stored, key=lambda k: (order.get(k, len(order)), k)):
        answer = stored[key]
        if not isinstance(answer, dict):
            continue
        found.append(
            {
                "field": key,
                "label": answer.get("label") or key,
                "type": answer.get("type", ""),
                "required": bool(answer.get("required")),
                "value": answer.get("value"),
                "choiceLabel": answer.get("choiceLabel", ""),
                "emptied": bool(answer.get("emptied")),
            }
        )
    return found


def detail_payload(s: Submission) -> dict:
    matches = possible_duplicates_of(s)
    shown = list(matches[:POSSIBLE_DUPLICATES_SHOWN])
    kinds = dict(EnquiryEventKind.choices)
    return {
        "reference": s.reference,
        "form": s.form,
        "formLabel": Form(s.form).label,
        "status": s.status,
        "statusLabel": SubmissionStatus(s.status).label,
        "receivedAt": s.created_at.isoformat(),
        "assignedTo": staff_payload(s.assigned_to, email=True),
        "lockVersion": s.lock_version,
        "privacyRequest": is_privacy_request(s),
        "fields": field_payload(s),
        "additionalAnswers": additional_answers(s),
        "record": {
            "formVersion": s.form_version,
            "privacyNoticeVersion": s.privacy_notice_version,
            "privacyAcknowledgedAt": s.privacy_acknowledged_at.isoformat(),
            # Which published field list the enquiry was sent with (empty: as built in code).
            "fieldSet": s.field_set,
            # Student Enquiry only. A recorded tick-box, NOT verified consent.
            "guardianConfirmed": (s.guardian_confirmed if s.form == Form.STUDENT_ENQUIRY else None),
        },
        "duplicates": {
            "duplicateOf": _brief(s.duplicate_of) if s.duplicate_of_id else None,
            "markedDuplicates": [
                _brief(d) for d in s.marked_duplicates.order_by("-created_at", "-id")
            ],
            "possible": [
                {
                    **_brief(d),
                    "matchedOn": [
                        f
                        for f in ("mobile", "email")
                        if getattr(s, f) and getattr(d, f) == getattr(s, f)
                    ],
                }
                for d in shown
            ],
            "possibleTotal": matches.count(),
        },
        "notes": [
            {
                "id": note.pk,
                "author": note.author_email or None,
                "createdAt": note.created_at.isoformat(),
                "body": note.body,
            }
            for note in s.notes.all()
        ],
        "privacy": _privacy_section(s),
        "history": [
            {
                "kind": event.kind,
                "label": kinds.get(event.kind, event.kind),
                "from": event.from_value,
                "to": event.to_value,
                "fields": event.fields,
                "actor": event.actor_email or None,
                "occurredAt": event.occurred_at.isoformat(),
            }
            for event in s.events.all()
        ],
    }


def _privacy_section(s: Submission) -> dict:
    from .admin_privacy import privacy_section  # imported late: it uses this module

    return privacy_section(s)


def get_by_reference(reference: str) -> Submission:
    if not isinstance(reference, str) or not REFERENCE_PATTERN.match(reference):
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    try:
        return Submission.objects.select_related("assigned_to", "duplicate_of").get(
            reference=reference
        )
    except Submission.DoesNotExist:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.") from None
