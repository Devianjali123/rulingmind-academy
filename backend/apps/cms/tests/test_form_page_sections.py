"""Phase 2D C1: the complete_form_pages command. Guarded test database only."""

from __future__ import annotations

import io
import json
from copy import deepcopy
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_corrections, form_pages
from apps.cms import form_page_sections as fps
from apps.cms.models import Page, PageRevision, checksum

from .helpers import publish
from .test_form_pages import editor, website  # noqa: F401 - fixtures

pytestmark = pytest.mark.django_db

FRONTEND = Path(__file__).resolve().parents[4] / "frontend" / "src" / "content" / "pages"
PATHS = [spec.path for spec in fps.PAGES]


@pytest.fixture
def as_in_development(website):  # noqa: F811
    """The form pages as in development since 2026-12-22 (Stages 4A-4 and 4A-6)."""
    form_pages.apply(form_pages.plan().fingerprint)
    page = Page.objects.get(path="/enquiry/class")  # 4A-4 as it ran then: the old help text
    for item in page.draft_content["sections"][0]["content"]["fieldText"]:
        if item["field"] == "message":
            item["help"] = form_corrections.CORRECTIONS[0].old
    page.draft_checksum = checksum(page.draft_content)
    page.save()
    form_corrections.apply(form_corrections.plan().fingerprint)  # 4A-6
    return {path: Page.objects.get(path=path) for path in PATHS}


def counts():
    return (Page.objects.count(), PageRevision.objects.count(), AuditEvent.objects.count())


def drafts():
    return {p.path: (p.draft_checksum, p.lock_version) for p in Page.objects.all()}


def dry_run() -> str:
    out = io.StringIO()
    call_command("complete_form_pages", stdout=out)
    return out.getvalue()


# --- the wording is the website's -------------------------------------------------------------


def test_every_page_value_is_the_website_wording():
    forms_ts = (FRONTEND / "forms.ts").read_text(encoding="utf-8")
    for spec in fps.PAGES:
        call = ",\n  ".join(
            json.dumps(value, ensure_ascii=False)
            for value in (
                spec.form,
                spec.title,
                spec.hero_title,
                spec.heading,
                spec.intro,
                spec.illustration,
            )
        )
        assert f"formPage(\n  {call},\n  " in forms_ts, spec.path
        highlights = "[" + ", ".join(json.dumps(h, ensure_ascii=False) for h in spec.highlights)
        assert f"{call},\n  {highlights}]," in forms_ts, spec.path
    assert 'eyebrow: form === "callback-request" ? "Contact" : "Enquiry"' in forms_ts
    assert 'point.icon !== "users"' in forms_ts and "cta: enquiryPage.cta" in forms_ts


def test_side_panel_and_band_are_those_of_the_enquiry_page():
    hero, form, cta = fps.website_parts()
    spec = fps.PAGES[0]
    new_hero, aside, new_cta = fps.new_sections(spec, (hero, form, cta))
    assert aside["asideHeading"] == "Before you start"
    assert [p["title"] for p in aside["points"]] == [
        "Every class, 6 to 12",
        "No place is reserved",
        "Only what is needed",
    ]
    assert aside["asideLink"] == {
        "label": "Read the privacy notice (draft)",
        "href": "/privacy-policy#form-privacy",
    }
    assert new_cta["content"] == cta["content"] and new_cta["type"] == "cta_band"
    assert new_cta["content"]["showPortal"] is True
    assert new_hero["content"]["links"][0]["href"] == "#student-enquiry-form"


# --- dry run ----------------------------------------------------------------------------------


def test_dry_run_shows_before_and_after_and_writes_nothing(as_in_development):
    before, saved = counts(), drafts()
    text = dry_run()
    print(text)  # shown with pytest -s: the dry run as the owner would see it
    assert counts() == before and drafts() == saved
    for spec in fps.PAGES:
        assert f"PAGE {spec.path}" in text and f"MAIN HEADING: {spec.hero_title}" in text
    assert text.count("Section order now:   form_section") == 4
    assert text.count("Section order after: hero, form_section, cta_band") == 4
    assert text.count("every other field of the form section unchanged: yes") == 4
    assert text.count("breadcrumb: unchanged: yes") == 4
    assert "Database unchanged by this dry run" in text and "Fingerprint: " in text


# --- apply ------------------------------------------------------------------------------------


def test_apply_needs_the_reviewed_fingerprint(as_in_development):
    before, saved = counts(), drafts()
    with pytest.raises(CommandError, match="needs the --fingerprint"):
        call_command("complete_form_pages", "--apply")
    with pytest.raises(CommandError, match="fingerprint differs"):
        call_command("complete_form_pages", "--apply", "--fingerprint", "0" * 64)
    with pytest.raises(CommandError, match="only used together"):
        call_command("complete_form_pages", "--fingerprint", "0" * 64)
    assert counts() == before and drafts() == saved


def test_apply_adds_the_sections_and_keeps_everything_else(as_in_development):
    old = {path: deepcopy(page.draft_content) for path, page in as_in_development.items()}
    locks = {path: page.lock_version for path, page in as_in_development.items()}
    others = {p.path: p.draft_checksum for p in Page.objects.exclude(path__in=PATHS)}
    revisions = PageRevision.objects.count()
    fps.apply(fps.plan().fingerprint)
    for spec in fps.PAGES:
        page = Page.objects.get(path=spec.path)
        new = page.draft_content
        assert [s["type"] for s in new["sections"]] == ["hero", "form_section", "cta_band"]
        hero, form, cta = new["sections"]
        assert hero["content"]["title"] == spec.hero_title  # the page's one main heading
        assert sum(s["type"] == "hero" for s in new["sections"]) == 1
        assert hero["wording"] == cta["wording"] == "draft"
        before_form = old[spec.path]["sections"][0]
        kept = {k: v for k, v in form["content"].items() if k not in fps.FILLED}
        assert kept == {k: v for k, v in before_form["content"].items() if k not in fps.FILLED}
        assert {k: v for k, v in form.items() if k != "content"} == {
            k: v for k, v in before_form.items() if k != "content"
        }
        assert form["content"]["eyebrow"] == spec.eyebrow
        assert {k: v for k, v in new.items() if k != "sections"} == {
            k: v for k, v in old[spec.path].items() if k != "sections"
        }
        assert page.lock_version == locks[spec.path] + 1 and page.published_revision_id is None
        latest, previous = page.revisions.order_by("-number")[:2]
        assert latest.kind == PageRevision.Kind.SAVE and latest.note == fps.NOTE
        assert previous.content == old[spec.path]  # the earlier version is kept
    assert PageRevision.objects.count() == revisions + 4
    events = AuditEvent.objects.filter(reason=fps.REASON)
    assert events.count() == 4 and {e.action for e in events} == {actions.CONTENT_SAVED}
    for event in events:
        assert sorted(event.changed_fields) == ["sections.cta", "sections.form", "sections.hero"]
    assert {p.path: p.draft_checksum for p in Page.objects.exclude(path__in=PATHS)} == others
    assert not Page.objects.filter(published_revision__isnull=False).exists()
    assert settings.ACADEMY_FORMS["ENABLED"] is False


def test_a_published_version_is_never_changed(as_in_development, editor):  # noqa: F811
    page = as_in_development["/enquiry/class"]
    assert publish(editor, page).status_code == 200
    page.refresh_from_db()
    published = (page.published_revision_id, page.published_revision.content)
    fps.apply(fps.plan().fingerprint)
    page.refresh_from_db()
    assert (page.published_revision_id, page.published_revision.content) == published
    assert len(page.draft_content["sections"]) == 3


def test_the_module_never_publishes_or_switches_forms():
    source = Path(fps.__file__).read_text(encoding="utf-8")
    for word in ("published_revision =", "published_at", "ACADEMY_FORMS", "Kind.PUBLISH"):
        assert word not in source


# --- refusals ---------------------------------------------------------------------------------


def test_a_second_run_is_refused(as_in_development):
    fps.apply(fps.plan().fingerprint)
    with pytest.raises(fps.CompletionRefused, match="already completed"):
        fps.plan()


def test_a_page_changed_since_the_dry_run_is_refused(as_in_development):
    fingerprint = fps.plan().fingerprint
    page = as_in_development["/callback-request"]
    page.draft_content["sections"][0]["content"]["submitLabel"] = "Edited by a person"
    page.lock_version += 1  # someone saved the page after the dry run
    page.save()
    before, saved = counts(), drafts()
    with pytest.raises(fps.CompletionRefused, match="fingerprint differs"):
        fps.apply(fingerprint)
    assert counts() == before and drafts() == saved


def test_refused_when_the_side_panel_was_edited(as_in_development):
    page = as_in_development["/enquiry/course"]
    page.draft_content["sections"][0]["content"]["asideHeading"] = "Written by a person"
    page.save()
    with pytest.raises(fps.CompletionRefused, match="it was edited"):
        fps.plan()


def test_refused_when_a_section_was_added(as_in_development):
    page = as_in_development["/enquiry/student"]
    extra = deepcopy(page.draft_content["sections"][0])
    extra["id"] = "form-2"
    page.draft_content["sections"].append(extra)
    page.save()
    with pytest.raises(fps.CompletionRefused, match="it was edited"):
        fps.plan()


def test_refused_while_a_page_is_in_review(as_in_development):
    page = as_in_development["/enquiry/class"]
    page.review_state = Page.Review.IN_REVIEW
    page.save()
    before = counts()
    with pytest.raises(CommandError, match="waiting for review"):
        dry_run()
    assert counts() == before


def test_refused_when_a_page_is_missing(website):  # noqa: F811
    with pytest.raises(fps.CompletionRefused, match="not an existing form page"):
        fps.plan()
