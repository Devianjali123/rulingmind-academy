"""Media Library Admin API (Phase 2B Stage 7).

GET    /api/admin/media/                  images (?q ?folder ?kind ?use ?period ?sort ?bin ?page
                                          ?source ?licence)
POST   /api/admin/media/                  upload (multipart)
GET    /api/admin/media/<uid>/            one image: versions and where it is used
PATCH  /api/admin/media/<uid>/            {lockVersion, name, description, altText, kind, folder,
                                          source, licenceDetails, licenceEvidence, creditLine,
                                          licenceExpires, defaultCaption}
POST   /api/admin/media/<uid>/replace/    new picture (multipart; pages = drafts to update)
POST   /api/admin/media/<uid>/versions/<n>/use/    {lockVersion, pages}
POST   /api/admin/media/<uid>/bin/        {lockVersion} to the recycle bin
POST   /api/admin/media/<uid>/restore/    {lockVersion}
POST   /api/admin/media/<uid>/purge/      {lockVersion} permanent (Super Admin)
GET    /api/admin/media/<uid>/file/<n>/<size>/     the picture itself; "square" and
                                          "squaresm" are centred square crops (made once)

Stage 5-3 (decisions M1-M5): source and licence details, credit line, optional
licence expiry (a reminder only), default caption, the Banner and
Illustration kinds, testimonial photos in "where it is used", and square crops.
POST   /api/admin/media/folders/          {name}
PATCH  /api/admin/media/folders/<id>/     {name}; DELETE for empty folders

Nothing here is public: pictures too are sent only to signed-in administrators
who may view website content.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta

from django.conf import settings
from django.db import ProgrammingError
from django.db.models import Count, Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView, ApiError
from apps.adminconsole.throttles import AdminUserThrottle
from apps.cms.fields import clean_text

from . import images, services, storage, usage
from .models import MediaAsset, MediaFolder, MediaVersion

PAGE_SIZE = 24
NO_SUCH_TABLE = 1146
SORTS = {
    "newest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "name": ("name", "id"),
    "changed": ("-updated_at", "-id"),
}
PERIODS = {"week": 7, "month": 31, "year": 366}
#: A licence ending this soon (or already ended) is shown as a reminder only.
LICENCE_REMINDER_DAYS = 30


class UploadThrottle(AdminUserThrottle):
    """Per administrator; no IP address is involved."""

    def rate_for(self, view) -> str:
        return settings.MEDIA_LIBRARY["UPLOAD_RATE"]

    def get_cache_key(self, request, view):
        key = super().get_cache_key(request, view)
        return f"{key}:media" if key else None


class MediaView(AdminAPIView):
    #: HTTP method -> permission; reading needs "view website content".
    perms: dict[str, str] = {}

    @property
    def required_perm(self):
        return self.perms.get(self.request.method, roles.VIEW_CMS)

    def handle_exception(self, exc):
        if isinstance(exc, ProgrammingError) and exc.args and exc.args[0] == NO_SUCH_TABLE:
            exc = ApiError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "media_not_ready",
                "The Media Library is installed, but its database tables have not been added yet.",
            )
        return super().handle_exception(exc)


# --- reading input ----------------------------------------------------------------


def _bad_request() -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")


def _number(value) -> int:
    """A whole number from JSON, an address or a form field."""
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise _bad_request()
    if isinstance(value, str) and not (value.isascii() and value.isdigit() and len(value) < 12):
        raise _bad_request()
    return int(value)


def _yes(data, name: str) -> bool:
    return data.get(name) in (True, "true")


DETAILS = {
    # name in the request: (field, longest, several lines, required)
    "name": ("name", 120, False, True),
    "description": ("description", 500, True, False),
    "altText": ("alt_text", 200, False, False),
    # Stage 5-3 (M1, M2)
    "licenceDetails": ("licence_details", 300, True, False),
    "licenceEvidence": ("licence_evidence", 200, False, False),
    "creditLine": ("credit_line", 200, False, False),
    "defaultCaption": ("default_caption", 300, False, False),
}
EXTRA_KEYS = {"kind", "folder", "source", "licenceExpires"}


def _details(data, *, creating: bool) -> dict:
    found: dict = {}
    for key, (field, longest, multiline, required) in DETAILS.items():
        if key not in data and not (creating and required):
            continue
        text, problem = clean_text(data.get(key), max_length=longest, multiline=multiline)
        if problem or (required and not text):
            raise services.invalid(key, problem or "Enter a name.")
        found[field] = text
    if "kind" in data or creating:
        kind = data.get("kind") or MediaAsset.Kind.IMAGE.value
        if kind not in MediaAsset.Kind.values:
            raise services.invalid("kind", "Choose image, logo, banner or illustration.")
        found["kind"] = kind
    if "source" in data or creating:
        source = data.get("source") or ""
        if source and source not in MediaAsset.Source.values:
            raise services.invalid("source", "Choose own photo, staff, licensed stock or other.")
        if creating and not source:
            # Stage 5-5 (owner decision on 5-3): every new upload says where it
            # came from. Images uploaded earlier keep an empty source and show
            # "Source not recorded"; nothing is filled in for them.
            raise services.invalid(
                "source",
                "Choose where the image came from: own photo, staff, licensed stock or other.",
            )
        found["source"] = source
    if "licenceExpires" in data:
        value = data.get("licenceExpires")
        expires = None
        if value not in (None, ""):
            if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise services.invalid("licenceExpires", "Use a date written as YYYY-MM-DD.")
            try:
                expires = date.fromisoformat(value)
            except ValueError:
                raise services.invalid("licenceExpires", "Use a real date.") from None
        found["licence_expires"] = expires
    if "folder" in data:
        folder = None
        if data.get("folder") not in (None, ""):
            folder = MediaFolder.objects.filter(pk=_number(data.get("folder"))).first()
            if folder is None:
                raise services.invalid("folder", "This folder no longer exists.")
        found["folder"] = folder
    return found


def _picture(request) -> tuple[object, bool]:
    """The uploaded file and the confirmations that belong to it."""
    file = request.FILES.get("file")
    if file is None:
        raise services.invalid("file", "Choose an image.")
    if not _yes(request.data, "rightsConfirmed"):
        raise services.invalid("rightsConfirmed", "Confirm that the academy may use this image.")
    shows_people = _yes(request.data, "showsPeople")
    if shows_people and not _yes(request.data, "consentConfirmed"):
        raise services.invalid(
            "consentConfirmed",
            "Confirm consent for everyone who can be recognised (a parent's, for a child).",
        )
    return file, shows_people


def _pages(request, value) -> list[dict]:
    """[{"id", "lockVersion"}] of the page drafts to update."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            raise _bad_request() from None
    if value in (None, []):
        return []
    if not isinstance(value, list) or len(value) > 500:
        raise _bad_request()
    if not request.user.has_perm(roles.EDIT_CONTENT):
        raise ApiError(status.HTTP_403_FORBIDDEN, "forbidden", "You do not have access to this.")
    rows = []
    for row in value:
        if not isinstance(row, dict):
            raise _bad_request()
        rows.append({"id": _number(row.get("id")), "lockVersion": _number(row.get("lockVersion"))})
    return rows


# --- payloads ---------------------------------------------------------------------


def _iso(value):
    return value.isoformat() if value else None


def version_row(version: MediaVersion) -> dict:
    return {
        "number": version.number,
        "width": version.width,
        "height": version.height,
        "bytes": version.files["full"]["bytes"],
        "storedBytes": version.total_bytes,
        "transparent": version.transparent,
        "sourceFormat": version.source_format,
        "showsPeople": version.shows_people,
        "uploadedBy": version.uploaded_by_email or None,
        "uploadedAt": _iso(version.created_at),
    }


def licence_expiring(asset: MediaAsset) -> bool:
    if asset.licence_expires is None:
        return False
    return asset.licence_expires <= timezone.localdate() + timedelta(days=LICENCE_REMINDER_DAYS)


def asset_row(asset: MediaAsset, version: MediaVersion, uses: list[dict]) -> dict:
    return {
        "id": asset.uid,
        "name": asset.name,
        "kind": asset.kind,
        "description": asset.description,
        "altText": asset.alt_text,
        "source": asset.source,
        "sourceRecorded": bool(asset.source),
        # Called licensed only with the licence details and evidence recorded (M1).
        "licensed": asset.source == MediaAsset.Source.LICENSED_STOCK
        and bool(asset.licence_details and asset.licence_evidence),
        "licenceDetails": asset.licence_details,
        "licenceEvidence": asset.licence_evidence,
        "creditLine": asset.credit_line,
        "licenceExpires": asset.licence_expires.isoformat() if asset.licence_expires else None,
        "licenceExpiring": licence_expiring(asset),
        "defaultCaption": asset.default_caption,
        "testimonialUses": sum(1 for use in uses if use.get("type") == "testimonial"),
        "folder": {"id": asset.folder_id, "name": asset.folder.name} if asset.folder_id else None,
        "lockVersion": asset.lock_version,
        "createdAt": _iso(asset.created_at),
        "updatedAt": _iso(asset.updated_at),
        "binnedAt": _iso(asset.binned_at),
        "useCount": len(uses),
        "current": version_row(version),
    }


def asset_detail(uid: str) -> dict:
    asset = MediaAsset.objects.select_related("folder").filter(uid=uid).first()
    if asset is None:
        raise services.not_found()
    versions = list(asset.versions.all())
    current = next(version for version in versions if version.number == asset.current_version)
    uses = usage.current_uses().get(uid, [])
    return {
        **asset_row(asset, current, uses),
        "versions": [version_row(version) for version in versions],
        "uses": uses,
        # Every kept version naming the image (pages and testimonial history),
        # and how many of them are testimonial history entries.
        "olderPageVersions": usage.in_older_versions(uid),
        "olderTestimonialVersions": usage.in_testimonial_history(uid),
    }


def folder_list() -> list[dict]:
    folders = MediaFolder.objects.annotate(
        images=Count("assets", filter=Q(assets__binned_at=None)), everything=Count("assets")
    )
    return [
        {"id": f.pk, "name": f.name, "imageCount": f.images, "isEmpty": f.everything == 0}
        for f in folders
    ]


# --- images -----------------------------------------------------------------------


class MediaListView(MediaView):
    perms = {"POST": roles.MANAGE_MEDIA}
    parser_classes = [MultiPartParser]
    throttle_classes = [UploadThrottle]

    def get(self, request):
        in_bin = request.query_params.get("bin") == "1"
        place = MediaAsset.objects.filter(binned_at__isnull=not in_bin)
        uses = usage.current_uses()
        assets = self._filtered(place, uses, request.query_params)
        found = assets.count()
        pages = max(1, math.ceil(found / PAGE_SIZE))
        page = min(max(1, _number(request.query_params.get("page") or 1)), pages)
        shown = list(assets.select_related("folder")[(page - 1) * PAGE_SIZE : page * PAGE_SIZE])
        versions = {
            (version.asset_id, version.number): version
            for version in MediaVersion.objects.filter(asset__in=[asset.pk for asset in shown])
        }
        return Response(
            {
                "results": [
                    asset_row(
                        asset, versions[asset.pk, asset.current_version], uses.get(asset.uid, [])
                    )
                    for asset in shown
                ],
                "page": page,
                "pages": pages,
                "found": found,
                "total": place.count(),
                "binCount": MediaAsset.objects.exclude(binned_at=None).count(),
                "folders": folder_list(),
                "limits": {
                    "bytes": settings.MEDIA_LIBRARY["MAX_BYTES"],
                    "pixels": settings.MEDIA_LIBRARY["MAX_PIXELS"],
                },
            }
        )

    @staticmethod
    def _filtered(assets, uses, params):
        query = (params.get("q") or "").strip()[:100]
        if query:
            assets = assets.filter(Q(name__icontains=query) | Q(description__icontains=query))
        if params.get("kind") in MediaAsset.Kind.values:
            assets = assets.filter(kind=params["kind"])
        if params.get("source") == "none":
            assets = assets.filter(source="")
        elif params.get("source") in MediaAsset.Source.values:
            assets = assets.filter(source=params["source"])
        if params.get("licence") == "expiring":
            assets = assets.filter(
                licence_expires__lte=timezone.localdate() + timedelta(days=LICENCE_REMINDER_DAYS)
            )
        if params.get("use") == "testimonial":
            assets = assets.filter(
                uid__in=[
                    uid
                    for uid, found in uses.items()
                    if any(use.get("type") == "testimonial" for use in found)
                ]
            )
        if params.get("folder") == "none":
            assets = assets.filter(folder=None)
        elif params.get("folder"):
            assets = assets.filter(folder=_number(params["folder"]))
        if params.get("use") == "used":
            assets = assets.filter(uid__in=list(uses))
        elif params.get("use") == "unused":
            assets = assets.exclude(uid__in=list(uses))
        if params.get("period") in PERIODS:
            since = timezone.now() - timedelta(days=PERIODS[params["period"]])
            assets = assets.filter(created_at__gte=since)
        return assets.order_by(*SORTS.get(params.get("sort"), SORTS["newest"]))

    def post(self, request):
        details = _details(request.data, creating=True)
        file, shows_people = _picture(request)
        asset = services.upload(
            request,
            file,
            details,
            shows_people=shows_people,
            allow_copy=_yes(request.data, "allowCopy"),
        )
        return Response(asset_detail(asset.uid), status=status.HTTP_201_CREATED)


class MediaDetailView(MediaView):
    perms = {"PATCH": roles.MANAGE_MEDIA}

    def get(self, request, uid):
        return Response(asset_detail(uid))

    def patch(self, request, uid):
        data = self.body()
        if set(data) - {*DETAILS, *EXTRA_KEYS, "lockVersion"}:
            raise _bad_request()
        details = _details(data, creating=False)
        services.update(request, uid, _number(data.get("lockVersion")), details)
        return Response(asset_detail(uid))


class MediaReplaceView(MediaView):
    perms = {"POST": roles.MANAGE_MEDIA}
    parser_classes = [MultiPartParser]
    throttle_classes = [UploadThrottle]

    def post(self, request, uid):
        file, shows_people = _picture(request)
        updated = services.replace(
            request,
            uid,
            file,
            _number(request.data.get("lockVersion")),
            _pages(request, request.data.get("pages")),
            shows_people=shows_people,
        )
        return Response({"updatedPages": updated, "image": asset_detail(uid)})


class MediaUseVersionView(MediaView):
    perms = {"POST": roles.MANAGE_MEDIA}

    def post(self, request, uid, number):
        data = self.body()
        updated = services.use_version(
            request,
            uid,
            int(number),
            _number(data.get("lockVersion")),
            _pages(request, data.get("pages")),
        )
        return Response({"updatedPages": updated, "image": asset_detail(uid)})


class MediaBinView(MediaView):
    perms = {"POST": roles.BIN_MEDIA}

    def post(self, request, uid):
        services.move_to_bin(request, uid, _number(self.body().get("lockVersion")))
        return Response(asset_detail(uid))


class MediaRestoreView(MediaView):
    perms = {"POST": roles.BIN_MEDIA}

    def post(self, request, uid):
        services.restore(request, uid, _number(self.body().get("lockVersion")))
        return Response(asset_detail(uid))


class MediaPurgeView(MediaView):
    perms = {"POST": roles.PURGE_MEDIA}

    def post(self, request, uid):
        services.purge(request, uid, _number(self.body().get("lockVersion")))
        return Response({"status": "ok"})


class MediaFileView(MediaView):
    def get(self, request, uid, number, size):
        version = MediaVersion.objects.filter(asset__uid=uid, number=int(number)).first()
        if version is None or size not in (*images.SIZES, *images.SQUARE_SIZES):
            raise services.not_found()
        if size in images.SQUARE_SIZES:
            services.ensure_square(version)
            name = size
        else:
            # A small picture has fewer copies: use the next larger one.
            names = list(images.SIZES)
            name = next(n for n in names[names.index(size) :] if n in version.files)
        try:
            file = storage.path_of(version.folder_path, name).open("rb")
        except OSError:
            raise ApiError(
                status.HTTP_404_NOT_FOUND, "file_missing", "The file of this image is missing."
            ) from None
        response = FileResponse(file, content_type="image/webp")
        response["Content-Disposition"] = "inline"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        response["X-Content-Type-Options"] = "nosniff"
        return response


# --- folders ----------------------------------------------------------------------


def _folder_name(data) -> str:
    name, problem = clean_text(data.get("name"), max_length=60, multiline=False)
    if problem or not name:
        raise services.invalid("name", problem or "Enter a folder name.")
    return name


class FolderListView(MediaView):
    perms = {"POST": roles.MANAGE_MEDIA}

    def get(self, request):
        return Response({"results": folder_list()})

    def post(self, request):
        folder = services.save_folder(request, _folder_name(self.body()))
        return Response({"id": folder.pk, "results": folder_list()}, status=status.HTTP_201_CREATED)


class FolderDetailView(MediaView):
    perms = {"PATCH": roles.MANAGE_MEDIA, "DELETE": roles.BIN_MEDIA}

    def get(self, request, pk):
        raise services.not_found()

    def patch(self, request, pk):
        services.save_folder(request, _folder_name(self.body()), pk)
        return Response({"results": folder_list()})

    def delete(self, request, pk):
        services.delete_folder(request, pk)
        return Response({"results": folder_list()})
