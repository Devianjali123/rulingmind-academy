"""Phase 2D C2: the stricter form-section rules, and the correct_form_messages
command. Guarded test database only; synthetic content."""

from __future__ import annotations

import io
from copy import deepcopy

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_message_corrections as fmc
from apps.cms import form_page_sections as fps
from apps.cms.models import Page, PageRevision, checksum
from apps.cms.services import add_revision

from .helpers import FORM_PAGES, complete_form
from .test_form_page_sections import as_in_development, website  # noqa: F401 - fixtures
from .test_library_corrections import page, section
from .test_schema import paths

pytestmark = pytest.mark.django_db

PATHS = [path for path, _form in fmc.PAGES]
AT = "sections[0].content"


def errors_of(content) -> set[str]:
    _, errors, _ = page(section("form_section", content), kind="form")
    return paths(errors)


# --- the rules (no database) ------------------------------------------------------------------


@pytest.mark.parametrize("form", list(FORM_PAGES))
def test_every_exported_form_is_complete_and_valid(form):
    assert errors_of(complete_form(form)) == set()


def test_the_export_has_the_corrected_length_messages():
    for form in FORM_PAGES:
        messages = complete_form(form)["messages"]
        assert messages["invalidMessageRange"] == fmc.NEW
        assert messages["invalidMessageMax"] == "Use no more than {max} characters."


@pytest.mark.parametrize(
    ("key", "text", "valid"),
    [
        ("invalidMessageRange", fmc.NEW, True),
        ("invalidMessageRange", fmc.OLD, False),  # the defect: {min} is missing
        ("invalidMessageRange", "Write at least {min} characters.", False),
        ("invalidMessageMax", "Use no more than {max} characters.", True),
        ("invalidMessageMax", "Your message is too long.", False),
        ("invalidMessageRange", "", False),  # the form needs it
    ],
)
def test_length_messages_keep_their_placeholders(key, text, valid):
    content = complete_form("contact")
    content["messages"][key] = text
    assert (errors_of(content) == set()) is valid


@pytest.mark.parametrize("form", list(FORM_PAGES))
def test_no_part_of_a_form_can_be_hidden_or_left_out(form):
    content = complete_form(form)
    content["groups"][0]["visible"] = False
    assert errors_of(content) == {f"{AT}.groups[0].visible"}
    content = complete_form(form)
    content["groups"].pop(0)
    assert errors_of(content) == {f"{AT}.groups"}


def test_every_class_from_6_to_12_stays_shown():
    for form in (
        "student-enquiry",
        "enquiry",
        "course-enquiry",
        "class-enquiry",
        "callback-request",
    ):
        content = complete_form(form)
        classes = [o for o in content["options"] if o["field"] == "student_class"]
        assert [o["value"] for o in classes] == ["6", "7", "8", "9", "10", "11", "12"], form
        for number in range(len(classes)):
            hidden = complete_form(form)
            at = [n for n, o in enumerate(hidden["options"]) if o["field"] == "student_class"]
            hidden["options"][at[number]]["visible"] = False
            assert errors_of(hidden) == {f"{AT}.options[{at[number]}].visible"}, (form, number)
        missing = complete_form(form)
        missing["options"] = [o for o in missing["options"] if o["value"] != "9"]
        assert errors_of(missing) == {f"{AT}.options"}, form


def test_the_i_am_choices_stay_shown():
    content = complete_form("contact")
    n = next(n for n, o in enumerate(content["options"]) if o["field"] == "role")
    content["options"][n]["visible"] = False
    assert errors_of(content) == {f"{AT}.options[{n}].visible"}


def test_every_field_keeps_its_wording():
    content = complete_form("class-enquiry")
    content["fieldText"] = [f for f in content["fieldText"] if f["field"] != "message"]
    assert errors_of(content) == {f"{AT}.fieldText"}
    content = complete_form("class-enquiry")
    content["fieldText"][0]["visible"] = False
    assert errors_of(content) == {f"{AT}.fieldText[0].visible"}


@pytest.mark.parametrize(
    ("change", "path"),
    [
        (lambda c: c["messages"].update(privacyLabel=""), "messages.privacyLabel"),
        (lambda c: c["messages"].update(privacyRequired=""), "messages.privacyRequired"),
        (lambda c: c.update(privacyLink={"label": "", "href": ""}), "privacyLink.href"),
        (lambda c: c.update(submitLabel=""), "submitLabel"),
    ],
)
def test_the_privacy_confirmation_and_needed_texts_stay_filled_in(change, path):
    content = complete_form("enquiry")
    change(content)
    found = errors_of(content)
    assert f"{AT}.{path}" in found


def test_managed_choices_can_still_be_hidden():
    content = complete_form("callback-request")
    content["callbackTimes"][0]["visible"] = False
    assert errors_of(content) == set()


def test_the_wording_itself_is_not_checked_beyond_being_there():
    """No privacy, consent or under-18 wording is required or written by the rules."""
    content = complete_form("student-enquiry")
    assert content["minorNote"] == ""
    assert errors_of(content) == set()


# --- the command ------------------------------------------------------------------------------


@pytest.fixture
def as_now_in_development(as_in_development):  # noqa: F811
    """Development since C1 (2026-12-24): six drafts with the old length message."""
    fps.apply(fps.plan().fingerprint)
    for path in PATHS:
        stored = Page.objects.get(path=path)
        for s in stored.draft_content["sections"]:
            if s["type"] == "form_section":
                s["content"]["messages"][fmc.KEY] = fmc.OLD
        stored.draft_checksum = checksum(stored.draft_content)
        stored.save()
        add_revision(
            stored, PageRevision.Kind.SAVE, stored.draft_content, None
        )  # as in development
    return {path: Page.objects.get(path=path) for path in PATHS}


def counts():
    return (Page.objects.count(), PageRevision.objects.count(), AuditEvent.objects.count())


def drafts():
    return {p.path: (p.draft_checksum, p.lock_version) for p in Page.objects.all()}


def dry_run() -> str:
    out = io.StringIO()
    call_command("correct_form_messages", stdout=out)
    return out.getvalue()


def message(path) -> str:
    stored = Page.objects.get(path=path)
    form = next(s for s in stored.draft_content["sections"] if s["type"] == "form_section")
    return form["content"]["messages"][fmc.KEY]


def test_dry_run_shows_the_six_changes_and_writes_nothing(as_now_in_development):
    before, saved = counts(), drafts()
    text = dry_run()
    print(text)  # shown with pytest -s: the dry run as the owner would see it
    assert counts() == before and drafts() == saved
    for path in PATHS:
        assert f"PAGE {path}  form" in text and message(path) == fmc.OLD
    assert text.count(f"now:   {fmc.OLD}") == 6 and text.count(f"after: {fmc.NEW}") == 6
    assert text.count("every other field of the page unchanged: yes") == 6
    assert "Database unchanged by this dry run" in text and "Fingerprint: " in text


def test_apply_needs_the_reviewed_fingerprint(as_now_in_development):
    before, saved = counts(), drafts()
    with pytest.raises(CommandError, match="needs the --fingerprint"):
        call_command("correct_form_messages", "--apply")
    with pytest.raises(CommandError, match="fingerprint differs"):
        call_command("correct_form_messages", "--apply", "--fingerprint", "0" * 64)
    with pytest.raises(CommandError, match="only used together"):
        call_command("correct_form_messages", "--fingerprint", "0" * 64)
    assert counts() == before and drafts() == saved


def test_apply_changes_only_that_text(as_now_in_development):
    old = {path: deepcopy(p.draft_content) for path, p in as_now_in_development.items()}
    locks = {path: p.lock_version for path, p in as_now_in_development.items()}
    others = {p.path: p.draft_checksum for p in Page.objects.exclude(path__in=PATHS)}
    revisions, events = PageRevision.objects.count(), AuditEvent.objects.count()
    fmc.apply(fmc.plan().fingerprint)
    for path in PATHS:
        stored = Page.objects.get(path=path)
        expected = deepcopy(old[path])
        for s in expected["sections"]:
            if s["type"] == "form_section":
                s["content"]["messages"][fmc.KEY] = fmc.NEW
        assert stored.draft_content == expected  # nothing else changed
        assert stored.lock_version == locks[path] + 1 and stored.published_revision_id is None
        latest, previous = stored.revisions.order_by("-number")[:2]
        assert latest.note == fmc.NOTE and previous.content == old[path]  # history kept
    assert PageRevision.objects.count() == revisions + 6
    assert AuditEvent.objects.count() == events + 6
    created = AuditEvent.objects.filter(reason=fmc.REASON)
    assert created.count() == 6 and {e.action for e in created} == {actions.CONTENT_SAVED}
    assert all(e.changed_fields == ["sections.form"] for e in created)
    assert {p.path: p.draft_checksum for p in Page.objects.exclude(path__in=PATHS)} == others
    assert not Page.objects.filter(published_revision__isnull=False).exists()
    assert settings.ACADEMY_FORMS["ENABLED"] is False


def test_a_second_run_is_refused(as_now_in_development):
    fmc.apply(fmc.plan().fingerprint)
    with pytest.raises(fmc.CorrectionRefused, match="already corrected"):
        fmc.plan()


def test_a_page_changed_since_the_dry_run_is_refused(as_now_in_development):
    fingerprint = fmc.plan().fingerprint
    stored = as_now_in_development["/enquiry"]
    stored.lock_version += 1  # someone saved the page after the dry run
    stored.save()
    before, saved = counts(), drafts()
    with pytest.raises(fmc.CorrectionRefused, match="fingerprint differs"):
        fmc.apply(fingerprint)
    assert counts() == before and drafts() == saved


def test_refused_when_the_text_was_edited(as_now_in_development):
    stored = as_now_in_development["/contact"]
    for s in stored.draft_content["sections"]:
        if s["type"] == "form_section":
            s["content"]["messages"][fmc.KEY] = "Edited by a person: {min} to {max}."
    stored.save()
    with pytest.raises(fmc.CorrectionRefused, match="it was edited"):
        fmc.plan()


def test_refused_while_a_page_is_in_review(as_now_in_development):
    stored = as_now_in_development["/enquiry/course"]
    stored.review_state = Page.Review.IN_REVIEW
    stored.save()
    before = counts()
    with pytest.raises(CommandError, match="waiting for review"):
        dry_run()
    assert counts() == before


def test_refused_when_a_page_is_published(as_now_in_development):
    stored = as_now_in_development["/callback-request"]
    stored.published_revision = stored.revisions.order_by("-number").first()
    stored.save()
    before, saved = counts(), drafts()
    with pytest.raises(CommandError, match="is published"):
        dry_run()
    assert counts() == before and drafts() == saved


def test_refused_when_a_page_is_missing(as_now_in_development):
    Page.objects.filter(path="/enquiry/course").update(path="/synthetic-moved")
    with pytest.raises(fmc.CorrectionRefused, match="not an existing form page"):
        fmc.plan()


def test_the_module_never_publishes_or_switches_forms():
    from pathlib import Path

    source = Path(fmc.__file__).read_text(encoding="utf-8")
    for word in ("published_revision =", "published_at", "ACADEMY_FORMS", "Kind.PUBLISH"):
        assert word not in source
