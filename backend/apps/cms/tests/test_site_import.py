"""Copy of the present header and footer: the trial reads only, the copy is locked."""

from __future__ import annotations

import copy
import io

import pytest
from django.core.management import CommandError, call_command

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.cms import importer, site_import
from apps.cms.models import SiteArea, SiteAreaRevision

from .helpers import CMS

COMMAND = "import_site_areas"


@pytest.fixture(scope="module")
def exported():
    return site_import.load()


@pytest.fixture
def data(exported):
    return copy.deepcopy(exported)


@pytest.fixture
def pages(db):
    content = importer.load_export()
    importer.run_import(content, fingerprint=importer.analyse(content).fingerprint)
    AuditEvent.objects.all().delete()


def run(*args) -> str:
    out = io.StringIO()
    call_command(COMMAND, *args, stdout=out, no_color=True)
    return out.getvalue()


def test_the_export_matches_the_website(exported):
    trial = site_import.analyse(exported)
    assert trial.issues == []
    assert site_import.changed_sources(exported) == []
    assert "contact" not in trial.areas


def test_all_seven_classes_are_in_menu_and_footer(exported):
    menu = exported["areas"]["header"]["menu"]["items"]
    header = next(item for item in menu if item["label"] == "Classes")
    footer = next(
        c for c in exported["areas"]["footer"]["columns"]["columns"] if c["heading"] == "Classes"
    )
    wanted = [f"/class-{n}" for n in range(6, 13)]
    for group in (header, footer):
        assert [link["href"] for link in group["links"]] == wanted
        assert all(link["visible"] for link in group["links"])


def _no_class(data):
    data["areas"]["header"]["menu"]["items"][4]["links"].pop()


def _renamed(data):
    data["areas"]["footer"]["columns"]["columns"][0]["links"][0]["label"] = "Other"


def _invented(data):
    data["areas"]["legal"]["statements"]["boardNote"] = "An invented note."


def _order(data):
    data["areas"]["header"]["menu"]["items"].reverse()


def _short_line(data):
    data["areas"]["header"]["menu"]["items"][4]["links"][0]["description"] = "Invented"


def _foreign_login(data):
    data["areas"]["details"]["portal"]["address"] = "https://example.com"


def _no_tagline(data):
    data["areas"]["details"]["names"]["tagline"] = ""


def _legal_text(data):
    data["areas"]["legal"]["statements"]["position"] = data["withheld"][site_import.WITHHELD]


def _contact_approved(data):
    data["areas"]["legal"]["privacyContact"]["confirmed"] = True


@pytest.mark.parametrize(
    "damage",
    [
        _legal_text,
        _contact_approved,
        _no_class,
        _renamed,
        _invented,
        _order,
        _short_line,
        _foreign_login,
        _no_tagline,
    ],
)
def test_any_difference_from_the_website_is_found(data, damage):
    damage(data)
    assert site_import.analyse(data).issues


def test_the_trial_reports_every_value_and_writes_nothing(pages, tmp_path, exported):
    report = tmp_path / "report.md"
    out = run("--report", str(report))
    assert "Problems: 0." in out and "Nothing was copied" in out
    assert not SiteArea.objects.exists() and not AuditEvent.objects.exists()
    text = report.read_text(encoding="utf-8")

    def values(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key != "id":
                    yield from values(item)
        elif isinstance(value, list):
            for item in value:
                yield from values(item)
        elif isinstance(value, str) and value:
            yield value.replace("|", "\\|")

    for value in values(exported["areas"]):
        assert value in text, value
    assert "Class 12 (/class-12)" in text  # unpublished pages are named
    assert "It stays empty until approved details are entered" in text


def test_a_trial_cannot_write(pages):
    with pytest.raises(importer.ImportRefused), importer.read_only():
        SiteArea.objects.create(key="header")
    assert not SiteArea.objects.exists()


def test_missing_pages_are_reported(db):
    assert "There is no page at /about." in run()


def test_the_copy_is_locked(pages, exported):
    for args in (["--apply"], ["--fingerprint", "x"], ["--apply", "--fingerprint", "x"]):
        with pytest.raises(CommandError):
            run(*args)
    assert not SiteArea.objects.exists()


def test_the_copy_creates_unpublished_drafts_only(pages, exported):
    trial = site_import.analyse(exported)
    run("--apply", "--fingerprint", trial.fingerprint)
    assert list(SiteArea.objects.values_list("key", flat=True)) == list(site_import.TARGETS)
    for area in SiteArea.objects.all():
        assert area.draft_content == exported["areas"][area.key]
        assert (area.lock_version, area.published_revision_id) == (1, None)
        assert area.review_state == "none"
        assert list(area.revisions.values_list("number", "kind")) == [(1, "import")]
    assert AuditEvent.objects.filter(reason="website_import").count() == 5
    with pytest.raises(CommandError, match="Already holds content"):
        run("--apply", "--fingerprint", trial.fingerprint)
    assert SiteAreaRevision.objects.count() == 5


def test_the_legal_draft_waits_for_the_statement(pages, exported):
    run("--apply", "--fingerprint", site_import.analyse(exported).fingerprint)
    legal = SiteArea.objects.get(key="legal")
    assert legal.draft_content["statements"] == {"position": "", "boardNote": ""}
    assert legal.draft_content["privacyContact"] == {
        "name": "",
        "email": "",
        "address": "",
        "confirmed": False,
    }
    assert not SiteArea.objects.filter(key="contact").exists()

    client = signed_in(make_admin("super_admin"))
    for key in site_import.TARGETS:
        shown = client.get(f"{CMS}/site/{key}/")
        assert shown.status_code == 200
        problems = shown.json()["checks"]["problems"]
        assert [p["path"] for p in problems] == (["statements.position"] if key == "legal" else [])
    refused = client.post(
        f"{CMS}/site/legal/publish/",
        {"lockVersion": 1, "confirmedLinks": ["/privacy-policy", "/terms"]},
    )
    assert refused.status_code == 400, refused.json()
    assert not SiteArea.objects.filter(published_revision__isnull=False).exists()


def test_existing_content_is_never_overwritten(pages, exported):
    SiteArea.objects.create(key="legal", draft_content={"mine": True}, lock_version=3)
    with pytest.raises(CommandError, match="legal"):
        run("--apply", "--fingerprint", site_import.analyse(exported).fingerprint)
    assert SiteArea.objects.count() == 1
    assert SiteArea.objects.get().draft_content == {"mine": True}


def test_a_failure_half_way_leaves_nothing(pages, exported, monkeypatch):
    real, calls = site_import.record, []

    def fail(*args, **kwargs):
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError
        return real(*args, **kwargs)

    monkeypatch.setattr(site_import, "record", fail)
    with pytest.raises(RuntimeError):
        site_import.run_import(exported, fingerprint=site_import.analyse(exported).fingerprint)
    assert not SiteArea.objects.exists() and not SiteAreaRevision.objects.exists()
    assert not AuditEvent.objects.exists()


def test_a_changed_website_file_stops_the_copy(pages, data, monkeypatch):
    data["sources"]["frontend/src/lib/site.ts"] = "0" * 64
    monkeypatch.setattr(site_import, "load", lambda path: data)
    with pytest.raises(CommandError, match="changed since the export"):
        run("--apply", "--fingerprint", site_import.analyse(data).fingerprint)
    assert not SiteArea.objects.exists()
