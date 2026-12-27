"""Query budgets of the Reports screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.

Growing (N+1) request, limit protects today's behaviour only and does not approve the
pattern as optimal: the testimonials and consent report, 2 queries per testimonial with a
photo (each photo is checked one by one).
"""

import pytest

from apps.academics import models as m
from apps.audit.service import record
from apps.cms.tests.helpers import make_page, valid_document
from apps.cms.tests.test_public_api import live, make_testimonial
from apps.core.tests.query_budget import (
    Budget,
    count,
    import_website,
    person_photo,
    picture,
    private_media,
)
from apps.testimonials.models import Status, Testimonial

from .helpers import URL, board, client_for, decide, level, subject

pytestmark = pytest.mark.django_db

A = m.Availability.AVAILABLE
# Measured worst-case count + 2.
FLAT = {"list": 7, "academic-completeness": 20, "class-offer": 19, "programmes-courses": 19,
        "batches-fees": 19, "publishing": 12, "media": 13, "admin-activity": 15}  # fmt: skip


def measure(admin):
    found = {"list": count(admin, URL)}
    for key in (*[k for k in FLAT if k != "list"], "testimonials-consent"):
        found[key] = count(admin, f"{URL}{key}/")
    return found


def photos() -> int:
    return (
        Testimonial.objects.exclude(photo_media_uid="")
        .exclude(photo_media_uid__isnull=True)
        .count()
    )


def test_reports_stay_within_their_query_budget(settings, tmp_path):
    private_media(settings, tmp_path)
    import_website()
    admin = client_for("super_admin")
    first_board, subjects = board("synb0"), [subject(f"syns{k}") for k in range(2)]
    for number in (9, 10):
        decide(level(number), boards=[(first_board, A)], subjects=[(s, A) for s in subjects],
               cells=[(first_board, s, A) for s in subjects])  # fmt: skip
    picture(admin, 0)
    make_testimonial(photo_media_uid=person_photo(admin, 0)["id"], photo_media_version=1)
    make_testimonial()
    normal, normal_photos = measure(admin), photos()

    # Worst case: more academic records, pages, pictures, testimonials (5 more with photos), audit.
    boards, more = [board(f"synw{k}") for k in range(2)], [subject(f"synw{k}") for k in range(4)]
    for number in range(6, 13):
        decide(level(number), boards=[(b, A) for b in boards], subjects=[(s, A) for s in more],
               cells=[(b, s, A) for b in boards for s in more])  # fmt: skip
    year = m.AcademicYear.objects.create(
        name="Synthetic year", starts_on="2027-06-01", ends_on="2028-03-31"
    )
    offerings = list(m.Offering.objects.order_by("id")[:6])
    for n in range(10):
        course = m.Course.objects.create(key=f"synthetic-course-{n}", name=f"Synthetic course {n}")
        for item in offerings[n % 3 : n % 3 + 3]:
            m.CourseOffering.objects.create(course=course, offering=item)
        batch = m.Batch.objects.create(
            name=f"Synthetic batch {n}", course=course, academic_year=year
        )
        m.FeeItem.objects.create(label="Synthetic fee", batch=batch, amount="100.00")
    for n in range(15):
        live(make_page(f"/synthetic-extra-{n:02d}", content=valid_document()))
    for n in range(1, 11):
        picture(admin, n, (400, 300))
    for n in range(1, 6):
        make_testimonial(photo_media_uid=person_photo(admin, n)["id"], photo_media_version=1)
    for n in range(15):
        make_testimonial(status=(Status.PUBLISHED, Status.DRAFT, Status.ARCHIVED)[n % 3])
    for n in range(60):
        record(
            "synthetic.event", target_type="cms.page", target_id=n, target_label=f"Synthetic {n}"
        )
    worst, worst_photos = measure(admin), photos()

    budget = Budget()
    for name, limit in FLAT.items():
        budget.flat(name, normal[name], worst[name], limit)
    for name in normal:
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    # Growing (N+1), measured: 7 + 2 per testimonial with a photo -> limit (7 + 2) + 2 per photo.
    for found, count_ in (
        (normal["testimonials-consent"], normal_photos),
        (worst["testimonials-consent"], worst_photos),
    ):
        budget.at_most(f"testimonials-consent report with {count_} photos", found, 9 + 2 * count_)
    budget.check()
