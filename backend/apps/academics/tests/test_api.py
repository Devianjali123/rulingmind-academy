"""Academic structure API: permissions, strict types, protection, audit."""

from __future__ import annotations

import json

import pytest

from apps.academics.models import Board, ClassLevel, Course, Offering, Subject
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.tests.helpers import make_page

pytestmark = pytest.mark.django_db

URL = "/api/admin/academics"


def delete(client, url, seen=None):
    """Names the version that was seen, as the console does."""
    seen = seen or client.get(url).json()["updatedAt"]
    return client.client.delete(
        url,
        data=json.dumps({"updatedAt": seen}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.token,
    )


RESOURCES = [
    "programmes",
    "class-levels",
    "boards",
    "subjects",
    "offerings",
    "academic-years",
    "delivery-modes",
    "courses",
    "batches",
    "fees",
]


def test_every_resource_starts_empty():
    client = signed_in(make_admin("viewer"))
    for resource in RESOURCES:
        response = client.get(f"{URL}/{resource}/")
        assert response.status_code == 200, resource
        assert response.json() == {"results": []}
    assert client.get(f"{URL}/unknown/").status_code == 404


def test_access_rules():
    assert AdminClient().get(f"{URL}/boards/").status_code == 401
    assert signed_in(make_admin("enquiry_manager")).get(f"{URL}/boards/").status_code == 403
    for role in ("viewer", "editor"):
        client = signed_in(make_admin(role))
        assert client.post(f"{URL}/boards/", {"key": "b", "name": "B"}).status_code == 403
    for role in ("publisher", "super_admin"):
        client = signed_in(make_admin(role))
        response = client.post(f"{URL}/boards/", {"key": f"b-{role[0]}", "name": "Board"})
        assert response.status_code == 201, response.content


def test_create_update_with_camel_case_and_audit_names_only():
    client = signed_in(make_admin("publisher"))
    response = client.post(
        f"{URL}/boards/",
        {"key": "test-board", "name": "Distinct board 9K", "shortName": "TB", "sortOrder": 2},
    )
    assert response.status_code == 201
    body = response.json()
    assert (body["key"], body["shortName"], body["sortOrder"], body["isActive"]) == (
        "test-board",
        "TB",
        2,
        True,
    )
    response = client.patch(f"{URL}/boards/{body['id']}/", {**body, "description": "Changed 4Z"})
    assert response.status_code == 200, response.content
    created, updated = AuditEvent.objects.filter(target_type="academics.board").order_by("id")
    assert created.action == actions.ACADEMIC_CREATED
    assert (updated.action, updated.changed_fields) == (actions.ACADEMIC_UPDATED, ["description"])
    text = json.dumps(list(AuditEvent.objects.values("changed_fields", "reason")))
    assert "Changed 4Z" not in text


@pytest.mark.parametrize(
    "data",
    [
        {"number": "10", "name": "Class 10"},
        {"number": 13, "name": "Class 13"},
        {"number": 5, "name": "Class 5"},
        {"number": 10, "name": "Class 10", "isActive": "yes"},
        {"number": 10, "name": "<b>Class</b>"},
        {"number": 10, "name": "Class 10", "secret": 1},
        {"number": 10},
        {"number": 10, "name": "Class 10", "programmeId": 999},
    ],
)
def test_strict_validation(data):
    client = signed_in(make_admin("publisher"))
    response = client.post(f"{URL}/class-levels/", data)
    assert response.status_code == 400, data
    assert response.json()["code"] == "invalid"
    assert not ClassLevel.objects.exists()


def test_offering_unique_and_protected_delete():
    client = signed_in(make_admin("publisher"))
    level = ClassLevel.objects.create(number=10, name="Class 10")
    board = Board.objects.create(key="b", name="Board")
    subject = Subject.objects.create(key="s", name="Subject")
    data = {"classLevelId": level.pk, "boardId": board.pk, "subjectId": subject.pk}
    # Only for a whole class, so that the history of the class is complete.
    assert client.post(f"{URL}/offerings/", data).json()["code"] == "use_offer"
    row = Offering.objects.create(class_level=level, board=board, subject=subject)
    assert client.patch(f"{URL}/offerings/{row.pk}/", data).json()["code"] == "use_offer"
    assert delete(client, f"{URL}/offerings/{row.pk}/").json()["code"] == "use_offer"
    response = delete(client, f"{URL}/boards/{board.pk}/")
    assert response.status_code == 409 and response.json()["code"] == "in_use"
    assert Board.objects.filter(pk=board.pk).exists()
    assert Offering.objects.count() == 1


def test_class_level_used_by_page_is_protected():
    client = signed_in(make_admin("publisher"))
    level = ClassLevel.objects.create(number=7, name="Class 7")
    page = make_page(path="/class-7", kind="class")
    page.class_level = level
    page.save()
    assert delete(client, f"{URL}/class-levels/{level.pk}/").status_code == 409


def test_fee_rules():
    client = signed_in(make_admin("super_admin"))
    course = Course.objects.create(key="c", name="Course")
    base = {"label": "Fee", "amount": "1500.00"}
    assert client.post(f"{URL}/fees/", base).status_code == 400  # no course or batch
    assert (
        client.post(f"{URL}/fees/", {**base, "amount": 1500.5, "courseId": course.pk}).status_code
        == 400
    )
    assert (
        client.post(f"{URL}/fees/", {**base, "amount": "-1", "courseId": course.pk}).status_code
        == 400
    )
    response = client.post(f"{URL}/fees/", {**base, "courseId": course.pk})
    assert response.status_code == 201
    body = response.json()
    assert (body["amount"], body["currency"], body["isApproved"]) == ("1500.00", "INR", False)


def test_one_current_academic_year_and_dates():
    client = signed_in(make_admin("super_admin"))
    year = {"name": "Year A", "startsOn": "2027-06-01", "endsOn": "2028-03-31", "isCurrent": True}
    assert client.post(f"{URL}/academic-years/", year).status_code == 201
    second = {**year, "name": "Year B"}
    response = client.post(f"{URL}/academic-years/", second)
    assert response.status_code == 400 and "isCurrent" in response.json()["fields"]
    backwards = {**year, "name": "Year C", "isCurrent": False, "endsOn": "2027-01-01"}
    assert client.post(f"{URL}/academic-years/", backwards).status_code == 400
    bad_date = {**year, "name": "Year D", "isCurrent": False, "startsOn": "2027-02-30"}
    assert client.post(f"{URL}/academic-years/", bad_date).status_code == 400


def test_batches_are_unpublished_by_default():
    client = signed_in(make_admin("super_admin"))
    course = Course.objects.create(key="c", name="Course")
    year = client.post(
        f"{URL}/academic-years/",
        {"name": "Year", "startsOn": "2027-06-01", "endsOn": "2028-03-31"},
    ).json()
    response = client.post(
        f"{URL}/batches/", {"name": "Batch", "courseId": course.pk, "academicYearId": year["id"]}
    )
    assert response.status_code == 201
    assert (response.json()["isPublished"], response.json()["status"]) == (False, "planned")
