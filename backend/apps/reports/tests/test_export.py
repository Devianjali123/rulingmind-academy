"""Stage R-5: CSV export and the print view of reports R1–R7.

Who may export (server-side), the 5,000-row limit, CSV formula injection, and
the audit entry (names and counts only: no contents, no filter values, no IP).
"""

from __future__ import annotations

import csv
import io

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.academics import models as m
from apps.adminconsole.tests.helpers import AdminClient
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.media_library.models import MediaAsset
from apps.reports import export

from .helpers import ALL_REPORTS, ROLES, URL, board, client_for, decide, level, subject
from .test_media import asset

pytestmark = pytest.mark.django_db

EXPORTERS = {"super_admin", "publisher"}
OPENS = {
    "super_admin": set(ALL_REPORTS),
    "publisher": set(ALL_REPORTS),
    "editor": set(ALL_REPORTS),
    "viewer": set(ALL_REPORTS),
    "enquiry_manager": {"admin-activity"},
}


def post(client, key, kind="csv", **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client.send(
        "post", f"{URL}{key}/export/" + (f"?{query}" if query else ""), {"format": kind}
    )


def read_csv(response) -> list[list[str]]:
    text = response.content.decode("utf-8")
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text[1:])))


def last_export() -> AuditEvent:
    return AuditEvent.objects.filter(
        action__in=(actions.REPORT_EXPORTED, actions.REPORT_PRINTED)
    ).latest("id")


# --- who may export ---------------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
def test_only_super_admin_and_publisher_export_and_only_what_they_may_open(role):
    client = client_for(role)
    for key in ALL_REPORTS:
        for kind in ("csv", "print"):
            response = post(client, key, kind)
            if role in EXPORTERS and key in OPENS[role]:
                assert response.status_code == 200, (role, key, kind, response.content[:200])
            else:
                assert response.status_code == 403, (role, key, kind)
                code = response.json()["code"]
                assert code == ("forbidden" if key not in OPENS[role] else "export_not_allowed")


def test_a_refused_export_is_recorded_as_denied():
    client = client_for("editor")
    assert post(client, "media").status_code == 403
    denied = last_export()
    assert (denied.action, denied.outcome, denied.reason) == (
        actions.REPORT_EXPORTED,
        AuditEvent.Outcome.DENIED,
        "export_not_allowed",
    )
    assert (denied.target_id, denied.actor_email) == ("media", "report-editor@example.test")
    assert denied.changed_fields == []
    # a report the role may not open at all: the usual "access denied" entry
    assert post(client_for("enquiry_manager"), "media").status_code == 403
    assert AuditEvent.objects.latest("id").action == actions.ACCESS_DENIED


def test_signed_out_and_without_csrf_nothing_is_exported():
    assert AdminClient().send("post", f"{URL}media/export/", {"format": "csv"}).status_code == 401
    client = client_for("super_admin")
    response = client.send("post", f"{URL}media/export/", {"format": "csv"}, csrf=False)
    assert response.status_code == 403
    assert client.get(f"{URL}media/export/").status_code == 405


def test_an_unknown_format_or_report_is_refused():
    client = client_for("super_admin")
    assert post(client, "media", "xlsx").status_code == 400
    assert post(client, "enquiries").status_code == 404


# --- admin activity: everyone's only for a Super Admin -------------------------------------


def test_super_admin_exports_everyones_activity_with_people():
    client_for("editor").get(URL)  # the Editor does something
    client = client_for("super_admin")
    rows = read_csv(post(client, "admin-activity"))
    people = [r[1] for r in rows[1:] if r[0] == "Person"]
    assert "report-editor@example.test" in people
    assert "report-super_admin@example.test" in people


def test_publisher_exports_only_their_own_activity_even_when_asking_for_others():
    editor = client_for("editor")
    editor.get(URL)
    editor_id = AuditEvent.objects.filter(actor_email="report-editor@example.test").first().actor_id
    publisher = client_for("publisher")
    for params in ({}, {"actor": editor_id}, {"role": "editor"}):
        response = post(publisher, "admin-activity", "print", **params)
        body = response.json()
        assert body["scope"] == "own"
        assert not any(r[0] == "Person" for r in body["rows"])
        assert "report-editor@example.test" not in response.content.decode()
        assert set(body["filters"]) <= {"period", "from", "to", "status"}
    rows = read_csv(post(publisher, "admin-activity", actor=editor_id))
    assert not any(r[0] == "Person" for r in rows[1:])
    assert "report-editor@example.test" not in str(rows)


# --- the CSV file -----------------------------------------------------------------------


@pytest.mark.parametrize("key", ALL_REPORTS)
def test_every_report_exports_a_table_and_the_print_view_has_the_same_rows(key):
    client = client_for("super_admin")
    response = post(client, key)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert response["Content-Disposition"].startswith(f'attachment; filename="rulingmind-{key}-')
    assert "no-store" in response["Cache-Control"]
    rows = read_csv(response)
    printed = post(client, key, "print").json()
    assert rows[0] == printed["head"]
    assert len(rows) - 1 == int(response["X-Report-Rows"])
    if key == "admin-activity":  # the CSV download is itself one more event by then
        assert ["Action", "Report downloaded as CSV"] in [r[:2] for r in printed["rows"]]
        return
    assert printed["rowCount"] == len(rows) - 1
    assert [[str(c) for c in r] for r in printed["rows"]] == rows[1:]


def test_csv_carries_the_report_values_with_filters_applied():
    nine = level(9)
    a, b = board("a"), board("b")
    s = subject("s")
    decide(nine, boards=[(a, "available"), (b, "not_offered")], subjects=[(s, "planned")])
    client = client_for("publisher")
    rows = read_csv(post(client, "class-offer", **{"class": 9}))
    assert rows[0] == ["Class", "Type", "Board", "Subject", "Status", "Still in use"]
    assert ["Class 9", "Board", "Test Board A", "", "Available", "Yes"] in rows
    assert ["Class 9", "Board", "Test Board B", "", "Not offered", "Yes"] in rows
    assert ["Class 9", "Subject", "", "Test Subject S", "Planned", "Yes"] in rows
    assert {r[0] for r in rows[1:]} == {"Class 9"}
    every = read_csv(post(client, "class-offer"))
    assert {r[0] for r in every[1:]} == {f"Class {n}" for n in range(6, 13)}


@pytest.mark.parametrize(
    "dangerous",
    [
        '=HYPERLINK("http://x")',
        "+1+1",
        "-2+3",
        "@SUM(A1)",
        "\t=1",
        "\r=1",
        "  =1+1",
        "=cmd|' /C calc'!A0",
    ],
)
def test_formula_injection_is_made_inert(dangerous):
    asset(dangerous)
    response = post(client_for("super_admin"), "media")
    names = [r[0] for r in read_csv(response)[1:]]
    assert names == ["'" + dangerous]
    assert not any(n[:1] in "=+-@\t\r" for n in names)


def test_safe_cells():
    assert export.safe("Class 9") == "Class 9"
    assert export.safe("=1") == "'=1"
    assert export.safe("  -1") == "'  -1"
    assert export.safe(-5) == -5  # numbers are numbers, never text
    assert export.safe(None) == ""
    assert export.safe(True) == "Yes"
    assert export.safe("₹1,500.50") == "₹1,500.50"


def test_media_export_lists_every_image_not_only_the_first_200(monkeypatch):
    from apps.reports import media

    monkeypatch.setattr(media, "LIMIT", 2)
    for n in range(5):
        MediaAsset.objects.create(name=f"made-up-{n}.jpg", alt_text="x")
    client = client_for("super_admin")
    shown = client.get(f"{URL}media/").json()
    assert shown["shown"] == 2 and shown["matching"] == 5
    assert len(read_csv(post(client, "media"))) - 1 == 5


# --- the 5,000-row limit ----------------------------------------------------------------


def test_the_limit_is_5000_rows():
    assert export.MAX_ROWS == 5000
    answer = {"images": [_image(n) for n in range(5000)]}
    head, rows = export.table("media", answer)
    assert len(rows) == 5000
    answer["images"].append(_image(5000))
    with pytest.raises(export.TooManyRows) as refused:
        export.table("media", answer)
    assert refused.value.rows == 5001


def _image(n):
    return {
        "name": f"made-up-{n}.jpg", "kind": "image", "folder": None, "states": ["unused"],
        "uses": 0, "bytes": 1, "width": 1, "height": 1,
        "uploadedAt": "2026-12-21T10:00:00+00:00", "binnedAt": None,
    }  # fmt: skip


@pytest.mark.parametrize("kind", ["csv", "print"])
def test_too_many_rows_is_refused_and_recorded(monkeypatch, kind):
    monkeypatch.setattr(export, "MAX_ROWS", 3)
    for n in range(4):
        MediaAsset.objects.create(name=f"made-up-{n}.jpg", alt_text="x")
    response = post(client_for("publisher"), "media", kind, status="unused")
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "too_many_rows" and body["rows"] == 4 and body["limit"] == 3
    assert "Narrow the filters" in body["message"]
    event = last_export()
    assert event.outcome == AuditEvent.Outcome.FAILURE and event.reason == "too_many_rows"
    assert event.changed_fields == ["filter:status", "rows:4"]


# --- the audit entry ----------------------------------------------------------------------


def test_export_audit_has_person_report_format_filter_names_and_row_count_only():
    nine = level(9)
    decide(nine, boards=[(board("a"), "available")])
    client = client_for("super_admin")
    response = post(client, "class-offer", **{"class": 9, "status": "available"})
    event = last_export()
    assert event.action == actions.REPORT_EXPORTED and event.reason == "csv"
    assert event.actor_email == "report-super_admin@example.test"
    assert (event.target_type, event.target_id) == ("report", "class-offer")
    assert event.target_label == "Subjects, boards and combinations by class"
    assert event.changed_fields == [
        "filter:class",
        "filter:status",
        f"rows:{len(read_csv(response)) - 1}",
    ]
    stored = " ".join(
        str(v) for v in AuditEvent.objects.filter(pk=event.pk).values().first().values()
    )
    assert "Test Board A" not in stored  # no contents
    assert "available" not in stored.replace("filter:status", "")  # no filter values
    assert "127.0.0.1" not in stored  # no IP address
    assert not any("ip" in f.name for f in AuditEvent._meta.get_fields())

    post(client, "admin-activity", "print", period="7d")
    printed = last_export()
    assert printed.action == actions.REPORT_PRINTED and printed.reason == "print"
    assert printed.changed_fields[0] == "filter:period"
    assert printed.changed_fields[-1].startswith("rows:")


def test_the_print_view_names_the_filters_in_words():
    nine = level(9)
    a = board("a")
    decide(nine, boards=[(a, "available")])
    printed = post(client_for("publisher"), "class-offer", "print", **{"class": 9, "board": a.pk})
    assert printed.json()["filterWords"] == [
        {"name": "Class", "value": "Class 9"},
        {"name": "Board", "value": "Test Board A"},
    ]
    activity = post(client_for("super_admin"), "admin-activity", "print", role="editor").json()
    assert {"name": "Role", "value": "Editor"} in activity["filterWords"]
    assert {"name": "Period", "value": "Last 30 days"} in activity["filterWords"]


def test_exports_change_nothing_but_the_audit_log():
    nine = level(9)
    decide(nine, boards=[(board("a"), "available")])
    client = client_for("super_admin")
    client.get(URL)
    counts = [model.objects.count() for model in (m.ClassBoard, m.Board, MediaAsset)]
    with CaptureQueriesContext(connection) as queries:
        for key in ALL_REPORTS:
            post(client, key)
            post(client, key, "print")
    writes = [
        q["sql"] for q in queries.captured_queries
        if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]  # fmt: skip
    assert writes and all("audit" in sql.lower() or "session" in sql.lower() for sql in writes), (
        writes
    )
    assert [model.objects.count() for model in (m.ClassBoard, m.Board, MediaAsset)] == counts


def test_the_session_says_who_may_export():
    for role in ROLES:
        flags = client_for(role).refresh().json()["user"]["permissions"]
        assert flags["exportReports"] is (role in EXPORTERS)
