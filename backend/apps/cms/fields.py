"""Field types for CMS content, with strict validation.

Every value an editor can change is described by one of these field types.
Each type validates its value, fills in an explicit empty default where a
value is optional, and describes itself for the Admin Console (``describe``)
so that forms can be built without code.

Text rules (all fields):
* plain text only: anything that looks like an HTML tag is rejected;
* no control characters (multi-line fields may contain line breaks);
* leading and trailing spaces are removed.

Safe formatting (``RichText``) is stored as structured JSON, never as HTML:
    [{"type": "paragraph", "children": [<inline>, ...]},
     {"type": "list", "ordered": false, "items": [[<inline>, ...], ...]}]
    <inline> = {"text": "...", "bold": true?, "italic": true?, "href": "..."?}
so bold, italic, links and lists are possible and scripts are not.

Links accept only: an internal path ("/about", "/class-10#boards"), an anchor
("#faq"), an https:// address, "mailto:" with one email address, or "tel:"
with a phone number.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email

from apps.media_library.references import clean_reference

ICONS = (
    "compass",
    "target",
    "steps",
    "arrow-right",
    "chevron-down",
    "external",
    "check",
    "document",
    "book",
    "columns",
    "landmark",
    "map-pin",
    "laptop",
    "users",
    "phone",
    "mail",
    "share",
    "help",
    "calendar",
    "clipboard",
    "shield",
    "user",
)
ILLUSTRATIONS = (
    "about",
    "programmes",
    "mathematics",
    "science",
    "teaching",
    "admissions",
    "contact",
    "faq",
    "faculty",
)
PATTERNS = ("grid", "rings", "dots", "diagonal", "waves")

ITEM_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
KEY = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
#: A testimonial reference (the same as apps.testimonials.models.REFERENCE_PATTERN).
TESTIMONIAL = re.compile(r"^TST-[A-HJ-NP-Z2-9]{8}$")
TOKEN = re.compile(r"\{([^{}]*)\}")
TAG_LIKE = re.compile(r"<\s*[A-Za-z!/?]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SEGMENT = r"[a-z0-9]+(?:-[a-z0-9]+)*"
INTERNAL_PATH = re.compile(rf"^/(?:{_SEGMENT}(?:/{_SEGMENT})*)?(?:#[a-z0-9][a-z0-9-]*)?$")
ANCHOR = re.compile(r"^#[a-z0-9][a-z0-9-]*$")
PHONE = re.compile(r"^\+?[0-9]{6,15}$")
HTTPS = URLValidator(schemes=["https"])
MAX_HREF = 500


class Errors:
    """Collects every problem with its location, e.g. sections[2].content.title."""

    def __init__(self):
        self.items: list[dict[str, str]] = []

    def add(self, path: str, message: str) -> None:
        if len(self.items) < 200:
            self.items.append({"path": path, "message": message})

    def __bool__(self) -> bool:
        return bool(self.items)


def check_href(value: Any) -> str | None:
    """Return an error message, or None when the link is allowed."""
    if not isinstance(value, str) or not value:
        return "Enter a link."
    if len(value) > MAX_HREF:
        return "This link is too long."
    if CONTROL.search(value) or any(ch.isspace() for ch in value):
        return "Links cannot contain spaces or hidden characters."
    if value.startswith("/"):
        if value.startswith("//") or not INTERNAL_PATH.match(value):
            return "Internal links look like /about or /class-10#boards (lowercase)."
        if value.startswith(("/admin", "/api", "/_next")):
            return "Links to the admin area or the API are not allowed."
        return None
    if value.startswith("#"):
        return None if ANCHOR.match(value) else "Anchors look like #faq (lowercase)."
    lowered = value.lower()
    if lowered.startswith("https://"):
        try:
            HTTPS(value)
        except ValidationError:
            return "Enter a valid https:// address."
        parts = urlsplit(value)
        if parts.username or parts.password:
            return "Web addresses cannot contain a user name or password."
        return None
    if lowered.startswith("mailto:"):
        address = value[7:]
        if "?" in address or "," in address:
            return "Email links may contain one address only."
        try:
            validate_email(address)
        except ValidationError:
            return "Enter a valid email address after mailto:."
        return None
    if lowered.startswith("tel:"):
        return None if PHONE.match(value[4:]) else "Phone links look like tel:+919876543210."
    return "Use an internal path, #anchor, https://, mailto: or tel: link."


def clean_text(value: Any, *, max_length: int, multiline: bool) -> tuple[str, str | None]:
    if value is None:
        value = ""
    if not isinstance(value, str):
        return "", "Enter text."
    value = value.replace("\r\n", "\n").strip()
    if len(value) > max_length:
        return value, f"Use {max_length} characters or fewer."
    if CONTROL.search(value) or (not multiline and "\n" in value):
        return value, "Remove line breaks or hidden characters."
    if TAG_LIKE.search(value):
        return value, "HTML is not allowed. Use plain text."
    return value, None


@dataclass(frozen=True)
class Field:
    label: str
    required: bool = False
    help: str = ""
    fixed: bool = False  # names something in code; the editor shows it but cannot change it

    kind = "field"

    def describe(self) -> dict:
        return {
            "kind": self.kind,
            "label": self.label,
            "required": self.required,
            "help": self.help,
            **({"fixed": True} if self.fixed else {}),
        }

    def default(self):
        return None

    def clean(self, value, path: str, errors: Errors, refs: set):
        raise NotImplementedError


@dataclass(frozen=True)
class Text(Field):
    """Plain text. ``tokens`` names the {placeholders} the website fills in;
    a misspelt placeholder is reported instead of being shown to visitors."""

    max_length: int = 200
    multiline: bool = False
    tokens: tuple[str, ...] = ()
    needs_tokens: bool = False
    #: Typed once for a new item, then shown read-only by the editor (a saved
    #: value that submissions refer to).
    locked_once_set: bool = False

    @property
    def kind(self):
        return "textarea" if self.multiline else "text"

    def describe(self):
        return {
            **super().describe(),
            "maxLength": self.max_length,
            **({"placeholders": list(self.tokens)} if self.tokens else {}),
            **({"lockedOnceSet": True} if self.locked_once_set else {}),
        }

    def default(self):
        return ""

    def clean(self, value, path, errors, refs):
        text, problem = clean_text(value, max_length=self.max_length, multiline=self.multiline)
        if problem:
            errors.add(path, problem)
        elif self.required and not text:
            errors.add(path, "This is required.")
        elif self.tokens and text:
            used = set(TOKEN.findall(text))
            allowed = ", ".join(f"{{{token}}}" for token in self.tokens)
            if used - set(self.tokens):
                errors.add(path, f"Use only these placeholders: {allowed}.")
            elif self.needs_tokens and used != set(self.tokens):
                errors.add(path, f"Keep {allowed} in this text.")
        return text


@dataclass(frozen=True)
class Href(Field):
    kind = "href"

    def default(self):
        return ""

    def clean(self, value, path, errors, refs):
        if value in (None, "") and not self.required:
            return ""
        problem = check_href(value)
        if problem:
            errors.add(path, problem)
        return value if isinstance(value, str) else ""


@dataclass(frozen=True)
class Bool(Field):
    kind = "boolean"

    def default(self):
        return False

    def clean(self, value, path, errors, refs):
        if value is None:
            return False
        if not isinstance(value, bool):
            errors.add(path, "Choose yes or no.")
            return False
        return value


@dataclass(frozen=True)
class Choice(Field):
    choices: tuple[str, ...] = ()
    default_value: str = ""
    picker: str = ""  # "icon" or "illustration": chosen by looking at it

    kind = "choice"

    def describe(self):
        return {
            **super().describe(),
            "choices": list(self.choices),
            "defaultValue": self.default_value,
            **({"picker": self.picker} if self.picker else {}),
        }

    def default(self):
        return self.default_value

    def clean(self, value, path, errors, refs):
        if value in (None, "") and not self.required:
            return self.default_value
        if value not in self.choices:
            errors.add(path, "Choose one of the listed options.")
            return self.default_value
        return value


def Icon(label="Icon", required=False, help=""):  # noqa: N802 - field factory
    return Choice(label, required, help, choices=ICONS, picker="icon")


def Illustration(label="Illustration", required=False, help=""):  # noqa: N802
    return Choice(label, required, help, choices=ILLUSTRATIONS, picker="illustration")


@dataclass(frozen=True)
class Ref(Field):
    """Reference to shared academic data, checked against the database at
    publish time. A missing or inactive record blocks publishing; there is no
    silent fallback.

    ``testimonial`` (Stage 5-6) names a testimonial by its reference; only a
    published one with complete consent may be chosen (apps.testimonials.cms).
    """

    target: str = ""  # programme | class | board | subject | testimonial

    kind = "reference"

    def describe(self):
        return {**super().describe(), "target": self.target}

    def clean(self, value, path, errors, refs):
        if value in (None, "") and not self.required:
            return None
        if self.target == "class":
            if not isinstance(value, int) or isinstance(value, bool) or not 6 <= value <= 12:
                errors.add(path, "Choose a class from 6 to 12.")
                return None
        elif self.target == "testimonial":
            if not isinstance(value, str) or not TESTIMONIAL.match(value):
                errors.add(path, "Choose a published testimonial.")
                return None
        elif not isinstance(value, str) or not KEY.match(value) or len(value) > 40:
            errors.add(path, f"Choose a {self.target}.")
            return None
        refs.add((self.target, value, path))
        return value


@dataclass(frozen=True)
class Group(Field):
    """A fixed set of named fields (an object)."""

    fields: tuple[tuple[str, Field], ...] = ()

    kind = "group"

    def describe(self):
        return {
            **super().describe(),
            "fields": [{"name": name, **spec.describe()} for name, spec in self.fields],
        }

    def default(self):
        return {name: spec.default() for name, spec in self.fields}

    def clean(self, value, path, errors, refs):
        if value is None:
            value = {}
        if not isinstance(value, dict):
            errors.add(path, "This section of the form is not valid.")
            return self.default()
        names = {name for name, _ in self.fields}
        for unknown in sorted(set(value) - names):
            errors.add(f"{path}.{unknown}", "This field is not part of the section.")
        return {
            name: spec.clean(value.get(name), f"{path}.{name}", errors, refs)
            for name, spec in self.fields
        }


class Link(Group):
    """{label, href, newTab}. Optional links may be left completely empty."""

    kind = "link"

    def __init__(self, label="Link", required=False, help=""):
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "required", required)
        object.__setattr__(self, "help", help)
        object.__setattr__(
            self,
            "fields",
            (
                ("label", Text("Link text", True, max_length=80)),
                ("href", Href("Link address", True)),
                ("newTab", Bool("Open in a new tab")),
            ),
        )

    def clean(self, value, path, errors, refs):
        empty = value is None or (
            isinstance(value, dict) and not value.get("label") and not value.get("href")
        )
        if empty and not self.required:
            return {"label": "", "href": "", "newTab": False}
        return super().clean(value, path, errors, refs)


class Image(Group):
    """Built-in artwork or an image of the Media Library, plus alternative
    text (empty alt = decorative). ``media`` is stored only when an image was
    chosen, so pages without one are exactly as they were before Stage 7."""

    kind = "image"

    def __init__(self, label="Image", required=False, help=""):
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "required", required)
        object.__setattr__(self, "help", help)
        object.__setattr__(
            self,
            "fields",
            (
                ("illustration", Illustration("Illustration", required)),
                (
                    "alt",
                    Text(
                        "Alternative text",
                        max_length=200,
                        help="Describe the image for screen readers. Leave empty if decorative.",
                    ),
                ),
            ),
        )

    def describe(self):
        return {**super().describe(), "media": True}

    def clean(self, value, path, errors, refs):
        media = None
        if isinstance(value, dict) and "media" in value:
            media = clean_reference(value["media"], f"{path}.media", errors, refs)
            value = {key: item for key, item in value.items() if key != "media"}
        cleaned = super().clean(value, path, errors, refs)
        return {**cleaned, "illustration": "", "media": media} if media else cleaned


@dataclass(frozen=True)
class Upload(Field):
    """One image of the Media Library without other text: {} or {"media": …}."""

    purpose: str = ""  # "logo": only images marked as a logo

    kind = "upload"

    def describe(self):
        return {**super().describe(), "purpose": self.purpose}

    def default(self):
        return {}

    def clean(self, value, path, errors, refs):
        if value in (None, "", {}):
            return {}
        if not isinstance(value, dict) or set(value) != {"media"}:
            errors.add(path, "Choose an image from the Media Library.")
            return {}
        media = clean_reference(value["media"], f"{path}.media", errors, refs)
        return {"media": media} if media else {}


@dataclass(frozen=True)
class Items(Field):
    """An ordered list of cards/items. Every item has a stable ``id`` and a
    ``visible`` switch; the list order is the display order."""

    fields: tuple[tuple[str, Field], ...] = ()
    max_items: int = 24
    item_label: str = "Item"

    kind = "items"

    def describe(self):
        return {
            **super().describe(),
            "itemLabel": self.item_label,
            "maxItems": self.max_items,
            "fields": [{"name": name, **spec.describe()} for name, spec in self.fields],
        }

    def default(self):
        return []

    def clean(self, value, path, errors, refs):
        if value is None:
            value = []
        if not isinstance(value, list):
            errors.add(path, "This list is not valid.")
            return []
        if len(value) > self.max_items:
            errors.add(path, f"Use {self.max_items} items or fewer.")
            value = value[: self.max_items]
        if self.required and not value:
            errors.add(path, "Add at least one item.")
        names = {name for name, _ in self.fields}
        seen: set[str] = set()
        cleaned = []
        for index, item in enumerate(value):
            at = f"{path}[{index}]"
            if not isinstance(item, dict):
                errors.add(at, "This item is not valid.")
                continue
            item_id = item.get("id")
            if not isinstance(item_id, str) or not ITEM_ID.match(item_id):
                errors.add(
                    f"{at}.id", "Each item needs a short id (lowercase letters, numbers, -)."
                )
            elif item_id in seen:
                errors.add(f"{at}.id", "Each item id must be unique in its list.")
            else:
                seen.add(item_id)
            visible = item.get("visible", True)
            if not isinstance(visible, bool):
                errors.add(f"{at}.visible", "Choose shown or hidden.")
                visible = True
            for unknown in sorted(set(item) - names - {"id", "visible"}):
                errors.add(f"{at}.{unknown}", "This field is not part of the item.")
            cleaned.append(
                {
                    "id": item_id if isinstance(item_id, str) else "",
                    "visible": visible,
                    **{
                        name: spec.clean(item.get(name), f"{at}.{name}", errors, refs)
                        for name, spec in self.fields
                    },
                }
            )
        return cleaned


@dataclass(frozen=True)
class RichText(Field):
    max_length: int = 5000
    max_blocks: int = 50

    kind = "richtext"

    def describe(self):
        return {
            **super().describe(),
            "maxLength": self.max_length,
            "formats": ["bold", "italic", "link", "bulletList", "numberedList"],
        }

    def default(self):
        return []

    def clean(self, value, path, errors, refs):
        if value is None:
            value = []
        if not isinstance(value, list):
            errors.add(path, "This formatted text is not valid.")
            return []
        if len(value) > self.max_blocks:
            errors.add(path, f"Use {self.max_blocks} paragraphs or lists or fewer.")
            return []
        total = [0]
        cleaned = []
        for index, block in enumerate(value):
            at = f"{path}[{index}]"
            if not isinstance(block, dict) or block.get("type") not in ("paragraph", "list"):
                errors.add(at, "Only paragraphs and lists are allowed.")
                continue
            if block["type"] == "paragraph":
                if set(block) - {"type", "children"}:
                    errors.add(at, "This paragraph is not valid.")
                cleaned.append(
                    {
                        "type": "paragraph",
                        "children": self._inline(
                            block.get("children"), f"{at}.children", errors, total
                        ),
                    }
                )
            else:
                if set(block) - {"type", "ordered", "items"}:
                    errors.add(at, "This list is not valid.")
                ordered = block.get("ordered", False)
                items = block.get("items")
                if not isinstance(ordered, bool) or not isinstance(items, list) or not items:
                    errors.add(at, "This list is not valid.")
                    continue
                if len(items) > 30:
                    errors.add(at, "Use 30 list items or fewer.")
                    continue
                cleaned.append(
                    {
                        "type": "list",
                        "ordered": ordered,
                        "items": [
                            self._inline(item, f"{at}.items[{n}]", errors, total)
                            for n, item in enumerate(items)
                        ],
                    }
                )
        if total[0] > self.max_length:
            errors.add(path, f"Use {self.max_length} characters or fewer in total.")
        if self.required and total[0] == 0:
            errors.add(path, "This is required.")
        return cleaned

    def _inline(self, runs, path, errors, total) -> list:
        if not isinstance(runs, list) or len(runs) > 100:
            errors.add(path, "This text is not valid.")
            return []
        cleaned = []
        for index, run in enumerate(runs):
            at = f"{path}[{index}]"
            if not isinstance(run, dict) or set(run) - {"text", "bold", "italic", "href"}:
                errors.add(at, "Only bold, italic and links are allowed.")
                continue
            # Spaces at the edges of a run are kept (they separate formatted pieces).
            text = run.get("text")
            if not isinstance(text, str):
                errors.add(at, "Enter text.")
                text = ""
            elif CONTROL.search(text) or "\n" in text:
                errors.add(at, "Remove line breaks or hidden characters.")
            elif TAG_LIKE.search(text):
                errors.add(at, "HTML is not allowed. Use plain text.")
            total[0] += len(text)
            item: dict[str, Any] = {"text": text}
            for mark in ("bold", "italic"):
                if mark in run:
                    if not isinstance(run[mark], bool):
                        errors.add(f"{at}.{mark}", "Formatting must be on or off.")
                    elif run[mark]:
                        item[mark] = True
            if "href" in run:
                problem = check_href(run["href"])
                if problem:
                    errors.add(f"{at}.href", problem)
                else:
                    item["href"] = run["href"]
            cleaned.append(item)
        return cleaned


def plain(text_runs: list) -> str:
    return "".join(run.get("text", "") for run in text_runs)
