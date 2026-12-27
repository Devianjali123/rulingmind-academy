"""The fixed programme of each class (owner decision 2026-12-27): Foundation 6–8,
Excel 9–10, Aspire 11–12. No Admin Console change, restored version or new class can
give a class another programme, and only Classes 6–12 exist. Made-up records only;
the tables start empty."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from apps.academics import rules
from apps.academics.models import AcademicRevision, ClassLevel, Programme
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.enquiries.models import CLASS_PROGRAMME as ENQUIRY_CLASS_PROGRAMME

from .test_api import URL
from .test_history import kinds, restore
from .test_rules import change

pytestmark = pytest.mark.django_db

EXPECTED = {6: "foundation", 7: "foundation", 8: "foundation",
            9: "excel", 10: "excel", 11: "aspire", 12: "aspire"}  # fmt: skip
EXPORT = Path(__file__).resolve().parents[2] / "cms" / "import_data" / "website-content.json"


@pytest.fixture
def programmes() -> dict[str, Programme]:
    return {
        key: Programme.objects.create(key=key, name=key.title(), sort_order=n)
        for n, key in enumerate(("foundation", "excel", "aspire"), start=1)
    }


@pytest.fixture
def seven(programmes) -> dict[int, ClassLevel]:
    """The seven classes, each with its correct programme."""
    return {
        n: ClassLevel.objects.create(
            number=n, name=f"Class {n}", programme=programmes[key], sort_order=n
        )
        for n, key in EXPECTED.items()
    }


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


def url(level: ClassLevel) -> str:
    return f"{URL}/class-levels/{level.pk}/"


def snapshot() -> list[dict]:
    return list(ClassLevel.objects.order_by("number").values())


def refused_on(response, field: str) -> bool:
    body = response.json()
    return response.status_code == 400 and body["code"] == "invalid" and field in body["fields"]


# --- the mapping itself ---------------------------------------------------------------


def test_the_mapping_is_the_approved_one():
    assert rules.CLASS_PROGRAMME == EXPECTED
    assert set(rules.PROGRAMME_NAMES) == {"foundation", "excel", "aspire"}


def test_the_mapping_matches_the_enquiry_forms():
    assert {n: str(p) for n, p in ENQUIRY_CLASS_PROGRAMME.items()} == rules.CLASS_PROGRAMME


def test_the_mapping_matches_the_website_import_data():
    records = json.loads(EXPORT.read_text(encoding="utf-8"))["records"]
    found = {row["number"]: row["programme"] for row in records["classes"]}
    assert found == rules.CLASS_PROGRAMME


# --- changing a class ---------------------------------------------------------------


@pytest.mark.parametrize("role", ["super_admin", "publisher"])
def test_no_class_can_move_to_another_programme(role, seven, programmes):
    client = signed_in(make_admin(role))
    before = snapshot()
    versions = AcademicRevision.objects.count()
    updates = AuditEvent.objects.filter(action=actions.ACADEMIC_UPDATED).count()
    for number, level in seven.items():
        for key, programme in programmes.items():
            if key == EXPECTED[number]:
                continue
            response = change(client, url(level), programmeId=programme.pk)
            assert refused_on(response, "programmeId"), (number, key, response.content)
    assert snapshot() == before
    assert AcademicRevision.objects.count() == versions
    assert AuditEvent.objects.filter(action=actions.ACADEMIC_UPDATED).count() == updates


def test_the_refusal_names_the_fixed_programme(admin, seven, programmes):
    response = change(admin, url(seven[9]), programmeId=programmes["aspire"].pk)
    assert response.json()["fields"]["programmeId"] == ["Class 9 always belongs to Excel."]


def test_the_programme_cannot_be_cleared(admin, seven):
    before = snapshot()
    for level in seven.values():
        assert refused_on(change(admin, url(level), programmeId=None), "programmeId")
    assert snapshot() == before


def test_the_correct_programme_can_be_set(admin, programmes):
    level = ClassLevel.objects.create(number=10, name="Class 10")  # none yet
    response = change(admin, url(level), programmeId=programmes["excel"].pk)
    assert response.status_code == 200, response.content
    level.refresh_from_db()
    assert level.programme.key == "excel"


def test_saving_the_same_programme_is_allowed(admin, seven, programmes):
    response = change(admin, url(seven[7]), programmeId=programmes["foundation"].pk)
    assert response.status_code == 200, response.content


def test_renaming_still_works_and_keeps_the_programme(admin, seven):
    response = change(admin, url(seven[11]), name="Class 11 renamed")
    assert response.status_code == 200, response.content
    level = ClassLevel.objects.get(number=11)
    assert (level.name, level.programme.key) == ("Class 11 renamed", "aspire")


def test_a_rename_is_not_refused_while_a_programme_is_missing(admin):
    """Old rows without a programme can still be renamed; nothing is filled in."""
    level = ClassLevel.objects.create(number=8, name="Class 8")
    assert change(admin, url(level), name="Class 8 renamed").status_code == 200
    level.refresh_from_db()
    assert level.programme is None


def test_class_numbers_still_cannot_change(admin, seven):
    before = snapshot()
    for number in (5, 13, 9):
        assert refused_on(change(admin, url(seven[6]), number=number), "number")
    assert snapshot() == before


@pytest.mark.parametrize("role", ["editor", "viewer", "enquiry_manager"])
def test_other_roles_still_cannot_change_classes(role, seven, programmes):
    client = signed_in(make_admin(role))
    before = snapshot()
    level = seven[6]
    response = client.patch(url(level), {"updatedAt": level.updated_at.isoformat(),
                                         "programmeId": programmes["excel"].pk})  # fmt: skip
    assert response.status_code == 403
    assert snapshot() == before


# --- restoring an earlier version ----------------------------------------------------


def test_a_version_with_another_programme_cannot_be_restored(admin, programmes):
    # Made directly in the database, as only an earlier, unchecked state could be.
    level = ClassLevel.objects.create(number=6, name="Class 6", programme=programmes["excel"])
    assert change(admin, url(level), name="Class 6 named").status_code == 200
    fixed = change(admin, url(level), programmeId=programmes["foundation"].pk)
    assert fixed.status_code == 200, fixed.content
    assert kinds(admin, "class-levels", level.pk) == ["start", "changed", "changed"]
    before = snapshot()
    for number in (1, 2):  # both earlier versions hold Excel
        assert refused_on(restore(admin, "class-levels", level.pk, number), "programmeId")
    assert snapshot() == before
    assert not AuditEvent.objects.filter(action=actions.ACADEMIC_RESTORED).exists()


def test_a_version_with_the_right_programme_can_be_restored(admin, seven):
    level = seven[12]
    assert change(admin, url(level), name="Class 12 renamed").status_code == 200
    assert restore(admin, "class-levels", level.pk, 1).status_code == 200
    level.refresh_from_db()
    assert (level.name, level.programme.key) == ("Class 12", "aspire")


# --- adding a class ------------------------------------------------------------------


def test_a_new_class_needs_its_fixed_programme(admin, programmes):
    create = f"{URL}/class-levels/"
    nine = {"number": 9, "name": "Class 9"}
    wrong = admin.post(create, {**nine, "programmeId": programmes["aspire"].pk})
    missing = admin.post(create, nine)
    assert refused_on(wrong, "programmeId")
    assert refused_on(missing, "programmeId")
    assert not ClassLevel.objects.exists()
    right = admin.post(create, {**nine, "programmeId": programmes["excel"].pk})
    assert right.status_code == 201, right.content
    assert ClassLevel.objects.get().programme.key == "excel"


@pytest.mark.parametrize("number", [0, 1, 5, 13, 14, 99])
def test_no_class_outside_6_to_12_can_be_added(admin, programmes, number):
    response = admin.post(
        f"{URL}/class-levels/",
        {"number": number, "name": f"Class {number}", "programmeId": programmes["aspire"].pk},
    )
    assert refused_on(response, "number"), response.content
    assert not ClassLevel.objects.exists()


@pytest.mark.parametrize("number", [5, 13, 0])
def test_the_rule_itself_refuses_unmapped_numbers(number, programmes):
    """Even if a number got past the field checks, the programme rule refuses it."""
    level = ClassLevel(number=number, name="x", programme=programmes["foundation"])
    for creating, changed in ((True, ["number", "name", "programme"]), (False, ["name"])):
        with pytest.raises(rules.ApiError) as refused:
            rules.check_class_programme(level, changed, creating=creating)
        assert refused.value.extra["fields"] == {"number": ["Only Classes 6 to 12 exist."]}


# --- what stays the same -------------------------------------------------------------


def test_the_seven_classes_keep_their_programmes_after_every_attempt(admin, seven, programmes):
    for level in seven.values():
        for programme in programmes.values():
            change(admin, url(level), programmeId=programme.pk)
        change(admin, url(level), programmeId=None)
    found = {c.number: c.programme.key for c in ClassLevel.objects.select_related("programme")}
    assert found == EXPECTED
