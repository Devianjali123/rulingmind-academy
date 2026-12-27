"""Media Library actions: upload, edit, replace, recycle bin, folders.

Rules (approved Stage 7 plan):
* replacing adds a version; only the page drafts ticked by the person change,
  each with a normal history entry. Live pages change when they are published;
* an image used by a draft, a live page, the logo or a testimonial (any
  status, Stage 5-3) cannot go to the bin;
* permanent deletion starts from the bin and is refused while any kept page
  version or testimonial history entry still names the image;
* locks are taken in one order (pages, then images) so that saving a page and
  changing an image at the same moment wait for each other.

Audit entries name the image and what was done, never its description.
"""

from __future__ import annotations

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status

from apps.adminconsole.api import ApiError
from apps.audit import actions
from apps.audit.service import record
from apps.cms.models import Page
from apps.cms.services import save_draft

from . import images, storage, usage
from .models import MediaAsset, MediaFolder, MediaVersion


def refused(code: str, message: str, http_status=status.HTTP_409_CONFLICT, **extra) -> ApiError:
    return ApiError(http_status, code, message, **extra)


def invalid(field: str, message: str) -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "invalid", message, fields={field: [message]})


def not_found() -> ApiError:
    return refused("not_found", "Not found.", status.HTTP_404_NOT_FOUND)


def locked(uid: str, lock_version: int, *, binned: bool = False) -> MediaAsset:
    asset = MediaAsset.objects.select_for_update().filter(uid=uid).first()
    if asset is None:
        raise not_found()
    if (asset.binned_at is not None) != binned:
        raise refused(
            "wrong_place",
            "This image is not in the recycle bin."
            if binned
            else "This image is in the recycle bin. Restore it first.",
        )
    if lock_version != asset.lock_version:
        raise refused("edit_conflict", "Someone else changed this image. Reload it and try again.")
    return asset


# --- uploading --------------------------------------------------------------------


def _process(upload, kind: str) -> images.Processed:
    try:
        lossless = kind in (MediaAsset.Kind.LOGO, MediaAsset.Kind.ILLUSTRATION)
        return images.process(upload, lossless=lossless)
    except images.ImageRefused as problem:
        raise invalid("file", str(problem)) from None


def _check_space(extra: int) -> None:
    used = MediaVersion.objects.aggregate(total=Sum("total_bytes"))["total"] or 0
    if used + extra > settings.MEDIA_LIBRARY["MAX_TOTAL_BYTES"]:
        raise refused(
            "library_full",
            "The Media Library is full. Delete unused images permanently to make room.",
        )


def _add_version(request, asset, number, done: images.Processed, folder_path, shows_people):
    return MediaVersion.objects.create(
        asset=asset,
        number=number,
        folder_path=folder_path,
        width=done.width,
        height=done.height,
        transparent=done.transparent,
        source_format=done.source_format,
        source_sha256=done.source_sha256,
        total_bytes=done.total_bytes,
        files=done.files,
        shows_people=shows_people,
        uploaded_by=request.user,
        uploaded_by_email=request.user.email,
    )


def check_licence(details: dict, current: MediaAsset | None = None) -> None:
    """M1: nothing is called licensed stock without the licence details and
    where the evidence is kept."""

    def value(name):
        if name in details:
            return details[name]
        return getattr(current, name) if current is not None else ""

    if value("source") == MediaAsset.Source.LICENSED_STOCK:
        for name, key in (
            ("licence_details", "licenceDetails"),
            ("licence_evidence", "licenceEvidence"),
        ):
            if not value(name):
                raise invalid(
                    key,
                    "Licensed stock needs the licence details and where the evidence is kept."
                    " Without them, choose another source.",
                )


def upload(request, file, details: dict, *, shows_people: bool, allow_copy: bool) -> MediaAsset:
    check_licence(details)
    done = _process(file, details["kind"])
    if not allow_copy:
        same = (
            MediaVersion.objects.filter(source_sha256=done.source_sha256)
            .select_related("asset")
            .first()
        )
        if same is not None:
            place = "recycle bin" if same.asset.binned_at else "library"
            raise refused(
                "duplicate", f"This picture is already in the {place} as “{same.asset.name}”."
            )
    _check_space(done.total_bytes)
    folder_path = storage.write(done.copies)
    try:
        with transaction.atomic():
            asset = MediaAsset.objects.create(
                **details, created_by=request.user, updated_by=request.user
            )
            _add_version(request, asset, 1, done, folder_path, shows_people)
            record(actions.MEDIA_UPLOADED, request=request, target=asset)
    except BaseException:
        storage.remove(folder_path)
        raise
    return asset


# --- replacing --------------------------------------------------------------------


def _point_to(value, uid: str, version: int):
    """A copy of ``value`` in which the image points to ``version``."""
    if isinstance(value, list):
        return [_point_to(item, uid, version) for item in value]
    if isinstance(value, dict):
        return {
            # Keeps a caption given for that place (M2); only the version changes.
            key: {**item, "version": version}
            if key == "media" and isinstance(item, dict) and item.get("id") == uid
            else _point_to(item, uid, version)
            for key, item in value.items()
        }
    return value


def _lock_pages(uid: str, chosen: list[dict]) -> list[Page]:
    """Lock the ticked pages (in a fixed order) and check them."""
    expected = {row["id"]: row["lockVersion"] for row in chosen}
    pages = list(Page.objects.select_for_update().filter(pk__in=expected).order_by("pk"))
    if len(pages) != len(expected):
        raise refused("not_found", "One of the pages no longer exists.", status.HTTP_404_NOT_FOUND)
    for page in pages:
        if page.lock_version != expected[page.pk]:
            raise refused(
                "edit_conflict",
                f"Someone else changed “{page.title}” in the meantime. Nothing was changed."
                " Reload the image and try again.",
            )
        if uid not in {found for found, _ in usage.references_in(page.draft_content)}:
            raise refused("not_used", f"“{page.title}” no longer uses this image.")
    return pages


def _make_current(request, asset: MediaAsset, number: int, pages: list[Page]) -> int:
    """Returns how many page drafts changed."""
    asset.current_version = number
    asset.lock_version += 1
    asset.updated_by = request.user
    asset.save()
    updated = 0
    for page in pages:
        document = _point_to(page.draft_content, asset.uid, number)
        _page, changed = save_draft(request, page.pk, page.lock_version, document)
        updated += changed
    return updated


def replace(request, uid: str, file, lock_version, chosen: list[dict], *, shows_people) -> int:
    asset = MediaAsset.objects.filter(uid=uid).first()
    if asset is None:
        raise not_found()
    done = _process(file, asset.kind)
    _check_space(done.total_bytes)
    folder_path = storage.write(done.copies)
    try:
        with transaction.atomic():
            pages = _lock_pages(uid, chosen)
            asset = locked(uid, lock_version)
            current = asset.versions.get(number=asset.current_version)
            if current.source_sha256 == done.source_sha256:
                raise refused("same_picture", "This is the same picture. Nothing was changed.")
            number = asset.versions.first().number + 1
            _add_version(request, asset, number, done, folder_path, shows_people)
            updated = _make_current(request, asset, number, pages)
            record(actions.MEDIA_REPLACED, request=request, target=asset)
    except BaseException:
        storage.remove(folder_path)
        raise
    return updated


def use_version(request, uid: str, number: int, lock_version, chosen: list[dict]) -> int:
    """Go back to an earlier version (or forward again)."""
    with transaction.atomic():
        pages = _lock_pages(uid, chosen)
        asset = locked(uid, lock_version)
        if not asset.versions.filter(number=number).exists():
            raise not_found()
        if number == asset.current_version:
            raise refused("same_picture", "This version is already the current one.")
        updated = _make_current(request, asset, number, pages)
        record(actions.MEDIA_VERSION_USED, request=request, target=asset)
    return updated


# --- details ----------------------------------------------------------------------


def update(request, uid: str, lock_version, details: dict) -> MediaAsset:
    with transaction.atomic():
        asset = locked(uid, lock_version)
        check_licence(details, asset)
        changed = [name for name, value in details.items() if getattr(asset, name) != value]
        if "kind" in changed and any(
            use.get("isLogo") for use in usage.current_uses().get(uid, [])
        ):
            raise refused("in_use", "This is the website logo, so its type cannot be changed.")
        if changed:
            for name in changed:
                setattr(asset, name, details[name])
            asset.lock_version += 1
            asset.updated_by = request.user
            asset.save()
            record(actions.MEDIA_UPDATED, request=request, target=asset, changed_fields=changed)
    return asset


# --- recycle bin ------------------------------------------------------------------


def move_to_bin(request, uid: str, lock_version) -> None:
    with transaction.atomic():
        asset = locked(uid, lock_version)
        if usage.current_uses().get(uid):
            raise refused(
                "in_use",
                "This image is in use, so it cannot be deleted. Remove it from the pages and"
                " testimonials first.",
            )
        asset.binned_at = timezone.now()
        asset.binned_by = request.user
        asset.lock_version += 1
        asset.save()
        record(actions.MEDIA_BINNED, request=request, target=asset)


def restore(request, uid: str, lock_version) -> None:
    with transaction.atomic():
        asset = locked(uid, lock_version, binned=True)
        asset.binned_at = None
        asset.binned_by = None
        asset.lock_version += 1
        asset.save()
        record(actions.MEDIA_RESTORED, request=request, target=asset)


def purge(request, uid: str, lock_version) -> None:
    with transaction.atomic():
        asset = locked(uid, lock_version, binned=True)
        if usage.in_older_versions(uid) or usage.current_uses().get(uid):
            raise refused(
                "in_history",
                "Saved page versions or testimonial history still show this image, so they"
                " could not be restored without it. It stays in the recycle bin.",
            )
        folders = list(asset.versions.values_list("folder_path", flat=True))
        record(actions.MEDIA_PURGED, request=request, target=asset)
        asset.delete()
        transaction.on_commit(lambda: [storage.remove(folder) for folder in folders])


# --- folders ----------------------------------------------------------------------


def _folder(folder_id: int) -> MediaFolder:
    folder = MediaFolder.objects.select_for_update().filter(pk=folder_id).first()
    if folder is None:
        raise not_found()
    return folder


def save_folder(request, name: str, folder_id: int | None = None) -> MediaFolder:
    action = actions.MEDIA_FOLDER_CREATED if folder_id is None else actions.MEDIA_FOLDER_RENAMED
    try:
        with transaction.atomic():
            if folder_id is None:
                if MediaFolder.objects.count() >= settings.MEDIA_LIBRARY["MAX_FOLDERS"]:
                    raise refused("too_many_folders", "There are too many folders already.")
                folder = MediaFolder(created_by=request.user)
            else:
                folder = _folder(folder_id)
            folder.name = name
            folder.save()
            record(action, request=request, target=folder)
    except IntegrityError:
        raise invalid("name", "Another folder already has this name.") from None
    return folder


def delete_folder(request, folder_id: int) -> None:
    with transaction.atomic():
        folder = _folder(folder_id)
        if folder.assets.exists():
            raise refused(
                "folder_not_empty",
                "This folder still has images (perhaps in the recycle bin)."
                " Move them to another folder first.",
            )
        record(actions.MEDIA_FOLDER_DELETED, request=request, target=folder)
        folder.delete()


# --- square crops (Stage 5-3, decision M5) ---------------------------------------


def ensure_square(version: MediaVersion) -> None:
    """Make the square copies of a version if they are not there yet. The
    version's own copies stay exactly as they are."""
    if all(storage.path_of(version.folder_path, n).is_file() for n in images.SQUARE_SIZES):
        return
    try:
        full = storage.path_of(version.folder_path, "full").read_bytes()
    except OSError:
        raise refused(
            "file_missing", "The file of this image is missing.", status.HTTP_404_NOT_FOUND
        ) from None
    storage.add_derived(version.folder_path, images.square_copies(full))
