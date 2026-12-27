"""The Admin form field manager (Form Field Manager FM-4; owner decisions 2026-12-27).

GET  /api/admin/cms/forms/<form>/fields/  the draft and published field lists of a
     form, and the rules the screen shows (anyone who may view the CMS).
PUT  same address, {"lockVersion", "fields"}: replaces ONLY the field list of the
     form in the page DRAFT, through ``services.save_draft``. So the same checks,
     the Super Admin rule (P-A, refused and audited for anyone else), the conflict
     rule, the version history and the audit entry apply; nothing is published.
     Publishing stays the normal review by a second person, with the privacy
     confirmation for newly collected or newly required fields.

The page is the one the forms server uses (FormListView): the first published form
page holding the form, else the first form page whose draft holds it.
"""

from __future__ import annotations

from copy import deepcopy

from rest_framework import status

from apps.accounts import roles
from apps.adminconsole.api import ApiError

from . import form_fields
from .form_fields import (
    ALWAYS_SHOWN,
    CORE,
    CORE_PARTS,
    LENGTH_LIMIT,
    MAX_CHOICES,
    MAX_EXTRA,
    MAX_TEXT_TOTAL,
    NUMBER_MAX,
    NUMBER_MIN,
    TYPE_LABELS,
    TYPES,
    optional_core,
)
from .form_wording import FORM_FIELDS, FORM_GROUPS, FORM_TITLES, form_sections
from .models import Page


def _content(document: dict | None, form: str) -> tuple[int, dict] | None:
    """(section index, content) of the first section of ``form`` in ``document``."""
    for index, content in form_sections(document or {}):
        if content.get("form") == form:
            return index, content
    return None


def form_page(form: str) -> Page | None:
    pages = list(
        Page.objects.filter(kind=Page.Kind.FORM)
        .select_related("published_revision", "updated_by", "published_by", "submitted_by")
        .order_by("id")
    )

    def live(page):
        return page.published_revision.content if page.published_revision_id else None

    holding = [p for p in pages if _content(p.draft_content, form) or _content(live(p), form)]
    published = [p for p in holding if _content(live(p), form)]
    return (published or holding or [None])[0]


def default_list(form: str) -> list[dict]:
    """The field list of the form as built in code (what an absent list means)."""
    return [
        {
            "id": f"core-{name.replace('_', '-')}",
            "field": name,
            "type": CORE,
            "group": CORE_PARTS[form][name],
            "label": "",
            "help": "",
            "placeholder": "",
            "required": False,
            "minLength": None,
            "maxLength": None,
            "min": None,
            "max": None,
            "choices": [],
            "visible": True,
        }
        for name in FORM_FIELDS[form]
    ]


def _locked(published: list[dict]) -> dict:
    """Published additional fields: their key, type and choice values never change."""
    return {
        item["field"]: {
            "type": item.get("type"),
            "choices": [c.get("value") for c in item.get("choices") or []],
        }
        for item in published
        if item.get("type") != CORE and item.get("field")
    }


def may_edit(user) -> bool:
    return roles.role_of(user) == roles.SUPER_ADMIN and user.has_perm(roles.EDIT_CONTENT)


def describe(request, form: str) -> dict:
    from .views import page_row

    page = form_page(form)
    base = {
        "form": form,
        "title": FORM_TITLES[form],
        "mayEdit": may_edit(request.user),
        "rules": rules(form),
    }
    if page is None:
        return {**base, "page": None}
    draft_found = _content(page.draft_content, form)
    live_document = page.published_revision.content if page.published_revision_id else None
    live_found = _content(live_document, form)
    draft_list = (draft_found[1].get("fields") or []) if draft_found else []
    live_list = (live_found[1].get("fields") or []) if live_found else []
    wording = draft_found[1] if draft_found else (live_found[1] if live_found else {})
    labels = {i.get("field"): i.get("label", "") for i in wording.get("fieldText") or []}
    legends = {i.get("group"): i.get("legend", "") for i in wording.get("groups") or []}
    return {
        **base,
        "page": {
            **page_row(page),
            "lockVersion": page.lock_version,
            "inDraft": draft_found is not None,
            "reviewState": page.review_state,
        },
        "draft": draft_list or default_list(form),
        "draftIsDefault": not draft_list,
        "published": live_list or None,
        "parts": [{"group": g, "legend": legends.get(g) or g} for g in FORM_GROUPS[form]],
        "core": [
            {
                "field": name,
                "label": labels.get(name) or name,
                "part": CORE_PARTS[form][name],
                "optional": name in optional_core(form),
                "alwaysShown": name in ALWAYS_SHOWN,
            }
            for name in FORM_FIELDS[form]
        ],
        "locked": _locked(live_list),
    }


def rules(form: str) -> dict:
    return {
        "maxExtra": MAX_EXTRA,
        "maxChoices": MAX_CHOICES,
        "textTotal": MAX_TEXT_TOTAL,
        "lengthLimit": LENGTH_LIMIT,
        "numberMin": NUMBER_MIN,
        "numberMax": NUMBER_MAX,
        "types": [
            {"value": kind, "label": TYPE_LABELS[kind]}
            for kind in TYPES
            if not (form == "student-enquiry" and kind in ("email", "phone"))
        ],
        "keyHelp": form_fields.EXTRA_KEY_HELP,
        "choiceHelp": form_fields.CHOICE_HELP,
        "blockedHelp": form_fields.BLOCKED_HELP,
        "studentContactHelp": form_fields.STUDENT_CONTACT_HELP if form == "student-enquiry" else "",
    }


def save(request, form: str, data: dict) -> tuple[Page, bool]:
    """Put ``data["fields"]`` in the draft of the form's page (only there)."""
    from . import services

    fields = data.get("fields")
    if not isinstance(fields, list):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "bad_request", "The request was not valid.")
    page = form_page(form)
    if page is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "No page has this form yet.")
    document = deepcopy(page.draft_content)
    found = _content(document, form)
    if found is None:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "form_not_in_draft",
            "The draft of this page no longer holds the form. Open the page to check it.",
        )
    index, _content_now = found
    document["sections"][index]["content"]["fields"] = fields
    return services.save_draft(request, page.pk, data.get("lockVersion"), document)
