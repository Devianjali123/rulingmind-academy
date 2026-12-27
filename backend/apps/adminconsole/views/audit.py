"""Audit log and dashboard.

GET /api/admin/audit/?page=&action=&outcome=&actor=
    Super Admin: every event (actor filter allowed). Everyone else: own events.
GET /api/admin/dashboard/
    Real data only: the signed-in account, recent activity and (Super Admin)
    admin account counts. No placeholder statistics.
"""

from __future__ import annotations

from django.contrib.auth.models import Group
from rest_framework.response import Response

from apps.accounts import roles
from apps.accounts.models import User
from apps.audit import actions
from apps.audit.models import AuditEvent

from .. import session
from ..api import AdminAPIView

PAGE_SIZE = 25
RECENT = 8


def event_payload(event: AuditEvent) -> dict:
    return {
        "id": event.pk,
        "occurredAt": event.occurred_at.isoformat(),
        "actor": {"id": event.actor_id, "email": event.actor_email} if event.actor_email else None,
        "action": event.action,
        "actionLabel": actions.LABELS.get(event.action, event.action),
        "outcome": event.outcome,
        "reason": event.reason,
        "target": (
            {"type": event.target_type, "id": event.target_id, "label": event.target_label}
            if event.target_type
            else None
        ),
        "changedFields": event.changed_fields,
    }


def visible_events(user):
    qs = AuditEvent.objects.all()
    if user.has_perm(roles.VIEW_ALL_AUDIT):
        return qs
    return qs.filter(actor=user)


def _positive_int(value, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default


class AuditListView(AdminAPIView):
    def get(self, request):
        params = request.query_params
        qs = visible_events(request.user)
        action = params.get("action")
        if action in actions.LABELS:
            qs = qs.filter(action=action)
        outcome = params.get("outcome")
        if outcome in AuditEvent.Outcome.values:
            qs = qs.filter(outcome=outcome)
        actor = params.get("actor")
        if actor and request.user.has_perm(roles.VIEW_ALL_AUDIT):
            qs = qs.filter(actor_id=_positive_int(actor, 0))
        total = qs.count()
        pages = max(1, -(-total // PAGE_SIZE))
        page = min(_positive_int(params.get("page"), 1), pages)
        start = (page - 1) * PAGE_SIZE
        return Response(
            {
                "results": [event_payload(e) for e in qs[start : start + PAGE_SIZE]],
                "page": page,
                "pages": pages,
                "total": total,
                "scope": "all" if request.user.has_perm(roles.VIEW_ALL_AUDIT) else "own",
                "actions": actions.LABELS,
            }
        )


class DashboardView(AdminAPIView):
    def get(self, request):
        user = request.user
        body = {
            "account": session.user_payload(request, user),
            "recentActivity": [event_payload(e) for e in visible_events(user)[:RECENT]],
            "activityScope": "all" if user.has_perm(roles.VIEW_ALL_AUDIT) else "own",
        }
        if user.has_perm(roles.MANAGE_USERS):
            admins = User.objects.filter(
                is_staff=True, role=User.Role.STAFF, groups__name__in=roles.ROLES_BY_NAME
            ).distinct()
            body["adminAccounts"] = {
                "active": admins.filter(is_active=True).count(),
                "inactive": admins.filter(is_active=False).count(),
                "byRole": {
                    group.name: group.user_set.filter(is_active=True, is_staff=True).count()
                    for group in Group.objects.filter(name__in=roles.ROLES_BY_NAME)
                },
            }
        return Response(body)
