"""Which images the public website may show, and their public addresses
(Phase 2D-2, decisions W3, W8 and W9).

An image may be shown only while all of this holds, checked again at every
request:

* the exact version exists and its image is not in the recycle bin;
* its licence has not expired (W8). An expired image is only hidden: it is
  never moved to the recycle bin or deleted, and it comes back if the
  licence date is extended;
* something public uses that exact version now (``apps.cms.public``).

The public address names the image's random id (32 hexadecimal characters,
never a database number) and version. Only the processed WebP copies are
ever sent; the uploaded file itself is not kept at all.
"""

from __future__ import annotations

from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone

from apps.media_library.models import MediaAsset, MediaVersion
from apps.media_library.references import caption_for

#: Sizes the page designs use. The largest copy ("full") is not public.
PAGE_SIZES = ("thumb", "medium", "large")
#: Square crops of testimonial photos.
SQUARE_SIZES = ("square", "squaresm")
PREFIX = "/api/public/media"


def address(uid: str, number: int) -> str:
    """Without the size: the website adds /thumb, /medium, /large or a square size."""
    return f"{PREFIX}/{uid}/{number}"


def _usable() -> Q:
    today = timezone.localdate()
    return Q(asset__binned_at__isnull=True) & (
        Q(asset__licence_expires__isnull=True) | Q(asset__licence_expires__gte=today)
    )


def usable_version(uid: str, number: int) -> MediaVersion | None:
    """The version, if its image may be shown at all (not binned, licence
    valid). Whether anything public uses it is checked separately."""
    try:
        return (
            MediaVersion.objects.filter(_usable(), asset__uid=uid, number=number)
            .select_related("asset")
            .first()
        )
    except DatabaseError as error:
        from .public import schema_missing

        if schema_missing(error):
            return None
        raise


def shown_images(pairs: set[tuple[str, int]]) -> dict:
    """For each (id, version) that may be shown: a function that turns a
    page's reference into what visitors receive (the address, the caption of
    that place or else the image's default caption, and the credit line)."""
    if not pairs:
        return {}
    uids = {uid for uid, _number in pairs}
    try:
        rows = list(
            MediaVersion.objects.filter(_usable(), asset__uid__in=uids).select_related("asset")
        )
    except DatabaseError as error:
        from .public import schema_missing

        if schema_missing(error):
            return {}
        raise
    found = {}
    for version in rows:
        key = (version.asset.uid, version.number)
        if key not in pairs:
            continue
        asset: MediaAsset = version.asset
        found[key] = _public_reference(asset, version)
    return found


def _public_reference(asset: MediaAsset, version: MediaVersion):
    def make(reference: dict) -> dict:
        return {
            "id": asset.uid,
            "version": version.number,
            "src": address(asset.uid, version.number),
            "caption": caption_for(reference, asset),
            "credit": asset.credit_line or "",
            "width": version.width,
            "height": version.height,
        }

    return make
