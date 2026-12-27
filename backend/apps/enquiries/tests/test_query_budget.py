"""Query budgets of the form setup answers and the enquiry screens (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.
Forms stay OFF (as configured); the form answers were only measured that way.
Opening one enquiry writes exactly one audit record (viewing is logged, decision E11).
"""

import pytest
from django.test import Client

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.core.tests.query_budget import Budget, count
from apps.enquiries.models import EnquiryEvent, EnquiryEventKind, EnquiryNote, Submission

from .test_admin_api import make

pytestmark = pytest.mark.django_db

URL = "/api/admin/enquiries/"


def measure(public, manager, admin):
    first = Submission.objects.order_by("id").first()
    return {
        "forms config": count(public, "/api/forms/config/"),
        "forms options": count(public, "/api/forms/options/"),
        "list": count(manager, URL),
        "overview": count(manager, f"{URL}overview/"),
        "search": count(manager, f"{URL}search/", post={"q": "Test"}),
        "detail": count(manager, f"{URL}{first.reference}/"),
        "list (super admin)": count(admin, URL),
    }


def notes(submission, author, how_many):
    for n in range(how_many):
        EnquiryNote.objects.create(
            submission=submission,
            author=author,
            author_email=author.email,
            body=f"Synthetic note {n}",
        )


def test_form_setup_and_enquiry_screens_stay_within_their_query_budget(settings):
    assert settings.ACADEMY_FORMS["ENABLED"] is False
    manager_user = make_admin("enquiry_manager")
    manager, admin, public = signed_in(manager_user), signed_in(make_admin("super_admin")), Client()
    for n, submission in enumerate([make() for _ in range(5)]):
        notes(submission, manager_user, 1 if n < 2 else 0)
    normal = measure(public, manager, admin)

    # Worst case: many more enquiries, each with notes, history and half of them assigned.
    for n in range(60):
        submission = make(assigned_to=manager_user if n % 2 else None)
        notes(submission, manager_user, 2)
        EnquiryEvent.objects.create(
            submission=submission,
            actor=manager_user,
            actor_email=manager_user.email,
            kind=EnquiryEventKind.NOTE_ADDED,
        )
    worst = measure(public, manager, admin)

    budget = Budget()
    # Measured worst-case count + 2 (Step A: forms 0, list 7, overview 13, search 7, detail 11).
    limits = {"forms config": 2, "forms options": 2, "list": 9, "overview": 15, "search": 9,
              "detail": 13, "list (super admin)": 9}  # fmt: skip
    for name, limit in limits.items():
        budget.flat(name, normal[name], worst[name], limit)
    for name in ("forms config", "forms options"):
        budget.public(name, normal[name])
        budget.public(name, worst[name])
    for name in ("list", "overview", "search", "list (super admin)"):
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    for found in (normal["detail"], worst["detail"]):
        tables = [w.split("`")[1] if "`" in w else w for w in found.writes]
        if tables != ["audit_auditevent"]:
            budget.problems.append(
                f"enquiry detail: expected one audit record written, found {found.writes}"
            )
    budget.check()
