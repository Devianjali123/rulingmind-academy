"""The dry-run report of the website import, as a Markdown document."""

from __future__ import annotations

from collections import Counter

from .importer import Analysis, PageReport, item_name, items

#: Parts of a form section that are listed separately in the report.
FORM_PARTS = ("groups", "fieldText", "options")


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headings, rows) -> list[str]:
    lines = [f"| {' | '.join(headings)} |", f"|{'---|' * len(headings)}"]
    return [*lines, *(f"| {' | '.join(_cell(c) for c in row)} |" for row in rows), ""]


def _counted(counter: Counter) -> str:
    return ", ".join(f"{name} ×{n}" for name, n in sorted(counter.items())) or "none"


def card_count(report: PageReport) -> int:
    return sum(
        len(entries)
        for section in report.sections
        for name, entries in items(section["content"])
        if not (section["type"] == "form_section" and name in FORM_PARTS)
        and section["type"] not in ("hero", "cta_band")
        and name not in ("icons", "programmes")
    )


def form_parts(report: PageReport) -> dict | None:
    for section in report.sections:
        if section["type"] == "form_section":
            content = section["content"]
            return {
                "form": content["form"],
                "fields": [f["field"] for f in content["fieldText"]],
                "options": Counter(o["field"] for o in content["options"]),
                "groups": [g["legend"] for g in content["groups"]],
                "messages": sum(1 for text in content["messages"].values() if text),
            }
    return None


def render(analysis: Analysis, *, changed: list[str], before: dict, after: dict, busy: list) -> str:
    pages, records = analysis.pages, analysis.data["records"]
    issues = analysis.all_issues
    sections = [s for p in pages for s in p.sections]
    out = [
        "# Website import: dry-run report",
        "",
        "Nothing was imported. This report was produced by a read-only dry run.",
        "",
        f"Content fingerprint: `{analysis.fingerprint}`",
        "",
        "## Summary",
        "",
        *table(
            ("Check", "Result"),
            [
                ("Pages detected", len(pages)),
                ("Pages that can be represented accurately", sum(not p.issues for p in pages)),
                ("Sections", len(sections)),
                ("Hidden sections (hidden today as well)", sum(not s["visible"] for s in sections)),
                (
                    "Sections with approved wording",
                    sum(s["wording"] == "approved" for s in sections),
                ),
                ("Cards and list items", sum(card_count(p) for p in pages)),
                ("Buttons", sum(len(p.buttons) for p in pages)),
                ("Other links", sum(len(p.links) for p in pages)),
                ("Content icons", sum(sum(p.icons.values()) for p in pages)),
                ("Illustrations", sum(len(p.images) for p in pages)),
                ("Programmes", len(records["programmes"])),
                ("Classes", len(records["classes"])),
                ("Boards", len(records["boards"])),
                ("Subjects", len(records["subjects"])),
                ("Problems found", len(issues)),
                ("Website files changed since the export", len(changed)),
                ("Database tables that changed", sum(before[t] != after.get(t) for t in before)),
            ],
        ),
        "## Problems",
        "",
        *([f"- {issue}" for issue in issues] or ["None."]),
        *[f"- Changed since the export: {name}" for name in changed],
        *[f"- Not empty, so a real import would be refused: {name}" for name in busy],
        "",
        "## Shared records detected",
        "",
        *table(("Programme", "Key"), [(r["name"], r["key"]) for r in records["programmes"]]),
        *table(("Class", "Programme"), [(r["name"], r["programme"]) for r in records["classes"]]),
        *table(
            ("Board", "Short name", "Key"),
            [(r["name"], r["shortName"], r["key"]) for r in records["boards"]],
        ),
        *table(("Subject", "Key"), [(r["name"], r["key"]) for r in records["subjects"]]),
        "## Pages",
        "",
        *table(
            ("Route", "Title", "Type", "Sections", "Cards", "Buttons", "Links", "Accurate"),
            [
                (
                    p.path,
                    p.document["seo"]["title"],
                    p.kind,
                    len(p.sections),
                    card_count(p),
                    len(p.buttons),
                    len(p.links),
                    "no" if p.issues else "yes",
                )
                for p in pages
            ],
        ),
    ]
    for report in pages:
        out += _page(report)
    out += _not_carried(analysis)
    out += ["## Database row counts (before and after)", ""]
    out += table(("Table", "Before", "After"), [(t, n, after.get(t)) for t, n in before.items()])
    return "\n".join(out).rstrip() + "\n"


def _page(report: PageReport) -> list[str]:
    out = [f"### {report.path}: {report.document['seo']['title']}", ""]
    rows = []
    for number, section in enumerate(report.sections, 1):
        content = section["content"]
        listed = []
        for name, entries in items(content):
            if section["type"] == "form_section" and name in FORM_PARTS:
                continue
            if name in ("classes", "programmes", "boards", "subjects"):
                names = [str(e["id"]) for e in entries]
            else:
                names = [item_name(e) for e in entries]
            listed.append(f"{name} ({len(entries)}): {'; '.join(names)}")
        rows.append(
            (
                number,
                content.get("heading") or content.get("title") or section["id"],
                f"{section['type']} / {section['settings']['layout']}",
                "shown" if section["visible"] else "hidden",
                section["wording"],
                " — ".join(listed) or "none",
            )
        )
    out += table(("#", "Section", "Type / layout", "Visible", "Wording", "Cards and items"), rows)
    buttons = [f"{text} → {href}" for _, text, href in report.buttons]
    links = [f"{text} → {href}" for _, text, href in report.links]
    out += [
        f"- **Buttons ({len(buttons)}):** {'; '.join(buttons) or 'none'}",
        f"- **Links ({len(links)}):** {'; '.join(links) or 'none'}",
        f"- **Icons:** {_counted(report.icons)}",
        f"- **Illustrations:** {', '.join(report.images) or 'none (artwork drawn by the layout)'}",
    ]
    form = form_parts(report)
    if form:
        out += [
            f"- **Form:** {form['form']}; groups: {', '.join(form['groups'])}; "
            f"fields: {', '.join(form['fields'])}; options: {_counted(form['options'])}; "
            f"{form['messages']} messages",
        ]
    if report.composed:
        out.append(f"- **Built from stored parts:** {'; '.join(report.composed)}")
    if report.artwork:
        out.append(f"- **Decoration in the artwork (stays in code):** {'; '.join(report.artwork)}")
    if report.other_state:
        out.append(
            f"- **Stored, shown only in another state:** {len(set(report.other_state))} texts"
        )
    out.append(f"- **Problems:** {'; '.join(report.issues) or 'none'}")
    return [*out, ""]


def _not_carried(analysis: Analysis) -> list[str]:
    unused = [x for x in analysis.data["leftover"] if x["why"] == "not-shown-today"]
    out = ["## Not imported", ""]
    out += [f'- "{x["text"]}" ({x["at"]}): in the code, shown on no page today' for x in unused]
    out += [
        "- Header menu, footer and site settings: entered on their own screens in a later stage.",
        "- Fees, batches, academic years, courses, offerings and delivery modes: left empty.",
        *[f"- Note: {note}" for note in analysis.notes],
        "",
    ]
    return out
