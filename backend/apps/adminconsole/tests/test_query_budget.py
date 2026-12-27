"""Query budgets of the Admin Console account screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.

Growing (N+1) request, limit protects today's behaviour only and does not approve the
pattern as optimal: the user list, 3 queries per staff account (role, two-step sign-in
and sign-in lockout are looked up one account at a time).
"""

import pytest

from apps.accounts.models import User
from apps.audit.service import record
from apps.core.tests.query_budget import Budget, count

from .helpers import AUDIT_URL, DASHBOARD_URL, SESSION_URL, USERS_URL, make_admin, signed_in

pytestmark = pytest.mark.django_db


def staff() -> int:
    return User.objects.filter(is_staff=True, role=User.Role.STAFF).count()


def measure(admin, viewer, viewer_user):
    return {
        "session": count(admin, SESSION_URL),
        "dashboard": count(admin, DASHBOARD_URL),
        "audit": count(admin, AUDIT_URL),
        "audit page 3": count(admin, f"{AUDIT_URL}?page=3"),
        "user detail": count(admin, f"{USERS_URL}{viewer_user.pk}/"),
        "dashboard (viewer)": count(viewer, DASHBOARD_URL),
        "users": count(admin, USERS_URL),
    }


def test_account_screens_stay_within_their_query_budget():
    admin_user, viewer_user = make_admin("super_admin"), make_admin("viewer")
    make_admin("enquiry_manager")
    admin, viewer = signed_in(admin_user), signed_in(viewer_user)
    normal, normal_staff = measure(admin, viewer, viewer_user), staff()

    # Worst case: more staff accounts and a long audit log.
    roles = ("editor", "viewer", "publisher", "enquiry_manager", "super_admin")
    for n in range(12):
        make_admin(roles[n % 5], email=f"synthetic{n}@example.test")
    for n in range(80):
        record(
            "synthetic.event",
            actor=admin_user,
            target_type="cms.page",
            target_id=n,
            target_label=f"Synthetic {n}",
        )
    worst, worst_staff = measure(admin, viewer, viewer_user), staff()

    budget = Budget()
    # Measured worst-case count + 2 (Step A: session 7, dashboard 16, audit 7, user detail 9,
    # viewer dashboard 8).
    limits = {"session": 9, "dashboard": 18, "audit": 9, "audit page 3": 9, "user detail": 11,
              "dashboard (viewer)": 10}  # fmt: skip
    for name, limit in limits.items():
        budget.flat(name, normal[name], worst[name], limit)
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    # Growing (N+1), measured: 7 + 3 per staff account -> limit (7 + 2) + 3 per account.
    for found, accounts in ((normal["users"], normal_staff), (worst["users"], worst_staff)):
        budget.at_most(f"users list with {accounts} staff accounts", found, 9 + 3 * accounts)
        budget.no_writes("users list", found)
    budget.check()
