"""Stage 4A-3: the six forms on the server.

Synthetic data only; guarded test database (conftest.py). Academic records
are created per test; "verified" means active and "available".
"""

from __future__ import annotations

import logging

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.academics import models as academics
from apps.enquiries import protection, storage
from apps.enquiries.choices import NOT_SURE
from apps.enquiries.models import Form, Submission

from .test_forms_api import ORIGIN, client, contact_payload, enquiry_payload, forms_settings, post

pytestmark = pytest.mark.django_db

AVAILABLE = academics.Availability.AVAILABLE
URL = {
    "contact": "/api/forms/contact/",
    "student": "/api/forms/student-enquiry/",
    "parent": "/api/forms/enquiry/",
    "course": "/api/forms/course-enquiry/",
    "class": "/api/forms/class-enquiry/",
    "callback": "/api/forms/callback-request/",
}
OPTIONS_URL = "/api/forms/options/"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()  # rate-limit counts must not leak between tests
    yield
    cache.clear()


@pytest.fixture
def enabled():
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES={"burst": "1000/min", "sustained": "1000/hour"}),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        yield


@pytest.fixture
def records():
    """Class 9 and 10; CBSE available in 10 only; one more board only PLANNED;
    Mathematics available in 10; a course covering Class 10 CBSE Mathematics;
    an inactive course; a course on a planned offering."""
    c9 = academics.ClassLevel.objects.create(number=9, name="Class 9")
    c10 = academics.ClassLevel.objects.create(number=10, name="Class 10")
    cbse = academics.Board.objects.create(key="cbse", name="CBSE")
    planned = academics.Board.objects.create(key="state-board", name="State Board")
    maths = academics.Subject.objects.create(key="mathematics", name="Mathematics")
    academics.ClassBoard.objects.create(class_level=c10, board=cbse, status=AVAILABLE)
    academics.ClassBoard.objects.create(
        class_level=c10, board=planned, status=academics.Availability.PLANNED
    )
    academics.ClassSubject.objects.create(class_level=c10, subject=maths, status=AVAILABLE)
    offered = academics.Offering.objects.create(
        class_level=c10, board=cbse, subject=maths, status=AVAILABLE
    )
    not_yet = academics.Offering.objects.create(
        class_level=c9, board=cbse, subject=maths, status=academics.Availability.PLANNED
    )
    course = academics.Course.objects.create(key="maths-10", name="Mathematics Class 10")
    academics.CourseOffering.objects.create(course=course, offering=offered)
    hidden = academics.Course.objects.create(key="old-course", name="Old", is_active=False)
    academics.CourseOffering.objects.create(course=hidden, offering=offered)
    future = academics.Course.objects.create(key="maths-9", name="Mathematics Class 9")
    academics.CourseOffering.objects.create(course=future, offering=not_yet)


def payload(form: str, **overrides) -> dict:
    common = {"privacy_acknowledged": True, "website": "", "form_token": protection.issue_token()}
    data = {
        "contact": contact_payload(),
        "parent": enquiry_payload(),
        "student": {
            **common,
            "student_name": "Test Student",
            "student_class": 10,
            "board": NOT_SURE,
            "subject": "",
            "message": "",
            "guardian_name": "Test Guardian",
            "guardian_mobile": "98765 43210",
            "guardian_email": "Guardian.Test@Example.com",
        },
        "course": {
            **common,
            "name": "Test Person",
            "role": "parent_guardian",
            "mobile": "9123456789",
            "email": "",
            "course": NOT_SURE,
            "student_class": "",
            "message": "",
        },
        "class": {
            **common,
            "name": "Test Person",
            "role": "student_adult",
            "mobile": "+91 91234 56789",
            "email": "person.test@example.com",
            "student_class": 12,
            "board": "",
            "message": "A synthetic question about a class.",
        },
        "callback": {
            **common,
            "name": "Test Person",
            "mobile": "09123456789",
            "preferred_time": "evening",
            "student_class": None,
            "topic": "",
        },
    }[form]
    data.update(overrides)
    return data


# --- each form saves the right row ------------------------------------------------------------


@pytest.mark.parametrize(
    ("form", "stored", "prefix"),
    [
        ("contact", Form.CONTACT, "MSG-"),
        ("student", Form.STUDENT_ENQUIRY, "STU-"),
        ("parent", Form.PARENT_ENQUIRY, "PAR-"),
        ("course", Form.COURSE_ENQUIRY, "CRS-"),
        ("class", Form.CLASS_ENQUIRY, "CLS-"),
        ("callback", Form.CALLBACK_REQUEST, "CBK-"),
    ],
)
def test_each_form_saves_one_row_of_its_kind(enabled, form, stored, prefix):
    token = protection.issue_token()
    response = post(URL[form], payload(form, form_token=token))
    assert response.status_code == 201, response.json()
    body = response.json()
    assert set(body) == {"status", "reference"} and body["reference"].startswith(prefix)
    row = Submission.objects.get()
    assert row.form == stored and row.reference == body["reference"]
    assert row.form_token_hash == storage.token_hash(token)


def test_student_enquiry_stores_guardian_contact_only(enabled):
    response = post(
        URL["student"],
        payload("student", student_mobile="9999999999", student_email="kid.test@example.com"),
    )
    assert response.status_code == 201
    row = Submission.objects.get()
    assert row.name == "Test Guardian"  # the person the academy replies to
    assert row.mobile == "+919876543210"
    assert row.email == "guardian.test@example.com"
    assert row.student_name == "Test Student"
    stored = str(Submission.objects.values().get())
    assert "9999999999" not in stored and "kid.test" not in stored


def test_student_enquiry_has_no_student_contact_fields():
    from apps.enquiries.serializers import StudentEnquirySerializer

    fields = set(StudentEnquirySerializer().fields)
    assert {"guardian_name", "guardian_mobile", "guardian_email"} <= fields
    assert not {"mobile", "email", "student_mobile", "student_email"} & fields


@pytest.mark.parametrize(
    ("form", "missing"),
    [
        ("student", ["student_name", "student_class", "guardian_name", "guardian_mobile"]),
        ("course", ["name", "role", "mobile", "course"]),
        ("class", ["name", "role", "mobile", "student_class", "message"]),
        ("callback", ["name", "mobile", "preferred_time"]),
    ],
)
def test_required_fields(enabled, form, missing):
    data = payload(form)
    for field in missing:
        data.pop(field)
    response = post(URL[form], data)
    assert response.status_code == 400
    assert set(missing) <= set(response.json()["errors"])
    assert Submission.objects.count() == 0


@pytest.mark.parametrize(
    ("form", "overrides", "field"),
    [
        ("student", {"guardian_mobile": "12345"}, "guardian_mobile"),
        ("student", {"guardian_email": "nope"}, "guardian_email"),
        ("student", {"student_name": "<b>x</b>"}, "student_name"),
        ("student", {"student_class": 5}, "student_class"),
        ("course", {"role": "teacher"}, "role"),
        ("course", {"message": "x" * 1001}, "message"),
        ("class", {"message": "short"}, "message"),
        ("class", {"student_class": 13}, "student_class"),
        ("callback", {"preferred_time": "midnight"}, "preferred_time"),
        ("callback", {"topic": "fees"}, "topic"),
        ("callback", {"mobile": "5876543210"}, "mobile"),
        ("contact", {"category": "jobs"}, "category"),
    ],
)
def test_wrong_values_are_refused(enabled, form, overrides, field):
    response = post(URL[form], payload(form, **overrides))
    assert response.status_code == 400
    assert field in response.json()["errors"]
    assert Submission.objects.count() == 0


def test_callback_request_stores_no_email(enabled):
    response = post(URL["callback"], payload("callback", email="person.test@example.com"))
    assert response.status_code == 201
    row = Submission.objects.get()
    assert row.email == "" and row.preferred_time == "evening"
    assert row.choice_labels == {"preferred_time": "Evening"}


# --- academic choices -------------------------------------------------------------------------


def test_without_records_only_not_sure_is_accepted(enabled):
    refused = post(URL["parent"], enquiry_payload(board="cbse"))
    assert refused.status_code == 400 and "board" in refused.json()["errors"]
    accepted = post(URL["parent"], enquiry_payload())
    assert accepted.status_code == 201
    row = Submission.objects.get()
    assert (row.board, row.subject) == (NOT_SURE, NOT_SURE)
    assert row.choice_labels == {"board": "Not sure yet", "subject": "Not sure yet"}


@pytest.mark.parametrize(
    ("form", "overrides", "ok"),
    [
        ("parent", {"board": "cbse", "subject": "mathematics"}, True),
        ("parent", {"board": "state-board"}, False),  # only planned
        ("parent", {"board": "cbse", "student_class": 9}, False),  # not for this class
        ("parent", {"subject": "science"}, False),  # no such record
        ("student", {"board": "cbse", "subject": "mathematics"}, True),
        ("student", {"board": "cbse", "student_class": 9}, False),
        ("class", {"student_class": 10, "board": "cbse"}, True),
        ("class", {"student_class": 10, "board": "state-board"}, False),
        ("course", {"course": "maths-10"}, True),
        ("course", {"course": "maths-10", "student_class": 10}, True),
        ("course", {"course": "maths-10", "student_class": 9}, False),  # not for this class
        ("course", {"course": "old-course"}, False),  # inactive
        ("course", {"course": "maths-9"}, False),  # offering only planned
        ("course", {"course": "no-such"}, False),
    ],
)
def test_only_verified_records_are_accepted(enabled, records, form, overrides, ok):
    response = post(URL[form], payload(form, **overrides))
    assert (response.status_code == 201) is ok, response.json()
    assert Submission.objects.count() == (1 if ok else 0)


def test_inactive_records_are_not_offered(enabled, records):
    academics.Board.objects.filter(key="cbse").update(is_active=False)
    response = post(URL["parent"], payload("parent", board="cbse", subject="mathematics"))
    assert response.status_code == 400 and "board" in response.json()["errors"]


def test_labels_shown_at_the_time_are_kept(enabled, records):
    post(URL["course"], payload("course", course="maths-10", student_class=10))
    row = Submission.objects.get()
    assert row.course == "maths-10" and row.choice_labels == {"course": "Mathematics Class 10"}
    academics.Course.objects.filter(key="maths-10").update(name="Renamed")
    row.refresh_from_db()
    assert row.choice_labels == {"course": "Mathematics Class 10"}


@pytest.mark.parametrize("form", ["student", "parent", "course", "class", "callback"])
def test_programme_comes_from_the_class_never_the_request(enabled, form):
    response = post(URL[form], payload(form, student_class=11, programme="foundation"))
    assert response.status_code == 201, response.json()
    row = Submission.objects.get()
    assert row.student_class == 11 and row.programme == "aspire"


def test_no_class_means_no_programme(enabled):
    post(URL["callback"], payload("callback", programme="aspire"))
    row = Submission.objects.get()
    assert row.student_class is None and row.programme == ""


# --- options endpoint -------------------------------------------------------------------------


def test_options_show_nothing_while_forms_are_off(records):
    response = client().get(OPTIONS_URL)
    assert response.status_code == 200
    assert response.json() == {"enabled": False}
    assert response["Cache-Control"] == "no-store"


def test_options_list_only_verified_records(enabled, records):
    body = client().get(OPTIONS_URL).json()
    not_sure = {"value": NOT_SURE, "label": "Not sure yet"}
    assert body["enabled"] is True
    assert body["boards"]["10"] == [{"value": "cbse", "label": "CBSE"}, not_sure]
    assert body["boards"]["9"] == [not_sure]
    assert body["subjects"]["10"] == [{"value": "mathematics", "label": "Mathematics"}, not_sure]
    assert body["courses"] == [{"value": "maths-10", "label": "Mathematics Class 10"}, not_sure]
    assert body["courseClasses"] == {"maths-10": [10]}
    assert [c["value"] for c in body["classes"]] == ["6", "7", "8", "9", "10", "11", "12"]
    assert {c["value"] for c in body["callbackTimes"]} == {
        "morning",
        "afternoon",
        "evening",
        "any_time",
    }


# --- protections apply to every form ----------------------------------------------------------


@pytest.mark.parametrize("form", list(URL))
def test_every_form_is_off_by_default(form):
    with override_settings(CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        response = post(URL[form], payload(form))
    assert response.status_code == 503 and response.json() == {"status": "disabled"}
    assert Submission.objects.count() == 0


@pytest.mark.parametrize("form", list(URL))
@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"origin": "https://evil.example"}, 403),
        ({"header": False}, 403),
    ],
)
def test_every_form_checks_origin_and_header(enabled, form, kwargs, code):
    assert post(URL[form], payload(form), **kwargs).status_code == code


@pytest.mark.parametrize("form", list(URL))
def test_every_form_has_the_spam_checks(enabled, form):
    assert post(URL[form], payload(form, website="http://spam.example")).status_code == 400
    assert post(URL[form], payload(form, form_token="forged")).status_code == 400
    assert Submission.objects.count() == 0


def test_one_token_one_row_across_all_six_forms(enabled):
    token = protection.issue_token()
    first = post(URL["callback"], payload("callback", form_token=token))
    assert first.status_code == 201
    for form in URL:
        replay = post(URL[form], payload(form, form_token=token))
        assert replay.status_code == 409
        assert replay.json() == {"status": "duplicate", "reference": first.json()["reference"]}
    assert Submission.objects.count() == 1


def test_one_rate_limit_budget_covers_the_new_forms():
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES={"burst": "3/min", "sustained": "100/hour"}),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        codes = [
            post(URL[form], payload(form)).status_code
            for form in ("student", "course", "class", "callback")
        ]
    assert codes == [201, 201, 201, 429]


def test_nothing_submitted_is_logged(enabled, records, caplog):
    caplog.set_level(logging.DEBUG)
    token = protection.issue_token()
    data = payload(
        "student",
        form_token=token,
        board="cbse",
        message="Private synthetic words.",
        guardian_email="guardian.private@example.com",
    )
    post(URL["student"], data, REMOTE_ADDR="203.0.113.9")
    post(URL["student"], data, REMOTE_ADDR="203.0.113.9")
    post(URL["class"], payload("class", message="x"), REMOTE_ADDR="203.0.113.9")
    text = caplog.text
    for secret in (
        token,
        storage.token_hash(token),
        "203.0.113.9",
        "Test Guardian",
        "Test Student",
        "guardian.private@example.com",
        "+919876543210",
        "Private synthetic words.",
    ):
        assert secret not in text
    assert "Form student_enquiry received." in text
    assert "Form student_enquiry duplicate refused." in text
