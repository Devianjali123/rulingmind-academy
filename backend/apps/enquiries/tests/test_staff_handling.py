"""Stage 4B-1: the enquiry-handling tables, their database rules, the role
permissions and the migration guards.

Runs only on the protected test database (conftest.py / config.settings.test).
Migration tests move the test database backwards and forwards and always
finish fully migrated.
"""

from __future__ import annotations

import pytest
from django.apps import apps as global_apps
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.state import ProjectState
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.models import User
from apps.adminconsole.tests.helpers import make_admin
from apps.enquiries import protection, storage
from apps.enquiries.models import (
    EnquiryEvent,
    EnquiryEventKind,
    EnquiryNote,
    Form,
    Submission,
    SubmissionStatus,
)

from .test_database_rules import _raw_insert

TABLE = "enquiries_submission"
NEW_TABLES = {"enquiries_enquirynote", "enquiries_enquiryevent"}
NEW_COLUMNS = {"assigned_to_id", "duplicate_of_id", "lock_version"}
ENQUIRY_PERMS = {roles.VIEW_ENQUIRIES, roles.CHANGE_ENQUIRIES, roles.DELETE_ENQUIRIES}
LATEST = "0008_submission_extra_answers"


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _columns(table: str = TABLE) -> set[str]:
    with connection.cursor() as cursor:
        return {c.name for c in connection.introspection.get_table_description(cursor, table)}


def _query(sql: str, params: list | None = None) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params or [])
        return cursor.fetchall()


def _applied(name: str) -> bool:
    return bool(
        _query("SELECT 1 FROM django_migrations WHERE app = 'enquiries' AND name = %s", [name])
    )


def _raw_delete_all() -> None:
    with connection.cursor() as cursor:
        if "duplicate_of_id" in _columns():  # clear links between enquiries first
            cursor.execute(f"UPDATE {TABLE} SET duplicate_of_id = NULL")  # noqa: S608
        for table in (
            "enquiries_privacyrequest",
            "enquiries_enquirynote",
            "enquiries_enquiryevent",
            TABLE,
        ):
            if table in _tables():
                cursor.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names


def _submission(**extra) -> Submission:
    return storage.save_submission(
        Submission(
            form=Form.CALLBACK_REQUEST,
            name="Test Person",
            privacy_acknowledged_at=timezone.now(),
            privacy_notice_version="test",
            **extra,
        ),
        protection.issue_token(),
    )


def _staff(email: str, role: roles.Role) -> User:
    user = make_admin(role.key, email=email, mfa=False)
    return User.objects.get(pk=user.pk)  # fresh: no permission cache


def _group_permissions() -> dict[str, set[str]]:
    return {
        group.name: {
            f"{p.content_type.app_label}.{p.codename}"
            for p in group.permissions.select_related("content_type")
        }
        for group in Group.objects.filter(name__in=roles.ROLES_BY_NAME)
    }


# --- the tables as MySQL sees them -------------------------------------------------------------


@pytest.mark.django_db
def test_new_tables_and_columns_exist_and_start_empty():
    assert NEW_TABLES <= _tables()
    assert NEW_COLUMNS <= _columns()
    for table in sorted(NEW_TABLES):
        assert _query(f"SELECT COUNT(*) FROM {table}")[0][0] == 0  # noqa: S608 - fixed names


@pytest.mark.django_db
def test_lock_version_has_a_database_default_of_one():
    # A row inserted without the new columns (as the 4A-2 tests do) is valid.
    _raw_insert("a" * 64, reference="MSG-RAWLOCK1")
    row = _query(
        f"SELECT lock_version, assigned_to_id, duplicate_of_id FROM {TABLE}"  # noqa: S608
        " WHERE reference = 'MSG-RAWLOCK1'"
    )
    assert list(row) == [(1, None, None)]


@pytest.mark.django_db
def test_duplicate_lookup_indexes_exist():
    rows = _query(
        "SELECT INDEX_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.STATISTICS"
        " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
        [TABLE],
    )
    assert ("enquiries_sub_mobile_idx", "mobile") in rows
    assert ("enquiries_sub_email_idx", "email") in rows


@pytest.mark.django_db
def test_check_constraints_are_present():
    names = {
        row[0]
        for row in _query(
            "SELECT CONSTRAINT_NAME FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS"
            " WHERE TABLE_SCHEMA = DATABASE() AND CONSTRAINT_TYPE = 'CHECK'"
        )
    }
    assert {"enquiries_note_body_not_blank", "enquiries_event_kind_valid"} <= names


@pytest.mark.django_db
def test_the_database_rejects_a_blank_note():
    enquiry = _submission()
    with pytest.raises(IntegrityError), transaction.atomic():
        EnquiryNote.objects.create(submission=enquiry, body="")
    assert EnquiryNote.objects.count() == 0


@pytest.mark.django_db
def test_the_database_rejects_an_unknown_event_kind():
    enquiry = _submission()
    with pytest.raises(IntegrityError), transaction.atomic():
        EnquiryEvent.objects.create(submission=enquiry, kind="deleted")
    assert EnquiryEvent.objects.count() == 0


@pytest.mark.django_db
def test_new_enquiries_start_unhandled():
    enquiry = _submission()
    enquiry.refresh_from_db()
    assert enquiry.status == SubmissionStatus.NEW
    assert enquiry.assigned_to is None and enquiry.duplicate_of is None
    assert enquiry.lock_version == 1


@pytest.mark.django_db
def test_statuses_are_unchanged():
    assert SubmissionStatus.values == ["new", "in_progress", "closed"]  # decision E3


# --- add-only notes and history ----------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "make",
    [
        lambda e: EnquiryNote.objects.create(submission=e, body="Called back."),
        lambda e: EnquiryEvent.objects.create(
            submission=e, kind=EnquiryEventKind.STATUS_CHANGED, from_value="new", to_value="closed"
        ),
    ],
    ids=["note", "event"],
)
def test_notes_and_history_are_add_only(make):
    row = make(_submission())
    with pytest.raises(RuntimeError, match="cannot be changed"):
        row.save()
    with pytest.raises(RuntimeError, match="cannot be deleted"):
        row.delete()
    assert type(row).objects.count() == 1


@pytest.mark.django_db
def test_notes_and_history_go_only_with_their_enquiry():
    keep, other = _submission(), _submission()
    for enquiry in (keep, other):
        EnquiryNote.objects.create(submission=enquiry, body="Note.")
        EnquiryEvent.objects.create(submission=enquiry, kind=EnquiryEventKind.NOTE_ADDED)
    Submission.objects.filter(pk=other.pk).delete()
    assert list(EnquiryNote.objects.values_list("submission", flat=True)) == [keep.pk]
    assert list(EnquiryEvent.objects.values_list("submission", flat=True)) == [keep.pk]


@pytest.mark.django_db
def test_removing_a_staff_account_unassigns_and_keeps_the_author_name():
    manager = _staff("manager@example.test", roles.ENQUIRY_MANAGER)
    enquiry = _submission()
    Submission.objects.filter(pk=enquiry.pk).update(assigned_to=manager)
    note = EnquiryNote.objects.create(
        submission=enquiry, author=manager, author_email=manager.email, body="Note."
    )
    manager.delete()
    enquiry.refresh_from_db()
    note = EnquiryNote.objects.get(pk=note.pk)
    assert enquiry.assigned_to is None
    assert note.author is None and note.author_email == "manager@example.test"


@pytest.mark.django_db
def test_a_duplicate_link_never_deletes_either_enquiry():
    first, second = _submission(), _submission()
    Submission.objects.filter(pk=second.pk).update(duplicate_of=first)
    Submission.objects.filter(pk=first.pk).delete()
    second.refresh_from_db()
    assert second.duplicate_of is None  # the link is cleared, the enquiry stays


# --- permissions (decisions E1, E2) ------------------------------------------------------------


@pytest.mark.django_db
def test_group_permissions_match_the_fixed_role_table():
    assert _group_permissions() == {r.name: set(r.permissions) for r in roles.ROLES}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (roles.SUPER_ADMIN, ENQUIRY_PERMS),
        (roles.ENQUIRY_MANAGER, {roles.VIEW_ENQUIRIES, roles.CHANGE_ENQUIRIES}),
        (roles.PUBLISHER, set()),
        (roles.EDITOR, set()),
        (roles.VIEWER, set()),
    ],
    ids=lambda v: v.key if isinstance(v, roles.Role) else None,
)
def test_who_holds_enquiry_permissions(role, expected):
    user = _staff(f"{role.key}@example.test", role)
    assert {p for p in ENQUIRY_PERMS if user.has_perm(p)} == expected


@pytest.mark.django_db
def test_no_add_permission_is_granted_and_no_new_permission_exists():
    granted = {p for perms in _group_permissions().values() for p in perms}
    assert "enquiries.add_submission" not in granted  # enquiries come only from the forms
    assert set(
        Permission.objects.filter(content_type__app_label="enquiries").values_list(
            "codename", flat=True
        )
    ) == {"add_submission", "change_submission", "delete_submission", "view_submission"}


@pytest.mark.django_db
def test_a_user_without_a_role_or_inactive_has_no_enquiry_access():
    manager = _staff("gone@example.test", roles.ENQUIRY_MANAGER)
    manager.is_active = False
    manager.save(update_fields=["is_active"])
    manager = User.objects.get(pk=manager.pk)
    assert not manager.has_perm(roles.VIEW_ENQUIRIES)
    plain = User.objects.create_user(email="plain@example.test", password="x")
    assert not plain.has_perm(roles.VIEW_ENQUIRIES)


# --- models and migrations agree; system checks ------------------------------------------------


@pytest.mark.django_db
def test_no_model_change_is_missing_a_migration():
    loader = MigrationLoader(None, ignore_no_migrations=True)
    changes = MigrationAutodetector(
        loader.project_state(), ProjectState.from_apps(global_apps)
    ).changes(graph=loader.graph)
    assert changes == {}


@pytest.mark.django_db
def test_system_checks_pass():
    call_command("check", "--fail-level", "WARNING", verbosity=0)


# --- migration guards (test database only) -----------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_rollback_to_4a_and_reapply():
    expected = _group_permissions()
    try:
        call_command("migrate", "enquiries", "0005", verbosity=0)
        assert not ENQUIRY_PERMS & {p for v in _group_permissions().values() for p in v}
        call_command("migrate", "enquiries", "0004", verbosity=0)
        assert not NEW_TABLES & _tables()
        call_command("migrate", "enquiries", "0003", verbosity=0)
        assert TABLE in _tables() and not NEW_COLUMNS & _columns()
        assert not _applied("0004_staff_handling")
    finally:
        call_command("migrate", verbosity=0)
    assert NEW_TABLES <= _tables() and NEW_COLUMNS <= _columns()
    assert _group_permissions() == expected
    assert _applied(LATEST)


@pytest.mark.django_db(transaction=True)
def test_forward_migration_refuses_a_table_holding_enquiries():
    try:
        call_command("migrate", "enquiries", "0003", verbosity=0)
        _raw_insert("b" * 64, reference="MSG-GUARD001")  # a 0003-shaped row
        with pytest.raises(RuntimeError, match="enquiries.0004 stopped"):
            call_command("migrate", "enquiries", "0004", verbosity=0)
        assert not NEW_COLUMNS & _columns()  # nothing changed
        assert not _applied("0004_staff_handling")
        assert _query(f"SELECT COUNT(*) FROM {TABLE}")[0][0] == 1  # noqa: S608 - the row stays
    finally:
        _raw_delete_all()
        call_command("migrate", verbosity=0)
    assert _applied(LATEST)


@pytest.mark.django_db(transaction=True)
def test_rollback_never_drops_notes_or_history():
    enquiry = _submission()
    EnquiryNote.objects.create(submission=enquiry, body="Keep me.")
    try:
        with pytest.raises(RuntimeError, match="Rollback of enquiries.0005 stopped"):
            call_command("migrate", "enquiries", "0004", verbosity=0)
        assert NEW_TABLES <= _tables()
        assert _applied("0005_notes_and_history")
        assert EnquiryNote.objects.count() == 1
    finally:
        _raw_delete_all()
        call_command("migrate", verbosity=0)
    assert _applied(LATEST)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("work", ["assigned", "duplicate", "changed"])
def test_rollback_never_loses_staff_handling(work):
    first = _submission()
    if work == "assigned":
        user = User.objects.create_user(email="assignee@example.test", password="x")
        Submission.objects.filter(pk=first.pk).update(assigned_to=user)
    elif work == "duplicate":
        Submission.objects.filter(pk=_submission().pk).update(duplicate_of=first)
    else:
        Submission.objects.filter(pk=first.pk).update(lock_version=2)
    try:
        with pytest.raises(RuntimeError, match="Rollback of enquiries.0004 stopped"):
            call_command("migrate", "enquiries", "0003", verbosity=0)
        assert NEW_COLUMNS <= _columns()  # columns kept
        assert _applied("0004_staff_handling")
    finally:
        _raw_delete_all()
        call_command("migrate", verbosity=0)
    assert _applied(LATEST) and NEW_TABLES <= _tables()


@pytest.mark.django_db(transaction=True)
def test_unhandled_enquiries_survive_a_rollback_of_the_staff_fields():
    _submission()
    try:
        call_command("migrate", "enquiries", "0003", verbosity=0)
        assert _query(f"SELECT COUNT(*) FROM {TABLE}")[0][0] == 1  # noqa: S608
        assert not NEW_COLUMNS & _columns()
    finally:
        _raw_delete_all()
        call_command("migrate", verbosity=0)
    assert _applied(LATEST)


def test_the_migration_plan_ends_at_the_new_migrations():
    leaves = [n for n in MigrationLoader(None).graph.leaf_nodes() if n[0] == "enquiries"]
    assert leaves == [("enquiries", LATEST)]
