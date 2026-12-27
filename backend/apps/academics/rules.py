"""Rules for academic records that go beyond one field (Phase 3, Part A).

* Every change names the version (``updatedAt``) that the person saw. If the
  record was changed meanwhile, the change is refused, never merged.
* The seven classes always stay: they cannot be deleted, renumbered or hidden,
  and each keeps its fixed programme (Foundation 6–8, Excel 9–10, Aspire 11–12).
* The short code of a record never changes, because pages refer to it.
* Fees and batches are private. Showing one is a separate step, and changing
  an approved one makes it private again.
* A course covers subjects of one class only, so classes stay independent.
* A record that a page or another record uses cannot be deleted.

Every change adds a version to the history of the record (see history.py).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from django.db import transaction
from django.db.models import Max
from django.db.models.deletion import ProtectedError
from rest_framework import status

from apps.accounts import roles
from apps.adminconsole.api import ApiError, RecordedRefusal
from apps.audit import actions
from apps.audit.service import record
from apps.cms.models import Page
from apps.cms.sections import validate_document

from . import history, setup
from . import models as m
from .history import ClassOffer

#: The field that makes a private record public, set on its own only.
GATES = {m.Batch: "is_published", m.FeeItem: "is_approved"}
#: Changing only these does not take an approval away.
NEUTRAL = {"sort_order", "is_active"}
#: Where their versions are kept (history.RESOURCES).
GATED_RESOURCE = {m.Batch: "batches", m.FeeItem: "fees"}
#: Added to the audit entry when a second person approves.
SECOND_PERSON = "approved-by-second-person"
#: How pages name a shared record: (kind of reference, its value).
REFERENCE = {
    m.Programme: ("programme", "key"),
    m.ClassLevel: ("class", "number"),
    m.Board: ("board", "key"),
    m.Subject: ("subject", "key"),
}
#: Board and subject pages share addresses (/class-7/<short code>).
CLASHING = {m.Board: m.Subject, m.Subject: m.Board}
ORDERED = (m.Programme, m.Board, m.Subject, m.DeliveryMode, m.Course, m.Batch, m.FeeItem)
MAX_ROWS = 2000
#: The programme of each class is fixed (owner decision 2026-12-27): Foundation 6–8,
#: Excel 9–10, Aspire 11–12 (programme short codes, which never change). Only these
#: seven class numbers exist.
CLASS_PROGRAMME = {6: "foundation", 7: "foundation", 8: "foundation",
                   9: "excel", 10: "excel", 11: "aspire", 12: "aspire"}  # fmt: skip
PROGRAMME_NAMES = {"foundation": "Foundation", "excel": "Excel", "aspire": "Aspire"}


def conflict() -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "edit_conflict",
        "Someone else changed this meanwhile. Nothing was saved. Load the latest version first.",
    )


def in_use(used_by: list[dict] | None = None) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "in_use",
        "Other records or pages use this one. Remove or change them first.",
        usedBy=used_by or [],
    )


def field_error(name: str, message: str) -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the highlighted fields.",
        fields={name: [message]},
    )


def check_version(obj, seen) -> None:
    if seen != obj.updated_at.isoformat():
        raise conflict()


def check_class_programme(level: m.ClassLevel, changed: list[str], *, creating: bool) -> None:
    """Only Classes 6–12 exist, and each keeps its fixed programme (CLASS_PROGRAMME):
    a new class, or a change or restored version that sets the programme, must name
    exactly that programme. A change that leaves the programme alone is not refused."""
    if level.number not in CLASS_PROGRAMME:
        raise field_error("number", "Only Classes 6 to 12 exist.")
    if not creating and "programme" not in changed:
        return
    expected = CLASS_PROGRAMME[level.number]
    actual = level.programme.key if level.programme_id else None
    if actual != expected:
        raise field_error(
            "programmeId",
            f"Class {level.number} always belongs to {PROGRAMME_NAMES[expected]}.",
        )


def check_change(request, obj, changed: list[str], *, creating: bool) -> list[str]:
    """``changed``: model field names already set on ``obj``. Returns the
    fields that changed in the end."""
    if not creating:
        for name in ("key", "number"):
            if name in changed:
                raise field_error(name, "This cannot be changed any more: pages refer to it.")
    if creating and type(obj) in CLASHING:
        other = CLASHING[type(obj)]
        if other.objects.filter(key=obj.key).exists():
            name = other._meta.verbose_name
            raise field_error("key", f"A {name} uses this short code. Pages need different ones.")
    if isinstance(obj, m.ClassLevel) and not obj.is_active:
        raise field_error("isActive", "All seven classes stay available.")
    if isinstance(obj, m.ClassLevel):
        check_class_programme(obj, changed, creating=creating)
    if isinstance(obj, m.Course) and "offerings" in changed:
        check_course(obj)
    gate = GATES.get(type(obj))
    if gate is None:
        return changed
    camel = "isPublished" if gate == "is_published" else "isApproved"
    if creating:
        if getattr(obj, gate):
            raise field_error(camel, "Save it first. It starts private.")
        return changed
    others = set(changed) - {gate} - NEUTRAL
    if gate in changed and getattr(obj, gate):
        if others:
            raise field_error(camel, "Save the changes first, then approve them.")
        if not request.user.has_perm(roles.PUBLISH_CONTENT):
            raise field_error(camel, "Only a Publisher or Super Admin can approve this.")
        if request.user.pk in approval_authors(obj, camel):
            message = "You changed this, so another Publisher or Super Admin must approve it."
            raise RecordedRefusal(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={camel: [message]},
                audit={
                    "action": actions.ACADEMIC_APPROVAL_REFUSED,
                    "target": obj,
                    "reason": "own_changes",
                },
            )
    elif others and getattr(obj, gate):
        setattr(obj, gate, False)  # what was approved has changed
        return [*changed, gate]
    return changed


def approval_authors(obj, camel: str) -> set[int]:
    """Who changed a batch or fee since it was last approved (decision D3).

    Adding it, changing what it says or restoring an earlier version counts.
    Making it private, its order and whether it is hidden do not. The academic
    history keeps every version, so nobody is missed."""
    versions = list(
        m.AcademicRevision.objects.filter(
            resource=GATED_RESOURCE[type(obj)], record_id=obj.pk
        ).order_by("number")
    )
    approved = [
        i
        for i, version in enumerate(versions)
        if camel in version.changed_fields and version.content.get(camel) is True
    ]
    since = versions[approved[-1] + 1 :] if approved else versions
    ignore = {camel, "sortOrder", "isActive"}
    Kind = m.AcademicRevision.Kind
    return {
        version.author_id
        for version in since
        if version.author_id is not None
        and (
            version.kind in (Kind.CREATED, Kind.RESTORED)
            or (version.kind == Kind.CHANGED and set(version.changed_fields) - ignore)
        )
    }


def check_course(course: m.Course) -> None:
    chosen = course.new_links["offerings"]
    if len({offering.class_level_id for offering in chosen}) > 1:
        raise field_error("offeringIds", "Choose subjects of one class only.")
    before = set(course.offerings.values_list("pk", flat=True)) if course.pk else set()
    for offering in chosen:
        if offering.pk not in before and offering.status == m.Availability.NOT_OFFERED:
            raise field_error("offeringIds", f"{offering} is not offered.")


# --- where a record is used ---------------------------------------------------


def used_by(obj) -> list[dict]:
    """Pages and records that use ``obj``."""
    found = []
    for relation in obj._meta.related_objects:
        if relation.related_model is Page:
            continue
        if relation.many_to_many and not setup.ready():
            continue  # its table is not in this database yet
        rows = setup.rows(relation.related_model).filter(**{relation.field.name: obj})
        kind = str(relation.related_model._meta.verbose_name)
        found += [{"kind": kind, "label": str(row), "pageId": None} for row in rows[:100]]
    if type(obj) in REFERENCE:
        target, attribute = REFERENCE[type(obj)]
        value = str(getattr(obj, attribute))
        own = {"class": "class_level_id"}.get(target, f"{target}_id")
        for page in Page.objects.select_related("published_revision").order_by("path"):
            documents = [page.draft_content]
            if page.published_revision_id:
                documents.append(page.published_revision.content)
            if getattr(page, own, None) == obj.pk or any(
                ref[0] == target and str(ref[1]) == value
                for document in documents
                for ref in validate_document(document, page.kind)[2]
            ):
                found.append(
                    {"kind": "page", "label": f"{page.title} ({page.path})", "pageId": page.pk}
                )
    return found


def check_delete(obj) -> None:
    if isinstance(obj, m.ClassLevel):
        raise ApiError(status.HTTP_409_CONFLICT, "core_class", "The seven classes always stay.")
    if getattr(obj, GATES.get(type(obj), ""), False):
        raise ApiError(
            status.HTTP_409_CONFLICT, "approved", "This is approved. Make it private first."
        )
    used = used_by(obj)
    if used:
        raise in_use(used)


# --- order ---------------------------------------------------------------------


def next_place(model) -> int:
    """A new record goes to the end of its list."""
    if model not in ORDERED:
        return 0
    return (model.objects.aggregate(last=Max("sort_order"))["last"] or 0) + 1


def reorder(request, resource: str, model, ids) -> None:
    """``ids``: every record of this kind, in the wanted order."""
    if model not in ORDERED:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    with transaction.atomic():
        rows = {row.pk: row for row in model.objects.select_for_update().order_by("pk")}
        if (
            not isinstance(ids, list)
            or not all(type(pk) is int for pk in ids)
            or sorted(ids) != sorted(rows)
        ):
            raise conflict()
        for place, pk in enumerate(ids, 1):
            row = rows[pk]
            if row.sort_order != place:
                before = history.snapshot(resource, row)
                row.sort_order = place
                row.save(update_fields=["sort_order", "updated_at"])
                history.changed(request, resource, row, before, ["sortOrder"])
                record(
                    actions.ACADEMIC_UPDATED,
                    request=request,
                    target=row,
                    changed_fields=["sortOrder"],
                )


# --- what one class offers ------------------------------------------------------


@dataclass(frozen=True)
class Wanted:
    """What a class shall offer. ``boards`` and ``subjects``: {id: status} in
    their order, or None to leave them as they are."""

    boards: dict[int, str] | None
    subjects: dict[int, str] | None
    cells: dict[tuple[int, int], str]


def class_offer(level: m.ClassLevel, *, lock=False) -> ClassOffer:
    def found(model, *related, order):
        rows = setup.rows(model).filter(class_level=level).select_related("class_level", *related)
        if lock:
            rows = rows.select_for_update(of=("self",))
        return list(rows.order_by(*order))

    return ClassOffer(
        found(m.ClassBoard, "board", order=("sort_order", "pk")),
        found(m.ClassSubject, "subject", order=("sort_order", "pk")),
        found(m.Offering, "board", "subject", order=("pk",)),
    )


def offer_token(state: ClassOffer) -> str:
    """Names exactly the state that was shown."""
    text = "|".join(
        f"{type(row).__name__}:{row.pk}:{row.updated_at.isoformat()}"
        for row in [*state.boards, *state.subjects, *state.cells]
    )
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def offer(level: m.ClassLevel) -> dict:
    state = class_offer(level)
    return {
        "classLevelId": level.pk,
        "number": level.number,
        "name": level.name,
        "version": offer_token(state),
        "boards": [{"boardId": row.board_id, "status": row.status} for row in state.boards],
        "subjects": [{"subjectId": row.subject_id, "status": row.status} for row in state.subjects],
        "cells": [
            {"boardId": row.board_id, "subjectId": row.subject_id, "status": row.status}
            for row in state.cells
        ],
    }


def offers_subject(level: m.ClassLevel, subject: m.Subject) -> bool:
    """Entered for this class, and not with the decision "Not offered"."""
    own = setup.rows(m.ClassSubject).filter(class_level=level, subject=subject).first()
    if own is not None:
        return own.status != m.Availability.NOT_OFFERED
    cells = m.Offering.objects.filter(class_level=level, subject=subject)
    return cells.exclude(status=m.Availability.NOT_OFFERED).exists()


def offers_board(level: m.ClassLevel, board: m.Board) -> bool:
    """Entered for this class, and not with the decision "Not offered"."""
    own = setup.rows(m.ClassBoard).filter(class_level=level, board=board).first()
    if own is not None:
        return own.status != m.Availability.NOT_OFFERED
    cells = m.Offering.objects.filter(class_level=level, board=board)
    return cells.exclude(status=m.Availability.NOT_OFFERED).exists()


def _entries(rows, keys: tuple[str, ...]) -> dict:
    """Strictly checked list -> {id, or tuple of ids: status}, in the same order."""
    bad = ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise bad
    found = {}
    for entry in rows:
        if (
            not isinstance(entry, dict)
            or set(entry) != {*keys, "status"}
            or any(type(entry[key]) is not int for key in keys)
            or entry["status"] not in m.Availability.values
        ):
            raise bad
        name = tuple(entry[key] for key in keys) if len(keys) > 1 else entry[keys[0]]
        if name in found:
            raise bad
        found[name] = entry["status"]
    return found


def save_offer(request, class_id: int, data: dict) -> m.ClassLevel:
    """Make the offer of ONE class exactly ``data``. Other classes are never touched."""
    wanted = Wanted(
        _entries(data.get("boards"), ("boardId",)),
        _entries(data.get("subjects"), ("subjectId",)),
        _entries(data.get("cells"), ("boardId", "subjectId")),
    )
    with transaction.atomic():
        level = m.ClassLevel.objects.select_for_update().filter(pk=class_id).first()
        if level is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        set_offer(request, level, data.get("version"), wanted)
    return level


def _check_listed(state: ClassOffer, wanted: Wanted) -> None:
    """A combination needs its board and its subject in the lists of the class.

    Combinations from before these lists existed may stay as they are."""
    present = {(row.board_id, row.subject_id) for row in state.cells}
    for place, rows, chosen in (
        (0, {row.board_id for row in state.boards}, wanted.boards),
        (1, {row.subject_id for row in state.subjects}, wanted.subjects),
    ):
        for pair in wanted.cells:
            if pair[place] not in chosen and (pair not in present or pair[place] in rows):
                raise ApiError(
                    status.HTTP_409_CONFLICT,
                    "not_listed",
                    "Enter the board and the subject for this class first.",
                )


def set_offer(request, level, seen, wanted: Wanted, *, ids=None, restored_from=None) -> list[str]:
    """Returns which parts changed: boards, subjects, cells.

    The caller holds the lock of the class. ``ids``: former numbers of
    combinations, so that a restored one is the same one again."""
    state = class_offer(level, lock=True)
    if seen != offer_token(state):
        raise conflict()
    if restored_from is None:
        _check_listed(state, wanted)
    before = history.offer_snapshot(state)
    # Only records that are in use, so nothing hidden is offered by mistake.
    active = {
        model: set(model.objects.filter(is_active=True).values_list("pk", flat=True))
        for model in (m.Board, m.Subject)
    }

    def audit(action, row, fields):
        record(action, request=request, target=row, changed_fields=fields)

    def remove(row):
        label, pk = str(row), row.pk
        row.delete()
        record(
            actions.ACADEMIC_DELETED,
            request=request,
            target_type=row._meta.label_lower,
            target_id=pk,
            target_label=label,
        )

    def set_list(rows, model, target, field, chosen) -> bool:
        if chosen is None or [(getattr(r, field), r.status) for r in rows] == list(chosen.items()):
            return False
        present = {getattr(row, field): row for row in rows}
        if set(chosen) - set(present) - active[target]:
            raise conflict()
        for pk, row in present.items():
            if pk not in chosen:
                remove(row)
        for place, (pk, value) in enumerate(chosen.items(), 1):
            row = present.get(pk)
            if row is None:
                new = model.objects.create(
                    class_level=level, **{field: pk}, status=value, sort_order=place
                )
                audit(actions.ACADEMIC_CREATED, new, ["status"])
                continue
            fields = [
                name
                for name, now in (("status", value), ("sort_order", place))
                if getattr(row, name) != now
            ]
            if fields:
                row.status, row.sort_order = value, place
                row.save(update_fields=[*fields, "updated_at"])
                names = {"sort_order": "sortOrder"}
                audit(actions.ACADEMIC_UPDATED, row, [names.get(name, name) for name in fields])
        return True

    def set_cells() -> bool:
        present = {(row.board_id, row.subject_id): row for row in state.cells}
        if {pair: row.status for pair, row in present.items()} == wanted.cells:
            return False
        new = {pair: value for pair, value in wanted.cells.items() if pair not in present}
        if any(b not in active[m.Board] or s not in active[m.Subject] for b, s in new):
            raise conflict()
        for pair, row in present.items():
            if pair not in wanted.cells:
                remove(row)
            elif row.status != wanted.cells[pair]:
                row.status = wanted.cells[pair]
                row.save(update_fields=["status", "updated_at"])
                audit(actions.ACADEMIC_UPDATED, row, ["status"])
        taken = set(
            m.Offering.objects.filter(pk__in=(ids or {}).values()).values_list("pk", flat=True)
        )
        for pair, value in new.items():
            former = (ids or {}).get(pair)
            row = m.Offering.objects.create(
                pk=former if former not in taken else None,
                class_level=level,
                board_id=pair[0],
                subject_id=pair[1],
                status=value,
            )
            audit(actions.ACADEMIC_CREATED, row, ["status"])
        return True

    try:
        parts = {
            "boards": set_list(state.boards, m.ClassBoard, m.Board, "board_id", wanted.boards),
            "subjects": set_list(
                state.subjects, m.ClassSubject, m.Subject, "subject_id", wanted.subjects
            ),
            "cells": set_cells(),
        }
    except ProtectedError as problem:
        courses = {str(link.course) for link in problem.protected_objects}
        raise in_use(
            [{"kind": "course", "label": label, "pageId": None} for label in sorted(courses)]
        ) from None
    changed = [name for name, did in parts.items() if did]
    if changed:
        history.start(history.OFFERS, level.pk, str(level), before)
        kind = history.Kind.CHANGED if restored_from is None else history.Kind.RESTORED
        now = history.offer_snapshot(class_offer(level))
        history.add(
            request, history.OFFERS, level.pk, str(level), kind, now, changed, restored_from
        )
    return changed
