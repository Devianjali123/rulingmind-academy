"""R7: admin activity and audit summary. Read-only.

The same rule as the audit log: a Super Admin sees everyone's events; anyone
else sees only their own. Staff email addresses are the only personal detail
shown; the audit log holds no IP addresses, and none are shown here.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from django.contrib.auth.models import Group
from django.db.models import Count, Max

from apps.accounts import roles
from apps.accounts.models import User
from apps.adminconsole.views.audit import visible_events
from apps.audit import actions
from apps.audit.models import AuditEvent

from .filters import Filters, series

OUTCOMES = tuple(AuditEvent.Outcome.values)
SECURITY = {
    "signInFailed": actions.LOGIN_FAILED,
    "lockedOut": actions.LOGIN_LOCKED,
    "mfaFailed": actions.MFA_FAILED,
    "accessDenied": actions.ACCESS_DENIED,
    "sessionsEnded": actions.SESSION_EXPIRED,
}
TOP = 50


def sees_everyone(user) -> bool:
    return user.has_perm(roles.VIEW_ALL_AUDIT)


def _role_names() -> dict[int, str]:
    """User id -> role name, for accounts with exactly one role."""
    found: dict[int, list[str]] = defaultdict(list)
    for group in Group.objects.filter(name__in=roles.ROLES_BY_NAME).prefetch_related("user_set"):
        for user in group.user_set.all():
            found[user.pk].append(group.name)
    return {pk: names[0] for pk, names in found.items() if len(names) == 1}


def activity(request, filters: Filters) -> dict:
    everyone = sees_everyone(request.user)
    events = visible_events(request.user).filter(
        occurred_at__gte=filters.start, occurred_at__lt=filters.end
    )
    if everyone and filters.actor:
        events = events.filter(actor_id=filters.actor)
    if everyone and filters.role:
        group = Group.objects.filter(name=roles.ROLES_BY_KEY[filters.role].name).first()
        ids = list(group.user_set.values_list("pk", flat=True)) if group else []
        events = events.filter(actor_id__in=ids)
    if filters.status:
        events = events.filter(outcome=filters.status)

    by_outcome = Counter(
        {r["outcome"]: r["n"] for r in events.values("outcome").annotate(n=Count("id"))}
    )
    per_action = Counter()
    for row in events.values("action", "outcome").annotate(n=Count("id")):
        per_action[(row["action"], row["outcome"])] += row["n"]
    names = sorted({action for action, _ in per_action})
    by_action = sorted(
        (
            {
                "action": action,
                "label": actions.LABELS.get(action, action),
                "count": sum(n for (a, _), n in per_action.items() if a == action),
                "denied": per_action[(action, AuditEvent.Outcome.DENIED)],
                "failed": per_action[(action, AuditEvent.Outcome.FAILURE)],
            }
            for action in names
        ),
        key=lambda row: (-row["count"], row["label"]),
    )
    body = {
        "scope": "all" if everyone else "own",
        "counts": {
            "events": sum(by_outcome.values()),
            **{outcome: by_outcome[outcome] for outcome in OUTCOMES},
        },
        "security": {
            key: sum(n for (a, _), n in per_action.items() if a == action)
            for key, action in SECURITY.items()
        },
        "byAction": by_action,
        "series": series(
            events.values_list("occurred_at", flat=True), filters.first_day, filters.last_day
        ),
    }
    if everyone:
        role_of = _role_names()
        people = (
            events.values("actor_id", "actor_email")
            .annotate(n=Count("id"), last=Max("occurred_at"))
            .order_by("-n", "actor_email")
        )
        denied = Counter(
            {
                r["actor_id"]: r["n"]
                for r in events.filter(outcome=AuditEvent.Outcome.DENIED)
                .values("actor_id")
                .annotate(n=Count("id"))
            }
        )
        active = set(
            User.objects.filter(pk__in=[p["actor_id"] for p in people if p["actor_id"]])
            .filter(is_active=True)
            .values_list("pk", flat=True)
        )
        body["byPerson"] = [
            {
                "id": p["actor_id"],
                "email": p["actor_email"] or None,
                "role": role_of.get(p["actor_id"]),
                "isActive": p["actor_id"] in active,
                "count": p["n"],
                "denied": denied[p["actor_id"]],
                "lastAt": p["last"].isoformat() if p["last"] else None,
            }
            for p in people[:TOP]
        ]
    return body
