"""Copy of the present header, footer and site-wide values into the CMS
(Phase 2B Stage 9, Part B).

``tools/content-export/site-areas.mjs`` describes them in one JSON file, with
what the real header and footer show when rendered. This module checks that
file, reports every value (``render``), and can create unpublished drafts
(``run_import``) for exactly the content that was reviewed.

Contact details are never part of it. The command ``import_site_areas`` is a
trial that only reads, unless told otherwise.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction

from apps.audit import actions
from apps.audit.service import record

from .import_report import table
from .importer import PROJECT_ROOT, ImportRefused
from .links import page_path, unpublished_from_area
from .models import Page, SiteArea, SiteAreaRevision, checksum
from .sections import canonical_json
from .site_areas import BY_KEY, clean, links_in, notices, publish_problems
from .site_store import Kind, ready

DATA_FILE = Path(__file__).resolve().parent / "import_data" / "site-areas.json"
#: "contact" is missing on purpose: official details are entered by a person.
TARGETS = ("header", "footer", "details", "search", "legal")
LEFT_EMPTY = {
    "footer.about.description": "The sentence belongs to Legal and waits there for approval.",
    "details.logos.onDark": "No official logo yet. The text logo stays.",
    "details.logos.onLight": "No official logo yet.",
    "details.logos.icon": "No official logo yet.",
    "search.defaults.shareImage": "The website has no sharing image.",
    "search.exceptions.pages": "No page has its own settings today.",
    "legal.statements.position": "Waits until the owner confirms the wording. "
    "The area cannot be published without it.",
    "legal.statements.boardNote": "The present footer does not show it.",
    "legal.privacyContact.name": "Waits for the approved contact.",
    "legal.privacyContact.email": "Waits for the approved contact.",
    "legal.privacyContact.address": "Waits for the approved contact.",
}
#: Required, but left empty until the owner confirms the wording.
WITHHELD = "legal.statements.position"


@dataclass
class Trial:
    areas: dict[str, dict]
    issues: list[str]
    fingerprint: str
    missing_pages: list[str] = field(default_factory=list)
    unpublished: dict[str, list[dict]] = field(default_factory=dict)
    occupied: list[str] = field(default_factory=list)


def load(path: Path = DATA_FILE) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ImportRefused(
            "The export file is missing. Run: node tools/content-export/site-areas.mjs"
        ) from None
    except ValueError:
        raise ImportRefused("The export file is not valid JSON.") from None
    if (
        not isinstance(data, dict)
        or data.get("format") != 1
        or not {"areas", "withheld", "rendered", "sources"} <= set(data)
        or set(data["areas"]) != set(TARGETS)
        or set(data["withheld"]) != {WITHHELD}
    ):
        raise ImportRefused("The export file does not have the expected format.")
    return data


def changed_sources(data: dict, root: Path = PROJECT_ROOT) -> list[str]:
    """Website files that differ from the ones the export was made from."""
    return [
        name
        for name, expected in data["sources"].items()
        if not (root / name).is_file()
        or hashlib.sha256((root / name).read_bytes()).hexdigest() != expected
    ]


# --- checks without the database --------------------------------------------------


def _shown(items: list[dict]) -> list[dict]:
    return [item for item in items if item["visible"]]


def _pairs(items: list[dict]) -> list[tuple]:
    return [(item["href"], item["label"]) for item in _shown(items)]


def _menu(items: list[dict]) -> list[tuple]:
    pairs = []
    for item in _shown(items):
        pairs += _pairs(item["links"]) if item["links"] else [(item["href"], item["label"])]
    return pairs


def _compare(areas: dict, rendered: dict, withheld: str) -> list[str]:
    """The drafts, with the withheld sentence, must say what the real header and
    footer show, in the same order."""
    header, footer, details, legal = (
        areas[key] for key in ("header", "footer", "details", "legal")
    )
    portal = (details["portal"]["address"], details["portal"]["label"])
    issues = []

    live = [(link["href"], link["texts"][0]) for link in rendered["header"]["links"]]
    # The logo comes first, then the computer menu, then the phone menu.
    if live[1:] != [*_menu(header["menu"]["items"]), portal] * 2:
        issues.append("Header: the links differ from the website.")
    texts = set(rendered["header"]["texts"])
    for item in _shown(header["menu"]["items"]):
        for text in (item["label"], *(link["description"] for link in _shown(item["links"]))):
            if text and text not in texts:
                issues.append(f"Header: “{text}” is not shown on the website.")

    columns = _shown(footer["columns"]["columns"])
    wanted = [pair for column in columns for pair in _pairs(column["links"])]
    wanted.append((portal[0], footer["portal"]["linkText"]))
    wanted += _pairs(footer["bottom"]["legalLinks"])
    if [(link["href"], link["texts"][0]) for link in rendered["footer"]["links"]] != wanted:
        issues.append("Footer: the links differ from the website.")
    said = [details["names"]["tagline"], footer["about"]["description"]]
    said += [withheld, legal["statements"]["boardNote"]]
    for column in columns:
        said += [column["heading"], *(label for _, label in _pairs(column["links"]))]
    said += [portal[1], footer["portal"]["linkText"], footer["bottom"]["copyright"]]
    said += [label for _, label in _pairs(footer["bottom"]["legalLinks"])]
    # Before the tagline stand only the words of the text logo.
    live = rendered["footer"]["texts"]
    start = live.index(said[0]) if said[0] in live else 0
    if live[start:] != [text for text in said if text]:
        issues.append("Footer: the texts differ from the website.")
    return issues


def _fields(value, at: str):
    if isinstance(value, dict) and value:
        for name, item in value.items():
            yield from _fields(item, f"{at}.{name}")
    else:
        yield at, value


def _empty(area: str, content: dict) -> list[str]:
    return [at for at, value in _fields(content, area) if value in ("", {}, [])]


def analyse(data: dict) -> Trial:
    areas, issues = {}, []
    for key in TARGETS:
        spec, content = BY_KEY[key], data["areas"][key]
        cleaned, errors, refs = clean(spec, content)
        waiting = key == "legal" and content["statements"]["position"] == ""
        issues += [
            f"{spec.label}: {e['path']}: {e['message']}"
            for e in errors
            if not (waiting and e["path"] == "statements.position")
        ]
        if cleaned != content:
            issues.append(f"{spec.label}: the content changes when it is saved.")
        if refs:
            issues.append(f"{spec.label}: images cannot be copied.")
        issues += [f"{spec.label}: {e['message']}" for e in publish_problems(spec, cleaned)]
        if key == "legal" and not waiting:
            issues.append(f"{spec.label}: the statement is not approved and must stay empty.")
        if key == "legal" and any(content["privacyContact"].values()):
            issues.append(f"{spec.label}: the privacy contact is not approved, leave it empty.")
        if not waiting:
            issues += [f"{spec.label}: {text}" for text in notices(spec, cleaned)]
        issues += [
            f"{spec.label}: {at} is empty without a reason."
            for at in _empty(key, cleaned)
            if at not in LEFT_EMPTY
        ]
        areas[key] = cleaned
    if not issues:
        issues = _compare(areas, data["rendered"], data["withheld"][WITHHELD])
    digest = hashlib.sha256(canonical_json(data["areas"]).encode()).hexdigest()
    return Trial(areas, issues, digest)


# --- database -------------------------------------------------------------------------


def look(trial: Trial) -> Trial:
    """Compare with the database. Reads only."""
    if not ready():
        raise ImportRefused("The tables of the site-wide areas do not exist yet.")
    paths = set(Page.objects.values_list("path", flat=True))
    wanted = {page_path(href) for key in TARGETS for href, _ in links_in(key, trial.areas[key])} - {
        None
    }
    trial.missing_pages = sorted(wanted - paths)
    trial.issues += [f"There is no page at {path}." for path in trial.missing_pages]
    trial.unpublished = {key: unpublished_from_area(key, trial.areas[key]) for key in TARGETS}
    trial.occupied = list(
        SiteArea.objects.filter(key__in=TARGETS).order_by("pk").values_list("key", flat=True)
    )
    return trial


def run_import(data: dict, *, fingerprint: str) -> list[str]:
    """Create one unpublished draft per area. All or nothing."""
    trial = analyse(data)
    if fingerprint != trial.fingerprint:
        raise ImportRefused("This is not the content that was reviewed (fingerprint differs).")
    with transaction.atomic():
        look(trial)
        if trial.issues:
            raise ImportRefused("The trial reports problems. Fix them first.")
        if trial.occupied:
            raise ImportRefused(
                f"Already holds content: {', '.join(trial.occupied)}. Nothing was changed."
            )
        for key, content in trial.areas.items():
            area = SiteArea.objects.create(
                key=key, draft_content=content, draft_checksum=checksum(content), lock_version=1
            )
            SiteAreaRevision.objects.create(
                area=area,
                number=1,
                kind=Kind.IMPORT,
                content=content,
                checksum=checksum(content),
                note="Copied from the current website",
            )
            record(actions.SITE_SAVED, target=area, reason="website_import")
        for area in SiteArea.objects.filter(key__in=TARGETS):
            if checksum(area.draft_content) != checksum(trial.areas[area.key]):
                raise ImportRefused(f"{area.key} was not stored exactly. Nothing was changed.")
    return list(trial.areas)


# --- the report -------------------------------------------------------------------------


def _value(value) -> str:
    if value is True or value is False:
        return "Yes" if value else "No"
    return str(value) if value not in ("", {}, []) else "(empty)"


def _link_rows(items: list[dict], description: bool) -> list[tuple]:
    return [
        (
            n,
            item["label"],
            item["href"],
            *([item["description"] or "(empty)"] if description else []),
            _value(item["newTab"]),
            _value(item["visible"]),
        )
        for n, item in enumerate(items, 1)
    ]


def _area_lines(key: str, content: dict) -> list[str]:
    """Every value of one area."""
    lines = []
    for part, label, _, fields in BY_KEY[key].parts:
        lines += [f"### {label}", ""]
        simple = []
        for name, spec in fields:
            value, at = content[part][name], f"{key}.{part}.{name}"
            if not (isinstance(value, list) and value):
                simple.append((spec.label, _value(value), LEFT_EMPTY.get(at, "")))
                continue
            heads = ("No.", "Text", "Address")
            if key == "header":
                rows = [
                    (
                        n,
                        item["label"],
                        item["href"] or f"(group of {len(item['links'])} links)",
                        _value(item["newTab"]),
                        _value(item["visible"]),
                    )
                    for n, item in enumerate(value, 1)
                ]
                lines += table((*heads, "New tab", "Shown"), rows)
            elif part == "bottom":
                lines += table((*heads, "New tab", "Shown"), _link_rows(value, False))
            for item in value:
                if item.get("links"):
                    title = item.get("label") or item["heading"]
                    lines += [f"**{title}** (shown: {_value(item['visible']).lower()})", ""]
                    more = ("Short line",) if key == "header" else ()
                    rows = _link_rows(item["links"], key == "header")
                    lines += table((*heads, *more, "New tab", "Shown"), rows)
        if simple:
            lines += table(("Field", "Proposed value", "Why empty"), simple)
    return lines


def render(trial: Trial, *, changed: list[str], before: dict, after: dict) -> str:
    """The complete trial report as a Markdown document."""
    differences = [t for t in sorted(set(before) | set(after)) if before.get(t) != after.get(t)]
    issues = [*trial.issues, *(f"Already holds content: {key}" for key in trial.occupied)]
    lines = [
        "# Site-wide areas: trial report",
        "",
        "Nothing was copied. This report was produced by a read-only trial.",
        "",
        f"Content fingerprint: `{trial.fingerprint}`",
        "",
        "## Summary",
        "",
        *table(
            ("Check", "Result"),
            (
                ("Drafts that a real copy would create", len(trial.areas)),
                ("History entries that it would create", len(trial.areas)),
                ("Published by the copy", 0),
                ("Links and texts equal to the real header and footer", "No" if issues else "Yes"),
                ("Shown today, but left empty until the wording is confirmed", 1),
                ("Links to a page that does not exist", len(trial.missing_pages)),
                ("Areas that already hold content", len(trial.occupied)),
                ("Website files changed since the export", len(changed)),
                ("Database tables that changed", len(differences)),
                ("Problems found", len(issues)),
            ),
        ),
        "## Problems",
        "",
        *([f"- {issue}" for issue in issues] or ["None."]),
        "",
    ]
    for key in TARGETS:
        lines += [f"## {BY_KEY[key].label}", "", *_area_lines(key, trial.areas[key])]
        waiting = trial.unpublished.get(key)
        if waiting:
            names = ", ".join(f"{row['title']} ({row['path']})" for row in waiting)
            lines += [f"Linked pages that are not published yet ({len(waiting)}): {names}", ""]
    lines += [
        f"## {BY_KEY['contact'].label}",
        "",
        "Not copied. No draft is created. It stays empty until approved details are entered.",
    ]
    return "\n".join(lines).rstrip() + "\n"
