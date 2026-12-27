"""Boards and subjects of each class, courses with several subjects, days and
times of a batch (Phase 3, Part B, Step B1). Made-up records only."""

from __future__ import annotations

import pytest
from django.db import connection

from apps.academics import setup
from apps.academics.models import (
    AcademicRevision,
    AcademicYear,
    Batch,
    Board,
    ClassBoard,
    ClassSubject,
    Course,
    CourseOffering,
    Offering,
    Subject,
)
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.models import Page

from .test_api import URL, delete
from .test_history import kinds, past, restore
from .test_rules import PAGES, admin, change, classes, course, offer  # noqa: F401

pytestmark = pytest.mark.django_db
STATUSES = ["available", "planned", "paused", "not_offered"]


@pytest.fixture
def boards():
    return [Board.objects.create(key=f"b{n}", name=f"Board {n}") for n in (1, 2, 3)]


@pytest.fixture
def subjects():
    return [Subject.objects.create(key=f"s{n}", name=f"Subject {n}") for n in (1, 2, 3)]


def stored(level) -> tuple:
    """Every stored value of one class."""
    return tuple(
        list(model.objects.filter(class_level=level).order_by("pk").values())
        for model in (ClassBoard, ClassSubject, Offering)
    )


def given(client, level) -> dict:
    return client.get(f"{URL}/class-levels/{level.pk}/offer/").json()


# --- boards and subjects of each class --------------------------------------------------


def test_every_class_is_set_up_on_its_own(admin, classes, boards, subjects):  # noqa: F811
    """The same for all seven: each change leaves the six others untouched."""
    for number, level in enumerate(classes):
        others = [c for c in classes if c != level]
        before = [stored(c) for c in others]
        status = STATUSES[number % 4]
        own = boards[number % 3 :] + boards[: number % 3]  # its own order
        saved = offer(
            admin,
            level,
            (own[0], subjects[0], status),
            boards=[(board, status) for board in own],
            subjects=[(subjects[2], "planned"), (subjects[0], status)],
        )
        assert saved.status_code == 200, saved.json()
        found = saved.json()
        assert found["boards"] == [{"boardId": b.pk, "status": status} for b in own]
        assert [s["subjectId"] for s in found["subjects"]] == [subjects[2].pk, subjects[0].pk]
        assert [stored(c) for c in others] == before
        assert kinds(admin, "offers", level.pk) == ["start", "changed"]
    every = admin.get(f"{URL}/offers/").json()["results"]
    assert [entry["number"] for entry in every] == [6, 7, 8, 9, 10, 11, 12]
    assert every == [given(admin, level) for level in classes]


def test_a_board_needs_no_subject(admin, classes, boards):  # noqa: F811
    assert offer(admin, classes[1], boards=[(boards[0], "planned")]).status_code == 200
    found = given(admin, classes[1])
    assert (len(found["boards"]), found["subjects"], found["cells"]) == (1, [], [])


def test_not_offered_is_not_the_same_as_not_entered(admin, classes, boards, subjects):  # noqa: F811
    level, board, subject = classes[0], boards[0], subjects[0]
    assert given(admin, level)["boards"] == []  # not entered yet
    no = "not_offered"
    offer(admin, level, (board, subject, no), boards=[(board, no)], subjects=[(subject, no)])
    found = given(admin, level)
    assert [found[k][0]["status"] for k in ("boards", "subjects", "cells")] == [no] * 3
    offer(admin, level)  # back to "not entered yet"
    assert [given(admin, level)[k] for k in ("boards", "subjects", "cells")] == [[], [], []]
    versions = past(admin, "offers", level.pk)["results"]
    assert [len(v["content"]["boards"]) for v in versions] == [0, 1, 0]
    assert versions[0]["changedFields"] == ["boards", "subjects", "cells"]


def test_order_of_one_class_only(admin, classes, boards, subjects):  # noqa: F811
    for level in classes[:2]:
        offer(admin, level, subjects=[(s, "available") for s in subjects])
    other, shared = stored(classes[1]), list(Subject.objects.order_by("pk").values())
    moved = [(s, "available") for s in subjects[::-1]]
    assert offer(admin, classes[0], subjects=moved).status_code == 200
    found = [s["subjectId"] for s in given(admin, classes[0])["subjects"]]
    assert found == [s.pk for s in subjects[::-1]]
    assert stored(classes[1]) == other
    assert list(Subject.objects.order_by("pk").values()) == shared  # the shared list stays
    last = AuditEvent.objects.filter(target_type="academics.classsubject").latest("id")
    assert (last.action, last.changed_fields) == (actions.ACADEMIC_UPDATED, ["sortOrder"])
    assert restore(admin, "offers", classes[0].pk, 2).status_code == 200
    found = [s["subjectId"] for s in given(admin, classes[0])["subjects"]]
    assert found == [s.pk for s in subjects]


def test_a_combination_needs_its_board_and_subject(admin, classes, boards, subjects):  # noqa: F811
    level, cell = classes[0], (boards[0], subjects[0], "planned")
    for lists in ({"boards": []}, {"subjects": []}):
        refused = offer(admin, level, cell, **lists)
        assert (refused.status_code, refused.json()["code"]) == (409, "not_listed")
    assert not Offering.objects.exists() and not ClassBoard.objects.exists()
    offer(admin, level, cell)
    assert offer(admin, level, cell, boards=[]).json()["code"] == "not_listed"
    # From before the lists of a class existed: it may stay, and be changed.
    old = Offering.objects.create(class_level=classes[1], board=boards[0], subject=subjects[0])
    assert offer(admin, classes[1], cell, boards=[], subjects=[]).json()["cells"][0]["status"]
    cell = (boards[0], subjects[0], "available")
    assert offer(admin, classes[1], cell, boards=[], subjects=[]).status_code == 200
    old.refresh_from_db()
    assert old.status == "available"


def test_class_lists_protect_shared_records(admin, classes, boards, subjects):  # noqa: F811
    offer(admin, classes[4], boards=[(boards[0], "planned")], subjects=[(subjects[0], "planned")])
    for url in (f"{URL}/boards/{boards[0].pk}/", f"{URL}/subjects/{subjects[0].pk}/"):
        refused = delete(admin, url).json()
        assert refused["code"] == "in_use"
        assert refused["usedBy"][0]["label"].startswith("Class 10 · ")
        assert change(admin, url, isActive=False).status_code == 200
    # Hidden: stays where it is, cannot be chosen for another class.
    assert (
        offer(
            admin, classes[4], boards=[(boards[0], "paused")], subjects=[(subjects[0], "planned")]
        ).status_code
        == 200
    )
    assert offer(admin, classes[5], boards=[(boards[0], "planned")]).status_code == 409
    assert delete(admin, f"{URL}/boards/{boards[1].pk}/").status_code == 204


def test_class_lists_restore_and_conflicts(admin, classes, boards, subjects):  # noqa: F811
    level = classes[6]
    two = [(boards[1], "available"), (boards[0], "not_offered")]
    offer(admin, level, (boards[1], subjects[0], "planned"), boards=two)  # version 2
    seen = past(admin, "offers", level.pk)["updatedAt"]
    offer(admin, level)  # version 3: empty
    late = restore(admin, "offers", level.pk, 2, seen)
    assert (late.status_code, late.json()["code"]) == (409, "edit_conflict")
    before = [stored(c) for c in classes[:6]]
    assert restore(admin, "offers", level.pk, 2).status_code == 200
    found = given(admin, level)
    assert found["boards"] == [{"boardId": b.pk, "status": v} for b, v in two]
    assert [stored(c) for c in classes[:6]] == before
    latest = past(admin, "offers", level.pk)["results"][0]
    assert (latest["number"], latest["kind"], latest["restoredFrom"]) == (4, "restored", 2)
    assert AuditEvent.objects.latest("id").action == actions.ACADEMIC_RESTORED
    offer(admin, level)
    Board.objects.filter(pk=boards[0].pk).update(is_active=False)
    refused = restore(admin, "offers", level.pk, 2).json()
    assert refused["code"] == "not_available" and "Board 1" in refused["message"]


def test_versions_from_before_the_lists(admin, classes, boards, subjects):  # noqa: F811
    """They say nothing about boards and subjects, so these stay as they are."""
    level = classes[2]
    old = {"id": 900, "boardId": boards[0].pk, "subjectId": subjects[0].pk, "status": "paused"}
    AcademicRevision.objects.create(
        resource="offers",
        record_id=level.pk,
        number=1,
        kind="changed",
        label="Class 8",
        content={"cells": [old]},
        names={"boards": {str(boards[0].pk): "B"}, "subjects": {str(subjects[0].pk): "S"}},
    )
    offer(admin, level, boards=[(boards[1], "planned")])
    assert restore(admin, "offers", level.pk, 1).status_code == 200
    found = given(admin, level)
    assert found["boards"] == [{"boardId": boards[1].pk, "status": "planned"}]
    assert found["cells"][0]["status"] == "paused"


def test_class_setup_permissions(classes, boards):  # noqa: F811
    url = f"{URL}/offers/"
    for role, read, write in (
        ("viewer", 200, 403),
        ("editor", 200, 403),
        ("publisher", 200, 200),
        ("super_admin", 200, 200),
    ):
        client = signed_in(make_admin(role))
        assert client.get(url).status_code == read
        answer = offer(client, classes[0], boards=[(boards[0], "planned")])
        assert answer.status_code == write, role
    assert signed_in(make_admin("enquiry_manager")).get(url).status_code == 403
    assert AdminClient().get(url).status_code == 401


def test_subject_page_follows_the_decision_of_the_class(admin, classes, boards, subjects):  # noqa: F811
    body = {"classLevelId": classes[0].pk, "subjectId": subjects[0].pk}
    offer(admin, classes[0], subjects=[(subjects[0], "not_offered")])
    offer(admin, classes[1], subjects=[(subjects[0], "available")])
    assert admin.post(PAGES, body).json()["code"] == "not_offered"
    offer(admin, classes[0], subjects=[(subjects[0], "planned")])
    assert admin.post(PAGES, body).status_code == 201
    assert Page.objects.get().path == "/class-6/s1"


# --- courses with several subjects ----------------------------------------------------------


@pytest.fixture
def offers(admin, classes, boards, subjects):  # noqa: F811
    """Two subjects in Class 6, one in Class 7."""
    offer(admin, classes[0], *[(boards[0], s, "available") for s in subjects[:2]])
    offer(admin, classes[1], (boards[0], subjects[0], "available"))
    return list(Offering.objects.order_by("class_level__number", "pk"))


def test_a_course_covers_several_subjects(admin, offers):  # noqa: F811
    one, two, seven = (o.pk for o in offers)
    data = {"key": "both", "name": "Both", "offeringIds": [two, one]}
    made = admin.post(f"{URL}/courses/", data)
    assert made.status_code == 201, made.json()
    pk, url = made.json()["id"], f"{URL}/courses/{made.json()['id']}/"
    assert made.json()["offeringIds"] == [one, two]
    assert admin.get(f"{URL}/courses/").json()["results"][0]["offeringIds"] == [one, two]
    mixed = change(admin, url, offeringIds=[one, seven]).json()
    assert "one class" in mixed["fields"]["offeringIds"][0]
    for wrong in ([one, one], [999], "1", [True], None):
        assert "offeringIds" in change(admin, url, offeringIds=wrong).json()["fields"], wrong
    assert change(admin, url, offeringIds=[one, two]).status_code == 200  # nothing changed
    assert kinds(admin, "courses", pk) == ["created"]
    assert change(admin, url, offeringIds=[two]).json()["offeringIds"] == [two]
    latest = past(admin, "courses", pk)["results"][0]
    assert latest["changedFields"] == ["offeringIds"]
    assert latest["names"]["offeringIds"] == {str(two): "Class 6 · Board 1 · Subject 2"}
    assert restore(admin, "courses", pk, 1).json()["results"][0]["content"]["offeringIds"] == [
        one,
        two,
    ]
    assert delete(admin, url).status_code == 204 and not CourseOffering.objects.exists()
    assert Offering.objects.count() == 3
    assert restore(admin, "courses", pk, 1).status_code == 200
    assert Course.objects.get().offerings.count() == 2


def test_a_course_protects_its_subjects(admin, classes, offers):  # noqa: F811
    course(*offers[:2])
    refused = offer(admin, classes[0]).json()
    assert refused["code"] == "in_use"
    assert [use["label"] for use in refused["usedBy"]] == ["Test course"]
    assert Offering.objects.count() == 3 and ClassBoard.objects.count() == 2


def test_a_course_cannot_start_with_what_is_not_offered(admin, offers):  # noqa: F811
    Offering.objects.filter(pk=offers[0].pk).update(status="not_offered")
    data = {"key": "x", "name": "X", "offeringIds": [offers[0].pk]}
    assert "offeringIds" in admin.post(f"{URL}/courses/", data).json()["fields"]
    assert not Course.objects.exists()


def test_an_old_course_version_with_one_subject(admin, offers):  # noqa: F811
    made = course(offers[1])
    AcademicRevision.objects.create(
        resource="courses",
        record_id=made.pk,
        number=1,
        kind="created",
        label="Old",
        content={"key": "c", "name": "Old", "description": "", "offeringId": offers[0].pk},
    )
    assert restore(admin, "courses", made.pk, 1).status_code == 200
    made.refresh_from_db()
    assert (made.name, [o.pk for o in made.offerings.all()]) == ("Old", [offers[0].pk])


# --- days and times ---------------------------------------------------------------------------


def time(day, start=None, end=None) -> dict:
    return {"day": day, "startsAt": start, "endsAt": end}


def test_days_and_times(admin):  # noqa: F811
    year = AcademicYear.objects.create(name="Y", starts_on="2027-06-01", ends_on="2028-03-01")
    data = {"name": "Batch", "courseId": course().pk, "academicYearId": year.pk}
    made = admin.post(f"{URL}/batches/", data).json()
    assert made["timetable"] == []  # optional, and empty
    url = f"{URL}/batches/{made['id']}/"
    change(admin, url, isPublished=True)
    times = [time("sat", "10:00", "11:30"), time("mon", "17:00"), time("wed")]
    saved = change(admin, url, timetable=times).json()
    assert [entry["day"] for entry in saved["timetable"]] == ["mon", "wed", "sat"]
    assert saved["isPublished"] is False  # what was approved has changed
    for wrong in (
        None,
        "mon",
        [time("monday")],
        [time("mon", "5pm")],
        [time("mon", "24:00")],
        [time("mon", None, "18:00")],
        [time("mon", "18:00", "17:00")],
        [time("mon", "18:00"), time("mon", "18:00")],
        [{"day": "mon"}],
        [time("mon", 5)],
        [time("mon")] * 40,
    ):
        assert "timetable" in change(admin, url, timetable=wrong).json()["fields"], wrong
    assert restore(admin, "batches", made["id"], 1).status_code == 200
    assert Batch.objects.get().timetable == []


# --- a database without the latest migration ------------------------------------------------------


def test_without_the_migration_everything_can_still_be_read(
    admin,  # noqa: F811
    classes,  # noqa: F811
    offers,
    monkeypatch,
):
    """Nothing that the database may not have yet is asked for."""
    year = AcademicYear.objects.create(name="Y", starts_on="2027-06-01", ends_on="2028-03-01")
    Batch.objects.create(name="Batch", course=course(), academic_year=year)
    monkeypatch.setattr(setup, "_ready", False)
    monkeypatch.setattr(setup, "LATEST", ("academics", "9999_not_there"))
    missing = ("academics_classboard", "academics_classsubject", "academics_courseoffering")
    asked = []

    def watch(execute, sql, params, many, context):
        asked.append(sql)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(watch):
        assert admin.get(f"{URL}/state/").json() == {"historyReady": False}
        for name in ("subjects", "boards", "offerings", "courses", "batches", "fees"):
            for row in admin.get(f"{URL}/{name}/").json()["results"]:
                assert admin.get(f"{URL}/{name}/{row['id']}/").status_code == 200
                assert admin.get(f"{URL}/{name}/{row['id']}/uses/").status_code == 200
            assert admin.get(f"{URL}/{name}/deleted/").status_code == 200
        assert len(admin.get(f"{URL}/offers/").json()["results"]) == 7
        assert past(admin, "offers", classes[0].pk)["results"]  # the history stays readable
        assert admin.get(PAGES).status_code == 200
        refused = offer(admin, classes[0])
    assert (refused.status_code, refused.json()["code"]) == (409, "not_set_up")
    assert not [sql for sql in asked if any(t in sql for t in missing) or "timetable" in sql]
