"""Drafts, review, publishing and versions of the site-wide areas.

The same rules as for pages (apps.cms.services): every change names the
``lockVersion`` it started from, saving never publishes, all published
versions are kept (plus the newest 100 others), and the audit log names the
changed parts but never their content. Differences: areas cannot be deleted
or unpublished, and publishing needs the exact list of links to unpublished
pages that the person was shown and accepted.

Until migration ``cms.0003`` has been applied the areas are read as empty and
nothing can be saved, so that the rest of the console keeps working.
"""

from __future__ import annotations

from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import status

from apps.adminconsole.api import ApiError
from apps.audit import actions
from apps.audit.service import record

from . import approval
from .models import Page, PageRevision, SiteArea, SiteAreaRevision, checksum
from .site_areas import AREAS, BY_KEY, Area, clean, image_problems, notices, publish_problems

VERSIONS_KEPT = 100
Kind = PageRevision.Kind
Review = Page.Review

_ready = False


def ready() -> bool:
    """Whether the two tables exist. Remembered once they do."""
    global _ready
    if not _ready:
        tables = set(connection.introspection.table_names())
        _ready = {SiteArea._meta.db_table, SiteAreaRevision._meta.db_table} <= tables
    return _ready


def rows() -> list[SiteArea]:
    """The saved areas, in their fixed order."""
    if not ready():
        return []
    found = {
        area.key: area
        for area in SiteArea.objects.select_related(
            "published_revision", "updated_by", "published_by", "submitted_by"
        ).filter(lock_version__gt=0)
    }
    return [found[spec.key] for spec in AREAS if spec.key in found]


def versions():
    return SiteAreaRevision.objects.all() if ready() else PageRevision.objects.none()


def row(key: str) -> SiteArea | None:
    return next((area for area in rows() if area.key == key), None)


def _refused(code: str, message: str, **extra) -> ApiError:
    return ApiError(status.HTTP_409_CONFLICT, code, message, **extra)


def _invalid(errors: list[dict], message="Please fix the problems listed.") -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "invalid_content", message, errors=errors)


def _not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")


def _locked(key: str, lock_version, *, create: bool = False) -> SiteArea:
    """Lock the area for this transaction and check the version it was read as."""
    if not ready():
        raise _refused(
            "not_set_up",
            "This area is not set up in the database yet, so nothing can be saved.",
        )
    if create:
        SiteArea.objects.get_or_create(key=key)
    area = SiteArea.objects.select_for_update().filter(key=key).first()
    current = area.lock_version if area else 0
    if (
        not isinstance(lock_version, int)
        or isinstance(lock_version, bool)
        or lock_version != current
    ):
        raise _refused(
            "edit_conflict",
            "Someone else changed this. Reload it to see the latest version.",
            lockVersion=current,
        )
    if current == 0 and not create:
        raise _refused("nothing_saved", "Save a draft first.")
    return area


def _validated(spec: Area, content) -> dict:
    cleaned, errors, refs = clean(spec, content)
    errors = errors + image_problems(spec, refs, lock=True)
    if errors:
        raise _invalid(errors)
    return cleaned


def _changed(old: dict, new: dict) -> list[str]:
    """Names of changed fields, and what happened to lists. Never content."""
    from .services import item_changes

    names = []
    for part, fields in new.items():
        before = old.get(part) or {}
        for name, value in fields.items():
            was = before.get(name)
            if was == value:
                continue
            names.append(f"{part}.{name}")
            changes = item_changes([] if was is None else was, value)
            names += [f"items-{change}:{part}" for change in sorted(changes)]
    return names


def _add_version(area: SiteArea, kind: str, content: dict, user, *, note="", restored_from=None):
    version = SiteAreaRevision.objects.create(
        area=area,
        number=(area.revisions.aggregate(top=Max("number"))["top"] or 0) + 1,
        kind=kind,
        content=content,
        checksum=checksum(content),
        note=note[:300],
        restored_from=restored_from,
        author=user,
        author_email=user.email,
    )
    others = area.revisions.exclude(kind__in=PageRevision.KEEP_ALWAYS).order_by("-number")
    stale = list(others.values_list("pk", flat=True)[VERSIONS_KEPT:])
    if stale:
        SiteAreaRevision.objects.filter(pk__in=stale).delete()
    return version


def _store(area: SiteArea, content: dict, user) -> None:
    area.draft_content = content
    area.draft_checksum = checksum(content)
    area.updated_by = user
    area.review_state = Review.NONE if area.review_state == Review.IN_REVIEW else area.review_state
    area.lock_version += 1
    area.save()


def save_draft(request, key: str, lock_version, content) -> bool:
    with transaction.atomic():
        area = _locked(key, lock_version, create=True)
        cleaned = _validated(BY_KEY[key], content)
        if checksum(cleaned) == area.draft_checksum:
            return False
        names = _changed(area.draft_content, cleaned)
        _store(area, cleaned, request.user)
        _add_version(area, Kind.SAVE, cleaned, request.user)
        record(actions.SITE_SAVED, request=request, target=area, changed_fields=names)
    return True


def submit(request, key: str, lock_version, note: str) -> None:
    with transaction.atomic():
        area = _locked(key, lock_version)
        if not area.has_unpublished_changes:
            raise _refused("nothing_to_submit", "There are no changes.")
        if area.review_state == Review.IN_REVIEW:
            raise _refused("already_submitted", "Already in review.")
        _validated(BY_KEY[key], area.draft_content)
        area.review_state = Review.IN_REVIEW
        area.review_comment = ""
        area.submitted_at = timezone.now()
        area.submitted_by = request.user
        area.lock_version += 1
        area.save()
        _add_version(area, Kind.SUBMIT, area.draft_content, request.user, note=note)
        record(actions.SITE_SUBMITTED, request=request, target=area)


def reject(request, key: str, lock_version, comment: str) -> None:
    with transaction.atomic():
        area = _locked(key, lock_version)
        if area.review_state != Review.IN_REVIEW:
            raise _refused("not_in_review", "This is not in review.")
        area.review_state = Review.CHANGES_REQUESTED
        area.review_comment = comment
        area.lock_version += 1
        area.save()
        record(actions.SITE_REJECTED, request=request, target=area)


def checks(spec: Area, content: dict) -> dict:
    """What blocks publishing, and what should be known before it."""
    from .links import unpublished_from_area

    cleaned, errors, refs = clean(spec, content)
    valid = not errors
    return {
        "problems": errors
        + image_problems(spec, refs)
        + (publish_problems(spec, cleaned) if valid else []),
        "notices": notices(spec, cleaned) if valid else [],
        "unpublishedLinks": unpublished_from_area(spec.key, cleaned),
    }


def publish(request, key: str, lock_version, confirmed_links, note: str) -> None:
    """``confirmed_links``: the addresses of unpublished pages that the person
    was shown and accepted. Any other list is refused with the present one."""
    spec = BY_KEY[key]
    with transaction.atomic():
        area = _locked(key, lock_version)
        if not area.has_unpublished_changes:
            raise _refused("nothing_to_publish", "The published version is already current.")
        cleaned, _, refs = clean(spec, area.draft_content)
        image_problems(spec, refs, lock=True)  # holds the images until the end
        found = checks(spec, cleaned)
        if found["problems"]:
            raise _invalid(
                found["problems"], "This cannot be published until these problems are fixed."
            )
        present = {link["path"] for link in found["unpublishedLinks"]}
        seen = confirmed_links if isinstance(confirmed_links, list) else []
        if {str(path) for path in seen} != present:
            raise _refused(
                "links_not_confirmed",
                "Check the links to pages that are not published, and confirm.",
                unpublishedLinks=found["unpublishedLinks"],
            )
        approval.check(request, area, refused_action=actions.SITE_PUBLISH_REFUSED)
        before = area.published_revision.content if area.published_revision_id else {}
        area.published_revision = _add_version(area, Kind.PUBLISH, cleaned, request.user, note=note)
        area.published_at = timezone.now()
        area.published_by = request.user
        area.draft_content = cleaned
        area.draft_checksum = checksum(cleaned)
        area.review_state = Review.NONE
        area.review_comment = ""
        area.submitted_at = None
        area.submitted_by = None
        area.lock_version += 1
        area.save()
        record(
            actions.SITE_PUBLISHED,
            request=request,
            target=area,
            changed_fields=[*_changed(before, cleaned), approval.SECOND_PERSON],
        )


def restore(request, key: str, lock_version, number: int) -> None:
    with transaction.atomic():
        area = _locked(key, lock_version)
        version = area.revisions.filter(number=number).first()
        if version is None:
            raise _not_found()
        cleaned = _validated(BY_KEY[key], version.content)
        names = _changed(area.draft_content, cleaned)
        _store(area, cleaned, request.user)
        _add_version(area, Kind.RESTORE, cleaned, request.user, restored_from=version.number)
        record(actions.SITE_RESTORED, request=request, target=area, changed_fields=names)


# --- reading ------------------------------------------------------------------


def _iso(value):
    return value.isoformat() if value else None


def summary(spec: Area, area: SiteArea | None) -> dict:
    """Status of one area, with the same names as a page row."""
    return {
        "key": spec.key,
        "title": spec.label,
        "description": spec.description,
        "superAdminOnly": spec.super_admin_only,
        "isSaved": area is not None,
        "isPublished": bool(area and area.published_revision_id),
        "hasUnpublishedChanges": area.has_unpublished_changes if area else False,
        "reviewState": area.review_state if area else Review.NONE,
        "lockVersion": area.lock_version if area else 0,
        "publishedAt": _iso(area.published_at) if area else None,
        "updatedAt": _iso(area.updated_at) if area else None,
        "updatedBy": area.updated_by.email if area and area.updated_by else None,
    }


def review_queue(user=None) -> list[dict]:
    """Areas waiting for review or sent back, oldest first. With ``user``:
    whether that person changed each one (two-person rule)."""
    waiting = sorted(
        (area for area in rows() if area.review_state != Review.NONE),
        key=lambda area: area.submitted_at,
    )
    result = []
    for area in waiting:
        sent = area.revisions.filter(kind=Kind.SUBMIT).order_by("-number").first()
        result.append(
            {
                **summary(BY_KEY[area.key], area),
                "submittedAt": _iso(area.submitted_at),
                "submittedBy": area.submitted_by.email if area.submitted_by else None,
                "note": sent.note if sent else "",
                "comment": area.review_comment,
                "ownChanges": approval.state(area, user)["ownChanges"] if user else False,
            }
        )
    return result


def for_preview(draft_of: str | None = None, number: int | None = None) -> dict:
    """Content of every area for a preview, None where nothing was saved.

    ``draft_of`` shows its saved draft (or the kept version ``number``). The
    others show what is published, or their draft while nothing is."""
    saved = {area.key: area for area in rows()}
    result = {}
    for spec in AREAS:
        area = saved.get(spec.key)
        if spec.key == draft_of and number is not None:
            version = area.revisions.filter(number=number).first() if area else None
            if version is None:
                raise _not_found()
            result[spec.key] = version.content
        elif area is None:
            result[spec.key] = None
        elif spec.key == draft_of or not area.published_revision_id:
            result[spec.key] = area.draft_content
        else:
            result[spec.key] = area.published_revision.content
    return result
