"""Stage 5-1: the testimonial tables, the rules MySQL itself enforces, the
append-only history, the role permissions and the migrations.

Runs only on the protected test database (conftest.py). Rows made here exist
only inside each test; nothing is seeded. Migration tests move the test
database backwards and forwards and always finish fully migrated.
"""

from __future__ import annotations

import datetime as dt
import re

import pytest
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import DataError, IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from apps.academics.models import Programme
from apps.accounts import roles
from apps.adminconsole.tests.helpers import make_admin
from apps.testimonials.models import (
    REFERENCE_PATTERN,
    TEXT_MAX,
    ConsentGivenBy,
    ConsentMethod,
    NameDisplay,
    PersonRole,
    RevisionAction,
    Status,
    Testimonial,
    TestimonialRevision,
    new_reference,
)

TABLES = {"testimonials_testimonial", "testimonials_testimonialrevision"}
PERMS = {
    roles.VIEW_TESTIMONIALS,
    roles.EDIT_TESTIMONIALS,
    roles.PUBLISH_TESTIMONIALS,
    roles.WITHDRAW_TESTIMONIAL_CONSENT,
}
EXPECTED = {
    "Super Admin": PERMS,
    "Publisher": PERMS,
    "Editor": {
        roles.VIEW_TESTIMONIALS,
        roles.EDIT_TESTIMONIALS,
        roles.WITHDRAW_TESTIMONIAL_CONSENT,
    },
    "Viewer": {roles.VIEW_TESTIMONIALS},
    "Enquiry Manager": set(),
}
UID = "a" * 32


def _tables() -> set[str]:
    return set(connection.introspection.table_names())


def _constraint_names(table: str) -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.get_constraints(cursor, table))


def _group_permissions() -> dict[str, set[str]]:
    return {
        group.name: {
            f"{p.content_type.app_label}.{p.codename}"
            for p in group.permissions.select_related("content_type")
        }
        for group in Group.objects.filter(name__in=roles.ROLES_BY_NAME)
    }


def _draft(**extra) -> dict:
    return {
        "person_name": "Test Person",
        "name_display": NameDisplay.FIRST_NAME_INITIAL,
        "person_role": PersonRole.STUDENT,
        "text": "Test wording.",
        **extra,
    }


def _consent(**extra) -> dict:
    return {
        "consent_given_by": ConsentGivenBy.SELF,
        "consent_giver_name": "Test Person",
        "consent_date": dt.date(2026, 12, 1),
        "consent_method": ConsentMethod.EMAIL,
        "consent_proof_reference": "Test proof reference",
        "consent_scope": "Test scope",
        **extra,
    }


def _published(**extra) -> dict:
    return _draft(**_consent(status=Status.PUBLISHED, published_at=timezone.now(), **extra))


def _refused(**fields) -> None:
    with pytest.raises((IntegrityError, DataError)), transaction.atomic():
        Testimonial.objects.create(**fields)


# --- tables ------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_tables_exist_and_start_empty():
    assert TABLES <= _tables()
    assert Testimonial.objects.count() == 0
    assert TestimonialRevision.objects.count() == 0


@pytest.mark.django_db
def test_check_constraints_are_present_in_mysql():
    names = _constraint_names("testimonials_testimonial")
    for name in (
        "testimonial_reference_format",
        "testimonial_status",
        "testimonial_name_and_text",
        "testimonial_anonymous_label",
        "testimonial_class_6_to_12",
        "testimonial_photo_reference",
        "testimonial_no_photo_of_minor",
        "testimonial_minor_parent_consent",
        "testimonial_published_needs_consent",
        "testimonial_withdrawn_is_archived",
    ):
        assert name in names, name
    revision_rules = _constraint_names("testimonials_testimonialrevision")
    for name in (
        "testimonial_wording_correction_approved",
        "testimonial_publish_claims_confirmed",
        "testimonial_flagged_claims_reason",
    ):
        assert name in revision_rules, name


@pytest.mark.django_db
def test_lock_version_has_a_database_default_of_one():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COLUMN_DEFAULT FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE()"
            " AND TABLE_NAME = 'testimonials_testimonial' AND COLUMN_NAME = 'lock_version'"
        )
        assert str(cursor.fetchone()[0]) == "1"


# --- what the database accepts -----------------------------------------------------------------


@pytest.mark.django_db
def test_a_draft_needs_no_consent_yet_and_gets_a_reference():
    item = Testimonial.objects.create(**_draft())
    assert item.status == Status.DRAFT and item.lock_version == 1
    assert re.fullmatch(REFERENCE_PATTERN, item.reference)


def test_references_use_the_unambiguous_alphabet():
    for _ in range(200):
        assert re.fullmatch(REFERENCE_PATTERN, new_reference())


@pytest.mark.django_db
def test_a_complete_consent_can_be_published():
    Testimonial.objects.create(**_published())


@pytest.mark.django_db
def test_a_minor_with_parent_consent_and_no_photo_is_allowed():
    Testimonial.objects.create(
        **_published(subject_is_minor=True, consent_given_by=ConsentGivenBy.PARENT_GUARDIAN)
    )


@pytest.mark.django_db
def test_an_adult_photo_reference_is_allowed():
    Testimonial.objects.create(**_draft(photo_media_uid=UID, photo_media_version=1))


@pytest.mark.django_db
def test_exactly_600_characters_is_allowed():
    Testimonial.objects.create(**_draft(text="x" * TEXT_MAX))


# --- what the database refuses -----------------------------------------------------------------


@pytest.mark.django_db
def test_text_over_600_characters_is_refused():
    _refused(**_draft(text="x" * (TEXT_MAX + 1)))
    with pytest.raises(ValidationError):
        Testimonial(**_draft(text="x" * (TEXT_MAX + 1))).full_clean()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"text": ""},
        {"person_name": ""},
        {"status": "deleted"},
        {"name_display": "nickname"},
        {"person_role": "teacher"},
        {"consent_given_by": "friend"},
        {"consent_method": "rumour"},
        {"name_display": NameDisplay.ANONYMOUS, "display_label": ""},
        {"class_number": 5},
        {"class_number": 13},
        {"photo_media_uid": UID},
        {"photo_media_version": 1},
        {"photo_media_uid": "NOT-A-UID", "photo_media_version": 1},
        {"reference": "TST-OOOOOOOO"},
        {"reference": "ENQ-ABCDEFGH"},
    ],
)
def test_invalid_values_are_refused(fields):
    _refused(**_draft(**fields))


@pytest.mark.django_db
def test_no_photo_of_a_minor():
    _refused(
        **_draft(
            subject_is_minor=True,
            consent_given_by=ConsentGivenBy.PARENT_GUARDIAN,
            photo_media_uid=UID,
            photo_media_version=1,
        )
    )


@pytest.mark.django_db
def test_a_minor_cannot_consent_for_themselves():
    _refused(**_draft(subject_is_minor=True, consent_given_by=ConsentGivenBy.SELF))


@pytest.mark.django_db
@pytest.mark.parametrize(
    "missing",
    [
        "consent_given_by",
        "consent_giver_name",
        "consent_date",
        "consent_method",
        "consent_proof_reference",
        "consent_scope",
    ],
)
def test_publishing_needs_every_consent_detail(missing):
    fields = _published()
    fields[missing] = None if missing == "consent_date" else ""
    _refused(**fields)


@pytest.mark.django_db
def test_publishing_needs_a_publication_time():
    fields = _published()
    fields["published_at"] = None
    _refused(**fields)


@pytest.mark.django_db
def test_withdrawn_consent_cannot_stay_published_or_unarchived():
    _refused(**_published(consent_withdrawn_at=timezone.now()))
    for status in (Status.DRAFT, Status.IN_REVIEW, Status.UNPUBLISHED):
        _refused(**_draft(**_consent(status=status, consent_withdrawn_at=timezone.now())))
    Testimonial.objects.create(
        **_draft(**_consent(status=Status.ARCHIVED, consent_withdrawn_at=timezone.now()))
    )


@pytest.mark.django_db
def test_an_update_cannot_publish_without_consent():
    item = Testimonial.objects.create(**_draft())
    with pytest.raises(IntegrityError), transaction.atomic():
        Testimonial.objects.filter(pk=item.pk).update(
            status=Status.PUBLISHED, published_at=timezone.now()
        )


@pytest.mark.django_db
def test_references_are_unique():
    item = Testimonial.objects.create(**_draft())
    _refused(**_draft(reference=item.reference))


# --- keeping everything: no deletion, add-only history -----------------------------------------


def _revision(item, number=1, **extra) -> TestimonialRevision:
    return TestimonialRevision.objects.create(
        testimonial=item,
        number=number,
        action=extra.pop("action", RevisionAction.CREATED),
        snapshot={"text": item.text},
        **extra,
    )


@pytest.mark.django_db
def test_a_testimonial_cannot_be_deleted():
    item = Testimonial.objects.create(**_draft())
    with pytest.raises(RuntimeError, match="archive"):
        item.delete()
    _revision(item)
    with pytest.raises(ProtectedError):
        Testimonial.objects.filter(pk=item.pk).delete()
    assert Testimonial.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
def test_history_is_add_only():
    item = Testimonial.objects.create(**_draft())
    entry = _revision(item)
    entry.note = "changed"
    with pytest.raises(RuntimeError, match="cannot be changed"):
        entry.save()
    with pytest.raises(RuntimeError, match="cannot be deleted"):
        entry.delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        _revision(item, number=1)  # numbers never repeat


@pytest.mark.django_db
def test_a_wording_correction_needs_the_persons_approval_and_a_note():
    item = Testimonial.objects.create(**_draft())
    for extra in (
        {"note": "Spelling of one word", "person_approved_wording": False},
        {"note": "", "person_approved_wording": True},
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            _revision(item, action=RevisionAction.WORDING_CORRECTED, **extra)
    _revision(
        item,
        action=RevisionAction.WORDING_CORRECTED,
        note="Spelling of one word",
        person_approved_wording=True,
    )


@pytest.mark.django_db
def test_an_unknown_history_action_is_refused():
    item = Testimonial.objects.create(**_draft())
    with pytest.raises(IntegrityError), transaction.atomic():
        _revision(item, action="erased")


@pytest.mark.django_db
def test_a_programme_in_use_cannot_be_deleted():
    programme = Programme.objects.create(key="test-programme", name="Test programme")
    Testimonial.objects.create(**_draft(programme=programme))
    with pytest.raises(ProtectedError):
        programme.delete()


@pytest.mark.django_db
def test_removing_a_staff_account_keeps_the_testimonial_and_history():
    user = make_admin(roles.EDITOR.key, email="editor@example.test", mfa=False)
    item = Testimonial.objects.create(**_draft(created_by=user, updated_by=user))
    _revision(item, created_by=user, created_by_name="Test Editor")
    user.delete()
    item.refresh_from_db()
    assert item.created_by is None
    entry = item.revisions.get()
    assert entry.created_by is None and entry.created_by_name == "Test Editor"


# --- roles and permissions ---------------------------------------------------------------------


def test_the_role_table_matches_decision_t1():
    for role in roles.ROLES:
        assert PERMS & set(role.permissions) == EXPECTED[role.name], role.name


@pytest.mark.django_db
def test_only_the_four_testimonial_permissions_exist():
    assert set(
        Permission.objects.filter(content_type__app_label="testimonials").values_list(
            "codename", flat=True
        )
    ) == {
        "view_testimonial",
        "edit_testimonial",
        "publish_testimonial",
        "record_consent_withdrawal",
    }


@pytest.mark.django_db(transaction=True)
def test_migration_0002_grants_exactly_the_role_table():
    # Rebuild the role groups through their own migrations (transactional
    # tests empty the database afterwards, including the groups).
    call_command("migrate", "accounts", "0002", verbosity=0)
    call_command("migrate", verbosity=0)
    granted = _group_permissions()
    assert granted == {role.name: set(role.permissions) for role in roles.ROLES}
    for name, expected in EXPECTED.items():
        assert granted[name] & PERMS == expected, name
    for role in roles.ROLES:
        user = make_admin(role.key, email=f"{role.key}@example.test", mfa=False)
        user = type(user).objects.get(pk=user.pk)  # fresh: no permission cache
        assert {p for p in PERMS if user.has_perm(p)} == EXPECTED[role.name], role.name


@pytest.mark.django_db(transaction=True)
def test_rollback_to_zero_and_reapply():
    call_command("migrate", "accounts", "0002", verbosity=0)
    call_command("migrate", verbosity=0)
    expected = _group_permissions()
    try:
        call_command("migrate", "testimonials", "0001", verbosity=0)
        assert not PERMS & {p for v in _group_permissions().values() for p in v}
        assert TABLES <= _tables()
        call_command("migrate", "testimonials", "zero", verbosity=0)
        assert not TABLES & _tables()
        assert {"cms_page", "media_mediaasset", "enquiries_submission"} <= _tables()
    finally:
        call_command("migrate", verbosity=0)
    assert TABLES <= _tables()
    assert _group_permissions() == expected


@pytest.mark.django_db(transaction=True)
def test_migration_0003_rolls_back_and_reapplies():
    call_command("migrate", "accounts", "0002", verbosity=0)
    call_command("migrate", verbosity=0)
    try:
        call_command("migrate", "testimonials", "0002", verbosity=0)
        assert TABLES <= _tables()
        assert "testimonial_revision_action" in _constraint_names(
            "testimonials_testimonialrevision"
        )
    finally:
        call_command("migrate", verbosity=0)
    item = Testimonial.objects.create(**_draft())
    _revision(item, action=RevisionAction.REVISION_RESTORED)  # allowed again after 0003
    _revision(item, number=2, action=RevisionAction.RESTORED)
