"""Public read API for the website (Phase 2D-1 and 2D-2). No sign-in.

GET /api/public/site/                         header, footer, details, official
                                              contact details, legal, search
                                              defaults; ``ready`` and the list
                                              of published page paths
GET /api/public/pages/?path=/class-6          one published page
GET /api/public/live/?path=/class-6           is a page published there, and are the
                                              site-wide areas ready? (Phase 2D C3)
GET /api/public/media/<id>/<version>/<size>/  one image copy (WebP): thumb,
                                              medium, large, square, squaresm

Only published content, through the allow-lists of ``apps.cms.public``. A
page that does not exist, one that is not published and a malformed path all
give the same 404 ``{"status": "not_found"}``; an image that may not be shown
gives the same 404 as one that does not exist. No parameter shows a draft,
an older version or a preview: other parameters are ignored.

Every answer: ``Cache-Control: no-store`` for data (W2) and ``public,
max-age=0, must-revalidate`` with an ETag for images (W3), ``X-Robots-Tag:
noindex, nofollow`` (W6), ``nosniff``. No session or CSRF cookie is read or
set, nothing is written to the database, and no address is stored; the
image rate limit keys its counter by a keyed hash only (apps.core.net).
"""

from __future__ import annotations

import re

from django.http import FileResponse, HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import net
from apps.core.ratelimit import SharedRateThrottle
from apps.media_library import storage

from . import public, public_media
from .models import PATH_VALIDATOR

PAGE_PATH = re.compile(PATH_VALIDATOR.regex.pattern)
UID = re.compile(r"^[0-9a-f]{32}$")
ROBOTS = "noindex, nofollow"
NOT_FOUND = {"status": "not_found"}


def _headers(response, cache: str = "no-store"):
    response["Cache-Control"] = cache
    response["X-Robots-Tag"] = ROBOTS
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "same-origin"
    return response


class PublicView(APIView):
    """No authentication at all: a session cookie is neither read nor needed,
    so a signed-in administrator receives exactly what a visitor receives."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    http_method_names = ["get", "head"]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if not response.has_header("Cache-Control"):  # refusals made by DRF itself (405, 429)
            _headers(response)
        return response


def _not_found() -> Response:
    return _headers(Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND))


class SiteView(PublicView):
    def get(self, request):
        return _headers(Response(public.site()))


class PageView(PublicView):
    def get(self, request):
        path = request.query_params.get("path", "")
        if not isinstance(path, str) or len(path) > 200 or not PAGE_PATH.match(path):
            return _not_found()
        found = public.page(path)
        return _not_found() if found is None else _headers(Response(found))


class LiveView(PublicView):
    """Asked by the website before it shows a page in CMS mode (Phase 2D C3), so that an
    address with no published page gets a real 404 and an unready website a real 503.
    Two yes/no answers only: never a page, an ID or a reason. A malformed path is simply
    not live."""

    def get(self, request):
        path = request.query_params.get("path", "")
        valid = isinstance(path, str) and len(path) <= 200 and bool(PAGE_PATH.match(path))
        return _headers(
            Response({"live": valid and public.is_live(path), "ready": public.site_ready()})
        )


class MediaRateThrottle(SharedRateThrottle):
    """Per client, by a keyed hash of its address (never the address)."""

    scope = "public-media"
    rate = "600/min"

    def get_cache_key(self, request, view):
        return f"public-media:{net.rate_key(request, salt='public-media')}"


class MediaView(PublicView):
    throttle_classes = [MediaRateThrottle]

    def get(self, request, uid, number, size):
        square = size in public_media.SQUARE_SIZES
        if not UID.match(uid) or size not in (*public_media.PAGE_SIZES, *public_media.SQUARE_SIZES):
            return _not_found()
        version = public_media.usable_version(uid, number)
        if version is None or not public.image_in_use(uid, number, square=square):
            return _not_found()
        if square:
            name = size  # made when the photo was chosen; never made here
        else:
            # A small picture has fewer copies: the next larger one, at most "full".
            names = ["thumb", "medium", "large", "full"]
            name = next((n for n in names[names.index(size) :] if n in version.files), None)
            if name is None:
                return _not_found()
        try:
            path = storage.path_of(version.folder_path, name)
        except ValueError:
            return _not_found()
        digest = (version.files.get(name) or {}).get("sha256") or version.source_sha256
        etag = f'"{digest[:32]}-{name}"'
        cache = "public, max-age=0, must-revalidate"
        if etag in request.headers.get("If-None-Match", ""):
            response = _headers(HttpResponse(status=status.HTTP_304_NOT_MODIFIED), cache)
        else:
            try:
                file = path.open("rb")
            except OSError:
                return _not_found()
            response = _headers(FileResponse(file, content_type="image/webp"), cache)
            response["Content-Disposition"] = "inline"
        response["ETag"] = etag
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        return response
