"""Where each image is used.

Worked out from the pages themselves each time (23 pages), so the answer can
never be out of date. ``current`` uses are the drafts and the live versions
of the pages and the site-wide areas (logos, sharing images), and every
testimonial photo, whatever the testimonial's status (Stage 5-3: an archived
or withdrawn testimonial still names its photo, and nothing is deleted
automatically). Older versions are checked separately. A testimonial use
names its reference only, never the person.
"""

from __future__ import annotations

from collections import defaultdict

from django.db.models import TextField
from django.db.models.functions import Cast

from apps.cms import site_store
from apps.cms.models import Page, PageRevision
from apps.cms.sections import TYPES_BY_KEY
from apps.testimonials.models import Status as TestimonialStatus
from apps.testimonials.models import Testimonial, TestimonialRevision


def references_in(value):
    """Every {"id", "version"} under a "media" key, at any depth."""
    if isinstance(value, list):
        for item in value:
            yield from references_in(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key == "media" and isinstance(item, dict) and item.get("id"):
                yield item["id"], item.get("version")
            else:
                yield from references_in(item)


def _section_name(section: dict) -> str:
    section_type = TYPES_BY_KEY.get(section.get("type"))
    content = section.get("content") or {}
    heading = content.get("heading") or content.get("title") or ""
    label = section_type.label if section_type else "Section"
    return f"{label}: {heading}" if heading else label


def _page_uses(document: dict):
    for section in document.get("sections", []):
        for uid, version in references_in(section.get("content")):
            yield uid, {"section": _section_name(section), "version": version}


def current_uses() -> dict[str, list[dict]]:
    """Image uid -> pages and settings that use it now."""
    uses: dict[str, list[dict]] = defaultdict(list)
    for page in Page.objects.select_related("published_revision").order_by("path"):
        live = page.published_revision.content if page.published_revision_id else {}
        found: dict[str, dict[str, list]] = defaultdict(lambda: {"draft": [], "live": []})
        for where, document in (("draft", page.draft_content), ("live", live)):
            for uid, place in _page_uses(document):
                found[uid][where].append(place)
        for uid, places in found.items():
            uses[uid].append(
                {
                    "type": "page",
                    "pageId": page.pk,
                    "title": page.title,
                    "path": page.path,
                    "lockVersion": page.lock_version,
                    "inReview": page.review_state == Page.Review.IN_REVIEW,
                    **places,
                }
            )
    for area in site_store.rows():
        spec = site_store.BY_KEY[area.key]
        live = area.published_revision.content if area.published_revision_id else {}
        found = defaultdict(lambda: {"draft": [], "live": []})
        for where, document in (("draft", area.draft_content), ("live", live)):
            for part, label, _, _ in spec.parts:
                for uid, version in references_in(document.get(part)):
                    found[uid][where].append({"section": label, "version": version})
        for uid, places in found.items():
            uses[uid].append(
                {
                    "type": "site",
                    "area": area.key,
                    "title": spec.label,
                    "isLogo": spec.image_kind == "logo",
                    **places,
                }
            )
    for reference, state, uid, version, withdrawn_at in Testimonial.objects.exclude(
        photo_media_uid=""
    ).values_list(
        "reference", "status", "photo_media_uid", "photo_media_version", "consent_withdrawn_at"
    ):
        uses[uid].append(
            {
                "type": "testimonial",
                "reference": reference,
                "title": f"Testimonial {reference}",
                "status": state,
                "version": version,
                "live": state == TestimonialStatus.PUBLISHED,
                # Withdrawn testimonials are archived; the screens say which (Stage 5-5).
                "withdrawn": withdrawn_at is not None,
            }
        )
    return uses


def in_testimonial_history(uid: str) -> int:
    """How many testimonial history entries name the image (Stage 5-5: shown
    separately from page versions; already included in ``in_older_versions``)."""
    return (
        TestimonialRevision.objects.annotate(text=Cast("snapshot", TextField()))
        .filter(text__contains=uid)
        .count()
    )


def in_older_versions(uid: str) -> int:
    """How many kept versions (page drafts, published, imported, and
    testimonial history entries) name the image."""
    pages = sum(
        versions.annotate(text=Cast("content", TextField())).filter(text__contains=uid).count()
        for versions in (PageRevision.objects, site_store.versions())
    )
    return pages + in_testimonial_history(uid)
