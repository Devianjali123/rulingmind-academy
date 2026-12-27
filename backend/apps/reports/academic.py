"""Academic reports R1–R4: completeness per class, what each class offers,
programmes and courses, batches and fees.

Read-only. Every class from 6 to 12 is always listed, whether or not anything
was entered for it. Nothing is estimated: a missing record is reported as
"not entered", never as a zero score.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from apps.academics import models as m
from apps.academics import setup
from apps.cms.models import Page
from apps.media_library.usage import references_in

from .filters import Filters

CLASSES = range(m.FIRST_CLASS, m.LAST_CLASS + 1)

# The state of one completeness item.
ENTERED, PARTLY, NOT_ENTERED, NO_PLACE = "entered", "partly", "not_entered", "no_place"
ITEM_STATES = (ENTERED, PARTLY, NOT_ENTERED, NO_PLACE)

#: "Not entered yet": no decision is recorded (unlike "Not offered", which is one).
NOT_DECIDED = "not_entered"
OFFER_STATES = (*m.Availability.values, NOT_DECIDED)

#: Batches and fees: "public" is a published batch or an approved fee.
PUBLIC, PRIVATE = "public", "private"
BATCH_FEE_STATES = (*m.Batch.Status.values, PUBLIC, PRIVATE)
COURSE_STATES = ("active", "hidden")


@dataclass
class Records:
    """Every academic record, read once (the tables are small)."""

    levels: dict[int, m.ClassLevel]  # by class number
    programmes: list[m.Programme]
    boards: list[m.Board]
    subjects: list[m.Subject]
    class_boards: dict[int, dict[int, str]]  # level id -> board id -> status
    class_subjects: dict[int, dict[int, str]]  # level id -> subject id -> status
    cells: dict[int, dict[tuple[int, int], str]]  # level id -> (board, subject) -> status
    offerings: dict[int, m.Offering]
    courses: list[m.Course]
    course_offerings: dict[int, set[int]]  # course id -> offering ids
    batches: list[m.Batch]
    fees: list[m.FeeItem]

    def offering_ids(self, course: m.Course) -> set[int]:
        return self.course_offerings.get(course.pk, set())

    def class_ids_of(self, course: m.Course) -> set[int]:
        return {self.offerings[i].class_level_id for i in self.offering_ids(course)}

    def courses_of(self, level: m.ClassLevel | None) -> list[m.Course]:
        if level is None:
            return []
        return [c for c in self.courses if level.pk in self.class_ids_of(c)]


def load() -> Records:
    def by_level(model, key):
        found: dict = defaultdict(dict)
        for row in setup.rows(model):
            found[row.class_level_id][key(row)] = row.status
        return found

    offerings = {o.pk: o for o in m.Offering.objects.all()}
    links: dict[int, set[int]] = defaultdict(set)
    for course_id, offering_id in setup.rows(m.CourseOffering).values_list(
        "course_id", "offering_id"
    ):
        links[course_id].add(offering_id)
    courses = list(m.Course.objects.all())
    for course in courses:  # the single link from before multi-subject courses
        if course.offering_id:
            links[course.pk].add(course.offering_id)
    return Records(
        levels={level.number: level for level in m.ClassLevel.objects.select_related("programme")},
        programmes=list(m.Programme.objects.all()),
        boards=list(m.Board.objects.all()),
        subjects=list(m.Subject.objects.all()),
        class_boards=by_level(m.ClassBoard, lambda r: r.board_id),
        class_subjects=by_level(m.ClassSubject, lambda r: r.subject_id),
        cells=by_level(m.Offering, lambda r: (r.board_id, r.subject_id)),
        offerings=offerings,
        courses=courses,
        course_offerings=links,
        batches=list(
            setup.rows(m.Batch).select_related("course", "academic_year", "delivery_mode")
        ),
        fees=list(m.FeeItem.objects.select_related("course", "batch")),
    )


def _offered(statuses: dict[int, str]) -> list[int]:
    """Entered for the class, and not "Not offered"."""
    return [key for key, value in statuses.items() if value != m.Availability.NOT_OFFERED]


def _share(done: int, expected: int) -> str:
    if expected and done >= expected:
        return ENTERED
    return PARTLY if done else NOT_ENTERED


def _item(key: str, label: str, state: str, **detail) -> dict:
    return {"key": key, "label": label, "state": state, "detail": detail}


def _classes(records: Records, filters: Filters) -> list[int]:
    numbers = [filters.class_number] if filters.class_number else list(CLASSES)
    if filters.programme:
        numbers = [
            n
            for n in numbers
            if n in records.levels and records.levels[n].programme_id == filters.programme
        ]
    return numbers


# --- R1: completeness of each class ------------------------------------------


def _pages_by_class():
    """Class, board and subject pages, without their large documents (except
    the class pages, whose wording, search details and images are checked)."""
    found = defaultdict(lambda: {"class": None, "board": {}, "subject": {}})
    pages = (
        Page.objects.filter(
            kind__in=(Page.Kind.CLASS, Page.Kind.BOARD, Page.Kind.SUBJECT),
            class_level__isnull=False,
        )
        .select_related("class_level", "published_revision")
        .defer("published_revision__content")
        .order_by("pk")
    )
    for page in pages:
        place = found[page.class_level.number]
        if page.kind == Page.Kind.CLASS:
            place["class"] = place["class"] or page
        elif page.kind == Page.Kind.BOARD and page.board_id:
            place["board"][page.board_id] = page
        elif page.kind == Page.Kind.SUBJECT and page.subject_id:
            place["subject"][page.subject_id] = page
    return found


def _class_page_items(page: Page | None) -> list[dict]:
    if page is None:
        return [
            _item("class_page", "Class page wording approved", NOT_ENTERED, page=False),
            _item("class_page_published", "Class page published", NOT_ENTERED, page=False),
            _item("seo", "Search title and description", NOT_ENTERED, page=False),
            _item("images", "Images on the class page", NOT_ENTERED, page=False),
        ]
    document = page.draft_content or {}
    shown = [s for s in document.get("sections", []) if s.get("visible", True)]
    approved = sum(s.get("wording") == "approved" for s in shown)
    seo = document.get("seo") or {}
    seo_done = sum(bool((seo.get(name) or "").strip()) for name in ("title", "description"))
    images = sum(1 for s in shown for _ in references_in(s.get("content")))
    published = page.published_revision_id is not None
    return [
        _item(
            "class_page",
            "Class page wording approved",
            _share(approved, len(shown)),
            page=True,
            approved=approved,
            sections=len(shown),
        ),
        _item(
            "class_page_published",
            "Class page published",
            ENTERED if published else NOT_ENTERED,
            page=True,
            unpublishedChanges=page.has_unpublished_changes if published else None,
        ),
        _item("seo", "Search title and description", _share(seo_done, 2), filled=seo_done, of=2),
        _item(
            "images", "Images on the class page", ENTERED if images else NOT_ENTERED, count=images
        ),
    ]


def _class_completeness(number: int, records: Records, pages) -> dict:
    level = records.levels.get(number)
    level_id = level.pk if level else None
    boards = records.class_boards.get(level_id, {})
    subjects = records.class_subjects.get(level_id, {})
    cells = records.cells.get(level_id, {})
    open_boards, open_subjects = _offered(boards), _offered(subjects)
    expected = {(b, s) for b in open_boards for s in open_subjects}
    decided = sum(pair in cells for pair in expected)
    described = {s.pk for s in records.subjects if s.description.strip()}
    courses = records.courses_of(level)
    course_ids = {c.pk for c in courses}
    batches = [b for b in records.batches if b.course_id in course_ids]
    batch_ids = {b.pk for b in batches}
    fees = [f for f in records.fees if f.course_id in course_ids or f.batch_id in batch_ids]
    approved_fees = sum(f.is_approved for f in fees)
    own_pages = pages.get(number, {"class": None, "board": {}, "subject": {}})
    board_pages = sum(b in own_pages["board"] for b in open_boards)
    subject_pages = sum(s in own_pages["subject"] for s in open_subjects)
    items = [
        _item(
            "programme",
            "Programme linked",
            ENTERED if level and level.programme_id else NOT_ENTERED,
            name=level.programme.name if level and level.programme_id else None,
        ),
        _item(
            "boards",
            "Boards decided",
            ENTERED if boards else NOT_ENTERED,
            byStatus=dict(Counter(boards.values())),
        ),
        _item(
            "subjects",
            "Subjects decided",
            ENTERED if subjects else NOT_ENTERED,
            byStatus=dict(Counter(subjects.values())),
        ),
        _item(
            "combinations",
            "Board and subject combinations decided",
            _share(decided, len(expected)),
            decided=decided,
            expected=len(expected),
        ),
        _item(
            "subject_descriptions",
            "Subject descriptions",
            _share(sum(s in described for s in open_subjects), len(open_subjects)),
            described=sum(s in described for s in open_subjects),
            subjects=len(open_subjects),
        ),
        _item(
            "class_subject_descriptions",
            "Subject descriptions for this class only",
            NO_PLACE,
        ),
        _item("courses", "Courses", ENTERED if courses else NOT_ENTERED, count=len(courses)),
        _item(
            "batches",
            "Batches",
            ENTERED if batches else NOT_ENTERED,
            count=len(batches),
            published=sum(b.is_published for b in batches),
        ),
        _item(
            "fees",
            "Approved fees",
            ENTERED if approved_fees else PARTLY if fees else NOT_ENTERED,
            count=len(fees),
            approved=approved_fees,
        ),
        *_class_page_items(own_pages["class"]),
        _item(
            "board_pages",
            "Board pages",
            _share(board_pages, len(open_boards)),
            made=board_pages,
            expected=len(open_boards),
        ),
        _item(
            "subject_pages",
            "Subject pages",
            _share(subject_pages, len(open_subjects)),
            made=subject_pages,
            expected=len(open_subjects),
        ),
    ]
    counted = [i for i in items if i["state"] != NO_PLACE]
    summary = Counter(i["state"] for i in counted)
    return {
        "number": number,
        "name": level.name if level else f"Class {number}",
        "isRecorded": level is not None,
        "summary": {
            "entered": summary[ENTERED],
            "partly": summary[PARTLY],
            "notEntered": summary[NOT_ENTERED],
            "counted": len(counted),
            "nothingEntered": not (summary[ENTERED] or summary[PARTLY]),
        },
        "items": items,
    }


def completeness(request, filters: Filters) -> dict:
    records, pages = load(), _pages_by_class()
    classes = [_class_completeness(n, records, pages) for n in _classes(records, filters)]
    if filters.status:
        for row in classes:
            row["items"] = [i for i in row["items"] if i["state"] == filters.status]
    return {"classes": classes}


# --- R2: subjects, boards and combinations of each class -------------------------


def _choices(items, statuses: dict[int, str], wanted: int | None, status: str | None):
    rows = []
    for item in items:
        value = statuses.get(item.pk, NOT_DECIDED)
        if (wanted and item.pk != wanted) or (status and value != status):
            continue
        rows.append({"id": item.pk, "name": item.name, "isActive": item.is_active, "status": value})
    return rows


def _class_offer(number: int, records: Records, filters: Filters) -> dict:
    level = records.levels.get(number)
    level_id = level.pk if level else None
    boards = records.class_boards.get(level_id, {})
    subjects = records.class_subjects.get(level_id, {})
    cells = records.cells.get(level_id, {})
    pairs = {(b, s) for b in _offered(boards) for s in _offered(subjects)} | set(cells)
    names_b = {b.pk: b.name for b in records.boards}
    names_s = {s.pk: s.name for s in records.subjects}
    order_b = {b.pk: n for n, b in enumerate(records.boards)}
    order_s = {s.pk: n for n, s in enumerate(records.subjects)}
    combinations = []
    for board, subject in sorted(pairs, key=lambda p: (order_b.get(p[0], 0), order_s.get(p[1], 0))):
        value = cells.get((board, subject), NOT_DECIDED)
        if (
            (filters.board and board != filters.board)
            or (filters.subject and subject != filters.subject)
            or (filters.status and value != filters.status)
        ):
            continue
        combinations.append(
            {
                "boardId": board,
                "board": names_b.get(board, ""),
                "subjectId": subject,
                "subject": names_s.get(subject, ""),
                "status": value,
            }
        )
    rows = {
        "boards": _choices(records.boards, boards, filters.board, filters.status),
        "subjects": _choices(records.subjects, subjects, filters.subject, filters.status),
    }
    return {
        "number": number,
        "name": level.name if level else f"Class {number}",
        "isRecorded": level is not None,
        **rows,
        "combinations": combinations,
        "counts": {
            "boards": dict(Counter(r["status"] for r in rows["boards"])),
            "subjects": dict(Counter(r["status"] for r in rows["subjects"])),
            "combinations": dict(Counter(r["status"] for r in combinations)),
        },
    }


def class_offer(request, filters: Filters) -> dict:
    records = load()
    classes = [_class_offer(n, records, filters) for n in _classes(records, filters)]
    totals = {kind: Counter() for kind in ("boards", "subjects", "combinations")}
    for row in classes:
        for kind, counts in row["counts"].items():
            totals[kind].update(counts)
    return {
        "classes": classes,
        "totals": {kind: dict(counts) for kind, counts in totals.items()},
        "boardsEntered": len(records.boards),
        "subjectsEntered": len(records.subjects),
    }


# --- R3: programmes and courses ----------------------------------------------


def _course_matches(course: m.Course, records: Records, filters: Filters, levels) -> bool:
    offerings = [records.offerings[i] for i in records.offering_ids(course)]
    if filters.class_number or filters.programme:
        if not any(o.class_level_id in levels for o in offerings):
            return False
    if filters.board and not any(o.board_id == filters.board for o in offerings):
        return False
    if filters.subject and not any(o.subject_id == filters.subject for o in offerings):
        return False
    if filters.status == "active" and not course.is_active:
        return False
    return not (filters.status == "hidden" and course.is_active)


def _course_row(course: m.Course, records: Records) -> dict:
    offerings = [records.offerings[i] for i in sorted(records.offering_ids(course))]
    numbers = {lv.pk: lv.number for lv in records.levels.values()}
    names_b = {b.pk: b.name for b in records.boards}
    names_s = {s.pk: s.name for s in records.subjects}
    batches = [b for b in records.batches if b.course_id == course.pk]
    batch_ids = {b.pk for b in batches}
    fees = [f for f in records.fees if f.course_id == course.pk or f.batch_id in batch_ids]
    return {
        "id": course.pk,
        "name": course.name,
        "key": course.key,
        "isActive": course.is_active,
        "classes": sorted(
            {numbers[o.class_level_id] for o in offerings if o.class_level_id in numbers}
        ),
        "boards": sorted({names_b.get(o.board_id, "") for o in offerings}),
        "subjects": sorted({names_s.get(o.subject_id, "") for o in offerings}),
        "combinations": len(offerings),
        "batches": len(batches),
        "publishedBatches": sum(b.is_published for b in batches),
        "fees": len(fees),
        "approvedFees": sum(f.is_approved for f in fees),
    }


def programmes_courses(request, filters: Filters) -> dict:
    records = load()
    numbers = _classes(records, filters)
    levels = {records.levels[n].pk for n in numbers if n in records.levels}
    programmes = []
    for programme in records.programmes:
        if filters.programme and programme.pk != filters.programme:
            continue
        own = [
            n
            for n in CLASSES
            if n in records.levels and records.levels[n].programme_id == programme.pk
        ]
        own_ids = {records.levels[n].pk for n in own}
        programmes.append(
            {
                "id": programme.pk,
                "name": programme.name,
                "key": programme.key,
                "isActive": programme.is_active,
                "classes": own,
                "courses": sum(bool(records.class_ids_of(c) & own_ids) for c in records.courses),
            }
        )
    courses = [
        _course_row(c, records)
        for c in records.courses
        if _course_matches(c, records, filters, levels)
    ]
    return {
        "programmes": programmes,
        "classesWithoutProgramme": [
            n for n in CLASSES if n not in records.levels or not records.levels[n].programme_id
        ],
        "courses": courses,
        "counts": {
            "programmes": len(records.programmes),
            "courses": len(records.courses),
            "shown": len(courses),
            "active": sum(c["isActive"] for c in courses),
            "hidden": sum(not c["isActive"] for c in courses),
            "withoutSubjects": sum(c["combinations"] == 0 for c in courses),
        },
    }


# --- R4: batches and fees ----------------------------------------------------


def _course_ids(records: Records, filters: Filters) -> set[int] | None:
    """Courses that the class, programme, board and subject filters allow
    (None: no such filter)."""
    if not (filters.class_number or filters.programme or filters.board or filters.subject):
        return None
    levels = {records.levels[n].pk for n in _classes(records, filters) if n in records.levels}
    return {c.pk for c in records.courses if _course_matches(c, records, filters, levels)}


def batches_fees(request, filters: Filters) -> dict:
    records = load()
    allowed = _course_ids(records, filters)
    status = filters.status
    batches = []
    for batch in records.batches:
        if allowed is not None and batch.course_id not in allowed:
            continue
        if status in m.Batch.Status.values and batch.status != status:
            continue
        if (status == PUBLIC and not batch.is_published) or (
            status == PRIVATE and batch.is_published
        ):
            continue
        batches.append(
            {
                "id": batch.pk,
                "name": batch.name,
                "course": batch.course.name,
                "courseId": batch.course_id,
                "academicYear": batch.academic_year.name,
                "deliveryMode": batch.delivery_mode.name if batch.delivery_mode_id else None,
                "status": batch.status,
                "isPublished": batch.is_published,
                "isActive": batch.is_active,
                "startsOn": batch.starts_on.isoformat() if batch.starts_on else None,
                "endsOn": batch.ends_on.isoformat() if batch.ends_on else None,
                "capacity": batch.capacity,
                "daysEntered": bool(batch.timetable) if setup.ready() else False,
                "fees": sum(f.batch_id == batch.pk for f in records.fees),
            }
        )
    by_course = {b.pk: b.course_id for b in records.batches}
    fees = []
    for fee in records.fees:
        course_id = fee.course_id or by_course.get(fee.batch_id)
        if allowed is not None and course_id not in allowed:
            continue
        if status in m.Batch.Status.values:
            continue  # a batch status says nothing about fees
        if (status == PUBLIC and not fee.is_approved) or (status == PRIVATE and fee.is_approved):
            continue
        fees.append(
            {
                "id": fee.pk,
                "label": fee.label,
                "linkedTo": (
                    {"type": "course", "id": fee.course_id, "name": fee.course.name}
                    if fee.course_id
                    else {"type": "batch", "id": fee.batch_id, "name": fee.batch.name}
                ),
                "amount": str(fee.amount),
                "currency": fee.currency,
                "period": fee.period,
                "isApproved": fee.is_approved,
                "isActive": fee.is_active,
            }
        )
    return {
        "batches": batches,
        "fees": fees,
        "counts": {
            "batches": len(batches),
            "batchesByStatus": dict(Counter(b["status"] for b in batches)),
            "publishedBatches": sum(b["isPublished"] for b in batches),
            "privateBatches": sum(not b["isPublished"] for b in batches),
            "fees": len(fees),
            "approvedFees": sum(f["isApproved"] for f in fees),
            "privateFees": sum(not f["isApproved"] for f in fees),
            "feesByPeriod": dict(Counter(f["period"] for f in fees)),
        },
    }
