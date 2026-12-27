"""Query budgets of the Academic Setup screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.

Growing (N+1) requests, limits protect today's behaviour only and do not approve the
pattern as optimal. Each row's label is built from its class, board and subject, which are
read one row at a time:
* offerings list: 3 queries per offering;
* where a class is used: 2 per board, 2 per subject and 3 per offering of that class;
* class offer screen: 3 queries per class. The academy has at most seven classes
  (Classes 6-12), so it never needs more than 8 + 3 x 7 = 29 queries.

One fixed step, not per row: once any course exists, the course list reads the courses'
offerings once (6 -> 7 queries). Its ceiling of 9 still applies; it has no no-growth check.
"""

import pytest

from apps.academics import models as m
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.core.tests.query_budget import Budget, count
from apps.reports.tests.helpers import board, decide, level, subject

pytestmark = pytest.mark.django_db

URL = "/api/admin/academics/"
A = m.Availability.AVAILABLE
LISTS = ("programmes", "class-levels", "boards", "subjects", "academic-years", "delivery-modes")
# Measured worst-case count + 2.
FLAT = {
    "state": 7,
    **{f"list {name}": 8 for name in LISTS},
    "list batches": 8,
    "offering detail": 11,
    "offering uses": 9,
    "deleted courses": 8,
}


def measure(admin, offering, class7):
    found = {"state": count(admin, f"{URL}state/"), "offers": count(admin, f"{URL}offers/")}
    for name in (*LISTS, "courses", "batches"):
        found[f"list {name}"] = count(admin, f"{URL}{name}/")
    found["offering detail"] = count(admin, f"{URL}offerings/{offering.pk}/")
    found["offering uses"] = count(admin, f"{URL}offerings/{offering.pk}/uses/")
    found["deleted courses"] = count(admin, f"{URL}courses/deleted/")
    found["offerings list"] = count(admin, f"{URL}offerings/")
    found["class uses"] = count(admin, f"{URL}class-levels/{class7.pk}/uses/")
    return found


def uses_of(lvl) -> tuple[int, int, int]:
    return (
        m.ClassBoard.objects.filter(class_level=lvl).count(),
        m.ClassSubject.objects.filter(class_level=lvl).count(),
        m.Offering.objects.filter(class_level=lvl).count(),
    )


def test_academic_screens_stay_within_their_query_budget():
    admin = signed_in(make_admin("super_admin"))
    first_board, subjects = board("synb0"), [subject(f"syns{k}") for k in range(2)]
    for number in (9, 10):
        decide(level(number), boards=[(first_board, A)], subjects=[(s, A) for s in subjects],
               cells=[(first_board, s, A) for s in subjects])  # fmt: skip
    offering, class7 = m.Offering.objects.order_by("id").first(), level(7)
    normal = measure(admin, offering, class7)
    normal_offerings, normal_uses = m.Offering.objects.count(), uses_of(class7)
    normal_classes = m.ClassLevel.objects.count()

    # Worst case: every class with more boards, subjects and offerings; courses, batches, fees.
    boards, more = [board(f"synw{k}") for k in range(2)], [subject(f"synw{k}") for k in range(4)]
    for number in range(6, 13):
        decide(level(number), boards=[(b, A) for b in boards], subjects=[(s, A) for s in more],
               cells=[(b, s, A) for b in boards for s in more])  # fmt: skip
    first = list(m.Offering.objects.order_by("id")[:6])
    years = [
        m.AcademicYear.objects.create(
            name=f"Synthetic year {n}", starts_on=f"20{27 + n}-06-01", ends_on=f"20{28 + n}-03-31"
        )
        for n in range(2)
    ]
    courses = []
    for n in range(10):
        course = m.Course.objects.create(key=f"synthetic-course-{n}", name=f"Synthetic course {n}")
        for item in first[n % 3 : n % 3 + 3]:
            m.CourseOffering.objects.create(course=course, offering=item)
        courses.append(course)
    for n in range(20):
        batch = m.Batch.objects.create(
            name=f"Synthetic batch {n}", course=courses[n % 10], academic_year=years[n % 2]
        )
        m.FeeItem.objects.create(label="Synthetic fee", batch=batch, amount="100.00")
    worst = measure(admin, offering, class7)
    worst_offerings, worst_uses = m.Offering.objects.count(), uses_of(class7)
    worst_classes = m.ClassLevel.objects.count()

    budget = Budget()
    for name, limit in FLAT.items():
        budget.flat(name, normal[name], worst[name], limit)
    for name in normal:
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    # One fixed step (course offerings read once when a course exists, 6 -> 7): ceiling 9.
    for found in (normal["list courses"], worst["list courses"]):
        budget.at_most("list courses", found, 9)
    # Growing, measured: 6 + 3 per class -> limit (6 + 2) + 3 per class; at most 7 classes = 29.
    for found, classes in ((normal["offers"], normal_classes), (worst["offers"], worst_classes)):
        budget.at_most(f"class offer screen with {classes} classes", found, 8 + 3 * classes)
    # Growing (N+1), measured: 6 + 3 per offering -> limit (6 + 2) + 3 per offering.
    for found, offerings in (
        (normal["offerings list"], normal_offerings),
        (worst["offerings list"], worst_offerings),
    ):
        budget.at_most(f"offerings list with {offerings} offerings", found, 8 + 3 * offerings)
    # Growing (N+1), measured: 10 + 2/board + 2/subject + 3/offering -> limit (10 + 2) + the same.
    for found, (b, s, o) in (
        (normal["class uses"], normal_uses),
        (worst["class uses"], worst_uses),
    ):
        budget.at_most(
            f"class uses ({b} boards, {s} subjects, {o} offerings)",
            found,
            12 + 2 * b + 2 * s + 3 * o,
        )
    budget.check()
