"""Stage 4A-6: the correct_form_wording command. Guarded test database only."""

from __future__ import annotations

import io

import pytest
from django.core.management import CommandError, call_command

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_corrections, form_pages
from apps.cms.models import Page, PageRevision, checksum

from .test_form_pages import form_of, website  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db

OLD, NEW = "Up to 1000 characters.", "Between 10 and 2000 characters."


def help_text(page=None):
    page = page or Page.objects.get(path="/enquiry/class")
    fields = form_of(page)["content"]["fieldText"]
    return next(f for f in fields if f["field"] == "message")["help"]


@pytest.fixture
def as_in_development(website):  # noqa: F811
    """The pages as prepared in development on 2026-12-22, before this fix."""
    form_pages.apply(form_pages.plan().fingerprint)
    page = Page.objects.get(path="/enquiry/class")
    for section in page.draft_content["sections"]:
        for item in section["content"].get("fieldText", []):
            if item["field"] == "message":
                item["help"] = OLD
    page.draft_checksum = checksum(page.draft_content)
    page.save()
    return page


def counts():
    return (Page.objects.count(), PageRevision.objects.count(), AuditEvent.objects.count())


def dry_run() -> str:
    out = io.StringIO()
    call_command("correct_form_wording", stdout=out)
    return out.getvalue()


def test_dry_run_shows_the_change_and_writes_nothing(as_in_development):
    before = counts()
    text = dry_run()
    assert counts() == before and help_text() == OLD
    assert f"now:   {OLD}" in text and f"after: {NEW}" in text
    assert "Database unchanged by this dry run" in text and "Fingerprint: " in text


def test_apply_needs_the_reviewed_fingerprint(as_in_development):
    before = counts()
    with pytest.raises(CommandError, match="needs the --fingerprint"):
        call_command("correct_form_wording", "--apply")
    with pytest.raises(CommandError, match="fingerprint differs"):
        call_command("correct_form_wording", "--apply", "--fingerprint", "0" * 64)
    assert counts() == before and help_text() == OLD


def test_apply_changes_only_that_text_as_a_new_unpublished_version(as_in_development):
    page = as_in_development
    old_document, old_lock = page.draft_content, page.lock_version
    others = {p.path: p.draft_checksum for p in Page.objects.exclude(pk=page.pk)}
    form_corrections.apply(form_corrections.plan().fingerprint)
    page.refresh_from_db()
    assert help_text(page) == NEW
    assert page.lock_version == old_lock + 1 and page.published_revision_id is None
    expected = old_document
    restored = page.draft_content
    for section in restored["sections"]:
        for item in section["content"].get("fieldText", []):
            if item["field"] == "message":
                item["help"] = OLD
    assert restored == expected  # nothing else changed
    latest = page.revisions.order_by("-number").first()
    assert latest.kind == PageRevision.Kind.SAVE and latest.note == form_corrections.NOTE
    event = AuditEvent.objects.get(reason=form_corrections.REASON)
    assert event.action == actions.CONTENT_SAVED and event.changed_fields == ["sections.form"]
    assert {p.path: p.draft_checksum for p in Page.objects.exclude(pk=page.pk)} == others
    assert not Page.objects.filter(published_revision__isnull=False).exists()


def test_a_second_run_is_refused(as_in_development):
    form_corrections.apply(form_corrections.plan().fingerprint)
    with pytest.raises(form_corrections.CorrectionRefused, match="already corrected"):
        form_corrections.plan()


def test_refused_when_someone_edited_the_text(as_in_development):
    page = as_in_development
    for section in page.draft_content["sections"]:
        for item in section["content"].get("fieldText", []):
            if item["field"] == "message":
                item["help"] = "Edited by a person."
    page.save()
    with pytest.raises(form_corrections.CorrectionRefused, match="edited"):
        form_corrections.plan()


def test_refused_while_the_page_is_in_review(as_in_development):
    page = as_in_development
    page.review_state = Page.Review.IN_REVIEW
    page.save()
    before = counts()
    with pytest.raises(CommandError, match="waiting for review"):
        dry_run()
    assert counts() == before


def test_a_plan_made_before_another_edit_is_refused(as_in_development):
    fingerprint = form_corrections.plan().fingerprint
    page = as_in_development
    page.lock_version += 1  # someone saved the page since the dry run
    page.save()
    with pytest.raises(form_corrections.CorrectionRefused, match="fingerprint differs"):
        form_corrections.apply(fingerprint)
    assert help_text() == OLD
