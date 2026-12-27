"""Bringing back an earlier version of an academic record.

Restoring is an ordinary change: the same strict checks, the same conflict
rule, one audit entry and one NEW version. No version is ever removed.

It brings back what the record said, not decisions about showing it: the
approval of a fee or batch, the mark of the current year, the place in the
list and "hidden" stay as they are now. A deleted record returns with its
old number, private, at the end of its list.
"""

from __future__ import annotations

from django.db import IntegrityError, transaction
from rest_framework import status

from apps.adminconsole.api import ApiError
from apps.audit import actions
from apps.audit.service import record

from . import history, rules
from . import models as m
from .resources import Resource, _field, apply, camel, store

DECISIONS = {"isApproved", "isPublished", "isCurrent", "sortOrder"}


def _version(resource: str, pk: int, number: int) -> m.AcademicRevision:
    """Locks the whole history of the record: two restores wait for each other."""
    entries = m.AcademicRevision.objects.select_for_update().filter(resource=resource, record_id=pk)
    entry = next((entry for entry in entries if entry.number == number), None)
    if entry is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    return entry


def _nothing() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT, "nothing_to_restore", "The record already says the same."
    )


def restore(request, resource: str, res: Resource, pk: int, number: int, seen) -> None:
    names = {camel(n, _field(res.model, n)): n for n in res.fields}
    try:
        with transaction.atomic():
            obj = res.model.objects.select_for_update().filter(pk=pk).first()
            entry = _version(resource, pk, number)
            missing = obj is None
            leave = DECISIONS if missing else DECISIONS | {"isActive"}
            said = dict(entry.content)
            if "offeringId" in said:  # a course from when it had one subject only
                one = said.pop("offeringId")
                said["offeringIds"] = [] if one is None else [one]
            content = {k: v for k, v in said.items() if k in names and k not in leave}
            if missing:
                if seen is not None:
                    raise rules.conflict()
                obj = res.model(pk=pk, sort_order=rules.next_place(res.model))
            else:
                rules.check_version(obj, seen)
                before = history.snapshot(resource, obj)
            changed = apply(res, obj, content, creating=missing)
            final = rules.check_change(
                request, obj, [names[key] for key in changed], creating=missing
            )
            changed = [key for key, name in names.items() if name in final]
            if not changed:
                raise _nothing()
            store(obj, force_insert=missing)
            if not missing:
                history.start(resource, pk, str(obj), before)
            history.add(
                request,
                resource,
                pk,
                str(obj),
                history.Kind.RESTORED,
                history.snapshot(resource, obj),
                changed,
                restored_from=number,
            )
            record(actions.ACADEMIC_RESTORED, request=request, target=obj, changed_fields=changed)
    except IntegrityError:
        raise rules.conflict() from None


def restore_offer(request, class_id: int, number: int, seen) -> None:
    """What ONE class offered. Other classes are never touched."""
    with transaction.atomic():
        level = m.ClassLevel.objects.select_for_update().filter(pk=class_id).first()
        if level is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        entry = _version(history.OFFERS, class_id, number)
        cells = entry.content["cells"]
        # Versions from before the lists of a class say nothing about them.
        boards, subjects = entry.content.get("boards"), entry.content.get("subjects")
        state = rules.class_offer(level)
        present = {(row.board_id, row.subject_id) for row in state.cells}
        new = [cell for cell in cells if (cell["boardId"], cell["subjectId"]) not in present]
        gone = set()
        for kind, model, key, rows, listed in (
            ("boards", m.Board, "boardId", {r.board_id for r in state.boards}, boards),
            ("subjects", m.Subject, "subjectId", {r.subject_id for r in state.subjects}, subjects),
        ):
            usable = set(model.objects.filter(is_active=True).values_list("pk", flat=True))
            needed = {cell[key] for cell in new}
            needed |= {item[key] for item in listed or [] if item[key] not in rows}
            gone |= {entry.names[kind].get(str(pk), "?") for pk in needed - usable}
        if gone:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "not_available",
                f"Deleted or hidden meanwhile: {', '.join(sorted(gone))}. "
                "Restore or show it first.",
            )
        wanted = rules.Wanted(
            None if boards is None else {item["boardId"]: item["status"] for item in boards},
            None if subjects is None else {i["subjectId"]: i["status"] for i in subjects},
            {(cell["boardId"], cell["subjectId"]): cell["status"] for cell in cells},
        )
        ids = {(cell["boardId"], cell["subjectId"]): cell["id"] for cell in cells}
        if not rules.set_offer(request, level, seen, wanted, ids=ids, restored_from=number):
            raise _nothing()
        record(actions.ACADEMIC_RESTORED, request=request, target=level, changed_fields=["offer"])
