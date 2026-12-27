"""Testimonials on website pages: the CMS "Testimonials" section (Stage 5-6).

A page stores only testimonial references (``TST-XXXXXXXX``), in order, each
with its own ``visible`` switch. The words, the name and the photo always come
from the testimonial record at the moment the page is shown, so:

* only a testimonial that is Published now, with every consent detail and no
  consent withdrawal, is ever shown (``eligible``). Draft, In review,
  Unpublished, Archived and consent-withdrawn testimonials never are;
* unpublishing a testimonial or recording a consent withdrawal removes it from
  every page at once, including pages that are already live: nothing on a
  page has to change, and the withdrawal is never blocked by a page;
* the page cannot change the verbatim wording (T5) or the chosen name (T4).

What leaves this module for a page (``page_payloads``) is only what a visitor
would see: the display name, the caption, the words and the photo (by Media
Library id and version; its address stays an Admin Console address until
Stage 2D). Never the person's full name when they chose otherwise, the consent
record, the proof reference, notes, history or who changed what.

Choosing: the editor offers only eligible testimonials, and the server
refuses to add any other (``problems`` with ``keep``). A testimonial that was
on the draft before it stopped being eligible may stay on the draft (so that
the rest of the page can still be saved), but publishing the page is refused
until it is removed (``apps.cms.sections.reference_errors``).
"""

from __future__ import annotations

import re

from django.db.models import Q

from apps.media_library.references import testimonial_photo_problem

from . import display
from .admin_api import CONSENT_REQUIRED
from .models import REFERENCE_PATTERN, Status, Testimonial

REFERENCE = re.compile(REFERENCE_PATTERN)
#: How many testimonials one section may show.
MAX_PER_SECTION = 12
#: Length of the words shown in the editor's list of choices.
CHOICE_EXCERPT = 60

NOT_FOUND = "This testimonial does not exist. Choose another one."
WITHDRAWN = (
    "Consent for this testimonial was withdrawn, so it can never be shown again. "
    "Remove it from the page."
)
NOT_PUBLISHED = (
    "This testimonial is {status}. Only published testimonials can be shown. "
    "Remove it from the page, or publish it under Testimonials first."
)


def eligible_q() -> Q:
    """Published, every consent detail present, no withdrawal (T2, T6).

    The database already refuses a published testimonial without complete
    consent or with a withdrawal; this repeats the rule, so a page can never
    depend on that alone."""
    q = Q(status=Status.PUBLISHED, consent_withdrawn_at__isnull=True, consent_date__isnull=False)
    for field in CONSENT_REQUIRED:
        if field != "consent_date":
            q &= ~Q(**{field: ""})
    return q


def is_reference(value) -> bool:
    return isinstance(value, str) and REFERENCE.match(value) is not None


def references_in(refs: set) -> set[str]:
    """The testimonial references among a document's collected references."""
    return {value for kind, value, _path in refs if kind == "testimonial"}


def _why_not(t: Testimonial | None) -> str:
    if t is None:
        return NOT_FOUND
    if t.consent_withdrawn_at is not None:
        return WITHDRAWN
    return NOT_PUBLISHED.format(status=Status(t.status).label.lower())


def problems(refs: set, *, lock: bool = False, keep: frozenset[str] = frozenset()) -> list[dict]:
    """A problem for every testimonial on the page that cannot be shown.

    ``keep``: references that were already on the saved draft. Saving a draft
    leaves those alone (they are listed as problems and block publishing), so
    a withdrawal elsewhere never stops anyone from saving the rest of a page.
    """
    wanted = references_in(refs)
    if not wanted:
        return []
    rows = Testimonial.objects.filter(reference__in=wanted)
    if lock:
        rows = rows.select_for_update()
    found = {t.reference: t for t in rows}
    shown = set(
        Testimonial.objects.filter(eligible_q(), reference__in=wanted).values_list(
            "reference", flat=True
        )
    )
    found_problems = []
    for kind, value, path in sorted(refs, key=lambda ref: ref[2]):
        if kind != "testimonial" or value in shown or value in keep:
            continue
        found_problems.append({"path": path, "message": _why_not(found.get(value))})
    return found_problems


def _photo(t: Testimonial) -> dict | None:
    """The photo, only while it is still an acceptable testimonial photo (M5):
    never for anyone under 18, never from the recycle bin."""
    if not t.photo_media_uid or t.subject_is_minor:
        return None
    problem, version = testimonial_photo_problem(t.photo_media_uid, t.photo_media_version)
    if problem or version is None:
        return None
    return {
        "id": t.photo_media_uid,
        "version": t.photo_media_version,
        "altText": version.asset.alt_text,
    }


def _shown(t: Testimonial) -> dict:
    return {
        **display.preview(
            person_name=t.person_name,
            name_display=t.name_display,
            display_label=t.display_label,
            person_role=t.person_role,
            class_number=t.class_number,
            programme_name=t.programme.name if t.programme_id else "",
            text=t.text,
        ),
        "photo": _photo(t),
    }


def page_payloads(references) -> dict[str, dict]:
    """What a page shows for each eligible reference; the others are absent,
    so the page simply leaves them out."""
    wanted = {value for value in references if is_reference(value)}
    if not wanted:
        return {}
    rows = Testimonial.objects.filter(eligible_q(), reference__in=wanted).select_related(
        "programme"
    )
    return {t.reference: _shown(t) for t in rows}


def _in_document(content) -> set[str]:
    """Testimonial references in a stored page document (any version)."""
    found = set()
    sections = content.get("sections") if isinstance(content, dict) else None
    for section in sections if isinstance(sections, list) else []:
        if not isinstance(section, dict) or section.get("type") != "testimonials":
            continue
        items = (section.get("content") or {}).get("testimonials")
        for item in items if isinstance(items, list) else []:
            value = item.get("testimonial") if isinstance(item, dict) else None
            if is_reference(value):
                found.add(value)
    return found


def page_uses() -> dict[str, dict[str, int]]:
    """For each testimonial on a page: on how many pages (draft or live
    version) and on how many live pages. Reads only."""
    from apps.cms.models import Page

    uses: dict[str, dict[str, int]] = {}
    pages = Page.objects.select_related("published_revision").only(
        "draft_content", "published_revision__content"
    )
    for page in pages:
        live = (
            _in_document(page.published_revision.content) if page.published_revision_id else set()
        )
        for reference in _in_document(page.draft_content) | live:
            entry = uses.setdefault(reference, {"pages": 0, "live": 0})
            entry["pages"] += 1
            entry["live"] += reference in live
    return uses


def choices() -> dict[str, str]:
    """Eligible testimonials for the editor's list: the shown name, the
    caption and the start of the words. Newest first."""
    names = {}
    for t in (
        Testimonial.objects.filter(eligible_q())
        .select_related("programme")
        .order_by("-published_at", "-id")
    ):
        shown = _shown(t)
        words = " ".join(shown["text"].split())
        if len(words) > CHOICE_EXCERPT:
            words = words[: CHOICE_EXCERPT - 1].rstrip() + "…"
        label = " · ".join(bit for bit in (shown["displayName"], shown["caption"]) if bit)
        names[t.reference] = f"{label} — “{words}”"
    return names
