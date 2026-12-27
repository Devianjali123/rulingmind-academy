"""Admin API of the six site-wide areas (header, footer, details, contact,
search, legal).

GET    /api/admin/cms/site/                       the areas and their status
GET    /api/admin/cms/site/<key>/                 fields, draft, checks, review
PUT    /api/admin/cms/site/<key>/draft/           {lockVersion, content}
POST   /api/admin/cms/site/<key>/submit/          {lockVersion, note?}
POST   /api/admin/cms/site/<key>/reject/          {lockVersion, comment}
POST   /api/admin/cms/site/<key>/publish/         {lockVersion, confirmedLinks, note?}
GET    /api/admin/cms/site/<key>/revisions/
GET    /api/admin/cms/site/<key>/revisions/<n>/
POST   /api/admin/cms/site/<key>/revisions/<n>/restore/   {lockVersion}

Header, footer and search: Editors prepare drafts, Publishers and Super
Admins publish. Website details, contact and legal: Super Admin only.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView, ApiError
from apps.adminconsole.permissions import Denied
from apps.adminconsole.session import console_role
from apps.media_library.references import image_names

from . import approval, site_store
from .models import Page
from .site_areas import AREAS, BY_KEY, Area, clean
from .views import _email, _iso, _text, revision_row


def _not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")


def _spec(key: str) -> Area:
    if key not in BY_KEY:
        raise _not_found()
    return BY_KEY[key]


def _may(request, spec: Area, perm: str) -> bool:
    """``super_admin_only``: only a Super Admin edits. Approving and publishing
    follow ``publish_perm`` and the two-person rule (decision D1)."""
    editing = perm != spec.publish_perm
    if editing and spec.super_admin_only and console_role(request.user) != roles.SUPER_ADMIN:
        return False
    return request.user.has_perm(perm)


def _rights(request, spec: Area) -> dict:
    return {
        "mayEdit": _may(request, spec, spec.edit_perm),
        "mayPublish": _may(request, spec, spec.publish_perm),
    }


def _page_titles() -> list[dict]:
    """The search title and description of every page, as saved in its draft."""
    return [
        {
            "id": page.pk,
            "path": page.path,
            "title": page.title,
            "seoTitle": page.draft_content.get("seo", {}).get("title", ""),
            "seoDescription": page.draft_content.get("seo", {}).get("description", ""),
        }
        for page in Page.objects.only("path", "title", "draft_content").order_by("path")
    ]


def area_detail(request, key: str) -> dict:
    spec = _spec(key)
    area = site_store.row(key)
    content = area.draft_content if area else spec.empty()
    _, _, refs = clean(spec, content)
    nothing = {"problems": [], "notices": [], "unpublishedLinks": []}
    return {
        **site_store.summary(spec, area),
        **_rights(request, spec),
        "setUp": site_store.ready(),
        "parts": spec.describe(),
        "content": content,
        "images": image_names(refs),
        "checks": site_store.checks(spec, content) if area else nothing,
        "review": {
            "state": area.review_state if area else Page.Review.NONE,
            "comment": area.review_comment if area else "",
            "submittedAt": _iso(area.submitted_at) if area else None,
            "submittedBy": _email(area.submitted_by) if area else None,
        },
        "publishedBy": _email(area.published_by) if area else None,
        "approval": approval.state(area, request.user)
        if area
        else {"inReview": False, "ownChanges": False},
        **({"pages": _page_titles()} if key == "search" else {}),
    }


class AreaListView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request):
        saved = {area.key: area for area in site_store.rows()}
        return Response(
            {
                "setUp": site_store.ready(),
                "results": [
                    {**site_store.summary(spec, saved.get(spec.key)), **_rights(request, spec)}
                    for spec in AREAS
                ],
            }
        )


class AreaView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request, key):
        return Response(area_detail(request, key))


class _ChangeView(AdminAPIView):
    """Every change checks the right for this one area first."""

    required_perm = roles.VIEW_CMS
    publishes = False

    def allow(self, key: str) -> None:
        spec = _spec(key)
        if not _may(self.request, spec, spec.publish_perm if self.publishes else spec.edit_perm):
            raise Denied("forbidden")


class AreaDraftView(_ChangeView):
    def put(self, request, key):
        self.allow(key)
        data = self.body()
        saved = site_store.save_draft(request, key, data.get("lockVersion"), data.get("content"))
        return Response({"saved": saved, "area": area_detail(request, key)})


class AreaSubmitView(_ChangeView):
    def post(self, request, key):
        self.allow(key)
        data = self.body()
        note = _text(data, "note", max_length=300)
        site_store.submit(request, key, data.get("lockVersion"), note)
        return Response(area_detail(request, key))


class AreaRejectView(_ChangeView):
    publishes = True

    def post(self, request, key):
        self.allow(key)
        data = self.body()
        comment = _text(data, "comment", max_length=1000, required=True)
        site_store.reject(request, key, data.get("lockVersion"), comment)
        return Response(area_detail(request, key))


class AreaPublishView(_ChangeView):
    publishes = True

    def post(self, request, key):
        self.allow(key)
        data = self.body()
        note = _text(data, "note", max_length=300)
        site_store.publish(request, key, data.get("lockVersion"), data.get("confirmedLinks"), note)
        return Response(area_detail(request, key))


class AreaRevisionListView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request, key):
        _spec(key)
        area = site_store.row(key)
        versions = area.revisions.defer("content").order_by("-number")[:300] if area else []
        return Response(
            {"results": [revision_row(row, area.published_revision_id) for row in versions]}
        )


class AreaRevisionView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request, key, number):
        spec = _spec(key)
        area = site_store.row(key)
        version = area.revisions.filter(number=number).first() if area else None
        if version is None:
            raise _not_found()
        _, _, refs = clean(spec, version.content)
        return Response(
            {
                **revision_row(version, area.published_revision_id),
                "content": version.content,
                "images": image_names(refs),
            }
        )


class AreaRestoreView(_ChangeView):
    def post(self, request, key, number):
        self.allow(key)
        site_store.restore(request, key, self.body().get("lockVersion"), number)
        return Response(area_detail(request, key))
