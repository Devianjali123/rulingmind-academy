"""Website import: the dry run reads only, finds problems, and never writes."""

from __future__ import annotations

import copy
import io
import json

import pytest
from django.core.management import CommandError, call_command
from django.db import DatabaseError, connection

from apps.academics.models import Board, ClassLevel, Offering, Programme, Subject
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page, PageRevision, SiteArea
from apps.cms.sections import reference_errors, validate_document

COMMAND = "import_site_content"


@pytest.fixture(scope="module")
def exported():
    return importer.load_export()


@pytest.fixture
def data(exported):
    return copy.deepcopy(exported)


def run(*args) -> str:
    out = io.StringIO()
    call_command(COMMAND, *args, stdout=out, no_color=True)
    return out.getvalue()


def page(data, path):
    return next(p for p in data["pages"] if p["path"] == path)


def section(data, path, section_id):
    return next(s for s in page(data, path)["content"]["sections"] if s["id"] == section_id)


def problems(data) -> str:
    return "\n".join(importer.analyse(data).all_issues)


# --- the real export ------------------------------------------------------------


def test_every_current_page_is_represented_accurately(exported):
    analysis = importer.analyse(exported)
    assert analysis.all_issues == []
    assert len(analysis.pages) == 23
    assert {p.path for p in analysis.pages} == set(exported["rendered"])


def test_export_matches_the_current_website_files(exported):
    assert importer.changed_sources(exported) == []


def test_all_seven_classes_have_the_same_structure(exported):
    shapes = []
    for number in range(6, 13):
        entry = page(exported, f"/class-{number}")
        assert entry["classLevel"] == number
        shapes.append([(s["id"], s["type"], s["settings"]) for s in entry["content"]["sections"]])
    assert all(shape == shapes[0] for shape in shapes)


def test_draft_marks_and_hidden_sections_are_kept(exported):
    special = {
        (p["path"], s["id"])
        for p in exported["pages"]
        for s in p["content"]["sections"]
        if s["wording"] == "approved" or not s["visible"]
    }
    assert special == {("/", "curriculum"), ("/", "subjects")}


# --- planted mistakes must be found -----------------------------------------------


def drop_page(data):
    data["pages"] = [p for p in data["pages"] if p["path"] != "/class-8"]


def repeat_page(data):
    data["pages"].append(copy.deepcopy(page(data, "/about")))


def change_text(data):
    section(data, "/about", "values")["content"]["cards"][0]["text"] = "Something else."


def drop_card(data):
    section(data, "/about", "offer")["content"]["cards"].pop()


def reorder_cards(data):
    section(data, "/teaching-method", "delivery")["content"]["cards"].reverse()


def reorder_sections(data):
    sections = page(data, "/programmes")["content"]["sections"]
    sections[2], sections[3] = sections[3], sections[2]


def wrong_icon(data):
    section(data, "/about", "offer")["content"]["cards"][0]["icon"] = "phone"


def wrong_picture(data):
    section(data, "/faq", "hero")["content"]["image"]["illustration"] = "about"


def wrong_link(data):
    section(data, "/admissions", "explore")["content"]["steps"][0]["link"]["href"] = "/nowhere"


def wrong_anchor(data):
    section(data, "/programmes", "roadmap")["settings"].pop("anchor")


def unsupported_field(data):
    section(data, "/contact", "students")["content"]["video"] = "x"


def unsupported_type(data):
    section(data, "/contact", "students")["type"] = "carousel"


def repeated_card(data):
    cards = section(data, "/about", "values")["content"]["cards"]
    cards.append({**cards[0], "id": "copy"})


def unknown_form_field(data):
    section(data, "/enquiry", "form")["content"]["fieldText"][0]["field"] = "parentName"


def wrong_placeholder(data):
    details = section(data, "/contact", "details")["content"]["details"]
    details[0]["placeholder"] = "Call any time."


def wrong_seo(data):
    page(data, "/terms")["content"]["seo"]["title"] = "Other"


def hide_visible(data):
    section(data, "/", "parents")["visible"] = False


def show_hidden(data):
    section(data, "/", "curriculum")["visible"] = True


def wrong_notice_version(data):
    section(data, "/privacy-policy", "notice")["content"]["version"] = "other"


def drop_board(data):
    data["records"]["boards"].pop()


def drop_class(data):
    data["records"]["classes"].pop(0)


def repeat_subject(data):
    data["records"]["subjects"].append(data["records"]["subjects"][0])


@pytest.mark.parametrize(
    ("mistake", "expected"),
    [
        (drop_page, "/class-8 is missing"),
        (repeat_page, "/about is exported 2 times"),
        (change_text, "Something else."),
        (drop_card, "which the document lacks"),
        (reorder_cards, "different order"),
        (reorder_sections, "not in the same order"),
        (wrong_icon, "icon phone"),
        (wrong_picture, "illustrations differ"),
        (wrong_link, "missing page (/nowhere)"),
        (wrong_anchor, "missing section (#prog-roadmap-heading)"),
        (unsupported_field, "/contact"),
        (unsupported_type, "section type from the library"),
        (repeated_card, "appears 2 times"),
        (unknown_form_field, "/enquiry"),
        (wrong_placeholder, "Call any time."),
        (wrong_seo, "page title differs"),
        (hide_visible, "which the document lacks"),
        (show_hidden, "is not shown on the website"),
        (wrong_notice_version, "notice version"),
        (drop_board, "board ap-ssc has no shared record"),
        (drop_class, "Classes 6 to 12"),
        (repeat_subject, "subjects has mathematics more than once"),
    ],
)
def test_mistakes_are_reported(data, mistake, expected):
    mistake(data)
    assert expected in problems(data)


def test_out_of_date_export_is_noticed(data):
    name = "frontend/src/content/home.ts"
    data["sources"][name] = "0" * 64
    assert importer.changed_sources(data) == [name]
    del data["sources"][name]
    assert importer.changed_sources(data) == [name]


def test_only_admin_and_preview_files_are_left_out_of_the_check():
    for name in ("components/cms/Hero.tsx", "lib/cms/document.ts", "proxy.ts"):
        assert not importer.is_website_source(f"frontend/src/{name}")
    assert not importer.is_website_source("frontend/src/app/admin/pages/page.tsx")
    for name in ("components/PageHero.tsx", "content/home.ts", "app/page.tsx", "lib/site.ts"):
        assert importer.is_website_source(f"frontend/src/{name}")


# --- dry run --------------------------------------------------------------------


@pytest.mark.django_db
def test_default_run_is_a_dry_run_and_writes_nothing(tmp_path):
    before = importer.table_counts()
    report = tmp_path / "report.md"
    output = run("--report", str(report))
    assert "DRY RUN finished. Nothing was imported." in output
    assert "Problems: 0" in output
    assert importer.table_counts() == before
    assert not Page.objects.exists() and not Programme.objects.exists()
    text = report.read_text(encoding="utf-8")
    assert all(f"### {path}:" in text for path in importer.load_export()["rendered"])


@pytest.mark.django_db
def test_dry_run_uses_only_select_statements():
    seen = []

    def spy(execute, sql, params, many, context):
        seen.append(str(sql).split()[0].upper())
        return execute(sql, params, many, context)

    with connection.execute_wrapper(spy):
        run()
    assert set(seen) <= {"SELECT", "SHOW", "SET", "SAVEPOINT", "RELEASE"}


@pytest.mark.django_db
def test_writes_are_refused_while_read_only():
    with pytest.raises(importer.ImportRefused), importer.read_only():
        Subject.objects.create(key="x", name="X")
    assert not Subject.objects.exists()


@pytest.mark.django_db
def test_mysql_session_is_read_only_inside_and_restored_after():
    def mode():
        with connection.cursor() as cursor:
            cursor.execute("SELECT @@SESSION.transaction_read_only")
            return cursor.fetchone()[0]

    with importer.read_only():
        assert mode() == 1
    assert mode() == 0


@pytest.mark.django_db
def test_mysql_itself_refuses_writes_in_read_only_mode():
    """Without Django's guard, on a second connection to the TEST database."""
    second = connection.copy()
    try:
        with second.cursor() as cursor:
            cursor.execute("SELECT DATABASE()")
            assert cursor.fetchone()[0].startswith("test_rulingmind_academy_")
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            with pytest.raises(DatabaseError, match="READ ONLY"):
                cursor.execute("INSERT INTO academics_subject (name) VALUES ('x')")
    finally:
        second.close()


# --- the real import stays locked (exercised in the test database only) ------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "args", [("--apply",), ("--fingerprint", "x"), ("--apply", "--fingerprint", "wrong")]
)
def test_import_needs_both_switches_and_the_right_fingerprint(args):
    with pytest.raises(CommandError):
        run(*args)
    assert not Page.objects.exists() and not Programme.objects.exists()


@pytest.mark.django_db
def test_import_is_refused_when_there_are_problems(data):
    change_text(data)
    fingerprint = importer.analyse(data).fingerprint
    with pytest.raises(importer.ImportRefused):
        importer.run_import(data, fingerprint=fingerprint)
    assert not Page.objects.exists()


@pytest.mark.django_db
def test_import_is_refused_when_the_website_changed(data, tmp_path):
    fingerprint = importer.analyse(data).fingerprint
    data["sources"]["frontend/src/content/home.ts"] = "0" * 64
    path = tmp_path / "old.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(CommandError, match="changed since the export"):
        run("--apply", "--fingerprint", fingerprint, "--data", str(path))
    assert not Page.objects.exists()


@pytest.mark.django_db
def test_import_is_all_or_nothing(data, monkeypatch):
    def fail(*args, **kwargs):
        raise importer.ImportRefused("stop")

    monkeypatch.setattr(importer, "add_revision", fail)
    with pytest.raises(importer.ImportRefused):
        importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)
    assert not Page.objects.exists() and not Programme.objects.exists()
    assert not AuditEvent.objects.exists()


@pytest.mark.django_db
def test_import_creates_unpublished_drafts_once(data):
    analysis = importer.analyse(data)
    importer.run_import(data, fingerprint=analysis.fingerprint)
    assert Page.objects.count() == 23
    assert not Page.objects.filter(published_revision__isnull=False).exists()
    assert not Page.objects.filter(is_system=False).exists()
    assert set(PageRevision.objects.values_list("kind", flat=True)) == {"import"}
    counts = [m.objects.count() for m in (Programme, ClassLevel, Board, Subject)]
    assert counts == [3, 7, 3, 2]
    assert not Offering.objects.exists()
    assert not SiteArea.objects.exists()
    for stored, report in ((Page.objects.get(path=p.path), p) for p in analysis.pages):
        assert stored.draft_content == report.document
        _, errors, refs = validate_document(stored.draft_content, stored.kind)
        assert errors == [] and reference_errors(refs) == []
    assert Page.objects.get(path="/class-10/cbse").board.short_name == "CBSE"
    logged = json.dumps(list(AuditEvent.objects.values("changed_fields", "target_label")))
    assert "Online academic support" not in logged

    with pytest.raises(importer.ImportRefused, match="already holds content"):
        importer.run_import(data, fingerprint=analysis.fingerprint)
    assert Page.objects.count() == 23
