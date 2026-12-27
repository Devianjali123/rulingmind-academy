"""Creating, renaming and deleting custom pages, and creating subject pages
(Super Admin only).

A new page starts empty or with a copy of another page's sections. The copy
is a separate document: nothing links it to the page it came from, and
changing either one never changes the other. The copied page is only read.
"""

from __future__ import annotations

from copy import deepcopy

from django.db import IntegrityError, transaction
from rest_framework import status

from apps.academics import rules as academic_rules
from apps.academics.models import Board, ClassLevel, Subject
from apps.adminconsole.api import ApiError
from apps.audit import actions
from apps.audit.service import record

from . import links, release, services, wording
from .models import Page, PageRevision, checksum
from .sections import TYPES_BY_KEY, empty_document

PATH_TAKEN = ("path_taken", "Another page uses this address.")


def _own_links(value, source_path: str):
    """Links from the copied page to its own sections stay within the new page."""
    if isinstance(value, list):
        return [_own_links(item, source_path) for item in value]
    if isinstance(value, dict):
        return {
            key: item.removeprefix(source_path)
            if key == "href" and isinstance(item, str) and item.startswith(f"{source_path}#")
            else _own_links(item, source_path)
            for key, item in value.items()
        }
    return value


def copy_of(source: Page, title: str) -> tuple[dict, list[str]]:
    """(document for a new custom page, names of sections that were left out)."""
    document, left_out = empty_document(), []
    for section in _own_links(deepcopy(source.draft_content.get("sections", [])), source.path):
        section_type = TYPES_BY_KEY[section["type"]]
        kinds = section_type.kinds
        if section_type.locked or (kinds and Page.Kind.CUSTOM not in kinds):
            left_out.append(section_type.label)
            continue
        layouts = section_type.layouts_for(Page.Kind.CUSTOM)
        if section["settings"]["layout"] not in layouts:
            section["settings"]["layout"] = layouts[0]
        section["wording"] = wording.DRAFT  # approval belongs to the original page
        document["sections"].append(section)
    if document["sections"]:
        document["sections"][0]["settings"]["joined"] = False
    crumbs = deepcopy(source.draft_content.get("breadcrumbs", []))
    if crumbs:
        crumbs[-1] = {**crumbs[-1], "label": title[:80], "href": ""}
        document["breadcrumbs"] = crumbs
    # The search description describes the original, so it is not copied.
    document["seo"]["title"] = title
    return document, left_out


def create(request, title: str, path: str, source_id=None) -> tuple[Page, list[str]]:
    left_out: list[str] = []
    try:
        with transaction.atomic():
            document, note, fields = empty_document(), "New page", []
            document["seo"]["title"] = title  # a start, so that the first save works
            if source_id is not None:
                # The lock keeps the images of the copy from being deleted meanwhile.
                source = services.locked_page(source_id)
                document, left_out = copy_of(source, title)
                note = f"New page, copied from {source.title}"
                fields = [f"copied-from:{source.path}"]
            page = Page(
                path=path,
                kind=Page.Kind.CUSTOM,
                title=title,
                created_by=request.user,
                updated_by=request.user,
            )
            if source_id is not None:
                document = services.validated(page, document)
            page.draft_content = document
            page.draft_checksum = checksum(document)
            page.save()
            services.add_revision(page, PageRevision.Kind.SAVE, document, request.user, note=note)
            record(actions.PAGE_CREATED, request=request, target=page, changed_fields=fields)
    except IntegrityError:
        raise ApiError(status.HTTP_409_CONFLICT, *PATH_TAKEN) from None
    return page, left_out


def create_subject_page(request, class_id, subject_id) -> Page:
    """An EMPTY page for one subject of one class.

    Every class and subject has a page of its own. Nothing is copied from
    another class, and the subject must first be entered for this class."""
    if type(class_id) is not int or type(subject_id) is not int:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
    try:
        with transaction.atomic():
            # The lock makes two requests at once wait for each other.
            level = ClassLevel.objects.select_for_update().filter(pk=class_id).first()
            subject = Subject.objects.filter(pk=subject_id, is_active=True).first()
            if (
                level is None
                or subject is None
                or not academic_rules.offers_subject(level, subject)
            ):
                raise ApiError(
                    status.HTTP_409_CONFLICT,
                    "not_offered",
                    "Enter this subject for the class first, and save.",
                )
            if Page.objects.filter(
                kind=Page.Kind.SUBJECT, class_level=level, subject=subject
            ).exists():
                raise ApiError(
                    status.HTTP_409_CONFLICT, "page_exists", "This class and subject has a page."
                )
            _clash(subject.key, Board)
            title, document = f"{level.name} {subject.name}"[:120], empty_document()
            document["seo"]["title"] = title
            page = Page(
                path=f"/class-{level.number}/{subject.key}",
                kind=Page.Kind.SUBJECT,
                title=title,
                class_level=level,
                subject=subject,
                created_by=request.user,
                updated_by=request.user,
                draft_content=document,
                draft_checksum=checksum(document),
            )
            page.save()
            services.add_revision(
                page, PageRevision.Kind.SAVE, document, request.user, note="New subject page"
            )
            record(actions.PAGE_CREATED, request=request, target=page)
    except IntegrityError:
        raise ApiError(status.HTTP_409_CONFLICT, *PATH_TAKEN) from None
    return page


def _clash(key: str, other) -> None:
    if other.objects.filter(key=key).exists():
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "code_clash",
            "A board and a subject use the same short code, so their pages would share an address.",
        )


def create_board_page(request, class_id, board_id) -> Page:
    """An EMPTY page for one board of one class.

    Nothing is copied from another class (not from Class 10 either), and the
    board must be entered for this class and not marked "Not offered"."""
    if type(class_id) is not int or type(board_id) is not int:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
    try:
        with transaction.atomic():
            level = ClassLevel.objects.select_for_update().filter(pk=class_id).first()
            board = Board.objects.filter(pk=board_id, is_active=True).first()
            if level is None or board is None or not academic_rules.offers_board(level, board):
                raise ApiError(
                    status.HTTP_409_CONFLICT,
                    "not_offered",
                    "Enter this board for the class first, and save.",
                )
            if Page.objects.filter(kind=Page.Kind.BOARD, class_level=level, board=board).exists():
                raise ApiError(
                    status.HTTP_409_CONFLICT, "page_exists", "This class and board has a page."
                )
            _clash(board.key, Subject)
            title = f"{level.name} {board.short_name or board.name}"[:120]
            document = empty_document()
            document["seo"]["title"] = title
            page = Page(
                path=f"/class-{level.number}/{board.key}",
                kind=Page.Kind.BOARD,
                title=title,
                class_level=level,
                board=board,
                created_by=request.user,
                updated_by=request.user,
                draft_content=document,
                draft_checksum=checksum(document),
            )
            page.save()
            services.add_revision(
                page, PageRevision.Kind.SAVE, document, request.user, note="New board page"
            )
            record(actions.PAGE_CREATED, request=request, target=page)
    except IntegrityError:
        raise ApiError(status.HTTP_409_CONFLICT, *PATH_TAKEN) from None
    return page


def update(request, page_id: int, lock_version, title: str | None, path: str | None) -> None:
    """``title`` and ``path`` are already checked; None keeps the present value."""
    try:
        with transaction.atomic():
            page = services.locked_page(page_id, lock_version)
            changed = []
            if title is not None and title != page.title:
                page.title = title
                changed.append("title")
            if path is not None and path != page.path:
                if page.is_system or release.was_published(page):
                    raise ApiError(
                        status.HTTP_409_CONFLICT,
                        "path_locked",
                        "The address of a core or published page cannot be changed.",
                    )
                page.path = path
                changed.append("path")
            if changed:
                page.updated_by = request.user
                page.lock_version += 1
                page.save()
                record(actions.PAGE_UPDATED, request=request, target=page, changed_fields=changed)
    except IntegrityError:
        raise ApiError(status.HTTP_409_CONFLICT, *PATH_TAKEN) from None


def delete(request, page_id: int, lock_version, typed_path) -> None:
    """Permanent. Only for a custom page that was never published and that
    nothing links to, after its address was typed."""
    with transaction.atomic():
        page = services.locked_page(page_id, lock_version)
        if page.is_system:
            raise ApiError(status.HTTP_409_CONFLICT, "system_page", "Core pages cannot be deleted.")
        if release.was_published(page):
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "was_published",
                "Pages that have been published cannot be deleted. Unpublish it instead.",
            )
        linked_from = links.links_to(page)
        if linked_from:
            raise ApiError(
                status.HTTP_409_CONFLICT,
                "linked",
                "Other pages or menus still link to this page. Remove those links first.",
                linkedFrom=linked_from,
            )
        if typed_path != page.path:
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "invalid",
                "Please check the highlighted fields.",
                fields={"path": [f"Type {page.path} exactly to delete this page."]},
            )
        record(actions.PAGE_DELETED, request=request, target=page)
        page.delete()
