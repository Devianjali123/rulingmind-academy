"""Phase 2A migrations: additive, empty, reversible.

Rehearses the documented rollback in the temporary test database:
    migrate media zero -> migrate cms zero -> migrate academics zero
then migrates forward again.
"""

from __future__ import annotations

import re

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.academics.models import Batch, Course, Subject
from apps.accounts import roles
from apps.accounts.models import User

PHASE2A_TABLES = {
    "cms_page",
    "cms_pagerevision",
    "cms_menu",
    "cms_menuitem",
    "cms_sitesetting",
    "cms_sitearea",
    "cms_sitearearevision",
    "academics_programme",
    "academics_classlevel",
    "academics_board",
    "academics_subject",
    "academics_offering",
    "academics_academicyear",
    "academics_deliverymode",
    "academics_course",
    "academics_batch",
    "academics_feeitem",
    "academics_academicrevision",
    "academics_classboard",
    "academics_classsubject",
    "academics_courseoffering",
}
CLASS_SETUP = {"academics_classboard", "academics_classsubject", "academics_courseoffering"}
MEDIA_TABLES = {"media_mediafolder", "media_mediaasset", "media_mediaversion"}
# What remains once the website apps are rolled back: the Phase 1 permissions
# plus the enquiry permissions (enquiries.0006 is not part of that rollback).
ENQUIRIES = {roles.VIEW_ENQUIRIES, roles.CHANGE_ENQUIRIES}
PHASE1_PERMISSIONS = {
    "Super Admin": {roles.CONSOLE, roles.MANAGE_USERS, roles.VIEW_ALL_AUDIT, *ENQUIRIES}
    | {roles.DELETE_ENQUIRIES},
    "Publisher": {roles.CONSOLE},
    "Editor": {roles.CONSOLE},
    "Enquiry Manager": {roles.CONSOLE, *ENQUIRIES},
    "Viewer": {roles.CONSOLE},
}


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _group_permissions() -> dict[str, set[str]]:
    return {
        group.name: {
            f"{p.content_type.app_label}.{p.codename}"
            for p in group.permissions.select_related("content_type")
        }
        for group in Group.objects.filter(name__in=roles.ROLES_BY_NAME)
    }


@pytest.mark.django_db
def test_new_tables_start_empty():
    assert PHASE2A_TABLES | MEDIA_TABLES <= _tables()
    with connection.cursor() as cursor:
        for table in sorted(PHASE2A_TABLES | MEDIA_TABLES):
            cursor.execute(f"SELECT COUNT(*) FROM {table}")  # noqa: S608 - fixed names
            assert cursor.fetchone()[0] == 0, table


@pytest.mark.django_db(transaction=True)
def test_phase2a_rollback_and_reapply():
    # Rebuild the role groups through their own migrations so this test does
    # not depend on test order (transactional tests flush data afterwards).
    call_command("migrate", "accounts", "0002", verbosity=0)
    call_command("migrate", verbosity=0)
    User.objects.create_user(email="keep@example.test", password="x")
    expected = {role.name: set(role.permissions) for role in roles.ROLES}
    assert _group_permissions() == expected
    try:
        call_command("migrate", "media", "zero", verbosity=0)
        assert not MEDIA_TABLES & _tables()
        call_command("migrate", "cms", "zero", verbosity=0)
        call_command("migrate", "academics", "zero", verbosity=0)
        assert not PHASE2A_TABLES & _tables()
        assert _group_permissions() == PHASE1_PERMISSIONS
        assert {"accounts_user", "audit_auditevent", "enquiries_submission"} <= _tables()
        assert User.objects.filter(email="keep@example.test").exists()
    finally:
        call_command("migrate", verbosity=0)
    assert PHASE2A_TABLES | MEDIA_TABLES <= _tables()
    assert _group_permissions() == expected


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("app", "before_name", "name", "new", "wider"),
    [
        ("cms", "0002", "0003_site_areas", {"cms_sitearea", "cms_sitearearevision"}, set()),
        ("academics", "0001", "0002_history", {"academics_academicrevision"}, set()),
        ("academics", "0002", "0003_class_setup", CLASS_SETUP, {"academics_batch"}),
    ],
)
def test_migration_only_adds_its_own_tables(app, before_name, name, new, wider):
    """Forward and back: new empty tables, and nothing else changes.
    ``wider``: tables that get a new column."""

    def state() -> dict[str, tuple]:
        found = {}
        with connection.cursor() as cursor:
            for table in sorted(_tables()):
                cursor.execute(f"SHOW CREATE TABLE {table}")
                schema = re.sub(r" AUTO_INCREMENT=\d+", "", cursor.fetchone()[1])
                cursor.execute(f"CHECKSUM TABLE {table}")
                found[table] = (schema, cursor.fetchone()[1])
        return found

    # Django's own records of a migration.
    own = {"django_migrations", "django_content_type", "auth_permission"}
    User.objects.create_user(email="keep@example.test", password="x")
    Subject.objects.create(key="keep", name="Keep")
    try:
        call_command("migrate", app, before_name, verbosity=0)
        before, rights = state(), _group_permissions()
        assert not new & set(before)
        assert {"cms_menu", "cms_menuitem", "cms_sitesetting"} <= set(before)
        call_command("migrate", app, name, verbosity=0)
        after = state()
        assert set(after) - set(before) == new
        assert {t for t in before if before[t] != after[t]} <= own | wider
        assert {t for t in before if before[t][0] != after[t][0]} == wider
        assert _group_permissions() == rights
        with connection.cursor() as cursor:
            for table in sorted(new):
                cursor.execute(f"SELECT COUNT(*) FROM {table}")  # noqa: S608 - fixed names
                assert cursor.fetchone()[0] == 0
        assert Subject.objects.filter(key="keep").exists()
    finally:
        call_command("migrate", verbosity=0)


@pytest.mark.django_db(transaction=True)
def test_class_setup_keeps_every_academic_record():
    """What was entered before 0003 stays, and a course keeps its subject."""

    def executor():
        found = MigrationExecutor(connection)
        found.loader.build_graph()
        return found

    def rows(table, leave=()) -> list[dict]:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")  # noqa: S608 - fixed names
            names = [column[0] for column in cursor.description]
            found = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
        return [{k: v for k, v in row.items() if k not in leave} for row in found]

    tables = sorted(t for t in PHASE2A_TABLES - CLASS_SETUP if t.startswith("academics_"))
    try:
        call_command("migrate", "academics", "0002", verbosity=0)
        old = executor().loader.project_state([("academics", "0002_history")]).apps
        get = lambda name: old.get_model("academics", name).objects  # noqa: E731
        programme = get("Programme").create(key="p", name="P")
        board = get("Board").create(key="b", name="B")
        subject = get("Subject").create(key="s", name="S")
        offers = [
            get("Offering").create(
                class_level=get("ClassLevel").create(
                    number=number, name=f"Class {number}", programme=programme
                ),
                board=board,
                subject=subject,
                status="available",
            )
            for number in range(6, 13)
        ]
        one = get("Course").create(key="one", name="One", offering=offers[1])
        get("Course").create(key="none", name="None")
        year = get("AcademicYear").create(name="Y", starts_on="2027-06-01", ends_on="2028-03-01")
        get("Batch").create(name="Batch", course=one, academic_year=year, capacity=9)
        get("FeeItem").create(label="F", course=one, amount="10.00", is_approved=True)
        get("AcademicRevision").create(
            resource="courses",
            record_id=one.pk,
            number=1,
            kind="created",
            label="One",
            content={"offeringId": offers[1].pk},
        )
        before = {t: rows(t, {"offering_id"}) for t in tables}

        call_command("migrate", "academics", "0003", verbosity=0)
        assert {t: rows(t, {"offering_id", "timetable"}) for t in tables} == before
        assert Batch.objects.get().timetable == []
        assert list(Course.objects.get(key="one").offerings.values_list("pk", flat=True)) == [
            offers[1].pk
        ]
        assert not Course.objects.get(key="none").offerings.exists()
        assert not rows("academics_classboard") and not rows("academics_classsubject")

        call_command("migrate", "academics", "0002", verbosity=0)  # and back
        assert {t: rows(t, {"offering_id"}) for t in tables} == before
        assert [row["offering_id"] for row in rows("academics_course")] == [offers[1].pk, None]
    finally:
        call_command("migrate", verbosity=0)
