"""Links from pages and settings to exact image versions.

Stored as {"id": "<32 hex characters>", "version": <number>}, optionally
with "caption": the caption for that one place, which overrides the image's
default caption there without changing it (Stage 5-3, decision M2). This
module knows only the media tables, so the page validation can use it.
"""

from __future__ import annotations

import re
import unicodedata

from .models import MediaAsset, MediaVersion

UID = re.compile(r"^[0-9a-f]{32}$")
CAPTION_MAX = 300


def _caption(value) -> str | None:
    """A one-line caption, or None when it is not acceptable."""
    if not isinstance(value, str):
        return None
    value = "".join(
        ch
        for ch in unicodedata.normalize("NFC", value)
        if unicodedata.category(ch)[0] != "C" or ch == " "
    )
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) <= CAPTION_MAX else None


def caption_for(reference: dict | None, asset: MediaAsset | None) -> str:
    """The caption shown in one place: its own, or else the image's default."""
    own = (reference or {}).get("caption") or ""
    return own or (asset.default_caption if asset is not None else "")


def clean_reference(value, path: str, errors, refs: set) -> dict | None:
    if value in (None, "", {}):
        return None
    caption = None
    if isinstance(value, dict) and "caption" in value:
        caption = _caption(value["caption"])
        if caption is None:
            errors.add(f"{path}.caption", f"Use a caption of at most {CAPTION_MAX} characters.")
            return None
        value = {key: item for key, item in value.items() if key != "caption"}
    if (
        not isinstance(value, dict)
        or set(value) != {"id", "version"}
        or not isinstance(value["id"], str)
        or not UID.match(value["id"])
        or not isinstance(value["version"], int)
        or isinstance(value["version"], bool)
        or not 1 <= value["version"] <= 100_000
    ):
        errors.add(path, "Choose an image from the Media Library.")
        return None
    refs.add(("media", f"{value['id']}:{value['version']}", path))
    cleaned = {"id": value["id"], "version": value["version"]}
    if caption:
        cleaned["caption"] = caption
    return cleaned


def image_names(refs: set) -> dict[str, dict]:
    """Names of the images named in ``refs``, for the page editor."""
    uids = {value.split(":")[0] for kind, value, _ in refs if kind == "media"}
    if not uids:
        return {}
    return {
        uid: {"name": name, "altText": alt, "current": current}
        for uid, name, alt, current in MediaAsset.objects.filter(uid__in=uids).values_list(
            "uid", "name", "alt_text", "current_version"
        )
    }


def reference_problems(refs: set, *, lock: bool = False, kind: str | None = None) -> list[dict]:
    """Problems with the images named in ``refs``.

    ``lock`` holds the images until the transaction ends, so that an image
    cannot be moved to the recycle bin while a page starts to use it.
    """
    wanted = sorted((ref for ref in refs if ref[0] == "media"), key=lambda ref: ref[2])
    if not wanted:
        return []
    uids = {value.split(":")[0] for _, value, _ in wanted}
    assets = MediaAsset.objects.filter(uid__in=uids).order_by("pk")
    if lock:
        assets = assets.select_for_update()
    found = {asset.uid: asset for asset in assets}
    versions = {
        f"{uid}:{number}"
        for uid, number in MediaVersion.objects.filter(asset__uid__in=uids).values_list(
            "asset__uid", "number"
        )
    }
    problems = []
    for _, value, path in wanted:
        asset = found.get(value.split(":")[0])
        message = None
        if asset is None or value not in versions:
            message = "This image is no longer in the Media Library. Choose another one."
        elif asset.binned_at is not None:
            message = f"“{asset.name}” is in the recycle bin. Restore it first, or choose another."
        elif kind and asset.kind != kind:
            message = f"“{asset.name}” is not marked as a logo."
        if message:
            problems.append({"path": path, "message": message})
    return problems


def testimonial_photo_problem(uid, number, *, lock: bool = False):
    """(message, version) for a picture chosen as a testimonial photo (M5).

    It must be an existing, current-library image (not a logo, banner or
    illustration, and not in the recycle bin), marked as showing people (which
    needed the consent confirmation when it was uploaded), and at least
    400 × 400 pixels. ``lock`` holds the image until the transaction ends, so
    it cannot be moved to the recycle bin while a testimonial starts to use it.
    """
    from .images import TESTIMONIAL_MIN_SIDE

    if (
        not isinstance(uid, str)
        or not UID.match(uid)
        or isinstance(number, bool)
        or not isinstance(number, int)
        or not 1 <= number <= 100_000
    ):
        return "Choose a photo from the Media Library.", None
    assets = MediaAsset.objects.filter(uid=uid)
    if lock:
        assets = assets.select_for_update()
    asset = assets.first()
    version = asset.versions.filter(number=number).first() if asset else None
    if version is None:
        return "This photo is no longer in the Media Library. Choose another one.", None
    if asset.binned_at is not None:
        return f"“{asset.name}” is in the recycle bin. Restore it first, or choose another.", None
    if asset.kind != MediaAsset.Kind.IMAGE:
        return "Choose a photo marked as an image (not a logo, banner or illustration).", None
    if not version.shows_people:
        return (
            "This picture is not marked as showing people, so no consent was confirmed "
            "for it. Upload the photo again with that confirmation."
        ), None
    if min(version.width, version.height) < TESTIMONIAL_MIN_SIDE:
        return (
            f"Testimonial photos must be at least {TESTIMONIAL_MIN_SIDE} × "
            f"{TESTIMONIAL_MIN_SIDE} pixels; this one is {version.width} × {version.height}."
        ), None
    return None, version
