"""Links between website pages.

Worked out from the pages and site-wide areas themselves each time, so the
answer can never be out of date. Used to warn before a page is published or unpublished
and to refuse deleting a page that something still links to.
"""

from __future__ import annotations

from . import site_areas, site_store
from .models import Page
from .sections import TYPES_BY_KEY


def hrefs(value, *, visible_only: bool = False):
    """Every link address at any depth, also inside formatted text."""
    if isinstance(value, list):
        for item in value:
            yield from hrefs(item, visible_only=visible_only)
    elif isinstance(value, dict):
        if visible_only and value.get("visible") is False:
            return
        if value.get("classLevel") and not (value.get("link") or {}).get("href"):
            # A class tile without its own address leads to its class page.
            yield f"/class-{value['classLevel']}"
        for key, item in value.items():
            if key == "href" and isinstance(item, str):
                yield item
            else:
                yield from hrefs(item, visible_only=visible_only)


def page_path(href: str) -> str | None:
    """The website page an address leads to, or None for other links."""
    return href.partition("#")[0] if href.startswith("/") else None


def _leads_to(value, path: str) -> bool:
    return any(page_path(href) == path for href in hrefs(value))


def _places(document: dict, path: str) -> list[str]:
    """Names of the sections with a link to ``path``."""
    names = ["Breadcrumbs"] if _leads_to(document.get("breadcrumbs", []), path) else []
    for section in document.get("sections", []):
        if _leads_to(section.get("content"), path):
            section_type = TYPES_BY_KEY.get(section.get("type"))
            content = section.get("content") or {}
            label = section_type.label if section_type else "Section"
            names.append(content.get("heading") or content.get("title") or label)
    return names


def links_to(page: Page) -> list[dict]:
    """Pages and site-wide areas (draft or published version) that link to ``page``."""
    found = []
    others = Page.objects.exclude(pk=page.pk).select_related("published_revision")
    for other in others.order_by("path"):
        live = other.published_revision.content if other.published_revision_id else {}
        draft, published = _places(other.draft_content, page.path), _places(live, page.path)
        if draft or published:
            found.append(
                {
                    "key": f"page:{other.pk}",
                    "type": "page",
                    "pageId": other.pk,
                    "title": other.title,
                    "path": other.path,
                    "draft": draft,
                    "live": published,
                }
            )
    for area in site_store.rows():
        live = area.published_revision.content if area.published_revision_id else {}
        draft, published = (
            [
                label
                for href, label in site_areas.links_in(area.key, document)
                if page_path(href) == page.path
            ]
            for document in (area.draft_content, live)
        )
        if draft or published:
            found.append(
                {
                    "key": f"site:{area.key}",
                    "type": "site",
                    "area": area.key,
                    "title": str(area),
                    "draft": draft,
                    "live": published,
                }
            )
    return found


def unpublished(wanted: set) -> list[dict]:
    """Those of the addresses that have no published page."""
    known = {
        path: (title, live is not None)
        for path, title, live in Page.objects.filter(path__in=wanted).values_list(
            "path", "title", "published_revision"
        )
    }
    return [
        {"path": path, "title": known[path][0] if path in known else None}
        for path in sorted(wanted)
        if not (path in known and known[path][1])
    ]


def unpublished_targets(page: Page, document: dict) -> list[dict]:
    """Pages that the visible content links to but that are not published."""
    wanted = {page_path(href) for href in hrefs(document, visible_only=True)}
    return unpublished(wanted - {None, page.path})


def unpublished_from_area(key: str, content: dict) -> list[dict]:
    """The same for one site-wide area."""
    wanted = {page_path(href) for href, _ in site_areas.links_in(key, content, visible_only=True)}
    return unpublished(wanted - {None})
