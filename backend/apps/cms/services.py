"""Page workflow: drafts, optimistic locking, review, publishing and revisions.

Rules (approved decisions 4, 5, 6, 18):
* every change names the ``lockVersion`` the editor started from; if someone
  else saved in the meantime the change is refused with 409 (never merged or
  overwritten silently);
* Editors save and submit; Publishers (and Super Admins) also publish,
  including their own edits, and can request changes;
* core (system) pages can never be unpublished or deleted; their sections can
  be hidden instead;
* only Super Admins and Publishers can approve wording (apps.cms.wording),
  one section at a time; a page whose visible sections are not all approved
  cannot be published (apps.cms.release), and publishing approves nothing;
* publishing re-validates the whole page and every reference to shared
  academic data; anything missing blocks publishing (no silent fallback);
* unpublishing names every page and menu that links to the page, and is
  refused unless exactly those were confirmed;
* images are checked on every save, and held until it ends, so that an image
  cannot be moved to the recycle bin while a page starts to use it;
* all published and imported revisions are kept, plus the newest 100 other
  revisions per page.

Audit entries name the page and which parts changed (section ids), never the
content itself.

Form fields (FM-1, owner decision P-A): only a Super Admin saves or restores a
change to a form's field list; publishing a newly collected or newly required
field needs the publisher's privacy-notice confirmation.
"""

from __future__ import annotations

from copy import deepcopy

import django.dispatch
from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import status

from apps.accounts import roles
from apps.adminconsole.api import ApiError, RecordedRefusal
from apps.audit import actions
from apps.audit.service import record
from apps.media_library.references import reference_problems
from apps.testimonials.cms import problems as testimonial_problems
from apps.testimonials.cms import references_in

from . import approval, links, release, wording
from .form_fields import fields_changed, newly_collected, published_field_problems
from .form_wording import published_choice_problems
from .models import Page, PageRevision, checksum
from .sections import TYPES_BY_KEY, validate_document

DRAFT_REVISIONS_KEPT = 100

#: Sent after a publish/unpublish has been committed (kwargs: page). Phase 2C
#: connects website cache revalidation here.
page_published = django.dispatch.Signal()
page_unpublished = django.dispatch.Signal()


def invalid(errors: list[dict], message="Please fix the problems listed.") -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "invalid_content", message, errors=errors)


_ANY = object()


def locked_page(page_id: int, lock_version=_ANY) -> Page:
    """Lock the row for this transaction and check the editor's version.

    A change must always name the version it started from; leaving it out is
    only for reading a page that must not change meanwhile."""
    try:
        page = Page.objects.select_for_update().get(pk=page_id)
    except Page.DoesNotExist:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.") from None
    if lock_version is not _ANY and (
        not isinstance(lock_version, int)
        or isinstance(lock_version, bool)
        or lock_version != page.lock_version
    ):
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "edit_conflict",
            "Someone else changed this page. Reload it to see the latest version.",
            lockVersion=page.lock_version,
        )
    return page


def _entries(value) -> dict | None:
    """Cards or sections by id, in order; None when ``value`` is not such a list."""
    if not isinstance(value, list) or not all(isinstance(v, dict) and "id" in v for v in value):
        return None
    return {entry["id"]: entry for entry in value}


def item_changes(old, new) -> set[str]:
    """What happened to the cards and list items inside one section."""
    before, after = _entries(old), _entries(new)
    if before is not None and after is not None:
        found = {"added"} if after.keys() - before.keys() else set()
        if before.keys() - after.keys():
            found.add("deleted")
        common = [key for key in before if key in after]
        if common != [key for key in after if key in before]:
            found.add("moved")
        for key in common:
            was, now = before[key].get("visible", True), after[key].get("visible", True)
            if was != now:
                found.add("shown" if now else "hidden")
            found |= item_changes(before[key], after[key])
        return found
    if isinstance(old, dict) and isinstance(new, dict):
        return set().union(*(item_changes(old[key], new[key]) for key in old.keys() & new.keys()))
    return set()


def changed_parts(old: dict, new: dict) -> list[str]:
    """Names of changed parts for the audit log: seo, breadcrumbs, section:<id>,
    and what happened to sections and their cards, such as section-deleted:<id>
    or items-moved:<id>. Never the content itself."""
    parts = [key for key in ("seo", "breadcrumbs") if old.get(key) != new.get(key)]
    before, after = _entries(old.get("sections", [])) or {}, _entries(new.get("sections", [])) or {}
    for section_id in sorted(set(before) | set(after), key=str):
        was, now = before.get(section_id), after.get(section_id)
        if was == now:
            continue
        parts.append(f"section:{section_id}")
        if was is None or now is None:
            parts.append(f"section-{'added' if was is None else 'deleted'}:{section_id}")
            continue
        if was.get("visible", True) != now.get("visible", True):
            parts.append(
                f"section-{'shown' if now.get('visible', True) else 'hidden'}:{section_id}"
            )
        if was.get("settings") != now.get("settings"):
            parts.append(f"section-design:{section_id}")
        changes = item_changes(was.get("content"), now.get("content"))
        parts += [f"items-{change}:{section_id}" for change in sorted(changes)]
    if [key for key in before if key in after] != [key for key in after if key in before]:
        parts.append("section-order")
    return parts


def add_revision(page: Page, kind: str, content: dict, user, *, note="", restored_from=None):
    number = (page.revisions.aggregate(top=Max("number"))["top"] or 0) + 1
    revision = PageRevision.objects.create(
        page=page,
        number=number,
        kind=kind,
        content=content,
        checksum=checksum(content),
        note=note[:300],
        restored_from=restored_from,
        author=user,
        author_email=user.email if user is not None else "",
    )
    prune_revisions(page)
    return revision


def live_content(page: Page) -> dict | None:
    """The published document, or None while the page has never been published."""
    return page.published_revision.content if page.published_revision_id else None


def prune_revisions(page: Page) -> int:
    """Keep every published/imported revision (and the live one) plus the
    newest ``DRAFT_REVISIONS_KEPT`` others."""
    others = page.revisions.exclude(kind__in=PageRevision.KEEP_ALWAYS)
    if page.published_revision_id:
        others = others.exclude(pk=page.published_revision_id)
    stale = list(others.order_by("-number").values_list("pk", flat=True)[DRAFT_REVISIONS_KEPT:])
    if not stale:
        return 0
    deleted, _ = PageRevision.objects.filter(pk__in=stale).delete()
    return deleted


def validated(page: Page, document) -> dict:
    """The document, checked as every saved draft must be.

    Testimonials (Stage 5-6): only a published one with complete consent can
    be added. One that was already on the saved draft may stay while the rest
    of the page is saved; publishing is refused until it is removed. So this
    also refuses to restore an old version that would bring back a testimonial
    that is no longer shown."""
    cleaned, errors, refs = validate_document(document, page.kind)
    errors = errors + reference_problems(refs, lock=True)
    _old, _old_errors, old_refs = validate_document(page.draft_content, page.kind)
    errors += testimonial_problems(refs, lock=True, keep=frozenset(references_in(old_refs)))
    errors += published_choice_problems(cleaned, live_content(page))
    errors += published_field_problems(cleaned, live_content(page))
    if errors:
        raise invalid(errors)
    return cleaned


#: Added to the audit entry of a save or restore that changed a form's field list.
FORM_FIELDS_CHANGED = "form-fields"
PRIVACY_CONFIRMED = "privacy-notice-confirmed"


def check_field_change(request, page: Page, before: dict, after: dict) -> bool:
    """True when ``after`` changes a form's field list; refused (and audited)
    unless the person is a Super Admin (owner decision P-A)."""
    if not fields_changed(before, after):
        return False
    if roles.role_of(request.user) != roles.SUPER_ADMIN:
        raise RecordedRefusal(
            status.HTTP_403_FORBIDDEN,
            "form_fields_super_admin",
            "Only a Super Admin can change form fields.",
            audit={"action": actions.FORM_FIELDS_REFUSED, "target": page, "reason": "role"},
        )
    return True


def save_draft(
    request, page_id: int, lock_version, document, note: str = "", marks: tuple[str, ...] = ()
) -> tuple[Page, bool]:
    user = request.user
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        cleaned = wording.apply_rule(user, page.draft_content, validated(page, document))
        new_checksum = checksum(cleaned)
        if new_checksum == page.draft_checksum:
            return page, False
        fields_moved = check_field_change(request, page, page.draft_content, cleaned)
        parts = changed_parts(page.draft_content, cleaned)
        if fields_moved:
            parts.append(FORM_FIELDS_CHANGED)
        parts += wording.changed_marks(page.draft_content, cleaned)
        parts += list(marks)
        marks_only = wording.only_marks_changed(page.draft_content, cleaned)
        page.draft_content = cleaned
        page.draft_checksum = new_checksum
        page.lock_version += 1
        page.updated_by = user
        if page.review_state == Page.Review.IN_REVIEW and not marks_only:
            page.review_state = Page.Review.NONE  # the submitted version changed
        page.save()
        add_revision(page, PageRevision.Kind.SAVE, cleaned, user, note=note)
        if marks_only:
            parts.append(approval.WORDING_ONLY)  # reviewing, not authoring
        record(actions.CONTENT_SAVED, request=request, target=page, changed_fields=parts)
    return page, True


def mark_wording(request, page_id: int, lock_version, section_id, approved: bool) -> Page:
    """Approve the wording of ONE section, or withdraw the approval.

    Saved like any other draft change, so the same checks, conflict rule,
    version history and audit entry apply. A page in review stays there."""
    page = Page.objects.filter(pk=page_id).first()
    if page is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    document = deepcopy(page.draft_content)
    section = next((s for s in document["sections"] if s["id"] == section_id), None)
    if section is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "This section was not found.")
    section["wording"] = wording.APPROVED if approved else wording.DRAFT
    content = section["content"]
    name = content.get("heading") or content.get("title") or TYPES_BY_KEY[section["type"]].label
    note = f"Wording {'approved' if approved else 'approval withdrawn'}: {name}"[:300]
    return save_draft(request, page_id, lock_version, document, note)[0]


def submit(request, page_id: int, lock_version, note: str = "") -> Page:
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        if not page.has_unpublished_changes:
            raise ApiError(status.HTTP_409_CONFLICT, "nothing_to_submit", "There are no changes.")
        if page.review_state == Page.Review.IN_REVIEW:
            raise ApiError(status.HTTP_409_CONFLICT, "already_submitted", "Already in review.")
        validated(page, page.draft_content)
        page.review_state = Page.Review.IN_REVIEW
        page.review_comment = ""
        page.submitted_at = timezone.now()
        page.submitted_by = request.user
        page.lock_version += 1
        page.save()
        add_revision(page, PageRevision.Kind.SUBMIT, page.draft_content, request.user, note=note)
        record(actions.CONTENT_SUBMITTED, request=request, target=page)
    return page


def reject(request, page_id: int, lock_version, comment: str) -> Page:
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        if page.review_state != Page.Review.IN_REVIEW:
            raise ApiError(status.HTTP_409_CONFLICT, "not_in_review", "This page is not in review.")
        page.review_state = Page.Review.CHANGES_REQUESTED
        page.review_comment = comment
        page.lock_version += 1
        page.save()
        record(actions.CONTENT_REJECTED, request=request, target=page)
    return page


def publish(
    request, page_id: int, lock_version, note: str = "", privacy_confirmed: bool = False
) -> Page:
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        if not page.has_unpublished_changes:
            raise ApiError(
                status.HTTP_409_CONFLICT, "nothing_to_publish", "The live page is already current."
            )
        cleaned, problems, unapproved = release.blockers(page, lock=True)
        if problems:
            raise invalid(problems, "The page cannot be published until these problems are fixed.")
        if unapproved:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "wording_not_approved",
                "Approve the wording of every visible section first.",
                errors=[
                    {"path": section["path"], "message": f"Not approved yet: {section['title']}"}
                    for section in unapproved
                ],
            )
        approval.check(request, page, refused_action=actions.CONTENT_PUBLISH_REFUSED)
        collected = newly_collected(live_content(page), cleaned)
        if collected and not privacy_confirmed:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "privacy_confirmation_required",
                "Confirm that the privacy notice covers the information these fields collect.",
                errors=collected,
            )
        previous = page.published_revision.content if page.published_revision_id else {}
        revision = add_revision(page, PageRevision.Kind.PUBLISH, cleaned, request.user, note=note)
        page.published_revision = revision
        page.published_at = timezone.now()
        page.published_by = request.user
        page.review_state = Page.Review.NONE
        page.review_comment = ""
        page.submitted_at = None
        page.submitted_by = None
        page.lock_version += 1
        page.save()
        record(
            actions.CONTENT_PUBLISHED,
            request=request,
            target=page,
            changed_fields=[
                *changed_parts(previous, cleaned),
                approval.SECOND_PERSON,
                *(
                    (
                        PRIVACY_CONFIRMED,
                        f"privacy-notice:{settings.ACADEMY_FORMS['PRIVACY_NOTICE_VERSION']}",
                    )
                    if collected
                    else ()
                ),
            ],
        )
        transaction.on_commit(lambda: page_published.send(sender=Page, page=page))
    return page


def unpublish(request, page_id: int, lock_version, confirmed_links) -> Page:
    """``confirmed_links``: the keys of all links (apps.cms.links) that the
    person was shown and accepted. Anything else is refused with the present
    list, so nobody confirms links they have not seen."""
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        if page.is_system:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "system_page",
                "Core pages cannot be unpublished. Hide individual sections instead.",
            )
        if page.published_revision_id is None:
            raise ApiError(status.HTTP_409_CONFLICT, "not_published", "This page is not live.")
        linked_from = links.links_to(page)
        present = {link["key"] for link in linked_from}
        seen = confirmed_links if isinstance(confirmed_links, list) else [None]
        if {str(key) for key in seen} != present:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "links_not_confirmed",
                "Check which pages and menus link to this page, and confirm.",
                linkedFrom=linked_from,
            )
        page.published_revision = None
        page.published_at = None
        page.published_by = None
        page.lock_version += 1
        page.save()
        record(actions.CONTENT_UNPUBLISHED, request=request, target=page)
        transaction.on_commit(lambda: page_unpublished.send(sender=Page, page=page))
    return page


def restore(request, page_id: int, lock_version, number) -> Page:
    with transaction.atomic():
        page = locked_page(page_id, lock_version)
        revision = page.revisions.filter(number=number).first() if isinstance(number, int) else None
        if revision is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        cleaned = wording.apply_rule(
            request.user, page.draft_content, validated(page, revision.content), restoring=True
        )
        fields_moved = check_field_change(request, page, page.draft_content, cleaned)
        parts = changed_parts(page.draft_content, cleaned)
        if fields_moved:
            parts.append(FORM_FIELDS_CHANGED)
        parts += wording.changed_marks(page.draft_content, cleaned)
        page.draft_content = cleaned
        page.draft_checksum = checksum(cleaned)
        page.lock_version += 1
        page.updated_by = request.user
        page.review_state = Page.Review.NONE
        page.save()
        add_revision(
            page, PageRevision.Kind.RESTORE, cleaned, request.user, restored_from=revision.number
        )
        record(actions.CONTENT_RESTORED, request=request, target=page, changed_fields=parts)
    return page
