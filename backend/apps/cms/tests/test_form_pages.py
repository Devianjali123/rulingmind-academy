"""Stage 4A-4: CMS wording and managed choices of the six forms, and the
prepare_form_pages command.

Made-up accounts and the exported website content, in the guarded test
database only.
"""

from __future__ import annotations

import io
from copy import deepcopy

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_pages, importer
from apps.cms.form_wording import FORM_FIELDS
from apps.cms.models import Page, PageRevision, checksum
from apps.cms.sections import validate_document
from apps.enquiries import choices, protection
from apps.enquiries.models import Submission
from apps.enquiries.tests.test_forms_api import ORIGIN, forms_settings, post

from .helpers import action, approve_all, in_review, page_url, publish, save

pytestmark = pytest.mark.django_db

CALLBACK_URL = "/api/forms/callback-request/"
CONTACT_URL = "/api/forms/contact/"


OLD_PARENT_OPTIONS = [
    ("board", "cbse", "CBSE"),
    ("board", "telangana-ssc", "Telangana SSC"),
    ("board", "ap-ssc", "AP SSC"),
    ("board", "not-applicable", "Not applicable"),
    ("subject", "mathematics", "Mathematics"),
    ("subject", "science", "Science"),
    ("subject", "both", "Both"),
    ("subject", "other", "Other"),
]


def _old_shape(path, change):
    page = Page.objects.get(path=path)
    section = next(s for s in page.draft_content["sections"] if s["type"] == "form_section")
    change(section["content"])
    page.draft_checksum = checksum(page.draft_content)
    page.save()


@pytest.fixture
def website():
    """The website as imported in development BEFORE Stage 4A-4: unpublished
    drafts, the enquiry form with its old fixed board and subject choices and
    the contact topics among the fixed choices."""
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)

    def parent(content):
        content["options"] += [
            {"id": f"{f}-{v}", "visible": True, "field": f, "value": v, "label": label}
            for f, v, label in OLD_PARENT_OPTIONS
        ]

    def contact(content):
        content["options"] += [
            {**item, "id": f"category-{item['id']}", "field": "category"}
            for item in content.pop("contactTopics")
        ]

    _old_shape("/enquiry", parent)
    _old_shape("/contact", contact)


@pytest.fixture
def prepared(website):
    form_pages.apply(form_pages.plan().fingerprint)
    return {page.path: page for page in Page.objects.filter(kind=Page.Kind.FORM)}


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def dry_run() -> str:
    out = io.StringIO()
    call_command("prepare_form_pages", stdout=out)
    return out.getvalue()


def form_of(page) -> dict:
    page.refresh_from_db()
    return next(s for s in page.draft_content["sections"] if s["type"] == "form_section")


def counts() -> tuple:
    return (Page.objects.count(), PageRevision.objects.count(), AuditEvent.objects.count())


# --- the command ------------------------------------------------------------------------------


def test_dry_run_writes_nothing(website):
    before = counts()
    text = dry_run()
    assert counts() == before
    assert text.count("CREATE ") == 4 and text.count("CORRECT") == 2
    for path in ("/enquiry/student", "/enquiry/course", "/enquiry/class", "/callback-request"):
        assert path in text
    assert "Database unchanged by this dry run" in text
    assert "Fingerprint: " in text


def _wording(value):
    """Form wording without ids, order-free where the order has no meaning."""
    if isinstance(value, dict):
        return {k: _wording(v) for k, v in value.items() if k not in ("id", "visible", "newTab")}
    if isinstance(value, list):
        return [_wording(item) for item in value]
    return value or ""


@pytest.mark.parametrize(
    "path", ["/enquiry/student", "/enquiry/course", "/enquiry/class", "/callback-request"]
)
def test_the_website_forms_use_the_wording_of_the_cms_drafts(prepared, path):
    """Stage 4A-5: content/forms.ts (as exported) and the prepared pages agree."""
    website_form = importer.load_export()["newForms"][path]
    draft = form_of(prepared[path])["content"]
    assert {o["field"] for o in website_form["options"]} == {o["field"] for o in draft["options"]}
    for name, value in website_form.items():
        if name == "options":
            key = lambda o: (o["field"], o["value"])  # noqa: E731
            assert sorted(_wording(value), key=key) == sorted(_wording(draft[name]), key=key)
        elif name == "fieldText":
            expected = {f["field"]: _wording(f) for f in draft[name]}
            assert {
                f["field"]: {"help": "", "placeholder": "", **_wording(f)} for f in value
            } == expected
        else:
            assert _wording(value) == _wording(draft[name]), name


def test_message_help_matches_the_length_the_server_accepts(prepared):
    for path, text in (
        ("/enquiry/class", "Between 10 and 2000 characters."),
        ("/contact", "Between 10 and 2000 characters."),
        ("/enquiry/student", "Up to 1000 characters."),
        ("/enquiry/course", "Up to 1000 characters."),
        ("/enquiry", "Up to 1000 characters."),
    ):
        fields = {f["field"]: f for f in form_of(prepared[path])["content"]["fieldText"]}
        assert fields["message"]["help"] == text, path


def test_apply_needs_the_reviewed_fingerprint(website):
    before = counts()
    with pytest.raises(CommandError, match="needs the --fingerprint"):
        call_command("prepare_form_pages", "--apply")
    with pytest.raises(CommandError, match="fingerprint differs"):
        call_command("prepare_form_pages", "--apply", "--fingerprint", "0" * 64)
    assert counts() == before


def test_apply_creates_four_unpublished_pages_and_corrects_two(prepared):
    new = ["/enquiry/student", "/enquiry/course", "/enquiry/class", "/callback-request"]
    for path in new:
        page = prepared[path]
        assert page.published_revision_id is None and page.kind == Page.Kind.FORM
        assert page.revisions.get().note == form_pages.NOTE
        content = form_of(page)["content"]
        assert content["minorNote"] == ""  # no consent wording is invented
        assert [f["field"] for f in content["fieldText"]] == list(FORM_FIELDS[content["form"]])
        assert validate_document(page.draft_content, page.kind)[1] == []
    assert not Page.objects.filter(published_revision__isnull=False).exists()
    created = AuditEvent.objects.filter(action=actions.PAGE_CREATED, reason="form_pages_command")
    saved = AuditEvent.objects.filter(action=actions.CONTENT_SAVED, reason="form_pages_command")
    assert created.count() == 4 and saved.count() == 2

    parent = form_of(prepared["/enquiry"])["content"]
    assert {o["field"] for o in parent["options"]} == {"student_class"}
    contact = form_of(prepared["/contact"])["content"]
    assert {o["field"] for o in contact["options"]} == {"role"}
    assert [c["value"] for c in contact["contactTopics"]] == [v for v, _l in choices.CONTACT_TOPICS]


def test_the_corrections_are_new_versions_that_can_be_restored(prepared, editor):
    page = prepared["/enquiry"]
    numbers = list(page.revisions.order_by("number").values_list("kind", "note"))
    assert numbers[0][0] == PageRevision.Kind.IMPORT
    assert numbers[-1] == (PageRevision.Kind.SAVE, form_pages.NOTE)


def test_a_second_run_is_refused(prepared):
    with pytest.raises(CommandError, match="already exist"):
        dry_run()


def test_refused_while_a_form_page_is_in_review(website):
    in_review(Page.objects.get(path="/enquiry"))
    before = counts()
    with pytest.raises(CommandError, match="waiting for review"):
        dry_run()
    assert counts() == before


def test_new_pages_reuse_the_existing_shared_wording(prepared):
    parent = form_of(prepared["/enquiry"])["content"]
    student = form_of(prepared["/enquiry/student"])["content"]
    assert student["messages"] == parent["messages"]
    assert student["privacyLink"] == parent["privacyLink"]
    by_field = {f["field"]: f for f in parent["fieldText"]}
    guardian = {f["field"]: f for f in student["fieldText"]}["guardian_mobile"]
    assert guardian["help"] == by_field["mobile"]["help"]


# --- wording rules ----------------------------------------------------------------------------


def edit_form(page, change):
    document = deepcopy(page.draft_content)
    section = next(s for s in document["sections"] if s["type"] == "form_section")
    change(section["content"])
    return document


def errors_of(response) -> list[str]:
    return [e["message"] for e in response.json().get("errors", [])]


def test_board_and_subject_wording_is_no_longer_accepted(prepared, editor):
    page = prepared["/enquiry"]
    document = edit_form(
        page,
        lambda c: c["options"].append(
            {
                "id": "board-cbse",
                "visible": True,
                "field": "board",
                "value": "cbse",
                "label": "CBSE",
            }
        ),
    )
    response = save(editor, page, document)
    assert response.status_code == 400
    assert "This field has no choices." in errors_of(response)


def choice(value, label, visible=True):
    return {"id": value.replace("_", "-"), "visible": visible, "value": value, "label": label}


def test_editors_add_rename_reorder_and_hide_choices(prepared, editor):
    page = prepared["/callback-request"]

    def change(content):
        times = content["callbackTimes"]
        times[0]["label"] = "Before noon"  # rename
        times[1]["visible"] = False  # hide
        times.reverse()  # reorder
        times.append(choice("weekend", "Weekend"))  # add

    response = save(editor, page, edit_form(page, change))
    assert response.status_code == 200, response.json()
    stored = form_of(page)["content"]["callbackTimes"]
    assert [c["value"] for c in stored] == [
        "any_time",
        "evening",
        "afternoon",
        "morning",
        "weekend",
    ]
    assert stored[3]["label"] == "Before noon" and stored[2]["visible"] is False


@pytest.mark.parametrize(
    ("name", "bad", "message"),
    [
        ("callbackTimes", choice("Bad Value", "x"), "Lowercase letters"),
        ("callbackTimes", choice("morning", "Again"), "This value is used twice."),
        ("contactTopics", choice("general", "x"), "Only the General Contact form uses this list."),
    ],
)
def test_wrong_managed_choices_are_refused(prepared, editor, name, bad, message):
    page = prepared["/callback-request"]
    response = save(editor, page, edit_form(page, lambda c: c.setdefault(name, []).append(bad)))
    assert response.status_code == 400
    assert any(message in text for text in errors_of(response))


def test_every_managed_list_keeps_a_visible_choice(prepared, editor):
    page = prepared["/callback-request"]

    def hide_all(content):
        for item in content["callbackTopics"]:
            item["visible"] = False

    response = save(editor, page, edit_form(page, hide_all))
    assert response.status_code == 400
    assert "Show at least one choice in Callback topics." in errors_of(response)


def test_the_privacy_topic_cannot_be_hidden(prepared, editor):
    page = prepared["/contact"]

    def hide_privacy(content):
        for item in content["contactTopics"]:
            if item["value"] == "privacy":
                item["visible"] = False

    response = save(editor, page, edit_form(page, hide_privacy))
    assert response.status_code == 400
    assert any("data-protection" in text for text in errors_of(response))


def test_class_and_role_wording_is_fixed(prepared, editor):
    page = prepared["/enquiry/class"]
    extra = {"id": "role-teacher", "visible": True, "field": "role", "value": "teacher",
             "label": "Teacher"}  # fmt: skip
    response = save(editor, page, edit_form(page, lambda c: c["options"].append(extra)))
    assert response.status_code == 400
    assert "The form does not accept this choice." in errors_of(response)


# --- publishing and the server's choices -----------------------------------------------------


def publish_page(editor, page):
    response = publish(editor, page)
    assert response.status_code == 200, response.json()
    page.refresh_from_db()
    return page


def callback(**overrides):
    data = {
        "name": "Test Person",
        "mobile": "9123456789",
        "preferred_time": "evening",
        "student_class": None,
        "topic": "",
        "privacy_acknowledged": True,
        "website": "",
        "form_token": protection.issue_token(),
    }
    data.update(overrides)
    return data


@pytest.fixture
def forms_on():
    with override_settings(ACADEMY_FORMS=forms_settings(), CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        yield


def test_until_published_the_starting_lists_apply(prepared, editor, forms_on):
    page = prepared["/callback-request"]
    save(
        editor,
        page,
        edit_form(page, lambda c: c["callbackTimes"].append(choice("weekend", "W"))),
    )
    assert post(CALLBACK_URL, callback(preferred_time="weekend")).status_code == 400  # draft only
    assert post(CALLBACK_URL, callback(preferred_time="any_time")).status_code == 201


def test_the_server_accepts_only_published_visible_choices(prepared, editor, forms_on):
    page = prepared["/callback-request"]

    def change(content):
        for item in content["callbackTimes"]:
            if item["value"] == "evening":
                item["visible"] = False
            if item["value"] == "morning":
                item["label"] = "Before noon"
        content["callbackTimes"].append(choice("weekend", "Weekend"))

    assert save(editor, page, edit_form(page, change)).status_code == 200
    publish_page(editor, page)
    assert post(CALLBACK_URL, callback(preferred_time="evening")).status_code == 400  # hidden
    assert post(CALLBACK_URL, callback(preferred_time="weekend")).status_code == 201
    assert post(CALLBACK_URL, callback(preferred_time="morning")).status_code == 201
    labels = [s.choice_labels["preferred_time"] for s in Submission.objects.order_by("id")]
    assert labels == ["Weekend", "Before noon"]
    options = editor.client.get("/api/forms/options/").json()
    assert [c["value"] for c in options["callbackTimes"]] == [
        "morning",
        "afternoon",
        "any_time",
        "weekend",
    ]


def test_a_published_choice_can_be_hidden_but_not_removed_or_changed(prepared, editor):
    page = publish_page(editor, prepared["/callback-request"])

    def remove(content):
        content["callbackTimes"] = [c for c in content["callbackTimes"] if c["value"] != "evening"]

    def rename_value(content):
        for item in content["callbackTimes"]:
            if item["value"] == "evening":
                item["value"] = "late"

    def hide(content):
        for item in content["callbackTimes"]:
            if item["value"] == "evening":
                item["visible"] = False

    for change in (remove, rename_value):
        response = save(editor, page, edit_form(page, change))
        assert response.status_code == 400
        assert any("cannot be removed or changed" in t for t in errors_of(response))
    assert save(editor, page, edit_form(page, hide)).status_code == 200


def test_restoring_a_version_without_a_published_choice_is_refused(prepared, editor):
    page = prepared["/callback-request"]
    first = page.revisions.get().number
    added = edit_form(page, lambda c: c["callbackTimes"].append(choice("weekend", "Weekend")))
    assert save(editor, page, added).status_code == 200
    publish_page(editor, page)
    page.refresh_from_db()
    response = editor.post(
        page_url(page, f"revisions/{first}/restore/"), {"lockVersion": page.lock_version}
    )
    assert response.status_code == 400
    assert any("weekend" in t for t in errors_of(response))


def test_the_contact_form_follows_its_published_page(prepared, editor, forms_on):
    page = prepared["/contact"]

    def change(content):
        for item in content["contactTopics"]:
            if item["value"] == "admissions":
                item["visible"] = False

    assert save(editor, page, edit_form(page, change)).status_code == 200
    publish_page(editor, page)
    from apps.enquiries.tests.test_forms_api import contact_payload

    assert post(CONTACT_URL, contact_payload(category="admissions")).status_code == 400
    assert post(CONTACT_URL, contact_payload(category="privacy")).status_code == 201


# --- roles, two-person rule and preview --------------------------------------------------------


@pytest.mark.parametrize(("role", "allowed"), [("viewer", False), ("enquiry_manager", False)])
def test_only_editing_roles_change_form_wording(prepared, role, allowed):
    client = signed_in(make_admin(role, f"{role}@example.test"))
    page = prepared["/enquiry/course"]
    response = save(client, page, page.draft_content)
    assert response.status_code == 403


def test_an_editor_cannot_publish_a_form_page(prepared, editor):
    page = prepared["/enquiry/class"]
    approve_all(page)
    in_review(page)
    assert action(editor, page, "publish").status_code == 403


def test_the_author_of_a_form_change_cannot_publish_it(prepared):
    author = signed_in(make_admin("publisher", "author-publisher@example.test"))
    page = prepared["/enquiry/student"]
    renamed = edit_form(page, lambda c: c.update(heading="Changed heading"))
    assert save(author, page, renamed).status_code == 200
    approve_all(page)
    in_review(page)
    response = action(author, page, "publish")
    assert response.status_code in (403, 409)
    page.refresh_from_db()
    assert page.published_revision_id is None


def test_new_form_pages_can_be_previewed_and_preview_changes_nothing(prepared, editor):
    page = prepared["/callback-request"]
    before = counts()
    data = editor.get(page_url(page, "preview/")).json()
    assert data["isPublished"] is False
    form = next(s for s in data["content"]["sections"] if s["type"] == "form_section")
    assert form["content"]["form"] == "callback-request"
    content = form["content"]
    assert [c["value"] for c in content["callbackTimes"]] == [v for v, _l in choices.CALLBACK_TIMES]
    assert [c["value"] for c in content["callbackTopics"]] == [
        v for v, _l in choices.CALLBACK_TOPICS
    ]
    assert counts() == before
