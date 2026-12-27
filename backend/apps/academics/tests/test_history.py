"""History of academic records: complete, append-only, with a safe restore.
Made-up records in the test database only."""

from __future__ import annotations

import json

import pytest

from apps.academics import history, rules
from apps.academics.models import (
    AcademicRevision,
    AcademicYear,
    Batch,
    Board,
    ClassLevel,
    Course,
    FeeItem,
    Offering,
    Subject,
)
from apps.academics.resources import RESOURCES, _field, camel
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.tests.helpers import second_reviewer

from .test_api import URL, delete
from .test_rules import (  # noqa: F401
    admin,
    board,
    change,
    classes,
    course,
    offer,
    private,
    subject,
)

pytestmark = pytest.mark.django_db
TIMES = [{"day": "mon", "startsAt": "17:00", "endsAt": "18:30"}]


def past(client, resource, pk) -> dict:
    response = client.get(f"{URL}/{resource}/{pk}/history/")
    assert response.status_code == 200, response.content
    return response.json()


def restore(client, resource, pk, number, seen=None):
    seen = seen or past(client, resource, pk)["updatedAt"]
    url = f"{URL}/{resource}/{pk}/history/{number}/restore/"
    return client.post(url, {"updatedAt": seen})


def kinds(client, resource, pk) -> list[str]:
    return [entry["kind"] for entry in reversed(past(client, resource, pk)["results"])]


# --- every change is kept, with who and when -----------------------------------------


def test_create_edit_delete_restore(admin):  # noqa: F811
    made = admin.post(f"{URL}/subjects/", {"key": "test", "name": "First"}).json()
    pk, url = made["id"], f"{URL}/subjects/{made['id']}/"
    publisher = signed_in(make_admin("publisher"))
    change(publisher, url, name="Second", description="More")
    assert delete(admin, url).status_code == 204
    gone = past(admin, "subjects", pk)
    assert (gone["exists"], gone["updatedAt"]) == (False, None)
    assert admin.get(f"{URL}/subjects/deleted/").json()["results"][0]["label"] == "Second"

    back = restore(publisher, "subjects", pk, 1)
    assert back.status_code == 200, back.json()
    entries = back.json()["results"][::-1]
    assert [e["number"] for e in entries] == [1, 2, 3, 4]
    assert [e["kind"] for e in entries] == ["created", "changed", "deleted", "restored"]
    assert [e["author"] for e in entries] == [
        "super_admin@example.test",
        "publisher@example.test",
        "super_admin@example.test",
        "publisher@example.test",
    ]
    assert all(e["createdAt"] for e in entries)
    assert [e["content"]["name"] for e in entries] == ["First", "Second", "Second", "First"]
    assert entries[1]["changedFields"] == ["name", "description"]
    assert entries[3]["restoredFrom"] == 1
    row = Subject.objects.get()  # the same record again, with its old number
    assert (row.pk, row.name, row.key, row.description) == (pk, "First", "test", "")
    assert admin.get(f"{URL}/subjects/deleted/").json()["results"] == []
    # An older version of a record that exists.
    assert restore(admin, "subjects", pk, 2).status_code == 200
    assert Subject.objects.get().name == "Second"
    assert kinds(admin, "subjects", pk)[-1] == "restored"


def test_an_older_record_starts_with_what_it_said_before(admin, board):  # noqa: F811
    assert past(admin, "boards", board.pk)["results"] == []
    change(admin, f"{URL}/boards/{board.pk}/", name="Changed")
    start, changed = past(admin, "boards", board.pk)["results"][::-1]
    assert (start["kind"], start["author"], start["content"]["name"]) == (
        "start",
        None,
        "Test board",
    )
    assert changed["author"] == "super_admin@example.test"
    restore(admin, "boards", board.pk, 1)
    assert Board.objects.get().name == "Test board"


def test_hiding_and_moving_are_changes_too(admin, subject):  # noqa: F811
    other = admin.post(f"{URL}/subjects/", {"key": "b", "name": "B"}).json()["id"]
    change(admin, f"{URL}/subjects/{subject.pk}/", isActive=False)
    admin.post(f"{URL}/subjects/order/", {"ids": [other, subject.pk]})
    entries = past(admin, "subjects", subject.pk)["results"]
    assert [e["changedFields"] for e in entries] == [["sortOrder"], ["isActive"], []]


def test_the_history_cannot_be_changed(admin, subject):  # noqa: F811
    change(admin, f"{URL}/subjects/{subject.pk}/", name="New")
    entry = AcademicRevision.objects.first()
    entry.label = "x"
    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()
    url = f"{URL}/subjects/{subject.pk}/history/"
    for method in ("post", "put", "patch", "delete"):
        assert admin.send(method, url, {}).status_code == 405


def test_a_refused_change_leaves_no_version(admin, subject):  # noqa: F811
    url = f"{URL}/subjects/{subject.pk}/"
    assert change(admin, url, name="").status_code == 400
    assert admin.patch(url, {"updatedAt": "x", "name": "n"}).status_code == 409
    assert change(admin, url, name=subject.name).status_code == 200  # nothing changed
    assert not AcademicRevision.objects.exists()


@pytest.mark.parametrize("resource", sorted(set(RESOURCES) - {"offerings", "class-levels"}))
def test_every_field_is_kept_and_comes_back(admin, private, resource):  # noqa: F811
    """Nothing of any kind of record is missing from its history."""
    data = {
        "academic-years": {"name": "N", "startsOn": "2027-06-01", "endsOn": "2028-03-31"},
        "courses": {"key": "new", "name": "N", "description": "D"},
        "batches": {
            **private["batches"][1],
            "startsOn": "2027-07-01",
            "capacity": 9,
            "timetable": TIMES,
        },
        "fees": {**private["fees"][1], "period": "monthly", "notes": "Note"},
    }.get(resource, {"key": "new", "name": "N", "description": "D"})
    made = admin.post(f"{URL}/{resource}/", data).json()
    url = f"{URL}/{resource}/{made['id']}/"
    fields = {camel(n, _field(RESOURCES[resource].model, n)) for n in RESOURCES[resource].fields}
    assert set(past(admin, resource, made["id"])["results"][0]["content"]) == fields
    assert delete(admin, url).status_code == 204
    assert restore(admin, resource, made["id"], 1).status_code == 200
    again = admin.get(url).json()
    assert {k: again[k] for k in fields} == {k: made[k] for k in fields}


# --- restoring is safe ---------------------------------------------------------------


def test_restore_conflicts_and_unknown_versions(admin, subject):  # noqa: F811
    url = f"{URL}/subjects/{subject.pk}/"
    change(admin, url, name="Second")
    seen = past(admin, "subjects", subject.pk)["updatedAt"]
    change(admin, url, name="Third")
    late = restore(admin, "subjects", subject.pk, 1, seen)
    assert (late.status_code, late.json()["code"]) == (409, "edit_conflict")
    assert restore(admin, "subjects", subject.pk, 99).status_code == 404
    assert restore(admin, "subjects", subject.pk, 3).json()["code"] == "nothing_to_restore"
    assert admin.get(f"{URL}/subjects/999/history/").status_code == 404
    assert Subject.objects.get().name == "Third"
    assert AcademicRevision.objects.count() == 3


def test_restoring_a_deleted_record_twice_or_with_a_used_code(admin):  # noqa: F811
    pk = admin.post(f"{URL}/subjects/", {"key": "same", "name": "Old"}).json()["id"]
    delete(admin, f"{URL}/subjects/{pk}/")
    new = admin.post(f"{URL}/subjects/", {"key": "same", "name": "New"}).json()["id"]
    refused = restore(admin, "subjects", pk, 1)
    assert refused.status_code == 400 and "key" in refused.json()["fields"]
    delete(admin, f"{URL}/subjects/{new}/")
    assert restore(admin, "subjects", pk, 1).status_code == 200
    url = f"{URL}/subjects/{pk}/history/1/restore/"
    assert admin.post(url, {"updatedAt": None}).status_code == 409  # it exists again
    assert Subject.objects.count() == 1


@pytest.mark.parametrize("resource", ["fees", "batches"])
def test_restoring_never_brings_back_an_approval(admin, private, resource):  # noqa: F811
    model, data, gate, edit = private[resource]
    pk = admin.post(f"{URL}/{resource}/", data).json()["id"]
    url = f"{URL}/{resource}/{pk}/"
    change(second_reviewer(), url, **{gate: True})  # version 2 is approved
    change(admin, url, **edit)  # version 3 is private
    assert restore(admin, resource, pk, 2).status_code == 200
    assert admin.get(url).json()[gate] is False
    change(second_reviewer(), url, **{gate: True})
    assert restore(admin, resource, pk, 3).status_code == 200  # other words: private again
    assert admin.get(url).json()[gate] is False
    delete(admin, url)
    assert restore(admin, resource, pk, 2).status_code == 200
    assert admin.get(url).json()[gate] is False
    assert model.objects.get().pk == pk


def test_current_year_place_and_hidden_stay_as_they_are(admin):  # noqa: F811
    dates = {"startsOn": "2027-06-01", "endsOn": "2028-03-31"}
    one = admin.post(f"{URL}/academic-years/", {"name": "A", **dates, "isCurrent": True}).json()
    url = f"{URL}/academic-years/{one['id']}/"
    change(admin, url, isCurrent=False, name="A2")
    admin.post(f"{URL}/academic-years/", {"name": "B", **dates, "isCurrent": True})
    assert restore(admin, "academic-years", one["id"], 1).status_code == 200
    assert list(AcademicYear.objects.filter(is_current=True).values_list("name", flat=True)) == [
        "B"
    ]
    subject_id = admin.post(f"{URL}/subjects/", {"key": "s", "name": "S"}).json()["id"]
    change(admin, f"{URL}/subjects/{subject_id}/", name="S2", isActive=False)
    restore(admin, "subjects", subject_id, 1)
    row = Subject.objects.get()
    assert (row.name, row.is_active) == ("S", False)


def test_links_to_deleted_records(admin, private):  # noqa: F811
    taught = Course.objects.get()
    year = AcademicYear.objects.get()
    data = {"name": "Batch", "courseId": taught.pk, "academicYearId": year.pk}
    batch = admin.post(f"{URL}/batches/", data).json()["id"]
    delete(admin, f"{URL}/batches/{batch}/")
    delete(admin, f"{URL}/courses/{taught.pk}/")
    refused = restore(admin, "batches", batch, 1)
    assert refused.status_code == 400 and "courseId" in refused.json()["fields"]
    assert past(admin, "batches", batch)["results"][0]["names"]["courseId"] == "Test course"
    assert restore(admin, "courses", taught.pk, 1).status_code == 200  # the course first
    assert restore(admin, "batches", batch, 1).status_code == 200
    assert Batch.objects.get().course_id == taught.pk
    assert not FeeItem.objects.exists()


def test_a_failure_leaves_everything_as_it_was(admin, subject, monkeypatch):  # noqa: F811
    from apps.academics import restoring

    change(admin, f"{URL}/subjects/{subject.pk}/", name="Second")
    seen = past(admin, "subjects", subject.pk)["updatedAt"]

    def fail(*args, **kwargs):
        raise RuntimeError

    monkeypatch.setattr(restoring, "record", fail)
    with pytest.raises(RuntimeError):
        restore(admin, "subjects", subject.pk, 1, seen)
    assert Subject.objects.get().name == "Second"
    assert AcademicRevision.objects.count() == 2


# --- classes and what they offer --------------------------------------------------------


def test_each_class_has_its_own_history(admin, classes, board, subject):  # noqa: F811
    for level in classes:
        offer(admin, level, (board, subject, "planned"))
        offer(admin, level, (board, subject, "available"))
        change(admin, f"{URL}/class-levels/{level.pk}/", name=f"Renamed {level.number}")
    others = [level.pk for level in classes[1:]]
    rows = list(ClassLevel.objects.filter(pk__in=others).values())
    offers = list(Offering.objects.filter(class_level__in=others).values())
    versions = AcademicRevision.objects.filter(record_id__in=others).count()
    first = classes[0]
    assert kinds(admin, "offers", first.pk) == ["start", "changed", "changed"]
    assert restore(admin, "offers", first.pk, 2).status_code == 200
    assert restore(admin, "class-levels", first.pk, 1).status_code == 200
    assert Offering.objects.get(class_level=first).status == "planned"
    assert ClassLevel.objects.get(pk=first.pk).name == "Class 6"
    assert list(ClassLevel.objects.filter(pk__in=others).values()) == rows
    assert list(Offering.objects.filter(class_level__in=others).values()) == offers
    assert AcademicRevision.objects.filter(record_id__in=others).count() == versions
    assert ClassLevel.objects.filter(is_active=True).count() == 7


def test_offer_restore(admin, classes, board, subject):  # noqa: F811
    level = classes[3]
    offer(admin, level, (board, subject, "available"))
    entry = Offering.objects.get().pk
    offer(admin, level)  # nothing offered any more
    assert restore(admin, "offers", level.pk, 1).json()["code"] == "nothing_to_restore"
    assert restore(admin, "offers", level.pk, 2).status_code == 200
    assert Offering.objects.get().pk == entry  # the same entry again
    latest = past(admin, "offers", level.pk)["results"][0]
    assert (latest["kind"], latest["restoredFrom"]) == ("restored", 2)
    assert latest["names"] == {
        "boards": {str(board.pk): "Test board"},
        "subjects": {str(subject.pk): "Test subject"},
    }
    # Back to "nothing", unless a course needs the entry.
    course(Offering.objects.get())
    assert restore(admin, "offers", level.pk, 1).json()["code"] == "in_use"
    Course.objects.all().delete()
    seen = past(admin, "offers", level.pk)["updatedAt"]
    assert restore(admin, "offers", level.pk, 1, "x").json()["code"] == "edit_conflict"
    assert restore(admin, "offers", level.pk, 1, seen).status_code == 200
    Subject.objects.update(is_active=False)
    refused = restore(admin, "offers", level.pk, 2).json()
    assert refused["code"] == "not_available" and "Test subject" in refused["message"]


# --- who may do it --------------------------------------------------------------------


def test_who_may_look_and_restore(admin, classes, board, subject):  # noqa: F811
    change(admin, f"{URL}/subjects/{subject.pk}/", name="Second")
    offer(admin, classes[0], (board, subject, "planned"))
    targets = [("subjects", subject.pk), ("offers", classes[0].pk)]
    count = AcademicRevision.objects.count()
    for role in ("viewer", "editor"):
        client = signed_in(make_admin(role))
        for resource, pk in targets:
            assert restore(client, resource, pk, 1).status_code == 403
        assert client.get(f"{URL}/subjects/deleted/").status_code == 200
    manager = signed_in(make_admin("enquiry_manager"))
    for client, code in ((manager, 403), (AdminClient(), 401)):
        for resource, pk in targets:
            url = f"{URL}/{resource}/{pk}/history/"
            assert client.get(url).status_code == code
            assert client.post(f"{url}1/restore/", {}).status_code == code
        assert client.get(f"{URL}/subjects/deleted/").status_code == code
    assert AcademicRevision.objects.count() == count
    publisher = signed_in(make_admin("publisher"))
    for resource, pk in targets:
        assert restore(publisher, resource, pk, 1).status_code == 200


def test_the_audit_log_names_the_restore_but_no_values(admin, subject):  # noqa: F811
    change(admin, f"{URL}/subjects/{subject.pk}/", description="Secret words 7Q")
    restore(admin, "subjects", subject.pk, 1)
    event = AuditEvent.objects.latest("id")
    assert (event.action, event.changed_fields) == (actions.ACADEMIC_RESTORED, ["description"])
    assert "7Q" not in json.dumps(list(AuditEvent.objects.values("changed_fields", "reason")))


# --- before the table exists --------------------------------------------------------------


def test_without_the_table_nothing_can_be_changed(admin, classes, board, monkeypatch):  # noqa: F811
    monkeypatch.setattr(history, "_ready", False)
    monkeypatch.setattr(history.m.AcademicRevision._meta, "db_table", "not_there")
    assert admin.get(f"{URL}/state/").json() == {"historyReady": False}
    url = f"{URL}/boards/{board.pk}/"
    assert admin.get(url).status_code == 200
    assert past(admin, "boards", board.pk)["results"] == []
    assert admin.get(f"{URL}/boards/deleted/").json()["results"] == []
    answers = [
        admin.post(f"{URL}/boards/", {"key": "x", "name": "x"}),
        change(admin, url, name="x"),
        delete(admin, url),
        admin.post(f"{URL}/boards/order/", {"ids": [board.pk]}),
        offer(admin, classes[0]),
        admin.post(f"{url}history/1/restore/", {}),
    ]
    assert {a.json()["code"] for a in answers} == {"not_set_up"}
    assert Board.objects.get().name == "Test board"
    assert rules.offer(classes[0])["cells"] == []
