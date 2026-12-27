"""Academic structure Admin API (Phase 2A; rules and screens: Phase 3, Part A).

GET    /api/admin/academics/<resource>/          list
POST   /api/admin/academics/<resource>/          create
GET    /api/admin/academics/<resource>/<id>/
PATCH  /api/admin/academics/<resource>/<id>/     change some fields
DELETE /api/admin/academics/<resource>/<id>/     409 "in_use" when something uses it
GET    /api/admin/academics/<resource>/<id>/uses/     pages and records that use it
POST   /api/admin/academics/<resource>/order/         {"ids": [...]}: all of them
GET    /api/admin/academics/class-levels/<id>/offer/  boards and subjects of one class
PUT    /api/admin/academics/class-levels/<id>/offer/  {"version", "boards", "subjects", "cells"}
GET    /api/admin/academics/offers/                   the same for every class

GET    /api/admin/academics/state/                    {"historyReady": yes or no}
GET    /api/admin/academics/<resource>/deleted/       deleted records, from their history
GET    /api/admin/academics/<resource>/<id>/history/  every version ("offers": by class id)
POST   /api/admin/academics/<resource>/<id>/history/<number>/restore/   {"updatedAt"}

PATCH and DELETE name the ``updatedAt`` that the person saw (see rules.py).

Resources: programmes, class-levels, boards, subjects, offerings,
academic-years, delivery-modes, courses, batches, fees.

Keys are camelCase (``sortOrder``, ``classLevelId``). Values are strictly
typed: text must be text, yes/no must be true/false, dates "YYYY-MM-DD",
amounts a string like "1500.00", links to other records their numeric id.
Reading needs "view academic structure"; changes need "manage academic
structure". Every change is audited by field name only.

Nothing here is shown on the public website yet.
"""

from __future__ import annotations

from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView, ApiError
from apps.audit import actions
from apps.audit.service import record

from . import history, restoring, rules, setup
from . import models as m
from .resources import RESOURCES, Resource, _field, apply, camel, row, store


def _resource(name: str) -> Resource:
    resource = RESOURCES.get(name)
    if resource is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    return resource


def _changeable(name: str) -> Resource:
    """Offers are changed for a whole class only, so that its history is complete."""
    if name == "offerings":
        raise ApiError(
            status.HTTP_409_CONFLICT, "use_offer", "Change this on the screen of the class."
        )
    return _resource(name)


class AcademicsView(AdminAPIView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)  # sign-in and permission first
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            history.require_ready()

    @property
    def required_perm(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return roles.VIEW_ACADEMICS
        return roles.MANAGE_ACADEMICS

    def _apply(self, res: Resource, obj, *, creating: bool) -> list[str]:
        names = {camel(n, _field(res.model, n)): n for n in res.fields}
        changed = apply(res, obj, self.body(), creating=creating)
        final = rules.check_change(
            self.request, obj, [names[key] for key in changed], creating=creating
        )
        return [key for key, name in names.items() if name in final]


class StateView(AcademicsView):
    def get(self, request):
        return Response({"historyReady": history.changeable()})


class ResourceListView(AcademicsView):
    def get(self, request, resource):
        res = _resource(resource)
        records = setup.rows(res.model)
        if res.model is m.Course and setup.ready():
            records = records.prefetch_related("offerings")
        return Response({"results": [row(res, obj) for obj in records[: rules.MAX_ROWS]]})

    def post(self, request, resource):
        res = _changeable(resource)
        obj = res.model()
        with transaction.atomic():
            obj.sort_order = rules.next_place(res.model)
            changed = self._apply(res, obj, creating=True)
            store(obj)
            history.created(request, resource, obj, changed)
            record(actions.ACADEMIC_CREATED, request=request, target=obj, changed_fields=changed)
        return Response(row(res, obj), status=status.HTTP_201_CREATED)


class ResourceDetailView(AcademicsView):
    def _get(self, res: Resource, pk: int, *, lock=False):
        queryset = res.model.objects.select_for_update() if lock else setup.rows(res.model)
        obj = queryset.filter(pk=pk).first()
        if obj is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        return obj

    def get(self, request, resource, pk):
        res = _resource(resource)
        return Response(row(res, self._get(res, pk)))

    def patch(self, request, resource, pk):
        res = _changeable(resource)
        with transaction.atomic():
            obj = self._get(res, pk, lock=True)
            rules.check_version(obj, self.body().get("updatedAt"))
            before = history.snapshot(resource, obj)
            changed = self._apply(res, obj, creating=False)
            if changed:
                store(obj)
                history.changed(request, resource, obj, before, changed)
                gate = rules.GATES.get(type(obj))
                approved = bool(gate and getattr(obj, gate)) and bool(
                    {"isPublished", "isApproved"} & set(changed)
                )
                fields = [*changed, rules.SECOND_PERSON] if approved else changed
                record(actions.ACADEMIC_UPDATED, request=request, target=obj, changed_fields=fields)
        return Response(row(res, obj))

    def delete(self, request, resource, pk):
        res = _changeable(resource)
        try:
            with transaction.atomic():
                obj = self._get(res, pk, lock=True)
                rules.check_version(obj, self.body().get("updatedAt"))
                rules.check_delete(obj)
                label = str(obj)
                history.deleted(request, resource, obj)
                obj.delete()
                record(
                    actions.ACADEMIC_DELETED,
                    request=request,
                    target_type=res.model._meta.label_lower,
                    target_id=pk,
                    target_label=label,
                )
        except ProtectedError:
            raise rules.in_use() from None
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResourceUsesView(ResourceDetailView):
    http_method_names = ["get", "head", "options"]

    def get(self, request, resource, pk):
        return Response({"results": rules.used_by(self._get(_resource(resource), pk))})


class ResourceOrderView(AcademicsView):
    def post(self, request, resource):
        rules.reorder(request, resource, _changeable(resource).model, self.body().get("ids"))
        return Response({"status": "ok"})


class ClassOfferView(AcademicsView):
    """The boards and subjects of ONE class. All seven classes work the same."""

    def get(self, request, pk):
        level = m.ClassLevel.objects.filter(pk=pk).first()
        if level is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        return Response(rules.offer(level))

    def put(self, request, pk):
        return Response(rules.offer(rules.save_offer(request, pk, self.body())))


class ClassOfferListView(AcademicsView):
    def get(self, request):
        levels = m.ClassLevel.objects.order_by("number")
        return Response({"results": [rules.offer(level) for level in levels]})


class DeletedView(AcademicsView):
    def get(self, request, resource):
        return Response({"results": history.deleted_records(resource, _resource(resource).model)})


class HistoryView(AcademicsView):
    """Every version of one record, the newest first. Also of a deleted one."""

    def get(self, request, resource, pk):
        model = m.ClassLevel if resource == history.OFFERS else _resource(resource).model
        obj = model.objects.filter(pk=pk).first()
        versions = history.versions(resource, pk)
        if obj is None and not versions:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        seen = None
        if obj is not None:
            offers = resource == history.OFFERS
            seen = rules.offer(obj)["version"] if offers else obj.updated_at.isoformat()
        return Response({"exists": obj is not None, "updatedAt": seen, "results": versions})


class RestoreView(AcademicsView):
    def post(self, request, resource, pk, number):
        seen = self.body().get("updatedAt")
        if resource == history.OFFERS:
            restoring.restore_offer(request, pk, number, seen)
        else:
            res = _changeable(resource)
            restoring.restore(request, resource, res, pk, number, seen)
        return HistoryView.get(self, request, resource, pk)
