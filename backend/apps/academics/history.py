"""Complete history of academic records (Phase 3).

Every change adds one version to ``AcademicRevision``: what the record then
said, which fields changed, who did it and when. Versions are never changed,
removed or thinned out, and they stay when the record is deleted.

A record that is older than this history gets a first version ("start") with
what it said before its first change.

Where the tables do not exist yet, records can be read but not changed, so
no change can ever be missing from the history.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.db import connection
from django.db.models import Max
from rest_framework import status

from apps.adminconsole.api import ApiError

from . import models as m
from . import setup
from .resources import RESOURCES, _field, camel, row

#: The boards and subjects of one class, kept as a whole under the class id.
OFFERS = "offers"
Kind = m.AcademicRevision.Kind

_ready = False


@dataclass(frozen=True)
class ClassOffer:
    """Everything that ONE class offers, as it is stored."""

    boards: list[m.ClassBoard]
    subjects: list[m.ClassSubject]
    cells: list[m.Offering]


def ready() -> bool:
    """Whether the table exists. Remembered once it does."""
    global _ready
    if not _ready:
        _ready = m.AcademicRevision._meta.db_table in connection.introspection.table_names()
    return _ready


def changeable() -> bool:
    """Whether every change can be saved and recorded completely."""
    return ready() and setup.ready()


def require_ready() -> None:
    if not changeable():
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "not_set_up",
            "The database is not ready for academic records yet, so nothing can be changed.",
        )


def snapshot(resource: str, obj) -> tuple[dict, dict]:
    """(what the record says, the names of the records it points to)."""
    res = RESOURCES[resource]
    said = row(res, obj)
    content = {key: said[key] for key in (camel(n, _field(res.model, n)) for n in res.fields)}
    names = {}
    for name in res.fields:
        field = _field(res.model, name)
        if field.many_to_many:
            linked = getattr(obj, name).all()
            names[camel(name, field)] = {str(item.pk): str(item) for item in linked}
        elif field.is_relation and getattr(obj, field.attname) is not None:
            names[camel(name, field)] = str(getattr(obj, name))
    return content, names


def offer_snapshot(state: ClassOffer) -> tuple[dict, dict]:
    """Boards and subjects in their order, then the single combinations."""
    content = {
        "boards": [{"boardId": r.board_id, "status": r.status} for r in state.boards],
        "subjects": [{"subjectId": r.subject_id, "status": r.status} for r in state.subjects],
        "cells": [
            {"id": r.pk, "boardId": r.board_id, "subjectId": r.subject_id, "status": r.status}
            for r in state.cells
        ],
    }
    names = {
        "boards": {
            str(r.board_id): r.board.short_name or r.board.name
            for r in [*state.boards, *state.cells]
        },
        "subjects": {str(r.subject_id): r.subject.name for r in [*state.subjects, *state.cells]},
    }
    return content, names


def add(request, resource, pk, label, kind, state, changed=(), restored_from=None) -> None:
    """The caller holds the lock of the record."""
    own = m.AcademicRevision.objects.filter(resource=resource, record_id=pk)
    user = request.user if request is not None else None
    content, names = state
    m.AcademicRevision.objects.create(
        resource=resource,
        record_id=pk,
        number=(own.aggregate(last=Max("number"))["last"] or 0) + 1,
        kind=kind,
        label=label[:255],
        content=content,
        names=names,
        changed_fields=list(changed),
        restored_from=restored_from,
        author=user,
        author_email=user.email if user is not None else "",
    )


def start(resource, pk, label, before) -> None:
    """What an older record said before its first recorded change."""
    if not m.AcademicRevision.objects.filter(resource=resource, record_id=pk).exists():
        add(None, resource, pk, label, Kind.START, before)


def created(request, resource, obj, fields) -> None:
    add(request, resource, obj.pk, str(obj), Kind.CREATED, snapshot(resource, obj), fields)


def changed(request, resource, obj, before, fields) -> None:
    start(resource, obj.pk, str(obj), before)
    add(request, resource, obj.pk, str(obj), Kind.CHANGED, snapshot(resource, obj), fields)


def deleted(request, resource, obj) -> None:
    state = snapshot(resource, obj)
    start(resource, obj.pk, str(obj), state)
    add(request, resource, obj.pk, str(obj), Kind.DELETED, state)


def versions(resource: str, pk: int) -> list[dict]:
    if not ready():
        return []
    return [
        {
            "number": entry.number,
            "kind": entry.kind,
            "label": entry.label,
            "content": entry.content,
            "names": entry.names,
            "changedFields": entry.changed_fields,
            "restoredFrom": entry.restored_from,
            "author": entry.author_email or None,
            "createdAt": entry.created_at.isoformat(),
        }
        for entry in m.AcademicRevision.objects.filter(resource=resource, record_id=pk)
    ]


def deleted_records(resource: str, model) -> list[dict]:
    """Records that only their history still knows, the last deleted first."""
    if not ready():
        return []
    entries = (
        m.AcademicRevision.objects.filter(resource=resource, kind=Kind.DELETED)
        .exclude(record_id__in=model.objects.values("pk"))
        .order_by("-id")
    )
    found = {}
    for entry in entries:
        found.setdefault(
            entry.record_id,
            {
                "id": entry.record_id,
                "label": entry.label,
                "number": entry.number,
                "deletedAt": entry.created_at.isoformat(),
                "deletedBy": entry.author_email or None,
            },
        )
    return list(found.values())
