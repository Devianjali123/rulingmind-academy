"""Query budgets of the Testimonials screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.
"""

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.tests.test_public_api import make_testimonial
from apps.core.tests.query_budget import Budget, count
from apps.testimonials.models import Status, Testimonial

pytestmark = pytest.mark.django_db

URL = "/api/admin/testimonials/"


def measure(admin):
    first = Testimonial.objects.order_by("id").first()
    return {
        "list": count(admin, URL),
        "overview": count(admin, f"{URL}overview/"),
        "search": count(admin, f"{URL}search/", post={"q": "Synthetic"}),
        "detail": count(admin, f"{URL}{first.reference}/"),
        "history": count(admin, f"{URL}{first.reference}/history/"),
    }


def test_testimonial_screens_stay_within_their_query_budget():
    admin = signed_in(make_admin("super_admin"))
    for _ in range(3):
        make_testimonial()
    normal = measure(admin)

    # Worst case: many more testimonials in every state.
    for n in range(45):
        make_testimonial(status=(Status.PUBLISHED, Status.DRAFT, Status.ARCHIVED)[n % 3])
    worst = measure(admin)

    budget = Budget()
    # Measured worst-case count + 2 (Step A: list 7, overview 10, search 7, detail 10, history 7).
    for name, limit in {"list": 9, "overview": 12, "search": 9, "detail": 12, "history": 9}.items():
        budget.flat(name, normal[name], worst[name], limit)
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    budget.check()
