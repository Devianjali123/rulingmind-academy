"""Stage 4A-2: what MySQL itself enforces, the migration guards, and privacy.

Runs only on the protected test database (conftest.py). Migration tests move
the test database backwards and forwards and always finish fully migrated.
"""

from __future__ import annotations

import logging

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import override_settings
from django.utils import timezone

from apps.enquiries import protection, storage
from apps.enquiries.models import Form, Submission

from .test_forms_api import (
    CONTACT_URL,
    ENQUIRY_URL,
    ORIGIN,
    contact_payload,
    enquiry_payload,
    forms_settings,
    post,
)

TABLE = "enquiries_submission"
OLD_TABLES = {"enquiries_enquiry", "enquiries_contactmessage"}


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _query(sql: str, params: list) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def _applied(name: str) -> bool:
    return bool(
        _query("SELECT 1 FROM django_migrations WHERE app = 'enquiries' AND name = %s", [name])
    )


def _raw_insert(token_hash: object, reference: str = "MSG-RAWTEST1") -> None:
    now = timezone.now()
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO {TABLE} (reference, form, status, name, role, mobile, email,"  # noqa: S608
            " student_name, programme, board, subject, course, topic, preferred_time,"
            " message, choice_labels, guardian_confirmed, form_version,"
            " privacy_acknowledged_at, privacy_notice_version, form_token_hash, created_at)"
            " VALUES (%s, 'contact', 'new', 'Test', '', '', '', '', '', '', '', '', '', '',"
            " '', '{}', 0, '', %s, 'test', %s, %s)",
            [reference, now, token_hash, now],
        )


# --- the table as MySQL sees it ---------------------------------------------------------------


@pytest.mark.django_db
def test_old_tables_are_gone_and_the_new_one_exists():
    assert TABLE in _tables()
    assert not OLD_TABLES & _tables()


@pytest.mark.django_db
def test_token_hash_column_is_ascii_64_characters_not_null():
    [(charset, collation, length, nullable)] = _query(
        "SELECT CHARACTER_SET_NAME, COLLATION_NAME, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE"
        " FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE()"
        " AND TABLE_NAME = %s AND COLUMN_NAME = 'form_token_hash'",
        [TABLE],
    )
    assert (charset, collation, length, nullable) == ("ascii", "ascii_bin", 64, "NO")


@pytest.mark.django_db
def test_token_hash_has_a_unique_index_of_its_own():
    rows = _query(
        "SELECT INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX FROM INFORMATION_SCHEMA.STATISTICS"
        " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = 'form_token_hash'",
        [TABLE],
    )
    assert ("enquiries_submission_token_uniq", 0, 1) in rows
    columns = _query(
        "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA = DATABASE()"
        " AND TABLE_NAME = %s AND INDEX_NAME = 'enquiries_submission_token_uniq'",
        [TABLE],
    )
    assert list(columns) == [("form_token_hash",)]  # unique on the hash alone


@pytest.mark.django_db
def test_hex_check_constraint_is_present():
    rows = _query(
        "SELECT CONSTRAINT_TYPE, ENFORCED FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS"
        " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s"
        " AND CONSTRAINT_NAME = 'enquiries_submission_token_hex64'",
        [TABLE],
    )
    assert list(rows) == [("CHECK", "YES")]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        "A" * 64,  # upper case is not what token_hash() writes
        "g" * 64,
        "a" * 63,
        "a" * 63 + " ",
    ],
)
def test_the_database_rejects_a_malformed_token_hash(bad):
    with pytest.raises(IntegrityError):
        _raw_insert(bad)
    assert Submission.objects.count() == 0


@pytest.mark.django_db
def test_the_database_rejects_a_second_row_with_the_same_hash():
    digest = storage.token_hash(protection.issue_token())
    _raw_insert(digest, "MSG-RAWTEST1")
    with pytest.raises(IntegrityError):
        _raw_insert(digest, "MSG-RAWTEST2")  # bypasses all application code
    assert Submission.objects.count() == 1


# --- privacy ---------------------------------------------------------------------------------


@pytest.mark.django_db
def test_only_a_plain_sha256_of_the_token_is_stored():
    token = protection.issue_token()
    with override_settings(ACADEMY_FORMS=forms_settings(), CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        assert post(ENQUIRY_URL, enquiry_payload(form_token=token)).status_code == 201
    row = Submission.objects.get()
    assert row.form == Form.PARENT_ENQUIRY and row.reference.startswith("PAR-")
    assert row.form_token_hash == storage.token_hash(token)
    assert len(row.form_token_hash) == 64 and token not in str(Submission.objects.values().get())


@pytest.mark.django_db
def test_logs_hold_no_form_values_token_hash_or_address(caplog):
    address = "203.0.113.77"
    token = protection.issue_token()
    payload = contact_payload(form_token=token, message="Very private words.")
    caplog.set_level(logging.DEBUG)
    with override_settings(ACADEMY_FORMS=forms_settings(), CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        saved = post(CONTACT_URL, payload, REMOTE_ADDR=address)
        duplicate = post(CONTACT_URL, payload, REMOTE_ADDR=address)
    assert (saved.status_code, duplicate.status_code) == (201, 409)
    logged = caplog.text
    reference = saved.json()["reference"]
    for secret in (
        token,
        storage.token_hash(token),
        address,
        "Very private words.",
        "person.test@example.com",
        "Test Person",
        reference,
    ):
        assert secret not in logged


# --- migration guards (test database only) --------------------------------------------------


def _old_model(name: str):
    executor = MigrationExecutor(connection)
    state = executor.loader.project_state(("enquiries", "0002_submission"))
    return state.apps.get_model("enquiries", name)


def _add_old_contact_row() -> None:
    _old_model("ContactMessage").objects.create(
        reference="MSG-OLDROW01",
        privacy_acknowledged_at=timezone.now(),
        privacy_notice_version="test",
        name="Test",
        role="other",
        email="old.test@example.com",
        category="general",
    )


@pytest.mark.django_db(transaction=True)
def test_full_rollback_and_reapply():
    try:
        call_command("migrate", "enquiries", "0002", verbosity=0)
        assert {TABLE} | OLD_TABLES <= _tables()
        call_command("migrate", "enquiries", "0001", verbosity=0)
        assert OLD_TABLES <= _tables() and TABLE not in _tables()
    finally:
        call_command("migrate", verbosity=0)
    assert TABLE in _tables() and not OLD_TABLES & _tables()


@pytest.mark.django_db(transaction=True)
def test_old_tables_are_not_removed_while_they_hold_rows():
    try:
        call_command("migrate", "enquiries", "0002", verbosity=0)
        _add_old_contact_row()
        with pytest.raises(RuntimeError, match="enquiries.0003 stopped"):
            call_command("migrate", "enquiries", "0003", verbosity=0)
        assert OLD_TABLES <= _tables()  # nothing removed
        assert not _applied("0003_remove_old_tables")
        assert _old_model("ContactMessage").objects.count() == 1
    finally:
        _old_model("ContactMessage").objects.all().delete()
        call_command("migrate", verbosity=0)
    assert not OLD_TABLES & _tables()


@pytest.mark.django_db(transaction=True)
def test_new_table_is_not_created_while_old_tables_hold_rows():
    try:
        call_command("migrate", "enquiries", "0001", verbosity=0)
        _add_old_contact_row()
        with pytest.raises(RuntimeError, match="enquiries.0002 stopped"):
            call_command("migrate", "enquiries", "0002", verbosity=0)
        assert TABLE not in _tables()  # nothing created
        assert not _applied("0002_submission")
    finally:
        _old_model("ContactMessage").objects.all().delete()
        call_command("migrate", verbosity=0)


@pytest.mark.django_db(transaction=True)
def test_rollback_never_drops_a_table_holding_submissions():
    storage.save_submission(
        Submission(
            form=Form.CALLBACK_REQUEST,
            name="Test Person",
            privacy_acknowledged_at=timezone.now(),
            privacy_notice_version="test",
        ),
        protection.issue_token(),
    )
    try:
        with pytest.raises(RuntimeError, match="Rollback of enquiries.0002 stopped"):
            call_command("migrate", "enquiries", "0001", verbosity=0)
        assert TABLE in _tables()
        assert _applied("0002_submission")
        assert Submission.objects.count() == 1  # the row survived
    finally:
        # Raw SQL: the table is now at its 0003 shape (0004-0006 were rolled
        # back before the 0002 guard stopped), which the current model is not.
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM {TABLE}")  # noqa: S608 - fixed name
        call_command("migrate", verbosity=0)
    assert TABLE in _tables() and not OLD_TABLES & _tables()
