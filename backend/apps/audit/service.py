"""``record()``: the single way to write an audit event.

Callers pass names and identifiers only. There is deliberately no parameter
for IP addresses, request bodies or field values.
"""

from __future__ import annotations

from collections.abc import Iterable

from .models import AuditEvent


def record(
    action: str,
    *,
    request=None,
    actor=None,
    outcome: str = AuditEvent.Outcome.SUCCESS,
    reason: str = "",
    target=None,
    target_type: str = "",
    target_id: str | int = "",
    target_label: str = "",
    changed_fields: Iterable[str] = (),
) -> AuditEvent:
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            actor = user
    if target is not None:
        target_type = target_type or target._meta.label_lower
        target_id = target_id or target.pk
        target_label = target_label or str(target)
    request_id = getattr(request, "admin_request_id", "") if request is not None else ""
    return AuditEvent.objects.create(
        actor=actor if actor is not None and actor.pk else None,
        actor_email=(actor.email if actor is not None else "")[:254],
        action=action[:64],
        outcome=outcome,
        reason=reason[:64],
        target_type=target_type[:64],
        target_id=str(target_id)[:64],
        target_label=target_label[:255],
        changed_fields=sorted({str(name)[:64] for name in changed_fields}),
        request_id=request_id[:32],
    )
