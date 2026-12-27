"""Form Field Manager FM-2: the server accepts, checks and stores answers to the
published additional fields; the migration adds two columns and never loses answers.

Synthetic data only, in the guarded test database. Pages are published straight in
the test database (no real page is ever published).
"""

from __future__ import annotations

import json

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from rest_framework.test import APIClient

from apps.cms.form_fields import CORE_PARTS
from apps.cms.form_wording import FORM_FIELDS
from apps.cms.models import Page, checksum
from apps.cms.tests.test_public_api import live
from apps.enquiries import fields_runtime, protection
from apps.enquiries.models import Submission

from .test_forms_api import ORIGIN, forms_settings, post
from .test_six_forms import URL, payload

pytestmark = pytest.mark.django_db

FORM = "class-enquiry"
SECRET = "Distinctive answer 9K3Z"
LINKS = "Please include no more than two links."


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def enabled():
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES={"burst": "1000/min", "sustained": "1000/hour"}),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        yield


def core(form=FORM, off=()):
    return [
        {"id": f"c-{n.replace('_', '-')}", "field": n, "type": "core",
         "group": CORE_PARTS[form][n], "visible": n not in off}
        for n in FORM_FIELDS[form]
    ]  # fmt: skip


def extra(key, kind, label, *, required=False, visible=True, **more):
    return {"id": key.replace("_", "-"), "field": key, "type": kind, "group": "class",
            "label": label, "required": required, "visible": visible, **more}  # fmt: skip


EXTRAS = [
    extra("x_school", "text", "School name", required=True, maxLength=50, minLength=2),
    extra("x_notes", "textarea", "Anything else", maxLength=300),
    extra("x_email2", "email", "Second email"),
    extra("x_phone2", "phone", "Second mobile number"),
    extra("x_children", "number", "Number of children", min=1, max=10),
    extra(
        "x_heard",
        "select",
        "How did you hear about us",
        choices=[
            {"id": "o-friend", "value": "friend", "label": "From a friend", "visible": True},
            {"id": "o-web", "value": "web", "label": "On the web", "visible": False},
        ],
    ),
    extra("x_old", "text", "Switched off", visible=False, maxLength=20),
]


def document(items, form=FORM) -> dict:
    return {"sections": [{"id": "form", "type": "form_section", "visible": True,
                          "content": {"form": form, "fields": items}}]}  # fmt: skip


def form_page(items, form=FORM, path="/enquiry/class") -> Page:
    """A form page whose published version holds ``items`` (test database only)."""
    doc = document(items, form)
    page = Page.objects.create(path=path, kind=Page.Kind.FORM, title="Synthetic form",
                               draft_content=doc, draft_checksum=checksum(doc))  # fmt: skip
    return live(page)


def answers(**overrides) -> dict:
    data = {
        "x_school": "Test School",
        "x_notes": "",
        "x_email2": "Second.Test@Example.com",
        "x_phone2": "98765 43210",
        "x_children": "2",
        "x_heard": "friend",
    }
    data.update(overrides)
    return payload("class", **data)


def send(data):
    return post(URL["class"], data)


def errors(response) -> dict:
    return response.json()["errors"]


# --- without a published field list nothing changes ------------------------------------------


def test_without_a_published_list_the_form_is_as_before(enabled):
    response = send(payload("class", x_school="Ignored"))
    assert response.status_code == 201, response.json()
    row = Submission.objects.get()
    assert row.extra_answers == {} and row.field_set == ""


def test_a_draft_only_list_is_ignored(enabled):
    doc = document([*core(), *EXTRAS])
    Page.objects.create(path="/enquiry/class", kind=Page.Kind.FORM, title="Draft only",
                        draft_content=doc, draft_checksum=checksum(doc))  # fmt: skip
    assert send(payload("class")).status_code == 201  # x_school is required only once published
    assert Submission.objects.get().extra_answers == {}


def test_a_published_page_without_a_list_is_as_before(enabled):
    form_page(None)
    assert fields_runtime.published(FORM) == fields_runtime.NONE
    assert send(payload("class")).status_code == 201


# --- published additional fields -------------------------------------------------------------


def test_answers_are_stored_with_their_label_and_type(enabled):
    page = form_page([*core(), *EXTRAS])
    response = send(answers())
    assert response.status_code == 201, response.json()
    row = Submission.objects.get()
    assert row.field_set == f"p{page.pk}-r{page.published_revision.number}"
    assert row.extra_answers == {
        "x_school": {"label": "School name", "type": "text", "required": True,
                     "value": "Test School"},
        "x_email2": {"label": "Second email", "type": "email", "required": False,
                     "value": "second.test@example.com"},
        "x_phone2": {"label": "Second mobile number", "type": "phone", "required": False,
                     "value": "+919876543210"},
        "x_children": {"label": "Number of children", "type": "number", "required": False,
                       "value": 2},
        "x_heard": {"label": "How did you hear about us", "type": "select", "required": False,
                    "value": "friend", "choiceLabel": "From a friend"},
    }  # fmt: skip


def test_empty_optional_answers_are_not_stored(enabled):
    form_page([*core(), *EXTRAS])
    data = answers(x_email2="", x_phone2="", x_children="", x_heard="")
    del data["x_notes"]
    assert send(data).status_code == 201
    assert set(Submission.objects.get().extra_answers) == {"x_school"}


def test_a_required_answer_is_required(enabled):
    form_page([*core(), *EXTRAS])
    for missing in ({"x_school": ""}, {"x_school": "   "}):
        response = send(answers(**missing))
        assert response.status_code == 400
        assert errors(response) == {"x_school": ["This field is required."]}
    data = answers()
    del data["x_school"]
    assert errors(send(data)) == {"x_school": ["This field is required."]}
    assert not Submission.objects.exists()


@pytest.mark.parametrize(
    ("overrides", "key", "message"),
    [
        ({"x_school": "A" * 51}, "x_school", "Use no more than 50 characters."),
        ({"x_school": "A"}, "x_school", "Write at least 2 characters."),
        ({"x_school": ["Test"]}, "x_school", "Enter text."),
        ({"x_notes": "A" * 301}, "x_notes", "Use no more than 300 characters."),
        ({"x_notes": "http://a www.b https://c"}, "x_notes", LINKS),
        ({"x_email2": "not-an-email"}, "x_email2", "Enter a valid email address."),
        ({"x_email2": "a@" + "b" * 260 + ".com"}, "x_email2", "Enter a valid email address."),
        ({"x_phone2": "12345"}, "x_phone2", "Enter a valid 10-digit Indian mobile number."),
        ({"x_phone2": 9876543210}, "x_phone2", "Enter a valid 10-digit Indian mobile number."),
        ({"x_children": "1.5"}, "x_children", "Enter a whole number."),
        ({"x_children": "abc"}, "x_children", "Enter a whole number."),
        ({"x_children": "٣"}, "x_children", "Enter a whole number."),
        ({"x_children": True}, "x_children", "Enter a whole number."),
        ({"x_children": 2.0}, "x_children", "Enter a whole number."),
        ({"x_children": "11"}, "x_children", "Enter a number from 1 to 10."),
        ({"x_children": 0}, "x_children", "Enter a number from 1 to 10."),
        ({"x_heard": "web"}, "x_heard", "Select a valid option."),
        ({"x_heard": "other"}, "x_heard", "Select a valid option."),
        ({"x_heard": 1}, "x_heard", "Select a valid option."),
    ],
)  # fmt: skip
def test_each_type_is_checked(enabled, overrides, key, message):
    form_page([*core(), *EXTRAS])
    response = send(answers(**overrides))
    assert response.status_code == 400
    assert errors(response) == {key: [message]}
    assert not Submission.objects.exists()


def test_numbers_may_be_sent_as_numbers_or_digits(enabled):
    form_page([*core(), *EXTRAS])
    assert send(answers(x_children=10)).status_code == 201
    assert Submission.objects.get().extra_answers["x_children"]["value"] == 10


def test_text_is_cleaned_like_the_core_fields(enabled):
    form_page([*core(), *EXTRAS])
    assert (
        send(
            answers(x_school="  Test\u0007   School  ", x_notes="Line one\r\n\r\n\r\nTwo")
        ).status_code
        == 201
    )
    stored = Submission.objects.get().extra_answers
    assert stored["x_school"]["value"] == "Test School"
    assert stored["x_notes"]["value"] == "Line one\n\nTwo"


def test_core_and_additional_errors_are_reported_together(enabled):
    form_page([*core(), *EXTRAS])
    response = send(answers(mobile="123", x_school=""))
    assert response.status_code == 400
    assert set(errors(response)) == {"mobile", "x_school"}


def test_errors_never_repeat_the_answer(enabled):
    form_page([*core(), *EXTRAS])
    response = send(answers(x_school=SECRET * 5, x_email2=SECRET, x_heard=SECRET))
    assert response.status_code == 400
    assert SECRET not in json.dumps(response.json())


def test_unknown_switched_off_and_unpublished_fields_are_ignored(enabled):
    form_page([*core(), *EXTRAS])
    data = answers(x_old="Sent anyway", x_unknown="Ignored", x_school="Test School")
    assert send(data).status_code == 201
    stored = Submission.objects.get().extra_answers
    assert "x_old" not in stored and "x_unknown" not in stored


def test_a_switched_off_optional_core_field_is_never_stored(enabled):
    form_page(core(off=("email",)))
    assert send(payload("class", email="person.test@example.com")).status_code == 201
    row = Submission.objects.get()
    assert row.email == ""
    assert row.extra_answers == {} and row.field_set.startswith("p")


def test_later_changes_never_alter_a_saved_answer(enabled):
    page = form_page([*core(), *EXTRAS])
    assert send(answers()).status_code == 201
    first = Submission.objects.get()
    saved = first.extra_answers
    renamed = [*core(), {**EXTRAS[0], "label": "Renamed", "visible": False}, *EXTRAS[1:]]
    live(page, document(renamed))
    first.refresh_from_db()
    assert first.extra_answers == saved
    assert send(answers()).status_code == 201
    second = Submission.objects.exclude(pk=first.pk).get()
    assert "x_school" not in second.extra_answers  # switched off now
    assert second.field_set != first.field_set


def test_only_the_first_published_page_of_a_form_counts(enabled):
    form_page([*core(), *EXTRAS])
    form_page(core(), path="/enquiry/class-copy")
    assert send(answers()).status_code == 201
    assert "x_school" in Submission.objects.get().extra_answers


# --- the protections still come first --------------------------------------------------------


def test_forms_off_still_refuses_first():
    form_page([*core(), *EXTRAS])
    response = post(URL["class"], answers())
    assert response.status_code == 503
    assert not Submission.objects.exists()


def test_spam_checks_still_come_first(enabled):
    form_page([*core(), *EXTRAS])
    assert send(answers(website="http://spam.example")).json()["status"] == "rejected"
    assert send(answers(form_token="bad")).json()["status"] == "rejected"
    assert not Submission.objects.exists()


def test_one_token_still_saves_one_row(enabled):
    form_page([*core(), *EXTRAS])
    data = answers(form_token=protection.issue_token())
    assert send(data).status_code == 201
    assert send(data).status_code == 409
    assert Submission.objects.count() == 1


def test_the_8_kb_limit_is_unchanged(enabled):
    form_page([*core(), *EXTRAS])
    assert protection.MAX_BODY_BYTES == 8 * 1024
    response = send(answers(x_notes="A" * (9 * 1024)))
    assert response.status_code == 413


def test_a_full_form_in_telugu_is_saved_or_refused_as_too_long(enabled):
    """Answers at the longest allowed lengths (1,500-character total), in Telugu (3 bytes a
    letter), sent as browsers send JSON. Within 8 KB it is saved; over it, the existing
    "too long" reply is given, never an error."""
    items = [*core(), extra("x_a", "textarea", "A", maxLength=1000),
             extra("x_b", "text", "B", maxLength=200), extra("x_c", "text", "C", maxLength=200),
             extra("x_d", "text", "D", maxLength=100)]  # fmt: skip
    form_page(items)
    telugu = "అ"
    results = {}
    for message in (500, 1000, 2000):
        cache.clear()
        data = payload("class", message=telugu * message, x_a=telugu * 1000, x_b=telugu * 200,
                       x_c=telugu * 200, x_d=telugu * 100)  # fmt: skip
        body = json.dumps(data, ensure_ascii=False).encode()
        response = APIClient().post(URL["class"], data=body, content_type="application/json",
                                    HTTP_ORIGIN=ORIGIN, HTTP_X_ACADEMY_FORM="1")  # fmt: skip
        expected = 201 if len(body) <= protection.MAX_BODY_BYTES else 413
        assert response.status_code == expected, (len(body), response.json())
        results[message] = (len(body), response.status_code)
    assert results[500][1] == 201  # a normal message with every additional field full fits
    assert results[2000][1] == 413  # the longest message plus full answers does not


# --- the migration (test database only) ------------------------------------------------------


def _columns() -> set[str]:
    with connection.cursor() as cursor:
        table = connection.introspection.get_table_description(cursor, "enquiries_submission")
        return {c.name for c in table}


def _applied(name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM django_migrations WHERE app = 'enquiries' AND name = %s", [name]
        )
        return cursor.fetchone()[0] == 1


def _submission() -> Submission:
    from django.utils import timezone

    return Submission.objects.create(
        reference="CLS-MIGR0001",
        form="class-enquiry",
        name="Test Person",
        privacy_acknowledged_at=timezone.now(),
        privacy_notice_version="test",
        form_token_hash="c" * 64,
    )


@pytest.mark.django_db(transaction=True)
def test_the_migration_adds_two_columns_and_can_be_reversed():
    assert {"extra_answers", "field_set"} <= _columns()
    row = _submission()
    try:
        call_command("migrate", "enquiries", "0007", verbosity=0)
        assert not {"extra_answers", "field_set"} & _columns()
        assert not _applied("0008_submission_extra_answers")
        call_command("migrate", "enquiries", verbosity=0)
        assert {"extra_answers", "field_set"} <= _columns()
        row.refresh_from_db()
        assert row.extra_answers == {} and row.field_set == ""  # existing rows: empty values
    finally:
        Submission.objects.all().delete()
        call_command("migrate", verbosity=0)
    assert _applied("0008_submission_extra_answers")


@pytest.mark.django_db(transaction=True)
def test_reversing_the_migration_never_loses_answers():
    row = _submission()
    Submission.objects.filter(pk=row.pk).update(
        extra_answers={"x_school": {"label": "School", "type": "text", "value": "Kept"}}
    )
    try:
        with pytest.raises(RuntimeError, match="Rollback of enquiries.0008 stopped"):
            call_command("migrate", "enquiries", "0007", verbosity=0)
        assert {"extra_answers", "field_set"} <= _columns()
        assert _applied("0008_submission_extra_answers")
        row.refresh_from_db()
        assert row.extra_answers["x_school"]["value"] == "Kept"
    finally:
        Submission.objects.all().delete()
        call_command("migrate", verbosity=0)


@pytest.mark.django_db
def test_rows_inserted_without_the_new_columns_get_their_database_defaults():
    from .test_database_rules import _raw_insert

    _raw_insert("d" * 64, "MSG-RAWDEF01")  # a row written without the two new columns
    row = Submission.objects.get(reference="MSG-RAWDEF01")
    assert row.extra_answers == {} and row.field_set == ""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COLUMN_NAME, COLUMN_DEFAULT, IS_NULLABLE FROM INFORMATION_SCHEMA.COLUMNS"
            " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'enquiries_submission'"
            " AND COLUMN_NAME IN ('extra_answers', 'field_set') ORDER BY COLUMN_NAME"
        )
        found = cursor.fetchall()
    assert [(name, nullable) for name, _default, nullable in found] == [
        ("extra_answers", "NO"),
        ("field_set", "NO"),
    ]
    assert found[0][1] is not None and "{}" in found[0][1]  # an expression default: '{}'
    assert found[1][1] == ""


@pytest.mark.django_db
def test_the_model_and_migration_0008_agree():
    from io import StringIO

    out = StringIO()
    call_command("makemigrations", "enquiries", "--check", "--dry-run", stdout=out)
    assert "No changes detected" in out.getvalue()
