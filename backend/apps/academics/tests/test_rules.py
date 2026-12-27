"""Academic records screens: conflicts, the seven classes, private fees and
batches, use by pages, order, what a class offers, independent subject pages.
Made-up records only; the tables start empty."""

from __future__ import annotations

import pytest
from django.db import connection

from apps.academics.models import (
    AcademicYear,
    Batch,
    Board,
    ClassLevel,
    Course,
    FeeItem,
    Offering,
    Programme,
    Subject,
)
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page
from apps.cms.tests.helpers import second_reviewer

from .test_api import URL, delete

pytestmark = pytest.mark.django_db
PAGES = "/api/admin/cms/subject-pages/"


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def classes():
    return [ClassLevel.objects.create(number=n, name=f"Class {n}") for n in range(6, 13)]


@pytest.fixture
def board():
    return Board.objects.create(key="test-board", name="Test board")


@pytest.fixture
def subject():
    return Subject.objects.create(key="test-subject", name="Test subject")


def change(client, url, **data):
    seen = client.get(url).json()["updatedAt"]
    return client.patch(url, {"updatedAt": seen, **data})


def offer(client, level, *cells, boards=None, subjects=None):
    """``cells``: (board, subject, status). ``boards`` and ``subjects``:
    [(record, status)] in order; by default those of the cells, available."""

    def listed(given, place):
        return (
            given if given is not None else [(c, "available") for c in {x[place]: 0 for x in cells}]
        )

    url = f"{URL}/class-levels/{level.pk}/offer/"
    body = {
        "version": client.get(url).json()["version"],
        "boards": [{"boardId": b.pk, "status": v} for b, v in listed(boards, 0)],
        "subjects": [{"subjectId": s.pk, "status": v} for s, v in listed(subjects, 1)],
        "cells": [{"boardId": b.pk, "subjectId": s.pk, "status": v} for b, s, v in cells],
    }
    return client.send("put", url, body)


def course(*offerings, key="c", name="Test course"):
    made = Course.objects.create(key=key, name=name)
    made.offerings.set(offerings)
    return made


# --- conflicts ------------------------------------------------------------------


def test_a_change_names_the_version_that_was_seen(admin, board):
    url = f"{URL}/boards/{board.pk}/"
    seen = admin.get(url).json()["updatedAt"]
    assert admin.patch(url, {"name": "First"}).status_code == 409  # no version
    assert admin.patch(url, {"updatedAt": seen, "name": "First"}).status_code == 200
    late = admin.patch(url, {"updatedAt": seen, "name": "Second"})
    assert (late.status_code, late.json()["code"]) == (409, "edit_conflict")
    assert delete(admin, url, seen).status_code == 409
    assert admin.send("delete", url, {}).status_code == 409
    assert Board.objects.get().name == "First"
    assert delete(admin, url).status_code == 204


# --- the seven classes ------------------------------------------------------------


def test_no_class_can_be_deleted_hidden_or_renumbered(admin, classes):
    for level in classes:
        url = f"{URL}/class-levels/{level.pk}/"
        refused = delete(admin, url)
        assert (refused.status_code, refused.json()["code"]) == (409, "core_class")
        assert "isActive" in change(admin, url, isActive=False).json()["fields"]
    assert "number" in change(admin, url, number=5).json()["fields"]
    assert admin.post(f"{URL}/class-levels/", {"number": 13, "name": "x"}).status_code == 400
    assert admin.post(f"{URL}/class-levels/order/", {"ids": []}).status_code == 404
    assert ClassLevel.objects.filter(is_active=True).count() == 7


def test_changing_one_class_leaves_the_others(admin, classes, board, subject):
    before = list(ClassLevel.objects.exclude(pk=classes[2].pk).values())
    url = f"{URL}/class-levels/{classes[2].pk}/"
    assert change(admin, url, name="Class 8 test").status_code == 200
    assert offer(admin, classes[2], (board, subject, "available")).status_code == 200
    assert list(ClassLevel.objects.exclude(pk=classes[2].pk).values()) == before
    assert set(Offering.objects.values_list("class_level__number", flat=True)) == {8}


# --- short codes, use, deletion -----------------------------------------------------


def test_the_short_code_is_fixed(admin, subject):
    assert "key" in change(admin, f"{URL}/subjects/{subject.pk}/", key="other").json()["fields"]


def test_records_used_by_pages_are_protected(admin):
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)
    for resource, model in (("subjects", Subject), ("boards", Board), ("programmes", Programme)):
        for row in model.objects.all():
            url = f"{URL}/{resource}/{row.pk}/"
            uses = admin.get(f"{url}uses/").json()["results"]
            assert any(use["pageId"] for use in uses), row
            assert delete(admin, url).json()["code"] == "in_use"
            assert delete(admin, url).json()["usedBy"] == uses
    # A subject that only the text of a page names, not the page record itself.
    Page.objects.filter(kind="subject").update(subject=None)
    maths = Subject.objects.get(key="mathematics")
    uses = admin.get(f"{URL}/subjects/{maths.pk}/uses/").json()["results"]
    assert any("(/class-10)" in use["label"] for use in uses)
    assert delete(admin, f"{URL}/subjects/{maths.pk}/").status_code == 409


# --- fees and batches stay private ----------------------------------------------------


@pytest.fixture
def private(admin):
    course = Course.objects.create(key="c", name="Test course")
    year = AcademicYear.objects.create(name="Y", starts_on="2027-06-01", ends_on="2028-03-01")
    return {
        "fees": (
            FeeItem,
            {"label": "Test fee", "courseId": course.pk, "amount": "10.00"},
            "isApproved",
            {"amount": "20.00"},
        ),
        "batches": (
            Batch,
            {"name": "Test batch", "courseId": course.pk, "academicYearId": year.pk},
            "isPublished",
            {"capacity": 5},
        ),
    }


@pytest.mark.parametrize("resource", ["fees", "batches"])
def test_private_until_approved_on_its_own(admin, private, resource):
    model, data, gate, edit = private[resource]
    assert gate in admin.post(f"{URL}/{resource}/", {**data, gate: True}).json()["fields"]
    made = admin.post(f"{URL}/{resource}/", data).json()
    url = f"{URL}/{resource}/{made['id']}/"
    assert made[gate] is False
    assert gate in change(admin, url, **edit, **{gate: True}).json()["fields"]
    # Two-person rule (decision D3): whoever added or changed it cannot approve it.
    refused = change(admin, url, **{gate: True}).json()
    assert "another Publisher or Super Admin" in refused["fields"][gate][0]
    assert change(second_reviewer(), url, **{gate: True}).json()[gate] is True
    assert delete(admin, url).json()["code"] == "approved"
    assert change(admin, url, sortOrder=3).json()[gate] is True
    again = change(admin, url, **edit, **{gate: True}).json()  # the form sends it back unchanged
    assert again[gate] is False
    last = AuditEvent.objects.filter(action=actions.ACADEMIC_UPDATED).latest("id")
    assert gate in last.changed_fields
    assert delete(admin, url).status_code == 204 and not model.objects.exists()


# --- order -----------------------------------------------------------------------------


def test_order(admin):
    ids = [Subject.objects.create(key=k, name=k).pk for k in "abc"]
    url = f"{URL}/subjects/order/"
    assert admin.post(url, {"ids": ids[::-1]}).status_code == 200
    rows = admin.get(f"{URL}/subjects/").json()["results"]
    assert [row["id"] for row in rows] == ids[::-1]
    for wrong in (ids[:2], [*ids, 999], [ids[0], ids[0], ids[1]], "abc", None, [True, *ids[1:]]):
        assert admin.post(url, {"ids": wrong}).status_code == 409
    admin.post(f"{URL}/subjects/", {"key": "new", "name": "New"})
    assert admin.get(f"{URL}/subjects/").json()["results"][-1]["key"] == "new"
    viewer = signed_in(make_admin("viewer"))
    assert viewer.post(url, {"ids": ids}).status_code == 403


# --- what a class offers -----------------------------------------------------------------


def test_offer_of_every_class_works_the_same(admin, classes, board, subject):
    for level in classes:
        url = f"{URL}/class-levels/{level.pk}/offer/"
        assert admin.get(url).json()["cells"] == []
        saved = offer(admin, level, (board, subject, "planned"))
        assert saved.status_code == 200, saved.json()
        cell = {"boardId": board.pk, "subjectId": subject.pk, "status": "planned"}
        assert saved.json()["cells"] == [cell]
    assert Offering.objects.count() == 7
    assert offer(admin, classes[0], (board, subject, "available")).status_code == 200
    assert Offering.objects.filter(status="planned").count() == 6
    assert offer(admin, classes[0]).json()["cells"] == []
    assert Offering.objects.count() == 6
    kinds = AuditEvent.objects.filter(target_type="academics.offering").values_list("action")
    assert {kind for (kind,) in kinds} == {
        actions.ACADEMIC_CREATED,
        actions.ACADEMIC_UPDATED,
        actions.ACADEMIC_DELETED,
    }


def test_offer_conflict_and_bad_values(admin, classes, board, subject):
    url = f"{URL}/class-levels/{classes[0].pk}/offer/"
    seen = admin.get(url).json()["version"]
    cell = {"boardId": board.pk, "subjectId": subject.pk, "status": "planned"}
    good = {
        "boards": [{"boardId": board.pk, "status": "available"}],
        "subjects": [{"subjectId": subject.pk, "status": "available"}],
        "cells": [cell],
    }
    assert admin.send("put", url, {"version": seen, **good}).status_code == 200
    assert admin.send("put", url, {"version": seen, **good, "cells": []}).status_code == 409
    seen = admin.get(url).json()["version"]
    for part, entry in (
        ("boards", good["boards"][0]),
        ("subjects", good["subjects"][0]),
        ("cells", cell),
    ):
        for wrong in (
            None,
            [entry, entry],
            [{**entry, "status": "x"}],
            [{**entry, "more": 1}],
            [1],
        ):
            body = {"version": seen, **good, part: wrong}
            assert admin.send("put", url, body).status_code == 400, (part, wrong)
    hidden = Subject.objects.create(key="h", name="Hidden", is_active=False)
    listed = [*good["subjects"], {"subjectId": hidden.pk, "status": "planned"}]
    assert admin.send("put", url, {"version": seen, **good, "subjects": listed}).status_code == 409
    assert Offering.objects.count() == 1


def test_an_offer_with_a_course_cannot_be_removed(admin, classes, board, subject):
    offer(admin, classes[0], (board, subject, "available"))
    course(Offering.objects.get())
    refused = offer(admin, classes[0])
    assert (refused.status_code, refused.json()["code"]) == (409, "in_use")
    assert refused.json()["usedBy"][0]["label"] == "Test course"
    assert Offering.objects.count() == 1


def test_offer_permissions(classes, board, subject):
    url = f"{URL}/class-levels/{classes[0].pk}/offer/"
    for role in ("viewer", "editor"):
        client = signed_in(make_admin(role))
        assert offer(client, classes[0], (board, subject, "available")).status_code == 403
    assert signed_in(make_admin("enquiry_manager")).get(url).status_code == 403
    publisher = signed_in(make_admin("publisher"))
    assert offer(publisher, classes[0], (board, subject, "available")).status_code == 200


# --- one independent page per class and subject --------------------------------------------


def test_subject_pages_are_separate_and_empty(admin, classes, board, subject):
    body = {"classLevelId": classes[0].pk, "subjectId": subject.pk}
    assert admin.post(PAGES, body).json()["code"] == "not_offered"
    made = []
    for level in classes:
        offer(admin, level, (board, subject, "planned"))
        body = {"classLevelId": level.pk, "subjectId": subject.pk}
        response = admin.post(PAGES, body)
        assert response.status_code == 201, response.json()
        page = response.json()
        assert page["path"] == f"/class-{level.number}/test-subject"
        assert (page["isPublished"], page["content"]["sections"]) == (False, [])
        assert page["kind"] == "subject" and not page["isSystem"]
        made.append(page)
        assert admin.post(PAGES, body).json()["code"] == "page_exists"
    rows = admin.get(PAGES).json()["results"]
    assert {(r["classLevelId"], r["subjectId"]) for r in rows} == {
        (level.pk, subject.pk) for level in classes
    }
    before = list(Page.objects.exclude(pk=made[0]["id"]).order_by("pk").values())
    content = made[0]["content"]
    content["seo"]["description"] = "Only Class 6"
    saved = admin.send(
        "put",
        f"/api/admin/cms/pages/{made[0]['id']}/draft/",
        {"lockVersion": 1, "content": content},
    )
    assert saved.status_code == 200, saved.json()
    assert list(Page.objects.exclude(pk=made[0]["id"]).order_by("pk").values()) == before


def test_only_a_super_admin_creates_subject_pages(classes, board, subject):
    offer(signed_in(make_admin("super_admin")), classes[0], (board, subject, "planned"))
    body = {"classLevelId": classes[0].pk, "subjectId": subject.pk}
    for role in ("publisher", "editor", "viewer", "enquiry_manager"):
        assert signed_in(make_admin(role)).post(PAGES, body).status_code == 403
    assert not Page.objects.exists()


def test_the_tables():
    tables = {t for t in connection.introspection.table_names() if t.startswith("academics_")}
    assert len(tables) == 14
