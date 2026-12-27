"""What the public website may read from the CMS (Phase 2D-1, decision W1).

Only what is published leaves this module, and only through allow-lists:

* a page is its **published** version. A draft, a kept older version, the
  review state, the author, dates, notes, the page's database id and its
  Admin Console name never leave. A page that does not exist and one that
  is not published give exactly the same answer (``None``);
* hidden sections and hidden items (cards, links, list entries) are removed,
  not just marked, so a visitor's browser never receives them;
* a section keeps only ``id``, ``type``, ``visible``, ``settings`` and
  ``content``: its wording approval mark stays in the Admin Console;
* links to pages that are not published lose their address (W10): in page
  content they become plain words, and in the header and footer they are
  left out (a group or column that is left without links goes too);
* an image reference becomes a public address only while the image may be
  shown (``public_media``); otherwise it is removed and the page shows its
  built-in artwork or nothing;
* testimonials are only those that may be shown now (Stage 5-6 rules), with
  what a visitor sees and nothing from the consent record;
* of the site-wide areas: the header, the footer, the name, tagline, header
  logo and Student Login of Website details, the contact details that are
  ticked as official, the legal statements and pages, the privacy contact
  only when ticked as official, and the search defaults without any sharing
  image (W7).

Everything is read at the moment of the request (W2: no cache), so
unpublishing, a consent withdrawal, the recycle bin or an expired licence
take effect on the next request.
"""

from __future__ import annotations

import re

from django.db import DatabaseError
from django.db.models import TextField
from django.db.models.functions import Cast

from apps.testimonials import cms as testimonial_cms

from . import public_media
from .models import Page, SiteArea
from .site_areas import portal_problem

#: Keys of a section that visitors may receive (``wording`` stays private).
SECTION_KEYS = ("id", "type", "visible", "settings", "content")
#: MySQL error numbers for a table or column that a migration would add.
MISSING_SCHEMA = {1146, 1054}

_DROP = object()


def schema_missing(error: Exception) -> bool:
    """True when a prepared migration has not been applied to this database
    (decision W13): the public side then behaves as if there were no rows."""
    return isinstance(error, DatabaseError) and bool(error.args) and error.args[0] in MISSING_SCHEMA


# --- pages ---------------------------------------------------------------------------------------


def published_paths() -> set[str]:
    return set(Page.objects.filter(published_revision__isnull=False).values_list("path", flat=True))


def link_target(href) -> str | None:
    """The page an internal link points to; None for other links (external,
    in-page, e-mail, phone or empty)."""
    if not isinstance(href, str) or not href.startswith("/") or href.startswith("//"):
        return None
    path = re.split(r"[?#]", href, maxsplit=1)[0]
    if len(path) > 1:
        path = path.rstrip("/")
    return path or "/"


def is_media_reference(value) -> bool:
    return (
        isinstance(value, dict)
        and {"id", "version"} <= set(value) <= {"id", "version", "caption"}
        and isinstance(value["id"], str)
        and re.fullmatch(r"[0-9a-f]{32}", value["id"]) is not None
        and type(value["version"]) is int
    )


class _Walk:
    """Copies stored content without hidden entries, collecting the images.

    ``drop_links``: a link to an unpublished page is removed from its list
    (header and footer) instead of losing only its address (page content).
    """

    def __init__(self, paths: set[str], *, drop_links: bool):
        self.paths = paths
        self.drop_links = drop_links
        self.media: set[tuple[str, int]] = set()

    def run(self, value, *, in_list=False):
        if isinstance(value, list):
            result = []
            for item in value:
                if isinstance(item, dict) and item.get("visible") is False:
                    continue
                copied = self.run(item, in_list=True)
                if copied is not _DROP:
                    result.append(copied)
            return result
        if isinstance(value, dict):
            if is_media_reference(value):
                self.media.add((value["id"], value["version"]))
                return dict(value)
            target = link_target(value.get("href"))
            if target is not None and target not in self.paths:
                if self.drop_links and in_list:
                    return _DROP
                value = {**value, "href": ""}
            return {key: self.run(item) for key, item in value.items()}
        return value


def _swap_media(value, shown: dict):
    """Replace every image reference by its public form, or by None."""
    if isinstance(value, list):
        return [_swap_media(item, shown) for item in value]
    if isinstance(value, dict):
        if is_media_reference(value):
            found = shown.get((value["id"], value["version"]))
            return found(value) if found else None
        return {key: _swap_media(item, shown) for key, item in value.items()}
    return value


def _cleaned(content, paths: set[str], *, drop_links: bool):
    walk = _Walk(paths, drop_links=drop_links)
    copied = walk.run(content)
    return _swap_media(copied, public_media.shown_images(walk.media))


def _sections(sections) -> list[dict]:
    return [
        {key: section[key] for key in SECTION_KEYS if key in section}
        for section in sections
        if isinstance(section, dict)
    ]


def _testimonial_refs(sections: list[dict]) -> set[str]:
    refs = set()
    for section in sections:
        if section.get("type") != "testimonials":
            continue
        for item in (section.get("content") or {}).get("testimonials") or []:
            if isinstance(item, dict) and testimonial_cms.is_reference(item.get("testimonial")):
                refs.add(item["testimonial"])
    return refs


def _without_references(sections: list[dict], shown: dict) -> dict:
    """Visitors never see a testimonial's Admin Console reference: on the
    public page each one is named by its place (``t1``, ``t2`` ...), in the
    page's own copy. Returns ``shown`` keyed the same way."""
    names: dict[str, str] = {}
    for section in sections:
        if section.get("type") != "testimonials":
            continue
        for item in (section.get("content") or {}).get("testimonials") or []:
            if not isinstance(item, dict):
                continue
            value = item.get("testimonial")
            if testimonial_cms.is_reference(value):
                item["testimonial"] = names.setdefault(value, f"t{len(names) + 1}")
            else:
                item["testimonial"] = ""
    return {names[ref]: payload for ref, payload in shown.items() if ref in names}


def _testimonials(refs: set[str]) -> dict:
    """What visitors see of each testimonial on the page that may be shown
    now, with the photo's public address; the others are absent."""
    if not refs:
        return {}
    try:
        payloads = testimonial_cms.page_payloads(refs)
    except DatabaseError as error:
        if schema_missing(error):
            return {}
        raise
    photos = {
        (p["photo"]["id"], p["photo"]["version"]) for p in payloads.values() if p.get("photo")
    }
    allowed = public_media.shown_images(photos)
    result = {}
    for reference, payload in payloads.items():
        photo = payload.get("photo")
        if photo and (photo["id"], photo["version"]) in allowed:
            photo = {
                "id": photo["id"],
                "version": photo["version"],
                "altText": photo["altText"],
                "src": public_media.address(photo["id"], photo["version"]),
            }
        else:
            photo = None
        result[reference] = {
            "displayName": payload["displayName"],
            "caption": payload["caption"],
            "text": payload["text"],
            "photo": photo,
        }
    return result


def _shared_names() -> dict:
    # Imported here: views imports this module's neighbours.
    from .views import shared_records

    shared = shared_records()
    shared.pop("testimonials", None)
    return shared


def _visible(stored) -> dict:
    """The parts of a stored page that may leave, before links and images
    are handled: hidden sections are gone, and so are private section keys."""
    stored = stored if isinstance(stored, dict) else {}
    sections = [s for s in stored.get("sections") or [] if isinstance(s, dict)]
    return {
        "seo": stored.get("seo") or {"title": "", "description": ""},
        "breadcrumbs": stored.get("breadcrumbs") or [],
        "sections": _sections([s for s in sections if s.get("visible") is not False]),
    }


def page(path: str) -> dict | None:
    """The published page at ``path``, or None (not found and not published
    are the same answer)."""
    if not isinstance(path, str) or len(path) > 200:
        return None
    found = (
        Page.objects.filter(path=path, published_revision__isnull=False)
        .select_related("published_revision")
        .first()
    )
    if found is None:
        return None
    document = _cleaned(
        _visible(found.published_revision.content), published_paths(), drop_links=False
    )
    seo = document["seo"] if isinstance(document["seo"], dict) else {}
    document["seo"] = {
        "title": seo.get("title") or "",
        "description": seo.get("description") or "",
    }
    sections = document["sections"]
    testimonials = _without_references(sections, _testimonials(_testimonial_refs(sections)))
    return {
        "path": found.path,
        "kind": found.kind,
        "classLevel": found.class_level.number if found.class_level_id else None,
        "board": found.board.key if found.board_id else None,
        "content": document,
        "shared": {
            **_shared_names(),
            "testimonials": testimonials,
        },
    }


def is_live(path: str) -> bool:
    """Is a page published at ``path``? (Phase 2D C3: the website asks before showing a page.)"""
    if not isinstance(path, str) or len(path) > 200:
        return False
    return Page.objects.filter(path=path, published_revision__isnull=False).exists()


# --- site-wide areas -----------------------------------------------------------------------------


def _published_areas() -> dict[str, dict]:
    rows = SiteArea.objects.filter(published_revision__isnull=False).select_related(
        "published_revision"
    )
    return {
        row.key: row.published_revision.content
        for row in rows
        if isinstance(row.published_revision.content, dict)
    }


def _header(content: dict, paths: set[str]) -> dict:
    items = _cleaned((content.get("menu") or {}).get("items") or [], paths, drop_links=True)
    kept = []
    for item in items:
        links = item.get("links") or []
        if not item.get("href") and not links:
            continue  # a group whose links all went, or an entry without an address
        kept.append(
            {
                "id": item.get("id", ""),
                "visible": True,
                "label": item.get("label", ""),
                "href": item.get("href", ""),
                "newTab": bool(item.get("newTab")),
                "links": [_link(link, description=True) for link in links],
            }
        )
    return {"menu": {"items": kept}}


def _link(link: dict, *, description=False) -> dict:
    found = {
        "id": link.get("id", ""),
        "visible": True,
        "label": link.get("label", ""),
        "href": link.get("href", ""),
        "newTab": bool(link.get("newTab")),
    }
    if description:
        found["description"] = link.get("description", "")
    return found


def _footer(content: dict, paths: set[str]) -> dict:
    cleaned = _cleaned(content, paths, drop_links=True)
    columns = [
        {
            "id": column.get("id", ""),
            "visible": True,
            "heading": column.get("heading", ""),
            "links": [_link(link) for link in column.get("links") or []],
        }
        for column in (cleaned.get("columns") or {}).get("columns") or []
        if column.get("links")
    ]
    bottom = cleaned.get("bottom") or {}
    return {
        "about": {"description": (cleaned.get("about") or {}).get("description", "")},
        "columns": {"columns": columns},
        "portal": {"linkText": (cleaned.get("portal") or {}).get("linkText", "")},
        "bottom": {
            "copyright": bottom.get("copyright", ""),
            "legalLinks": [_link(link) for link in bottom.get("legalLinks") or []],
        },
    }


def _details(content: dict, paths: set[str]) -> dict | None:
    names = content.get("names") or {}
    portal = content.get("portal") or {}
    address = portal.get("address", "")
    if not names.get("siteName") or not portal.get("label") or portal_problem(address):
        return None  # never a Student Login address other than the learning portal
    logo = _cleaned(
        {"media": (content.get("logos") or {}).get("onDark", {}).get("media")},
        paths,
        drop_links=False,
    )
    return {
        "names": {"siteName": names["siteName"], "tagline": names.get("tagline", "")},
        "logos": {
            "onDark": {"media": logo["media"]} if logo.get("media") else {},
            "onLight": {},
            "icon": {},
        },
        "portal": {"label": portal["label"], "address": address},
    }


CONTACT_KEYS = ("id", "type", "label", "value", "link", "onContactPage", "inFooter")


def _contact(content: dict) -> dict:
    items = [
        {**{key: item.get(key) for key in CONTACT_KEYS}, "visible": True, "confirmed": True}
        for item in ((content.get("details") or {}).get("items") or [])
        if isinstance(item, dict)
        and item.get("visible") is not False
        and item.get("confirmed") is True
        and item.get("value")
    ]
    return {"details": {"items": items}}


def _legal(content: dict, paths: set[str]) -> dict:
    statements = content.get("statements") or {}
    contact = content.get("privacyContact") or {}
    pages = content.get("pages") or {}

    def own(href):
        target = link_target(href)
        return href if target is not None and target in paths else ""

    return {
        "statements": {
            "position": statements.get("position", ""),
            "boardNote": statements.get("boardNote", ""),
        },
        "privacyContact": (
            {
                "name": contact.get("name", ""),
                "email": contact.get("email", ""),
                "address": contact.get("address", ""),
                "confirmed": True,
            }
            if contact.get("confirmed") is True
            else {"name": "", "email": "", "address": "", "confirmed": False}
        ),
        "pages": {
            "privacyPolicy": own(pages.get("privacyPolicy")),
            "terms": own(pages.get("terms")),
        },
    }


def _search(content: dict) -> dict:
    defaults = content.get("defaults") or {}
    return {
        "defaults": {
            "titleEnding": defaults.get("titleEnding", ""),
            "description": defaults.get("description", ""),
        }
    }


def site() -> dict:
    """The site-wide areas as visitors may see them. ``ready`` is False while
    the header, the footer or Website details are not published: the website
    then shows no page at all in CMS mode (W12), never the old header."""
    areas = _published_areas()
    paths = published_paths()
    details = _details(areas["details"], paths) if "details" in areas else None
    result = {
        "header": _header(areas["header"], paths) if "header" in areas else None,
        "footer": _footer(areas["footer"], paths) if "footer" in areas else None,
        "details": details,
        "contact": _contact(areas["contact"]) if "contact" in areas else None,
        "legal": _legal(areas["legal"], paths) if "legal" in areas else None,
        "search": _search(areas["search"]) if "search" in areas else None,
    }
    missing = [key for key in ("header", "footer", "details") if result[key] is None]
    return {"ready": not missing, "missing": missing, "pages": sorted(paths), **result}


def site_ready() -> bool:
    """The same answer as ``site()["ready"]``, without building the areas: the header, the
    footer and valid Website details are published (Phase 2D C3)."""
    areas = _published_areas()
    if not all(key in areas for key in ("header", "footer", "details")):
        return False
    return _details(areas["details"], set()) is not None


# --- is an image in public use now? (Phase 2D-2) -------------------------------------------------


def _live_pages_mentioning(text: str):
    """Published pages whose published version contains ``text`` somewhere
    (a quick narrowing in the database; the exact check follows in Python)."""
    return (
        Page.objects.filter(published_revision__isnull=False)
        .annotate(stored=Cast("published_revision__content", TextField()))
        .filter(stored__contains=text)
        .select_related("published_revision")
    )


def _shown_parts(found: Page):
    """What of a live page visitors receive, before links and images."""
    walk = _Walk(set(), drop_links=False)
    shown = walk.run(_visible(found.published_revision.content))
    return shown, walk.media


def image_in_use(uid: str, number: int, *, square: bool) -> bool:
    """True while something public shows this exact version now: a visible
    part of a published page, the published header logo, or (for the
    square crops) the photo of a testimonial that may be shown, on a visible
    part of a published page."""
    if square:
        return _testimonial_photo_in_use(uid, number)
    for found in _live_pages_mentioning(uid):
        if (uid, number) in _shown_parts(found)[1]:
            return True
    details = _published_areas().get("details")
    if details:
        shown = _details(details, set())
        media = ((shown or {}).get("logos") or {}).get("onDark", {}).get("media")
        if media and (media["id"], media["version"]) == (uid, number):
            return True
    return False


def _testimonial_photo_in_use(uid: str, number: int) -> bool:
    from apps.media_library.references import testimonial_photo_problem
    from apps.testimonials.models import Testimonial

    try:
        references = set(
            Testimonial.objects.filter(
                testimonial_cms.eligible_q(),
                photo_media_uid=uid,
                photo_media_version=number,
                subject_is_minor=False,
            ).values_list("reference", flat=True)
        )
        if not references or testimonial_photo_problem(uid, number)[0] is not None:
            return False
    except DatabaseError as error:
        if schema_missing(error):
            return False
        raise
    for reference in references:
        for found in _live_pages_mentioning(reference):
            if references & _testimonial_refs(_shown_parts(found)[0]["sections"]):
                return True
    return False
