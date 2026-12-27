"""Import of the current website into the CMS (Phase 2B Stage 2).

``tools/content-export/export.mjs`` describes the 23 current pages and the
shared academic records in one JSON file. This module

* checks that file (``analyse``): every page must be a valid CMS document and
  must match what the real page shows when rendered;
* compares it with the database without changing anything (``read_only`` makes
  MySQL itself refuse writes, and a second guard refuses any other statement);
* can write it (``run_import``), only into empty tables and only for the exact
  content that was reviewed. Pages are created as unpublished drafts.

The command ``import_site_content`` is a dry run unless told otherwise.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.academics.models import Board, ClassLevel, Programme, Subject
from apps.audit import actions
from apps.audit.service import record

from .form_wording import MANAGED_LISTS
from .models import Page, PageRevision, checksum
from .sections import canonical_json, validate_document
from .services import add_revision

DATA_FILE = Path(__file__).resolve().parent / "import_data" / "website-content.json"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
PORTAL = "https://learn.rulingmind.com"
SITE_NAME = "RULINGMIND Academy"
EXPECTED_PAGES = 23
TARGETS = (Programme, ClassLevel, Board, Subject, Page, PageRevision)

#: Icons that the website layouts draw themselves (arrows, ticks, the document
#: icon beside disclaimers, and the two icons inside the form panel).
LAYOUT_ICONS = {"arrow-right", "external", "check", "chevron-down", "document", "help", "book"}
#: Words that the layouts add around content, for screen readers.
LAYOUT_WORDS = {"programme", "breadcrumb"}
#: Wording that is only shown in another state of the page, so it cannot be
#: compared with the page as first displayed.
OTHER_STATES = re.compile(
    r"\.(messages\.\w+|success\w+|classNotice|submitLabel|awaitingLabel|currentLabel|detailsPending"
    r"|subjectsHeading|boardsHeading|image\.alt)$"
)
NOT_WORDING = {
    "id", "type", "layout", "tone", "spacing", "anchor", "icon", "noteIcon", "pattern", "status",
    "illustration", "programme", "board", "subject", "form", "field", "group", "columns", "href",
    "wording",
}  # fmt: skip


class ImportRefused(Exception):
    """The import cannot run; nothing was written."""


@dataclass
class PageReport:
    path: str
    kind: str
    title: str
    document: dict
    issues: list[str] = field(default_factory=list)
    composed: list[str] = field(default_factory=list)
    artwork: list[str] = field(default_factory=list)
    other_state: list[str] = field(default_factory=list)
    links: list[tuple[str, str, str]] = field(default_factory=list)  # place, text, address
    buttons: list[tuple[str, str, str]] = field(default_factory=list)
    icons: Counter = field(default_factory=Counter)
    layout_icons: Counter = field(default_factory=Counter)
    images: list[str] = field(default_factory=list)
    rendered: dict = field(default_factory=dict)

    @property
    def sections(self) -> list[dict]:
        return self.document["sections"]


@dataclass
class Analysis:
    data: dict
    pages: list[PageReport]
    issues: list[str]
    notes: list[str]
    fingerprint: str

    @property
    def all_issues(self) -> list[str]:
        return self.issues + [f"{p.path}: {issue}" for p in self.pages for issue in p.issues]


# --- reading the export ---------------------------------------------------------


def load_export(path: Path = DATA_FILE) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ImportRefused(
            "The export file is missing. Run: node tools/content-export/export.mjs"
        ) from None
    except ValueError:
        raise ImportRefused("The export file is not valid JSON.") from None
    parts = {"records", "pages", "rendered", "leftover", "sources"}
    if not isinstance(data, dict) or data.get("format") != 1 or not parts <= set(data):
        raise ImportRefused("The export file does not have the expected format.")
    return data


# Files of the Admin Console and its page preview. The public website shows none of
# them, so they are no reason to export again. Keep in step with export.mjs.
NOT_WEBSITE_CONTENT = (
    "/admin/",
    "frontend/src/components/cms/",
    "frontend/src/lib/cms/",
    "frontend/src/proxy.ts",
    # Browser security headers (Stage 10 Item 2): no website text.
    "frontend/src/lib/security-headers.ts",
    # Cache-Control rule (Stage 10 Item 3): no website text.
    "frontend/src/lib/cache-policy.ts",
)


def is_website_source(name: str) -> bool:
    return not any(part in name for part in NOT_WEBSITE_CONTENT)


def changed_sources(data: dict, root: Path = PROJECT_ROOT) -> list[str]:
    """Website files that differ from the ones the export was made from."""
    changed = []
    for name, expected in data["sources"].items():
        if not is_website_source(name):
            continue
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            changed.append(name)
    src = root / "frontend" / "src"
    for path in src.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_file() and is_website_source(name) and name not in data["sources"]:
            changed.append(name)
    return sorted(changed)


# --- checks -----------------------------------------------------------------------


def items(content: dict):
    """Every list of cards/items in a section: (field name, items)."""
    for name, value in content.items():
        if isinstance(value, list) and value and isinstance(value[0], dict) and "id" in value[0]:
            yield name, value


def item_name(item: dict) -> str:
    for key in ("title", "question", "heading", "label", "legend", "text", "icon"):
        if isinstance(item.get(key), str) and item[key]:
            return item[key]
    return str(item["id"])


def visible_only(value):
    """The document without hidden sections and hidden items."""
    if isinstance(value, dict):
        return {key: visible_only(item) for key, item in value.items()}
    if isinstance(value, list):
        return [
            visible_only(item)
            for item in value
            if not (isinstance(item, dict) and item.get("visible") is False)
        ]
    return value


def wording(value, path=""):
    """Every piece of wording in a document, with its location."""
    if isinstance(value, dict):
        for key, item in value.items():
            saved_value = key == "value" and (
                "field" in value or path.rsplit(".", 1)[-1] in MANAGED_LISTS
            )
            if key not in NOT_WORDING and not saved_value:
                yield from wording(item, f"{path}.{key}")
    elif isinstance(value, list):
        for item in value:
            yield from wording(item, path)
    elif isinstance(value, str) and value.strip():
        yield path, " ".join(value.split())


def composed_of(text: str, known: set[str]) -> bool:
    """True when a text is put together from known texts, numbers and signs."""
    rest = text.casefold()
    for part in sorted({k.casefold() for k in known if len(k) > 1}, key=len, reverse=True):
        rest = re.sub(rf"(?<!\w){re.escape(part)}(?!\w)", " ", rest)
    words = set(re.findall(r"[^\W\d_]+", rest))
    return words <= LAYOUT_WORDS


def squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _collect(report: PageReport) -> None:
    """Links, buttons, icons and images of every visible or hidden section."""

    def walk(value, place, button=False):
        if isinstance(value, dict):
            if value.get("href"):
                target = report.buttons if button else report.links
                target.append((place, value.get("label") or value.get("title", ""), value["href"]))
            for key in ("icon", "noteIcon"):
                if value.get(key):
                    report.icons[value[key]] += 1
            if value.get("illustration"):
                report.images.append(value["illustration"])
            for key, item in value.items():
                walk(item, place, button=key == "links" and place_type in ("hero", "cta_band"))
        elif isinstance(value, list):
            for item in value:
                walk(item, place, button)

    for section in report.sections:
        place_type, content = section["type"], section["content"]
        walk(content, section["id"])
        if content.get("showPortalButton") or content.get("showPortal"):
            report.buttons.append((section["id"], "Student Login", PORTAL))
        if place_type == "student_portal":
            report.buttons.append((section["id"], content["buttonLabel"], PORTAL))
        if place_type == "form_section":
            report.buttons.append((section["id"], content["submitLabel"], "(sends the form)"))


def _anchors(document: dict) -> set[str]:
    found = set()
    for section in document["sections"]:
        anchor = section["settings"]["anchor"]
        if anchor:
            found.add(anchor)
        if section["type"] == "legal_document":
            found |= {f"{anchor}-{item['id']}" for item in section["content"]["sections"]}
        if section["settings"]["layout"] == "topics":
            found |= {f"faq-{item['id']}" for item in section["content"]["groups"]}
    return found


def _duplicates(report: PageReport) -> None:
    for section in report.sections:
        for name, entries in items(section["content"]):
            # Cards about different records may share their text (each board card does).
            shared = ("board", "subject", "programme", "classLevel", "field", "group")
            keys = [(item_name(e), *(e.get(key) for key in shared)) for e in entries]
            for key, count in Counter(keys).items():
                if count > 1:
                    report.issues.append(
                        f'{section["id"]}: "{key[0]}" appears {count} times in {name}.'
                    )
    anchors = Counter(s["settings"]["anchor"] for s in report.sections if s["settings"]["anchor"])
    report.issues += [f"The anchor {a} is used twice." for a, n in anchors.items() if n > 1]


def _compare(report: PageReport, names: set[str]) -> None:
    """The document must contain what the real page shows, and nothing else."""
    live, shown = report.rendered, visible_only(report.document)
    seo = report.document["seo"]
    for key in ("title", "description"):
        if seo[key] != live[key]:
            report.issues.append(f"The page {key} differs from the website.")

    texts = [(path, text) for path, text in wording({**shown, "seo": {}})]
    known = {text for _, text in texts} | names
    on_page = {*live["texts"], *live["aria"], *live["placeholders"], *live["artwork"]}
    for text in sorted(on_page - known):
        if not re.search(r"[^\W\d_]", text):
            continue  # numbers and signs drawn by the layout
        if composed_of(text, known):
            report.composed.append(text)
        elif text in live["artwork"]:
            report.artwork.append(text)
        else:
            report.issues.append(f'The website shows "{text}", which the document lacks.')
    everything = " ".join(" ".join([*live["texts"], *live["aria"], *live["artwork"]]).split())
    squeezed = squeeze(everything)
    for path, text in texts:
        if text in on_page or squeeze(text) in squeezed:
            continue
        # A class page shows the board note only once its boards are listed.
        waiting_note = report.kind == "class" and path.endswith(".disclaimer")
        if OTHER_STATES.search(path) or waiting_note:
            report.other_state.append(text)
        else:
            report.issues.append(f'"{text}" ({path.strip(".")}) is not shown on the website.')

    headings = []
    for section in shown["sections"]:
        content = section["content"]
        headings += [content.get("heading") or content.get("title") or ""]
        headings += [content.get("asideHeading", "")]
    live_headings = [squeeze(h.removeprefix(f"{SITE_NAME}:")) for h in live["headings"]]
    if [squeeze(h) for h in headings if h] != live_headings:
        report.issues.append("The section headings are not in the same order as on the website.")
    _compare_order(report, shown)

    hrefs = {link["href"] for link in live["links"]}
    mine = {
        href
        for place, _, href in report.links + report.buttons
        if href.startswith(("/", "#", "https://", "mailto:", "tel:"))
        and any(s["id"] == place for s in shown["sections"])
    } | {c["href"] for c in report.document["breadcrumbs"] if c["href"]}
    own_anchors = {f"#{a}" for a in _anchors(report.document)}
    for href in sorted(hrefs - mine - own_anchors):
        report.issues.append(f"The website links to {href}, which the document lacks.")
    for href in sorted(mine - hrefs):
        report.issues.append(f"The document links to {href}, which the website does not show.")

    visible = PageReport(report.path, report.kind, report.title, shown)
    _collect(visible)
    live_icons = Counter(live["icons"])
    for name in sorted(set(visible.icons) - set(live_icons)):
        report.issues.append(f"The document uses the icon {name}, which the website does not show.")
    for name, count in live_icons.items():
        extra = count - visible.icons[name]
        if extra > 0:
            report.layout_icons[name] = extra
            if name not in LAYOUT_ICONS and not visible.icons[name]:
                report.issues.append(f"The website shows the icon {name}, which is missing.")
    if sorted(visible.images) != sorted(live["illustrations"]):
        report.issues.append("The illustrations differ from the website.")
    if live["images"]:
        report.issues.append("The website shows image files, which this import does not support.")


def _compare_order(report: PageReport, shown: dict) -> None:
    """Cards, steps, facts and questions appear in the same order as today."""
    stream = [squeeze(t) for t in report.rendered["texts"]]
    for section in shown["sections"]:
        for name, entries in items(section["content"]):
            if name in ("fieldText", "options", "icons", "highlights"):
                continue
            titles = [item_name(e) for e in entries]
            titles = [squeeze(t) for t in titles if squeeze(t) in stream]
            starts = [i for i, text in enumerate(stream) if titles and text == titles[0]]
            if titles and not any(_in_order(titles, stream[start:]) for start in starts):
                report.issues.append(f"{section['id']}: {name} are in a different order.")


def _in_order(wanted: list[str], stream: list[str]) -> bool:
    position = iter(stream)
    return all(any(text == item for item in position) for text in wanted)


def _record_issues(records: dict) -> list[str]:
    problems = []
    for name, key in (
        ("programmes", "key"), ("classes", "number"), ("boards", "key"), ("subjects", "key")
    ):  # fmt: skip
        for label in (key, "name"):
            for value, count in Counter(r[label] for r in records[name]).items():
                if count > 1:
                    problems.append(f"Records: {name} has {value} more than once.")
    if sorted(r["number"] for r in records["classes"]) != list(range(6, 13)):
        problems.append("Records: Classes 6 to 12 must each be present once.")
    programme_keys = {r["key"] for r in records["programmes"]}
    for row in records["classes"]:
        if row["programme"] not in programme_keys:
            problems.append(f"Records: {row['name']} has an unknown programme.")
    for instance in _record_models(records):
        try:
            instance.clean_fields(exclude=["programme"])
        except ValidationError as error:
            problems.append(f"Records: {instance} is not valid ({', '.join(error.message_dict)}).")
    return problems


def _record_models(records: dict) -> list:
    """Unsaved model rows, in the order they would be created."""
    programmes = {
        r["key"]: Programme(key=r["key"], name=r["name"], sort_order=r["order"])
        for r in records["programmes"]
    }
    classes = [
        ClassLevel(
            number=r["number"],
            name=r["name"],
            programme=programmes.get(r["programme"]),
            sort_order=r["order"],
        )
        for r in records["classes"]
    ]
    boards = [
        Board(key=r["key"], name=r["name"], short_name=r["shortName"], sort_order=r["order"])
        for r in records["boards"]
    ]
    subjects = [
        Subject(key=r["key"], name=r["name"], sort_order=r["order"]) for r in records["subjects"]
    ]
    return [*programmes.values(), *classes, *boards, *subjects]


def _reference_issues(refs: set, available: dict[str, set]) -> list[str]:
    problems = []
    for kind, value, path in sorted(refs, key=lambda ref: ref[2]):
        if kind == "notice-version":
            if value != settings.ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]:
                problems.append(f"{path}: not the notice version the forms use.")
        elif value not in available[kind]:
            problems.append(f"{path}: {kind} {value} has no shared record.")
    return problems


def analyse(data: dict) -> Analysis:
    """Every check that needs no database."""
    records, exported = data["records"], data["pages"]
    issues, notes = _record_issues(records), []
    available = {
        "programme": {r["key"] for r in records["programmes"]},
        "class": {r["number"] for r in records["classes"]},
        "board": {r["key"] for r in records["boards"]},
        "subject": {r["key"] for r in records["subjects"]},
    }
    names = {"Student Login", SITE_NAME}
    for rows in records.values():
        for row in rows:
            names |= {row["name"], row.get("shortName", row["name"])}

    paths = Counter(p["path"] for p in exported)
    issues += [f"{path} is exported {n} times." for path, n in paths.items() if n > 1]
    for path in sorted(set(data["rendered"]) - set(paths)):
        issues.append(f"The website page {path} is missing from the export.")
    for path in sorted(set(paths) - set(data["rendered"])):
        issues.append(f"{path} is exported but is not a website page.")
    if len(exported) != EXPECTED_PAGES:
        issues.append(f"Expected {EXPECTED_PAGES} pages, found {len(exported)}.")

    pages = []
    for page in exported:
        document, errors, refs = validate_document(page["content"], page["kind"])
        report = PageReport(page["path"], page["kind"], page["title"], document)
        report.issues += [f"{e['path']}: {e['message']}" for e in errors]
        report.issues += _reference_issues(refs, available)
        for key, kind in (("classLevel", "class"), ("board", "board"), ("subject", "subject")):
            if page.get(key) is not None and page[key] not in available[kind]:
                report.issues.append(f"The page belongs to an unknown {kind}.")
        if validate_document(document, page["kind"])[0] != document:
            report.issues.append("The document changes when it is saved again.")
        _collect(report)
        _duplicates(report)
        if page["path"] in data["rendered"]:
            report.rendered = data["rendered"][page["path"]]
            _compare(report, names)
        pages.append(report)

    anchors = {p.path: _anchors(p.document) for p in pages}
    for report in pages:
        for place, text, href in report.links + report.buttons:
            path, _, anchor = href.partition("#")
            target = path or report.path
            if href.startswith(("/", "#")) and target not in anchors:
                report.issues.append(f'{place}: "{text}" links to a missing page ({href}).')
            elif anchor and anchor not in anchors[target]:
                report.issues.append(f'{place}: "{text}" links to a missing section ({href}).')
            elif href.startswith("https://") and not href.startswith(PORTAL):
                notes.append(f"{report.path}: external link {href}")
    for title, count in Counter(p.document["seo"]["title"] for p in pages).items():
        if count > 1:
            notes.append(f'The page title "{title}" is used by {count} pages.')
    for item in data["leftover"]:
        if item["why"] == "missing":
            issues.append(f'"{item["text"]}" ({item["at"]}) is shown but not exported.')
    source = canonical_json({"records": records, "pages": exported})
    return Analysis(data, pages, issues, notes, hashlib.sha256(source.encode()).hexdigest())


# --- database -------------------------------------------------------------------


@contextmanager
def read_only():
    """Make any write impossible: MySQL refuses it, and so does Django."""

    def guard(execute, sql, params, many, context):
        if not str(sql).strip().upper().startswith(("SELECT", "SHOW")):
            raise ImportRefused("A dry run may only read from the database.")
        return execute(sql, params, many, context)

    with connection.cursor() as cursor:
        cursor.execute("SET SESSION TRANSACTION READ ONLY")
    try:
        with transaction.atomic(), connection.execute_wrapper(guard):
            yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ WRITE")


def table_counts() -> dict[str, int]:
    """Row counts of every table (numbers only, never contents)."""
    with connection.cursor() as cursor:
        counts = {}
        for table in sorted(connection.introspection.table_names(cursor)):
            cursor.execute(f"SELECT COUNT(*) FROM {connection.ops.quote_name(table)}")  # noqa: S608
            counts[table] = cursor.fetchone()[0]
    return counts


def occupied() -> list[str]:
    """Import targets that already hold rows; the import needs them empty."""
    return [m._meta.db_table for m in TARGETS if m.objects.exists()]


def run_import(data: dict, *, fingerprint: str) -> dict[str, int]:
    """Write the reviewed content. All or nothing."""
    analysis = analyse(data)
    if fingerprint != analysis.fingerprint:
        raise ImportRefused("This is not the content that was reviewed (fingerprint differs).")
    if analysis.all_issues:
        raise ImportRefused("The dry run reports problems. Fix them first.")
    with transaction.atomic():
        if occupied():
            raise ImportRefused("The CMS already holds content. Nothing was changed.")
        for row in _record_models(data["records"]):
            if isinstance(row, ClassLevel):
                row.programme = Programme.objects.get(key=row.programme.key)
            row.full_clean()
            row.save()
            record(actions.ACADEMIC_CREATED, target=row, reason="website_import")
        classes = {c.number: c for c in ClassLevel.objects.all()}
        boards = {b.key: b for b in Board.objects.all()}
        subjects = {s.key: s for s in Subject.objects.all()}
        for exported, report in zip(data["pages"], analysis.pages, strict=True):
            page = Page(
                path=report.path,
                kind=report.kind,
                title=report.title,
                is_system=True,
                class_level=classes.get(exported.get("classLevel")),
                board=boards.get(exported.get("board")),
                subject=subjects.get(exported.get("subject")),
                draft_content=report.document,
                draft_checksum=checksum(report.document),
            )
            page.full_clean()
            page.save()
            add_revision(
                page,
                PageRevision.Kind.IMPORT,
                report.document,
                None,
                note="Imported from the current website",
            )
            record(actions.PAGE_CREATED, target=page, reason="website_import")
        for report in analysis.pages:
            stored = Page.objects.get(path=report.path)
            if checksum(stored.draft_content) != checksum(report.document):
                raise ImportRefused(f"{report.path} was not stored exactly. Nothing was changed.")
        return {m._meta.db_table: m.objects.count() for m in TARGETS}
