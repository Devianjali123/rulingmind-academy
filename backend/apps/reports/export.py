"""Exports of reports R1–R7 (Stage R-5) and R9 (Stage 5-6): CSV, and the table of the print view.

Nothing is calculated here: each report's own answer (the same one the screen
shows) is laid out as one table, a header row and data rows. The same table is
the CSV file and the printable page.

* At most ``MAX_ROWS`` data rows: a larger export is refused, never cut short,
  and the person is asked to narrow the filters.
* CSV formula injection: a text cell that a spreadsheet could run as a formula
  (it starts with = + - @, a tab or a line break, even after spaces) is
  written with a leading apostrophe, so it is shown as text.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from collections.abc import Callable, Iterable
from zoneinfo import ZoneInfo

from apps.academics import models as m
from apps.cms.models import Page

from . import academic

MAX_ROWS = 5000
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r", "\n")
INDIA = ZoneInfo("Asia/Kolkata")

STATE_WORDS = {
    # R1
    academic.ENTERED: "Entered",
    academic.PARTLY: "Partly entered",
    academic.NOT_ENTERED: "Not entered yet",
    academic.NO_PLACE: "No place to record this yet",
    # R2 (a decision, or nothing entered)
    **dict(m.Availability.choices),
    # R4
    **dict(m.Batch.Status.choices),
    # R5
    "published": "Published",
    "draft": "Not published yet",
    "unpublished_changes": "Unpublished changes",
    "in_review": "Waiting for review",
    "changes_requested": "Changes requested",
    # R6
    "used": "Used",
    "unused": "Not used anywhere",
    "binned": "In the recycle bin",
    "missing_alt": "Missing a description",
    "shows_people": "Shows people",
}
KIND_WORDS = dict(Page.Kind.choices)
PERIOD_WORDS = dict(m.FeeItem.Period.choices)


class TooManyRows(Exception):
    def __init__(self, rows: int):
        super().__init__(rows)
        self.rows = rows


# --- cells -----------------------------------------------------------------------


def safe(value) -> str | int:
    """One cell: numbers stay numbers; text that could start a formula is made inert."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, int):
        return value
    text = str(value)
    if text.lstrip(" ").startswith(FORMULA_STARTS):
        return "'" + text
    return text


def when(value: str | None) -> str:
    """An ISO moment as India time, "2026-12-21 15:26"."""
    if not value:
        return ""
    moment = dt.datetime.fromisoformat(value)
    if moment.tzinfo is None:
        return moment.isoformat(sep=" ", timespec="minutes")
    return moment.astimezone(INDIA).strftime("%Y-%m-%d %H:%M")


def states(values: Iterable[str]) -> str:
    return "; ".join(STATE_WORDS.get(v, v) for v in values)


def word(value) -> str:
    return STATE_WORDS.get(value, value) if isinstance(value, str) else value


def _detail(detail: dict) -> str:
    """R1 item details, as "name value" pairs (the server's figures, unchanged)."""
    parts = []
    for name, value in detail.items():
        if isinstance(value, dict):
            inner = ", ".join(f"{word(k)} {v}" for k, v in value.items())
            parts.append(f"{name}: {inner or 'none'}")
        elif isinstance(value, bool):
            parts.append(f"{name}: {'yes' if value else 'no'}")
        elif value is not None:
            parts.append(f"{name}: {value}")
    return "; ".join(parts)


def _joined(values: Iterable) -> str:
    return ", ".join(str(v) for v in values)


# --- one table per report -------------------------------------------------------------


def _completeness(a: dict):
    head = ["Class", "Item", "State", "Details"]
    rows = [
        [c["name"], item["label"], word(item["state"]), _detail(item["detail"])]
        for c in a["classes"]
        for item in c["items"]
    ]
    return head, rows


def _class_offer(a: dict):
    head = ["Class", "Type", "Board", "Subject", "Status", "Still in use"]
    rows = []
    for c in a["classes"]:
        rows += [
            [c["name"], "Board", b["name"], "", word(b["status"]), b["isActive"]]
            for b in c["boards"]
        ]
        rows += [
            [c["name"], "Subject", "", s["name"], word(s["status"]), s["isActive"]]
            for s in c["subjects"]
        ]
        rows += [
            [c["name"], "Combination", x["board"], x["subject"], word(x["status"]), ""]
            for x in c["combinations"]
        ]
    return head, rows


def _programmes(a: dict):
    head = [
        "Type", "Name", "Key", "Shown", "Classes", "Boards", "Subjects",
        "Combinations", "Courses", "Batches", "Published batches", "Fees", "Approved fees",
    ]  # fmt: skip
    rows = [
        ["Programme", p["name"], p["key"], p["isActive"], _joined(p["classes"]),
         "", "", "", p["courses"], "", "", "", ""]
        for p in a["programmes"]
    ]  # fmt: skip
    rows += [
        ["Course", c["name"], c["key"], c["isActive"], _joined(c["classes"]),
         _joined(c["boards"]), _joined(c["subjects"]), c["combinations"], "",
         c["batches"], c["publishedBatches"], c["fees"], c["approvedFees"]]
        for c in a["courses"]
    ]  # fmt: skip
    return head, rows


def _batches_fees(a: dict):
    head = [
        "Type", "Name", "Course or batch", "Academic year", "Delivery mode", "Status",
        "Published or approved", "Active", "Starts on", "Ends on", "Capacity",
        "Amount", "Currency", "Fee period", "Fees",
    ]  # fmt: skip
    rows = [
        ["Batch", b["name"], b["course"], b["academicYear"], b["deliveryMode"],
         word(b["status"]), b["isPublished"], b["isActive"], b["startsOn"], b["endsOn"],
         b["capacity"], "", "", "", b["fees"]]
        for b in a["batches"]
    ]  # fmt: skip
    rows += [
        ["Fee", f["label"], f"{f['linkedTo']['type'].title()}: {f['linkedTo']['name']}", "", "",
         "", f["isApproved"], f["isActive"], "", "", "",
         f["amount"], f["currency"], PERIOD_WORDS.get(f["period"], f["period"]), ""]
        for f in a["fees"]
    ]  # fmt: skip
    return head, rows


def _publishing(a: dict):
    head = [
        "Type", "Title", "Address", "Page type", "Class", "States", "Published at (IST)",
        "Sent for review by", "Sent at (IST)", "Days waiting", "Times", "Refused",
    ]  # fmt: skip
    rows = [
        ["Page", p["title"], p["path"], KIND_WORDS.get(p["kind"], p["kind"]), p["classNumber"],
         states(p["states"]), when(p["publishedAt"]), p["submittedBy"], when(p["submittedAt"]),
         p["waitingDays"], "", ""]
        for p in a["pages"]
    ]  # fmt: skip
    rows += [
        ["Site setting", s["title"], "", "", "",
         states(s["states"]) if s["isSaved"] else "Not entered yet",
         "", s["submittedBy"], when(s["submittedAt"]), s["waitingDays"], "", ""]
        for s in a["areas"]
    ]  # fmt: skip
    rows += [
        ["Review step", x["label"], "", "", "", "", "", "", "", "", x["count"], x["denied"]]
        for x in a["activity"]
    ]
    return head, rows


def _media(a: dict):
    head = [
        "Name", "Kind", "Folder", "States", "Used in (places)", "Size (bytes)",
        "Width", "Height", "Uploaded (IST)", "Moved to the bin (IST)",
    ]  # fmt: skip
    rows = [
        [i["name"], "Logo" if i["kind"] == "logo" else "Image", i["folder"], states(i["states"]),
         i["uses"], i["bytes"], i["width"], i["height"], when(i["uploadedAt"]), when(i["binnedAt"])]
        for i in a["images"]
    ]  # fmt: skip
    return head, rows


TESTIMONIAL_WORDS = {
    "draft": "Draft",
    "in_review": "In review",
    "published": "Published",
    "unpublished": "Unpublished",
    "archived": "Archived",
    "consent_complete": "Consent complete",
    "consent_incomplete": "Consent incomplete",
    "consent_withdrawn": "Consent withdrawn",
    "review_due": "Consent review due",
    "possible_claim": "Possible claim (check)",
    "has_photo": "Has a photo",
    "on_pages": "On website pages",
}
PHOTO_WORDS = {
    "shown": "Shown",
    "not_shown": "Not shown (testimonial not published)",
    "protected": "Protected (never shown again)",
    "problem": "Left out (no longer an acceptable photo)",
}
REQUIREMENT_WORDS = {
    "consentGivenBy": "Who gave consent",
    "consentGiverName": "Name of the person who gave consent",
    "consentDate": "Consent date",
    "consentMethod": "Consent method",
    "consentProofReference": "Where the proof is kept",
    "consentScope": "Consent scope",
    "guardianConsent": "Parent or guardian consent (under 18)",
    "claimExplanation": "Explanation of possible claim, when publishing",
}


def _testimonials(a: dict):
    """R9: references and flags only; never names, wording or consent details."""
    head = [
        "Reference", "Status", "States", "Photo", "Missing for publication",
        "Pages", "Live pages", "Shown now", "Last changed (IST)",
    ]  # fmt: skip
    rows = [
        [t["reference"], TESTIMONIAL_WORDS.get(t["status"], t["status"]),
         "; ".join(TESTIMONIAL_WORDS.get(s, s) for s in t["states"][1:]),
         PHOTO_WORDS.get(t["photo"], "") if t["photo"] else "No photo",
         "; ".join(REQUIREMENT_WORDS.get(m, m) for m in t["missing"]),
         t["pages"], t["livePages"], t["shownNow"], when(t["updatedAt"])]
        for t in a["testimonials"]
    ]  # fmt: skip
    return head, rows


def _activity(a: dict):
    head = ["Type", "Name", "Role", "Events", "Denied", "Failed", "Last activity (IST)"]
    rows = [
        ["Action", x["label"], "", x["count"], x["denied"], x["failed"], ""] for x in a["byAction"]
    ]
    for p in a.get("byPerson", []):  # only in a Super Admin's report
        rows.append(
            ["Person", p["email"] or "No account (system or set-up)", p["role"] or "",
             p["count"], p["denied"], "", when(p["lastAt"])]
        )  # fmt: skip
    return head, rows


TABLES: dict[str, Callable[[dict], tuple[list[str], list[list]]]] = {
    "academic-completeness": _completeness,
    "class-offer": _class_offer,
    "programmes-courses": _programmes,
    "batches-fees": _batches_fees,
    "publishing": _publishing,
    "media": _media,
    "testimonials-consent": _testimonials,
    "admin-activity": _activity,
}


def table(key: str, answer: dict, *, limit: int | None = None) -> tuple[list[str], list[list]]:
    """The report as a header and safe rows; refused if longer than the limit."""
    head, rows = TABLES[key](answer)
    most = MAX_ROWS if limit is None else limit
    if len(rows) > most:
        raise TooManyRows(len(rows))
    return [safe(h) for h in head], [[safe(cell) for cell in row] for row in rows]


FILTER_NAMES = {
    "period": "Period",
    "from": "From",
    "to": "To",
    "class": "Class",
    "programme": "Programme",
    "board": "Board",
    "subject": "Subject",
    "kind": "Page type",
    "status": "Status",
    "actor": "Person",
    "role": "Role",
}
PERIOD_NAMES = {
    "7d": "Last 7 days",
    "30d": "Last 30 days",
    "90d": "Last 90 days",
    "1y": "Last year",
}
STATUS_EXTRA = {
    "active": "Shown",
    "hidden": "Hidden",
    "public": "Published batches and approved fees",
    "private": "Private (not published or not approved)",
    "success": "Success",
    "failure": "Failed",
    "denied": "Denied",
}


def filter_words(applied: dict, key: str = "") -> list[dict]:
    """The filters a report used, in words, for the printed page (not the audit log)."""
    from apps.accounts.models import User
    from apps.accounts.roles import ROLES_BY_KEY

    named = {"programme": m.Programme, "board": m.Board, "subject": m.Subject}
    words = []
    for name, value in applied.items():
        if name in named:
            found = named[name].objects.filter(pk=value).values_list("name", flat=True).first()
            text = found or "Not found"
        elif name == "actor":
            text = User.objects.filter(pk=value).values_list("email", flat=True).first() or "—"
        elif name == "role":
            text = ROLES_BY_KEY[value].name if value in ROLES_BY_KEY else value
        elif name == "class":
            text = f"Class {value}"
        elif name == "period":
            text = PERIOD_NAMES.get(value, value)
        elif name == "kind":
            text = KIND_WORDS.get(value, value)
        elif name == "status" and key == "testimonials-consent":
            text = TESTIMONIAL_WORDS.get(value, value)
        elif name == "status":
            text = STATUS_EXTRA.get(value) or STATE_WORDS.get(value, value)
        else:
            text = str(value)
        words.append({"name": FILTER_NAMES.get(name, name), "value": text})
    return words


def csv_bytes(head: list, rows: list[list]) -> bytes:
    """UTF-8 with a byte-order mark, so spreadsheet programs read ₹ and names correctly."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(head)
    writer.writerows(rows)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")
