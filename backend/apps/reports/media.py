"""R6: media usage. Read-only.

"Used" means named by a page or a site-wide area now (its draft or its live
version), worked out the same way as on the Media screen. An image in the
recycle bin is counted apart, never as unused.
"""

from __future__ import annotations

from django.db.models import Sum

from apps.media_library.models import MediaAsset, MediaVersion
from apps.media_library.usage import current_uses

from .filters import Filters

STATES = ("used", "unused", "binned", "missing_alt", "shows_people")
COUNT_NAMES = {"missing_alt": "missingAlt", "shows_people": "showsPeople"}
LIMIT = 200


def _current_versions(assets) -> dict[int, MediaVersion]:
    found = {}
    for version in MediaVersion.objects.filter(asset__in=[a.pk for a in assets]).only(
        "asset_id", "number", "total_bytes", "shows_people", "width", "height"
    ):
        found[(version.asset_id, version.number)] = version
    return {a.pk: found.get((a.pk, a.current_version)) for a in assets}


def media(request, filters: Filters, *, everything: bool = False) -> dict:
    """The screen lists the first ``LIMIT`` images; an export asks for every one."""
    limit = None if everything else LIMIT
    uses = current_uses()
    assets = list(MediaAsset.objects.select_related("folder").order_by("-created_at", "-id"))
    current = _current_versions(assets)

    def states(asset) -> list[str]:
        version = current.get(asset.pk)
        found = []
        if asset.binned_at:
            found.append("binned")
        else:
            found.append("used" if asset.uid in uses else "unused")
            if not asset.alt_text.strip():
                found.append("missing_alt")
        if version is not None and version.shows_people:
            found.append("shows_people")
        return found

    rows = []
    for asset in assets:
        version = current.get(asset.pk)
        rows.append(
            {
                "uid": asset.uid,
                "name": asset.name,
                "kind": asset.kind,
                "folder": asset.folder.name if asset.folder_id else None,
                "states": states(asset),
                "uses": len(uses.get(asset.uid, [])),
                "bytes": version.total_bytes if version else None,
                "width": version.width if version else None,
                "height": version.height if version else None,
                "uploadedAt": asset.created_at.isoformat(),
                "binnedAt": asset.binned_at.isoformat() if asset.binned_at else None,
            }
        )
    shown = [r for r in rows if not filters.status or filters.status in r["states"]]
    count = {state: sum(state in r["states"] for r in rows) for state in STATES}
    live = [r for r in rows if "binned" not in r["states"]]
    return {
        "counts": {
            "total": len(live),
            "images": sum(r["kind"] == MediaAsset.Kind.IMAGE for r in live),
            "logos": sum(r["kind"] == MediaAsset.Kind.LOGO for r in live),
            **{COUNT_NAMES.get(state, state): n for state, n in count.items()},
            "storageBytes": MediaVersion.objects.aggregate(total=Sum("total_bytes"))["total"] or 0,
            "currentBytes": sum(r["bytes"] or 0 for r in rows),
        },
        "images": shown[:limit],
        "shown": len(shown[:limit]),
        "matching": len(shown),
    }
