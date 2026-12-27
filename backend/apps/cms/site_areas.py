"""The six site-wide areas: header menu, footer, website details, contact
details, search engines, and legal and privacy (Phase 2B Stage 9).

Each area is one document of named parts. Every part is built from the same
field types as page sections (apps.cms.fields), so the Admin Console builds
its forms from ``describe`` and nothing here needs code to be edited.

Rules:
* contact details and the privacy contact are shown only after a Super Admin
  ticked "official, approved"; nothing is ever filled in automatically;
* the Student Login address must stay on the approved Moodle domain;
* text is plain text, links follow the rules of page links.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.accounts import roles
from apps.media_library.references import reference_problems

from .fields import Bool, Choice, Errors, Group, Href, Items, Text, Upload
from .sections import canonical_json

PORTAL_HOST = "learn.rulingmind.com"
MAX_BYTES = 100_000
PHONE_TEXT = re.compile(r"^\+?[0-9][0-9 ()-]{5,19}$")
ONE_LINE_TYPES = ("phone", "whatsapp", "email", "social")
# What fits beside the logo and the Student Login button on a small computer.
MENU_ITEMS_THAT_FIT = 7
MENU_LETTERS_THAT_FIT = 60


def _links(label: str, max_items: int, extra=()) -> Items:
    return Items(
        label,
        fields=(
            ("label", Text("Link text", True, max_length=80)),
            ("href", Href("Link address", True)),
            *extra,
            ("newTab", Bool("Open in a new tab")),
        ),
        max_items=max_items,
        item_label="Link",
    )


_DESCRIPTION = ("description", Text("Short line under the link", max_length=200))

HEADER = (
    (
        "menu",
        "Main menu",
        "The links at the top of every page. The logo and the Student Login button are always "
        "there as well.",
        (
            (
                "items",
                Items(
                    "Menu items",
                    fields=(
                        ("label", Text("Menu text", True, max_length=80)),
                        (
                            "href",
                            Href(
                                "Link address",
                                help="Leave empty for a group that opens a list of links.",
                            ),
                        ),
                        ("newTab", Bool("Open in a new tab")),
                        ("links", _links("Links in this group", 12, (_DESCRIPTION,))),
                    ),
                    max_items=12,
                    item_label="Menu item",
                ),
            ),
        ),
    ),
)
FOOTER = (
    (
        "about",
        "Beside the logo",
        "The tagline comes from Website details; the statement below it from Legal and privacy.",
        (("description", Text("Description", max_length=400, multiline=True)),),
    ),
    (
        "columns",
        "Link columns",
        "Each column has a heading and its links.",
        (
            (
                "columns",
                Items(
                    "Columns",
                    fields=(
                        ("heading", Text("Heading", True, max_length=60)),
                        ("links", _links("Links", 14)),
                    ),
                    max_items=4,
                    item_label="Column",
                ),
            ),
        ),
    ),
    (
        "portal",
        "Student Login column",
        "The heading and the address come from Website details.",
        (("linkText", Text("Link text", True, max_length=60)),),
    ),
    (
        "bottom",
        "Bottom line",
        "The last line of every page.",
        (
            ("copyright", Text("Copyright line", True, max_length=160)),
            ("legalLinks", _links("Legal links", 6)),
        ),
    ),
)
DETAILS = (
    (
        "names",
        "Name and tagline",
        "Used in the footer, in browser tabs and for screen readers.",
        (
            ("siteName", Text("Website name", True, max_length=80)),
            ("tagline", Text("Tagline", True, max_length=80)),
        ),
    ),
    (
        "logos",
        "Logo",
        "Logos come from the Media Library. Without one, the present text logo is shown.",
        (
            (
                "onDark",
                Upload(
                    "Logo for dark backgrounds",
                    help="For the navy header and footer. Light or gold lettering reads best.",
                    purpose="logo",
                ),
            ),
            (
                "onLight",
                Upload(
                    "Logo for light backgrounds",
                    help="For white areas. Navy lettering reads best.",
                    purpose="logo",
                ),
            ),
            (
                "icon",
                Upload(
                    "Small logo icon",
                    help="A square mark for small places, such as the browser tab.",
                    purpose="logo",
                ),
            ),
        ),
    ),
    (
        "portal",
        "Student Login",
        "The button in the header, the phone menu and the footer.",
        (
            ("label", Text("Button text", True, max_length=60)),
            (
                "address",
                Text(
                    "Address",
                    True,
                    max_length=200,
                    help=f"Only https://{PORTAL_HOST} addresses are accepted.",
                ),
            ),
        ),
    ),
)
CONTACT = (
    (
        "details",
        "Official contact details",
        "Only details that the Academy has approved. A detail is shown to visitors only after it "
        "is ticked as official.",
        (
            (
                "items",
                Items(
                    "Contact details",
                    fields=(
                        (
                            "type",
                            Choice(
                                "Type",
                                True,
                                choices=(
                                    "phone",
                                    "whatsapp",
                                    "email",
                                    "address",
                                    "social",
                                    "hours",
                                ),
                                default_value="phone",
                            ),
                        ),
                        ("label", Text("Name", True, "For example Phone or Office.", False, 60)),
                        (
                            "value",
                            Text(
                                "Detail",
                                help="Exactly as visitors should read it. Phone and email links "
                                "are made from it automatically.",
                                max_length=300,
                                multiline=True,
                            ),
                        ),
                        (
                            "link",
                            Href(
                                "Profile or directions link",
                                help="Only for a social account or an address.",
                            ),
                        ),
                        (
                            "confirmed",
                            Bool(
                                "This is an official, approved detail",
                                help="Without this tick the detail cannot be published.",
                            ),
                        ),
                        ("onContactPage", Bool("Show on the Contact page")),
                        ("inFooter", Bool("Show in the footer")),
                    ),
                    max_items=20,
                    item_label="Detail",
                ),
            ),
        ),
    ),
)
SEARCH = (
    (
        "defaults",
        "For every page",
        "Used where a page has nothing of its own.",
        (
            (
                "titleEnding",
                Text(
                    "Ending of every page title",
                    max_length=60,
                    help="For example | and the website name. Added after the title of the page.",
                ),
            ),
            (
                "description",
                Text("Description for pages without their own", max_length=320, multiline=True),
            ),
            (
                "shareImage",
                Upload("Image when a page is shared", help="Best at 1200 × 630 pixels."),
            ),
        ),
    ),
    (
        "exceptions",
        "Single pages",
        "Only for pages that need something different.",
        (
            (
                "pages",
                Items(
                    "Pages with their own settings",
                    fields=(
                        ("page", Href("Page", True)),
                        ("hideFromSearch", Bool("Keep this page out of search engines")),
                        ("shareImage", Upload("Own image when the page is shared")),
                    ),
                    max_items=60,
                    item_label="Page",
                ),
            ),
        ),
    ),
)
LEGAL = (
    (
        "statements",
        "Statements",
        "Shown at the foot of every page.",
        (
            (
                "position",
                Text(
                    "What the Academy is",
                    True,
                    help="Must say clearly that the Academy is not a school.",
                    max_length=400,
                    multiline=True,
                ),
            ),
            ("boardNote", Text("Board independence note", max_length=600, multiline=True)),
        ),
    ),
    (
        "privacyContact",
        "Privacy contact",
        "The person or role for questions and complaints about personal data. Shown on the "
        "Privacy Policy page, only after it is ticked as official.",
        (
            ("name", Text("Name or role", max_length=120)),
            ("email", Text("Email address", max_length=200)),
            ("address", Text("Postal address", max_length=400, multiline=True)),
            (
                "confirmed",
                Bool(
                    "This is an official, approved contact",
                    help="Without this tick it is kept here but never shown.",
                ),
            ),
        ),
    ),
    (
        "pages",
        "Legal pages",
        "Which pages hold the approved legal text. The text itself is edited under Website pages.",
        (
            ("privacyPolicy", Href("Privacy Policy page")),
            ("terms", Href("Terms page")),
        ),
    ),
)


@dataclass(frozen=True)
class Area:
    key: str
    label: str
    description: str
    parts: tuple
    edit_perm: str
    publish_perm: str
    super_admin_only: bool = False
    image_kind: str | None = None  # every image of the area must be of this kind

    def describe(self) -> list[dict]:
        return [
            {
                "key": key,
                "label": label,
                "description": description,
                "fields": [{"name": name, **spec.describe()} for name, spec in fields],
            }
            for key, label, description, fields in self.parts
        ]

    def empty(self) -> dict:
        return {
            key: {name: spec.default() for name, spec in fields} for key, _, _, fields in self.parts
        }


_OPEN = {"edit_perm": roles.EDIT_CONTENT}
#: Decision D1 (2026-12-21): only a Super Admin edits these, and a different
#: Publisher or Super Admin approves and publishes them.
_SUPER = {
    "edit_perm": roles.MANAGE_SETTINGS,
    "publish_perm": roles.PUBLISH_CONTENT,
    "super_admin_only": True,
}
AREAS: tuple[Area, ...] = (
    Area(
        "header",
        "Header menu",
        "The links and groups at the top of every page.",
        HEADER,
        publish_perm=roles.MANAGE_NAVIGATION,
        **_OPEN,
    ),
    Area(
        "footer",
        "Footer",
        "Description, link columns, legal links and the copyright line.",
        FOOTER,
        publish_perm=roles.MANAGE_NAVIGATION,
        **_OPEN,
    ),
    Area(
        "details",
        "Website details and branding",
        "Name, tagline, logos and Student Login.",
        DETAILS,
        image_kind="logo",
        **_SUPER,
    ),
    Area(
        "contact",
        "Contact details",
        "Official phone, email, address and social accounts, entered once.",
        CONTACT,
        **_SUPER,
    ),
    Area(
        "search",
        "Search engines",
        "Title ending, default description, sharing image and settings for single pages.",
        SEARCH,
        publish_perm=roles.PUBLISH_CONTENT,
        **_OPEN,
    ),
    Area(
        "legal",
        "Legal and privacy",
        "Statements, the privacy contact and the legal pages.",
        LEGAL,
        **_SUPER,
    ),
)
BY_KEY = {area.key: area for area in AREAS}


def clean(area: Area, content) -> tuple[dict, list[dict], set]:
    """(normalised content, errors, image references)."""
    errors, refs = Errors(), set()
    if not isinstance(content, dict):
        errors.add("", "The content is not valid.")
        return area.empty(), errors.items, refs
    for unknown in sorted(set(content) - {part[0] for part in area.parts}, key=str):
        errors.add(str(unknown)[:60], "This is not part of these settings.")
    cleaned = {
        key: Group(label, fields=fields).clean(content.get(key), key, errors, refs)
        for key, label, _, fields in area.parts
    }
    if not errors:
        _CHECKS[area.key](cleaned, errors)
    if len(canonical_json(cleaned).encode()) > MAX_BYTES:
        errors.add("", "This is too large. Remove some content.")
    return cleaned, errors.items, refs


def image_problems(area: Area, refs: set, *, lock: bool = False) -> list[dict]:
    return reference_problems(refs, lock=lock, kind=area.image_kind)


# --- rules that involve more than one field -----------------------------------


def _check_header(content: dict, errors: Errors) -> None:
    for n, item in enumerate(content["menu"]["items"]):
        at = f"menu.items[{n}]"
        if item["href"] and item["links"]:
            errors.add(
                f"{at}.href", "A group opens its own list. Remove this link or the links below."
            )
        elif not item["href"] and not item["links"]:
            errors.add(f"{at}.href", "Add a link, or add links to the group.")


def portal_problem(value: str) -> str | None:
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return f"Use an https://{PORTAL_HOST} address."
    if (
        parts.scheme != "https"
        or parts.hostname != PORTAL_HOST
        or port is not None
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or "\\" in value
        or any(ch.isspace() for ch in value)
    ):
        return f"Use an https://{PORTAL_HOST} address."
    return None


def _check_details(content: dict, errors: Errors) -> None:
    problem = portal_problem(content["portal"]["address"])
    if problem:
        errors.add("portal.address", problem)


def _is_email(value: str) -> bool:
    try:
        validate_email(value)
    except ValidationError:
        return False
    return True


def _check_contact(content: dict, errors: Errors) -> None:
    for n, item in enumerate(content["details"]["items"]):
        at, kind = f"details.items[{n}]", item["type"]
        value, link = item["value"], item["link"]
        if value:
            if kind in ONE_LINE_TYPES and "\n" in value:
                errors.add(f"{at}.value", "Use one line.")
            elif kind in ("phone", "whatsapp") and not PHONE_TEXT.match(value):
                errors.add(f"{at}.value", "Enter a phone number, for example +91 and 10 digits.")
            elif kind == "whatsapp" and not value.startswith("+"):
                errors.add(f"{at}.value", "Start with the country code, for example +91.")
            elif kind == "email" and not _is_email(value):
                errors.add(f"{at}.value", "Enter a valid email address.")
        if item["confirmed"] and not value:
            errors.add(f"{at}.value", "An approved detail needs its text.")
        if link and kind not in ("social", "address"):
            errors.add(f"{at}.link", "Only a social account or an address can have a link.")
        elif link and not link.lower().startswith("https://"):
            errors.add(f"{at}.link", "Use a complete https:// address.")
        elif item["confirmed"] and kind == "social" and not link:
            errors.add(f"{at}.link", "Add the link of this account.")


def _own_page(value: str) -> bool:
    return value.startswith("/") and "#" not in value


def _check_search(content: dict, errors: Errors) -> None:
    seen = set()
    for n, item in enumerate(content["exceptions"]["pages"]):
        at = f"exceptions.pages[{n}].page"
        if not _own_page(item["page"]):
            errors.add(at, "Choose a page of this website.")
        elif item["page"] in seen:
            errors.add(at, "This page is already in the list.")
        seen.add(item["page"])


def _check_legal(content: dict, errors: Errors) -> None:
    contact = content["privacyContact"]
    if contact["email"] and not _is_email(contact["email"]):
        errors.add("privacyContact.email", "Enter a valid email address.")
    if contact["confirmed"] and not (contact["name"] and (contact["email"] or contact["address"])):
        errors.add(
            "privacyContact.name", "An approved contact needs a name or role, and an email or post."
        )
    for name in ("privacyPolicy", "terms"):
        if content["pages"][name] and not _own_page(content["pages"][name]):
            errors.add(f"pages.{name}", "Choose a page of this website.")


_CHECKS = {
    "header": _check_header,
    "footer": lambda content, errors: None,
    "details": _check_details,
    "contact": _check_contact,
    "search": _check_search,
    "legal": _check_legal,
}


# --- before publishing --------------------------------------------------------


def publish_problems(area: Area, content: dict) -> list[dict]:
    """What may be saved as a draft but not be published."""
    errors = Errors()
    if area.key == "header":
        items = [(n, item) for n, item in enumerate(content["menu"]["items"]) if item["visible"]]
        if not items:
            errors.add("menu.items", "Show at least one menu item.")
        for n, item in items:
            if not item["href"] and not any(link["visible"] for link in item["links"]):
                errors.add(
                    f"menu.items[{n}].links", f"“{item['label']}” has no link that is shown."
                )
    elif area.key == "contact":
        for n, item in enumerate(content["details"]["items"]):
            if item["visible"] and not item["confirmed"]:
                errors.add(
                    f"details.items[{n}].confirmed",
                    f"“{item['label']}” is not ticked as official. Tick it, or hide the detail.",
                )
    return errors.items


def notices(area: Area, content: dict) -> list[str]:
    """Worth knowing before publishing; never blocks."""
    found = []
    if area.key == "header":
        shown = [item["label"] for item in content["menu"]["items"] if item["visible"]]
        if (
            len(shown) > MENU_ITEMS_THAT_FIT
            or len("".join(shown).replace(" ", "")) > MENU_LETTERS_THAT_FIT
        ):
            found.append(
                "This menu may be too wide for small computers. Use fewer or shorter items, or a "
                "group. Check it in the preview."
            )
    elif area.key == "contact":
        for item in content["details"]["items"]:
            if item["visible"] and not (item["onContactPage"] or item["inFooter"]):
                found.append(f"“{item['label']}” is not shown anywhere: no place is ticked.")
    elif area.key == "legal":
        if "not a school" not in content["statements"]["position"].lower():
            found.append("The statement does not contain the words “not a school”.")
        contact = content["privacyContact"]
        if not contact["confirmed"] and any(
            (contact["name"], contact["email"], contact["address"])
        ):
            found.append("The privacy contact is not ticked as official, so it is not shown.")
    return found


#: Addresses of pages that are stored outside a normal link.
_PAGE_FIELDS = {
    "legal": (
        ("pages", "privacyPolicy", "Privacy Policy page"),
        ("pages", "terms", "Terms page"),
    ),
}


def links_in(area_key: str, content: dict, *, visible_only: bool = False):
    """(address, name) of every link in an area."""

    def walk(value):
        if isinstance(value, list):
            for item in value:
                yield from walk(item)
        elif isinstance(value, dict):
            if visible_only and value.get("visible") is False:
                return
            if value.get("href"):
                yield value["href"], value.get("label") or ""
            for item in value.values():
                yield from walk(item)

    yield from walk(content)
    for part, name, label in _PAGE_FIELDS.get(area_key, ()):
        address = (content.get(part) or {}).get(name)
        if address:
            yield address, label
    if area_key == "search":
        for item in (content.get("exceptions") or {}).get("pages", []):
            if item.get("page") and not (visible_only and not item.get("visible", True)):
                yield item["page"], "Single pages"
