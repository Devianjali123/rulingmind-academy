"""Website CMS Admin API (Phase 2A).

GET    /api/admin/cms/overview/                 page counts, review queue, recent edits
GET    /api/admin/cms/classes/                  Classes 6–12, each with its own page
GET    /api/admin/cms/forms/                    the six forms, their pages, forms on/off
GET    /api/admin/cms/section-types/            section library (for building forms)
GET    /api/admin/cms/pages/                    pages (?kind=, ?q=)
GET    /api/admin/cms/reviews/                  pages waiting for review or sent back
POST   /api/admin/cms/pages/                    {path, title, copyFrom?} custom page
                                                (Super Admin)
GET    /api/admin/cms/pages/<id>/               page with draft, status and problems
PATCH  /api/admin/cms/pages/<id>/               {lockVersion, title, path} (Super Admin;
                                                path only if never published)
POST   /api/admin/cms/pages/<id>/delete/        {lockVersion, path} custom pages never
                                                published and not linked (Super Admin)
GET    /api/admin/cms/pages/<id>/checks/        what blocks publishing; links
POST   /api/admin/cms/pages/<id>/wording/       {lockVersion, section, approved}
PUT    /api/admin/cms/pages/<id>/draft/         {lockVersion, content}
POST   /api/admin/cms/pages/<id>/submit/        {lockVersion, note?}
POST   /api/admin/cms/pages/<id>/reject/        {lockVersion, comment}
POST   /api/admin/cms/pages/<id>/publish/       {lockVersion, note?}
POST   /api/admin/cms/pages/<id>/unpublish/     {lockVersion, confirmedLinks} custom
                                                pages only
GET    /api/admin/cms/pages/<id>/revisions/
GET    /api/admin/cms/pages/<id>/revisions/<n>/
GET    /api/admin/cms/pages/<id>/revisions/<n>/preview/
POST   /api/admin/cms/pages/<id>/revisions/<n>/restore/   {lockVersion}
(the six site-wide areas under /api/admin/cms/site/ are in site_views.py)

Reading needs "view website content"; each change needs its own permission
(see apps.accounts.roles). Nothing here is used by the public website yet.
"""

from __future__ import annotations

from django.db.models import F, Max, OuterRef, Q, Subquery
from rest_framework import status
from rest_framework.response import Response

from apps.academics import setup as academic_setup
from apps.academics.models import (
    FIRST_CLASS,
    LAST_CLASS,
    Board,
    ClassBoard,
    ClassLevel,
    Programme,
    Subject,
)
from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView, ApiError
from apps.adminconsole.permissions import Denied
from apps.enquiries.protection import form_settings
from apps.media_library.references import image_names
from apps.testimonials import cms as testimonial_cms

from . import (
    academic_sync,
    approval,
    custom_pages,
    fields,
    form_field_manager,
    release,
    sections,
    services,
    site_store,
    wording,
)
from .form_wording import FORM_TITLES, describe_forms, form_sections
from .models import PATH_VALIDATOR, RESERVED_PREFIXES, Page, PageRevision
from .sections import reference_errors, validate_document

#: The 23 core website routes. Custom pages can never take these addresses,
#: even before the core pages are imported (Phase 2C).
CORE_PATHS = frozenset(
    {
        "/",
        "/about",
        "/admissions",
        "/contact",
        "/enquiry",
        "/faculty",
        "/faq",
        "/privacy-policy",
        "/programmes",
        "/teaching-method",
        "/terms",
        "/subjects/mathematics",
        "/subjects/science",
        "/class-10/cbse",
        "/class-10/telangana-ssc",
        "/class-10/ap-ssc",
        *(f"/class-{n}" for n in range(6, 13)),
    }
)


class MethodPermsMixin:
    """``perms`` maps an HTTP method to the permission it needs."""

    perms: dict[str, str] = {}

    @property
    def required_perm(self):
        return self.perms.get(self.request.method, roles.VIEW_CMS)


def _iso(value):
    return value.isoformat() if value else None


def _email(user):
    return user.email if user is not None else None


def page_row(page: Page) -> dict:
    return {
        "id": page.pk,
        "path": page.path,
        "kind": page.kind,
        "title": page.title,
        "isSystem": page.is_system,
        "isPublished": page.published_revision_id is not None,
        "hasUnpublishedChanges": page.has_unpublished_changes,
        "reviewState": page.review_state,
        "lockVersion": page.lock_version,
        "publishedAt": _iso(page.published_at),
        "updatedAt": _iso(page.updated_at),
        "updatedBy": _email(page.updated_by),
    }


def section_summary(document: dict) -> list[dict]:
    """What a page consists of, without its full content."""
    rows = []
    for section in document.get("sections", []):
        section_type = sections.TYPES_BY_KEY.get(section.get("type"))
        content = section.get("content") or {}
        rows.append(
            {
                "id": section.get("id"),
                "typeLabel": section_type.label if section_type else "",
                "heading": content.get("heading") or content.get("title") or "",
                "visible": section.get("visible", True),
                "wording": section.get("wording", "draft"),
            }
        )
    return rows


def page_detail(request, page: Page) -> dict:
    _cleaned, errors, refs = validate_document(page.draft_content, page.kind)
    return {
        **page_row(page),
        "classLevel": page.class_level.number if page.class_level_id else None,
        "board": page.board.key if page.board_id else None,
        "subject": page.subject.key if page.subject_id else None,
        "content": page.draft_content,
        "sections": section_summary(page.draft_content),
        "review": {
            "state": page.review_state,
            "comment": page.review_comment,
            "submittedAt": _iso(page.submitted_at),
            "submittedBy": _email(page.submitted_by),
        },
        "publishedRevision": page.published_revision.number if page.published_revision_id else None,
        "publishedBy": _email(page.published_by),
        "approval": approval.state(page, request.user),
        "problems": errors + reference_errors(refs),
        "images": image_names(refs),
    }


def _pages():
    return Page.objects.select_related(
        "published_revision", "updated_by", "published_by", "submitted_by"
    )


def _page_rows():
    """Pages for lists: everything page_row needs, without the large documents."""
    return _pages().defer("draft_content", "published_revision__content")


def _get_page(pk: int) -> Page:
    page = _pages().filter(pk=pk).first()
    if page is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    return page


def _text(data: dict, key: str, *, max_length: int, required=False) -> str:
    value, problem = fields.clean_text(data.get(key), max_length=max_length, multiline=True)
    if problem or (required and not value):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "invalid",
            "Please check the highlighted fields.",
            fields={key: [problem or "This is required."]},
        )
    return value


def _bad_request() -> ApiError:
    return ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")


def _check_path(path) -> str:
    problem = None
    if not isinstance(path, str):
        problem = "Enter a path."
    else:
        try:
            PATH_VALIDATOR(path)
        except Exception:  # noqa: BLE001 - ValidationError; message below
            problem = "Use a path like /open-day (lowercase, no trailing slash)."
        else:
            if path == "/" or path.startswith(RESERVED_PREFIXES) or path in CORE_PATHS:
                problem = "This address is reserved for a core page or the system."
            elif len(path) > 200:
                problem = "This path is too long."
    if problem:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "invalid",
            "Please check the highlighted fields.",
            fields={"path": [problem]},
        )
    if Page.objects.filter(path=path).exists():
        raise ApiError(status.HTTP_409_CONFLICT, "path_taken", "Another page uses this address.")
    return path


def reference_names(user=None) -> dict:
    """Names of the shared records that pages refer to, for the editor."""
    may_see = user is not None and user.has_perm(roles.VIEW_TESTIMONIALS)
    boards = Board.objects.values_list("key", "short_name", "name")
    return {
        "programme": dict(Programme.objects.values_list("key", "name")),
        "class": {str(n): name for n, name in ClassLevel.objects.values_list("number", "name")},
        "board": {key: short or name for key, short, name in boards},
        "subject": dict(Subject.objects.values_list("key", "name")),
        # Only testimonials that may be shown now (Stage 5-6): name, caption
        # and the start of the words, never anything from the consent record.
        "testimonial": testimonial_cms.choices() if may_see else {},
    }


def shared_records(content: dict | None = None, kind: str = "standard", user=None) -> dict:
    """Facts the page designs need besides the page itself, for the preview.

    ``testimonials``: what visitors would see of each testimonial on the page
    that may be shown now (Stage 5-6). One that is not published now, or
    whose consent was withdrawn, is absent, so the page leaves it out."""
    may_see = user is not None and user.has_perm(roles.VIEW_TESTIMONIALS)
    refs = validate_document(content, kind)[2] if content is not None and may_see else set()
    return {
        "testimonials": testimonial_cms.page_payloads(testimonial_cms.references_in(refs)),
        "programmes": {
            key: {"name": name} for key, name in Programme.objects.values_list("key", "name")
        },
        "classes": {
            str(number): {"name": name, "programme": programme}
            for number, name, programme in ClassLevel.objects.values_list(
                "number", "name", "programme__key"
            )
        },
        "boards": {
            key: {"name": short or name, "fullName": name}
            for key, short, name in Board.objects.values_list("key", "short_name", "name")
        },
        "subjects": {
            key: {"name": name} for key, name in Subject.objects.values_list("key", "name")
        },
    }


class SectionTypesView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request):
        return Response(
            {
                "sectionTypes": sections.library(),
                "seo": sections.SEO.describe(),
                "breadcrumbs": sections.BREADCRUMBS.describe(),
                "references": reference_names(request.user),
                "pageKinds": [{"key": k, "label": label} for k, label in Page.Kind.choices],
                "icons": list(fields.ICONS),
                "illustrations": list(fields.ILLUSTRATIONS),
                "patterns": list(fields.PATTERNS),
                "tones": list(sections.TONES),
                "spacing": list(sections.SPACING),
                "forms": describe_forms(),
                "limits": {
                    "sections": sections.MAX_SECTIONS,
                    "documentBytes": sections.MAX_DOCUMENT_BYTES,
                },
            }
        )


class OverviewView(AdminAPIView):
    """Real figures for the dashboard. Reads only."""

    required_perm = roles.VIEW_CMS

    def get(self, request):
        pages = Page.objects
        published = pages.filter(published_revision__isnull=False)
        in_review = Page.Review.IN_REVIEW
        # "Edited" means saved or restored by a person; imports do not count.
        edits = PageRevision.objects.filter(
            page=OuterRef("pk"), kind__in=(PageRevision.Kind.SAVE, PageRevision.Kind.RESTORE)
        ).order_by("-number")
        recent = (
            _page_rows()
            .annotate(
                edited_at=Subquery(edits.values("created_at")[:1]),
                edited_by=Subquery(edits.values("author_email")[:1]),
            )
            .filter(edited_at__isnull=False)
            .order_by("-edited_at")[:6]
        )
        waiting = _page_rows().filter(review_state=in_review).order_by("submitted_at", "pk")
        imported = PageRevision.objects.filter(kind=PageRevision.Kind.IMPORT)
        return Response(
            {
                "counts": {
                    "total": pages.count(),
                    "draft": pages.filter(published_revision__isnull=True).count(),
                    "published": published.count(),
                    "unpublishedChanges": published.exclude(
                        draft_checksum=F("published_revision__checksum")
                    ).count(),
                    "inReview": pages.filter(review_state=in_review).count(),
                    "changesRequested": pages.filter(
                        review_state=Page.Review.CHANGES_REQUESTED
                    ).count(),
                },
                "awaitingReview": [
                    {
                        **page_row(page),
                        "submittedAt": _iso(page.submitted_at),
                        "submittedBy": _email(page.submitted_by),
                    }
                    for page in waiting[:10]
                ],
                "recentlyEdited": [
                    {
                        **page_row(page),
                        "editedAt": _iso(page.edited_at),
                        "editedBy": page.edited_by or None,
                    }
                    for page in recent
                ],
                "areasInReview": sum(
                    area["reviewState"] == in_review for area in site_store.review_queue()
                ),
                "importedAt": _iso(imported.aggregate(at=Max("created_at"))["at"]),
            }
        )


class ClassListView(AdminAPIView):
    """Classes 6–12, always all seven, each with its own separate page record."""

    required_perm = roles.VIEW_CMS

    def get(self, request):
        levels = {c.number: c for c in ClassLevel.objects.select_related("programme")}
        pages = {
            page.class_level.number: page
            for page in _pages()
            .select_related("class_level")
            .filter(kind=Page.Kind.CLASS, class_level__isnull=False)
        }
        return Response(
            {
                "results": [
                    self._row(number, levels.get(number), pages.get(number))
                    for number in range(FIRST_CLASS, LAST_CLASS + 1)
                ]
            }
        )

    @staticmethod
    def _row(number: int, level: ClassLevel | None, page: Page | None) -> dict:
        summary = section_summary(page.draft_content) if page else []
        return {
            "number": number,
            "name": level.name if level else f"Class {number}",
            "programme": level.programme.name if level and level.programme else None,
            "page": {
                **page_row(page),
                "sectionCount": len(summary),
                "draftWordingCount": sum(s["wording"] != "approved" for s in summary),
            }
            if page
            else None,
        }


def _has_form(document: dict | None, form: str) -> bool:
    return bool(document) and any(c.get("form") == form for _i, c in form_sections(document))


class FormListView(AdminAPIView):
    """The six website forms, each with the page that holds it (read only).

    A form's page is chosen exactly as the forms server does (apps.enquiries.choices):
    the first published form page whose published version has that form; if none is
    published, the first form page whose draft has it. Fields and checks stay in code;
    this only points to the existing page editor. Forms on/off is the server setting,
    reported here and never changed here."""

    required_perm = roles.VIEW_CMS

    def get(self, request):
        pages = list(_pages().filter(kind=Page.Kind.FORM).order_by("id"))
        return Response(
            {
                "formsEnabled": bool(form_settings()["ENABLED"]),
                "results": [self._row(form, title, pages) for form, title in FORM_TITLES.items()],
            }
        )

    @staticmethod
    def _row(form: str, title: str, pages: list[Page]) -> dict:
        def published(page):
            return page.published_revision.content if page.published_revision_id else None

        holding = [
            p for p in pages if _has_form(p.draft_content, form) or _has_form(published(p), form)
        ]
        live = [p for p in holding if _has_form(published(p), form)]
        page = (live or holding or [None])[0]
        if page is None:
            return {"form": form, "title": title, "page": None, "otherPages": 0}
        summary = section_summary(page.draft_content)
        return {
            "form": form,
            "title": title,
            "page": {
                **page_row(page),
                "inDraft": _has_form(page.draft_content, form),
                "inPublished": _has_form(published(page), form),
                "sectionCount": len(summary),
                "draftWordingCount": sum(s["wording"] != "approved" for s in summary),
            },
            "otherPages": len(holding) - 1,
        }


class FormFieldsView(MethodPermsMixin, AdminAPIView):
    """The field list of one form (Form Field Manager FM-4): read by anyone who may
    view the CMS; saved to the page DRAFT only, through the normal draft save (Super
    Admin only, checked and audited there). See apps.cms.form_field_manager."""

    perms = {"PUT": roles.EDIT_CONTENT}

    def _form(self, form: str) -> str:
        if form not in FORM_TITLES:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
        return form

    def get(self, request, form):
        return Response(form_field_manager.describe(request, self._form(form)))

    def put(self, request, form):
        form = self._form(form)
        _page, changed = form_field_manager.save(request, form, self.body())
        return Response({"saved": changed, **form_field_manager.describe(request, form)})


class PageListView(MethodPermsMixin, AdminAPIView):
    perms = {"POST": roles.MANAGE_PAGES}

    def get(self, request):
        pages = _page_rows()
        kind = request.query_params.get("kind")
        if kind:
            pages = pages.filter(kind=kind)
        query = (request.query_params.get("q") or "").strip()[:100]
        if query:
            pages = pages.filter(Q(title__icontains=query) | Q(path__icontains=query))
        return Response({"results": [page_row(page) for page in pages[:500]]})

    def post(self, request):
        data = self.body()
        title = _text(data, "title", max_length=120, required=True)
        path = _check_path(data.get("path"))
        source = data.get("copyFrom")
        if source is not None and (isinstance(source, bool) or not isinstance(source, int)):
            raise _bad_request()
        page, left_out = custom_pages.create(request, title, path, source)
        return Response(
            {**page_detail(request, _get_page(page.pk)), "leftOut": left_out},
            status=status.HTTP_201_CREATED,
        )


class SubjectPageListView(MethodPermsMixin, AdminAPIView):
    """Pages for one subject of one class, each independent of all others."""

    perms = {"POST": roles.MANAGE_PAGES}

    def get(self, request):
        pages = _page_rows().select_related("class_level", "subject")
        return Response(
            {
                "results": [
                    {
                        **page_row(page),
                        "classLevelId": page.class_level_id,
                        "subjectId": page.subject_id,
                    }
                    for page in pages.filter(kind=Page.Kind.SUBJECT)
                ]
            }
        )

    def post(self, request):
        data = self.body()
        page = custom_pages.create_subject_page(
            request, data.get("classLevelId"), data.get("subjectId")
        )
        return Response(page_detail(request, _get_page(page.pk)), status=status.HTTP_201_CREATED)


class BoardPageListView(MethodPermsMixin, AdminAPIView):
    """Pages for one board of one class, each independent of all others.

    ``status``: what the academic records now say about the board in that
    class (None: not entered), so that a page can warn about it."""

    perms = {"POST": roles.MANAGE_PAGES}

    def get(self, request):
        pages = _page_rows().select_related("class_level", "board")
        decided = academic_setup.rows(ClassBoard).values_list(
            "class_level_id", "board_id", "status"
        )
        decided = {(level, board): value for level, board, value in decided}
        return Response(
            {
                "results": [
                    {
                        **page_row(page),
                        "classLevelId": page.class_level_id,
                        "boardId": page.board_id,
                        "status": decided.get((page.class_level_id, page.board_id)),
                    }
                    for page in pages.filter(kind=Page.Kind.BOARD, class_level__isnull=False)
                ]
            }
        )

    def post(self, request):
        data = self.body()
        page = custom_pages.create_board_page(
            request, data.get("classLevelId"), data.get("boardId")
        )
        return Response(page_detail(request, _get_page(page.pk)), status=status.HTTP_201_CREATED)


class AcademicUpdateView(AdminAPIView):
    """What "Update from academic records" would change. Saves nothing."""

    required_perm = roles.EDIT_CONTENT

    def post(self, request, pk):
        data = self.body()
        planned = data.get("includePlanned", False)
        if type(planned) is not bool:
            raise _bad_request()
        document, changes = academic_sync.propose(_get_page(pk), data.get("content"), planned)
        return Response({"content": document, "changes": changes})


class PageDetailView(MethodPermsMixin, AdminAPIView):
    perms = {"PATCH": roles.MANAGE_PAGES}

    def get(self, request, pk):
        return Response(page_detail(request, _get_page(pk)))

    def patch(self, request, pk):
        data = self.body()
        if set(data) - {"title", "path", "lockVersion"}:
            raise _bad_request()
        title = _text(data, "title", max_length=120, required=True) if "title" in data else None
        path = data.get("path")
        page = _get_page(pk)
        if path is not None and path != page.path and not page.is_system:
            _check_path(path)
        custom_pages.update(request, pk, data.get("lockVersion"), title, path)
        return Response(page_detail(request, _get_page(pk)))


class PageDeleteView(AdminAPIView):
    """Permanent deletion; the body names the version seen and the typed address."""

    required_perm = roles.MANAGE_PAGES

    def post(self, request, pk):
        data = self.body()
        custom_pages.delete(request, pk, data.get("lockVersion"), data.get("path"))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PageChecksView(AdminAPIView):
    """What blocks publishing, and which links are affected. Reads only."""

    required_perm = roles.VIEW_CMS

    def get(self, request, pk):
        return Response(release.checks(_get_page(pk)))


class PageWordingView(AdminAPIView):
    """Approve the wording of one section, or withdraw the approval."""

    required_perm = roles.EDIT_CONTENT

    def post(self, request, pk):
        if not roles.can_approve_wording(request.user):
            raise Denied("forbidden", "Only a Super Admin or Publisher can approve wording.")
        data = self.body()
        if not isinstance(data.get("approved"), bool):
            raise _bad_request()
        services.mark_wording(
            request, pk, data.get("lockVersion"), data.get("section"), data["approved"]
        )
        return Response(page_detail(request, _get_page(pk)))


class ReviewListView(AdminAPIView):
    """Pages waiting for review, and pages sent back. Reads only."""

    required_perm = roles.VIEW_CMS

    def get(self, request):
        submissions = PageRevision.objects.filter(
            page=OuterRef("pk"), kind=PageRevision.Kind.SUBMIT
        ).order_by("-number")
        pages = (
            _pages()
            .exclude(review_state=Page.Review.NONE)
            .annotate(submit_note=Subquery(submissions.values("note")[:1]))
            .order_by("submitted_at", "pk")
        )
        return Response(
            {
                "results": [
                    {
                        **page_row(page),
                        "submittedAt": _iso(page.submitted_at),
                        "submittedBy": _email(page.submitted_by),
                        "note": page.submit_note or "",
                        "comment": page.review_comment,
                        "ownChanges": approval.state(page, request.user)["ownChanges"],
                        "unapprovedCount": sum(
                            section["visible"] and section["wording"] != wording.APPROVED
                            for section in section_summary(page.draft_content)
                        ),
                    }
                    for page in pages
                ],
                "areas": site_store.review_queue(request.user),
            }
        )


def _site_for(request) -> dict:
    """Header, footer and the other areas around a previewed page. ``?area=``
    shows that area's saved draft, or with ``?areaVersion=`` a kept version."""
    key, version = (request.query_params.get(name) for name in ("area", "areaVersion"))
    if key and key not in site_store.BY_KEY:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    if version and not (version.isascii() and version.isdigit() and len(version) < 8):
        raise _bad_request()
    return site_store.for_preview(key, int(version) if version else None)


class PagePreviewView(AdminAPIView):
    """The saved draft with everything needed to show it. Reads only.

    The same roles that may open a page record may preview it; nobody else,
    and never without signing in. There is no public or shareable address.
    """

    required_perm = roles.VIEW_CMS

    def get(self, request, pk):
        page = _get_page(pk)
        return Response(
            {
                **page_detail(request, page),
                "shared": shared_records(page.draft_content, page.kind, request.user),
                "site": _site_for(request),
            }
        )


class PageDraftView(AdminAPIView):
    required_perm = roles.EDIT_CONTENT

    def put(self, request, pk):
        data = self.body()
        synced = data.get("fromAcademicRecords", False)
        if type(synced) is not bool:
            raise _bad_request()
        page, changed = services.save_draft(
            request,
            pk,
            data.get("lockVersion"),
            data.get("content"),
            note=academic_sync.NOTE if synced else "",
            marks=("academic-records",) if synced else (),
        )
        return Response({"saved": changed, "page": page_detail(request, _get_page(page.pk))})


class PageSubmitView(AdminAPIView):
    required_perm = roles.EDIT_CONTENT

    def post(self, request, pk):
        data = self.body()
        note = _text(data, "note", max_length=300)
        page = services.submit(request, pk, data.get("lockVersion"), note)
        return Response(page_detail(request, _get_page(page.pk)))


class PageRejectView(AdminAPIView):
    required_perm = roles.PUBLISH_CONTENT

    def post(self, request, pk):
        data = self.body()
        comment = _text(data, "comment", max_length=1000, required=True)
        page = services.reject(request, pk, data.get("lockVersion"), comment)
        return Response(page_detail(request, _get_page(page.pk)))


class PagePublishView(AdminAPIView):
    required_perm = roles.PUBLISH_CONTENT

    def post(self, request, pk):
        data = self.body()
        note = _text(data, "note", max_length=300)
        page = services.publish(
            request, pk, data.get("lockVersion"), note, data.get("privacyConfirmed") is True
        )
        return Response(page_detail(request, _get_page(page.pk)))


class PageUnpublishView(AdminAPIView):
    required_perm = roles.PUBLISH_CONTENT

    def post(self, request, pk):
        data = self.body()
        page = services.unpublish(request, pk, data.get("lockVersion"), data.get("confirmedLinks"))
        return Response(page_detail(request, _get_page(page.pk)))


def revision_row(revision: PageRevision, live_id) -> dict:
    return {
        "number": revision.number,
        "kind": revision.kind,
        "note": revision.note,
        "author": revision.author_email or None,
        "createdAt": _iso(revision.created_at),
        "checksum": revision.checksum,
        "restoredFrom": revision.restored_from,
        "isLive": revision.pk == live_id,
    }


class RevisionListView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request, pk):
        page = _get_page(pk)
        revisions = page.revisions.defer("content").order_by("-number")[:300]
        return Response(
            {"results": [revision_row(r, page.published_revision_id) for r in revisions]}
        )


def _get_revision(page: Page, number: int) -> PageRevision:
    revision = page.revisions.filter(number=number).first()
    if revision is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    return revision


class RevisionDetailView(AdminAPIView):
    required_perm = roles.VIEW_CMS

    def get(self, request, pk, number):
        page = _get_page(pk)
        revision = _get_revision(page, number)
        _cleaned, _errors, refs = validate_document(revision.content, page.kind)
        return Response(
            {
                **revision_row(revision, page.published_revision_id),
                "content": revision.content,
                "images": image_names(refs),
            }
        )


class RevisionPreviewView(AdminAPIView):
    """One kept version, as the page preview shows it. Reads only."""

    required_perm = roles.VIEW_CMS

    def get(self, request, pk, number):
        page = _get_page(pk)
        revision = _get_revision(page, number)
        content, _errors, _refs = validate_document(revision.content, page.kind)
        return Response(
            {
                **page_detail(request, page),
                "content": content,
                "sections": section_summary(content),
                "version": revision_row(revision, page.published_revision_id),
                "shared": shared_records(content, page.kind, request.user),
                "site": site_store.for_preview(),
            }
        )


class RevisionRestoreView(AdminAPIView):
    required_perm = roles.EDIT_CONTENT

    def post(self, request, pk, number):
        data = self.body()
        page = services.restore(request, pk, data.get("lockVersion"), number)
        return Response(page_detail(request, _get_page(page.pk)))
