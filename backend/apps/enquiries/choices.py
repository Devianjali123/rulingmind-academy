"""Where every drop-down choice of the six forms comes from (Stage 4A-3).

Three kinds (owner decisions D5 and D6, 2026-12-21):

* Fixed in code: class (6–12) and "I am" (it carries the 18-or-older rule).
* From the verified academic records: board, subject and course, plus
  "Not sure yet". A record counts only when it, and every record it depends
  on, is active and its availability is "available". Nothing is assumed:
  with no such records the only choice is "Not sure yet".
* Managed in the CMS (Stage 4A-4): contact topic, callback time and callback
  topic. Only the visible choices of the PUBLISHED form page count; until a
  page with that form is published, the starting lists below are used.

The value submitted is always a key, checked here on the server; the label
shown at the time is stored with the submission (``choice_labels``).
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.academics import models as academics

from .models import CLASS_PROGRAMME, ContactCategory, ContactRole

#: "Not sure yet". Academic keys use only a-z, 0-9 and hyphens, so a value
#: with an underscore can never clash with a record.
NOT_SURE = "not_sure"
NOT_SURE_LABEL = "Not sure yet"

CLASSES: tuple[tuple[int, str], ...] = tuple((n, f"Class {n}") for n in sorted(CLASS_PROGRAMME))
ROLES: tuple[tuple[str, str], ...] = tuple(ContactRole.choices)

#: Starting lists, used until the form page is published (and as the first
#: draft of the CMS lists). Neutral wording only: no times, days or services
#: are promised.
CONTACT_TOPICS: tuple[tuple[str, str], ...] = tuple(ContactCategory.choices)
CALLBACK_TIMES: tuple[tuple[str, str], ...] = (
    ("morning", "Morning"),
    ("afternoon", "Afternoon"),
    ("evening", "Evening"),
    ("any_time", "Any time"),
)
CALLBACK_TOPICS: tuple[tuple[str, str], ...] = (
    ("general", "General question"),
    ("admissions", "Admissions"),
    ("programmes", "Programmes and subjects"),
    ("other", "Other"),
)

STARTING_LISTS = {
    ("contact", "category"): CONTACT_TOPICS,
    ("callback-request", "preferred_time"): CALLBACK_TIMES,
    ("callback-request", "topic"): CALLBACK_TOPICS,
}

_AVAILABLE = academics.Availability.AVAILABLE


def managed(form: str, field: str) -> tuple[tuple[str, str], ...]:
    """(value, label) of the choices people may pick, in order.

    ``form`` is the CMS/API form name (for example "callback-request")."""
    from apps.cms.form_wording import form_sections, list_for
    from apps.cms.models import Page

    name = list_for(form, field)
    pages = (
        Page.objects.filter(kind=Page.Kind.FORM, published_revision__isnull=False)
        .select_related("published_revision")
        .order_by("id")
    )
    for page in pages:
        for _index, content in form_sections(page.published_revision.content):
            if content.get("form") == form:
                return tuple(
                    (item["value"], item["label"])
                    for item in content.get(name, [])
                    if item.get("visible")
                )
    return STARTING_LISTS[(form, field)]


@dataclass(frozen=True)
class Option:
    value: str
    label: str


def _with_not_sure(options: list[Option]) -> list[Option]:
    return [*options, Option(NOT_SURE, NOT_SURE_LABEL)]


def boards_for_class(number: int) -> list[Option]:
    rows = (
        academics.ClassBoard.objects.filter(
            class_level__number=number,
            class_level__is_active=True,
            board__is_active=True,
            is_active=True,
            status=_AVAILABLE,
        )
        .select_related("board")
        .order_by("sort_order", "board__sort_order", "board__id")
    )
    return _with_not_sure([Option(row.board.key, row.board.name) for row in rows])


def subjects_for_class(number: int) -> list[Option]:
    rows = (
        academics.ClassSubject.objects.filter(
            class_level__number=number,
            class_level__is_active=True,
            subject__is_active=True,
            is_active=True,
            status=_AVAILABLE,
        )
        .select_related("subject")
        .order_by("sort_order", "subject__sort_order", "subject__id")
    )
    return _with_not_sure([Option(row.subject.key, row.subject.name) for row in rows])


def _available_offerings():
    return academics.Offering.objects.filter(
        is_active=True,
        status=_AVAILABLE,
        class_level__is_active=True,
        board__is_active=True,
        subject__is_active=True,
    )


def courses(number: int | None = None) -> list[Option]:
    """Active courses covering at least one available offering (of the class)."""
    offerings = _available_offerings()
    if number is not None:
        offerings = offerings.filter(class_level__number=number)
    covered = academics.CourseOffering.objects.filter(offering__in=offerings).values("course_id")
    rows = academics.Course.objects.filter(is_active=True, id__in=covered).order_by(
        "sort_order", "id"
    )
    return _with_not_sure([Option(row.key, row.name) for row in rows])


def course_classes() -> dict[str, list[int]]:
    """For each offered course, the classes it covers (for the form page)."""
    result: dict[str, set[int]] = {}
    links = academics.CourseOffering.objects.filter(
        offering__in=_available_offerings(), course__is_active=True
    ).values_list("course__key", "offering__class_level__number")
    for key, number in links:
        result.setdefault(key, set()).add(number)
    return {key: sorted(numbers) for key, numbers in result.items()}


def label_for(options, value) -> str | None:
    """The label of ``value`` among ``options`` (Option list or pairs), else None."""
    for option in options:
        key, label = (option.value, option.label) if isinstance(option, Option) else option
        if str(key) == str(value):
            return label
    return None


def public_options() -> dict:
    """Every choice of the six forms, for the form pages (only while enabled)."""
    from . import fields_runtime

    def pairs(options) -> list[dict]:
        return [{"value": str(value), "label": label} for value, label in options]

    def records(options: list[Option]) -> list[dict]:
        return [{"value": o.value, "label": o.label} for o in options]

    numbers = [number for number, _label in CLASSES]
    return {
        "notSure": {"value": NOT_SURE, "label": NOT_SURE_LABEL},
        "classes": pairs(CLASSES),
        "roles": pairs(ROLES),
        "contactTopics": pairs(managed("contact", "category")),
        "callbackTimes": pairs(managed("callback-request", "preferred_time")),
        "callbackTopics": pairs(managed("callback-request", "topic")),
        "boards": {str(n): records(boards_for_class(n)) for n in numbers},
        "subjects": {str(n): records(subjects_for_class(n)) for n in numbers},
        "courses": records(courses()),
        "courseClasses": course_classes(),
        # Form Field Manager (FM-3): published field lists only, never drafts.
        "fields": fields_runtime.public_fields(),
    }
