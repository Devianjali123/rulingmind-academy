"""API tests for the public enquiry and contact forms.

Synthetic data only; runs against the guarded test_rulingmind_academy_*
database (see conftest.py). Each test starts with an empty cache so rate
limits do not leak between tests.
"""

from __future__ import annotations

import copy
import json

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from apps.enquiries import protection
from apps.enquiries.choices import NOT_SURE
from apps.enquiries.models import Form, Programme, Submission

ORIGIN = "http://localhost:3000"
ENQUIRY_URL = "/api/forms/enquiry/"
CONTACT_URL = "/api/forms/contact/"
CONFIG_URL = "/api/forms/config/"


def parent_enquiries():
    return Submission.objects.filter(form=Form.PARENT_ENQUIRY)


def contact_messages():
    return Submission.objects.filter(form=Form.CONTACT)


def forms_settings(**overrides):
    value = copy.deepcopy(settings.ACADEMY_FORMS)
    value.update({"ENABLED": True, "MIN_FILL_SECONDS": 0})
    value.update(overrides)
    return value


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def class10_records():
    """Synthetic verified academic records: Class 10, CBSE, Mathematics."""
    from apps.academics import models as academics

    available = academics.Availability.AVAILABLE
    level = academics.ClassLevel.objects.create(number=10, name="Class 10")
    board = academics.Board.objects.create(key="cbse", name="CBSE")
    subject = academics.Subject.objects.create(key="mathematics", name="Mathematics")
    academics.ClassBoard.objects.create(class_level=level, board=board, status=available)
    academics.ClassSubject.objects.create(class_level=level, subject=subject, status=available)
    return level, board, subject


@pytest.fixture
def enabled():
    with override_settings(ACADEMY_FORMS=forms_settings(), CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        yield


def client() -> APIClient:
    return APIClient()


def post(url: str, payload: dict, *, origin: str | None = ORIGIN, header: bool = True, **extra):
    headers = {}
    if origin:
        headers["HTTP_ORIGIN"] = origin
    if header:
        headers["HTTP_X_ACADEMY_FORM"] = "1"
    headers.update(extra)
    return client().post(url, data=json.dumps(payload), content_type="application/json", **headers)


def enquiry_payload(**overrides) -> dict:
    data = {
        "parent_name": "Test Parent",
        "mobile": "98765 43210",
        "email": "Parent.Test@Example.com",
        "student_name": "",
        "student_class": 10,
        "board": NOT_SURE,  # valid without any academic records
        "subject": NOT_SURE,
        "message": "Synthetic test enquiry.",
        "privacy_acknowledged": True,
        "website": "",
        "form_token": protection.issue_token(),
    }
    data.update(overrides)
    return data


def contact_payload(**overrides) -> dict:
    data = {
        "name": "Test Person",
        "role": "parent_guardian",
        "email": "person.test@example.com",
        "mobile": "",
        "category": "general",
        "message": "This is a synthetic contact message.",
        "privacy_acknowledged": True,
        "website": "",
        "form_token": protection.issue_token(),
    }
    data.update(overrides)
    return data


# --- configuration -----------------------------------------------------------


def test_config_reports_disabled_by_default():
    assert settings.ACADEMY_FORMS["ENABLED"] is False
    response = client().get(CONFIG_URL)
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is False
    assert isinstance(body["token"], str) and body["token"]
    assert response["Cache-Control"] == "no-store"


@pytest.mark.django_db
def test_submissions_rejected_while_disabled():
    with override_settings(CSRF_TRUSTED_ORIGINS=[ORIGIN]):
        response = post(ENQUIRY_URL, enquiry_payload())
    assert response.status_code == 503
    assert response.json() == {"status": "disabled"}
    assert parent_enquiries().count() == 0


# --- valid submissions ------------------------------------------------------------


@pytest.mark.django_db
def test_valid_enquiry_is_saved_and_normalised(enabled, class10_records):
    response = post(ENQUIRY_URL, enquiry_payload(board="cbse", subject="mathematics"))
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "received"
    assert body["reference"].startswith("PAR-")
    assert set(body) == {"status", "reference"}  # no personal data echoed

    enquiry = parent_enquiries().get()
    assert enquiry.name == "Test Parent"
    assert enquiry.board == "cbse" and enquiry.subject == "mathematics"
    assert enquiry.choice_labels == {"board": "CBSE", "subject": "Mathematics"}
    assert len(enquiry.form_token_hash) == 64
    assert enquiry.mobile == "+919876543210"
    assert enquiry.email == "parent.test@example.com"
    assert enquiry.programme == Programme.EXCEL
    assert enquiry.privacy_notice_version == settings.ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]
    assert str(enquiry) == enquiry.reference


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("student_class", "programme"),
    [(6, "foundation"), (8, "foundation"), (9, "excel"), (11, "aspire"), (12, "aspire")],
)
def test_programme_is_derived_from_class(enabled, student_class, programme):
    response = post(
        ENQUIRY_URL,
        enquiry_payload(student_class=student_class, programme="aspire"),
    )
    assert response.status_code == 201
    assert parent_enquiries().get().programme == programme


@pytest.mark.django_db
def test_valid_contact_message_is_saved(enabled):
    response = post(CONTACT_URL, contact_payload(mobile="+91 91234 56789"))
    assert response.status_code == 201
    assert response.json()["reference"].startswith("MSG-")
    message = contact_messages().get()
    assert message.mobile == "+919123456789"
    assert message.role == "parent_guardian" and message.topic == "general"
    assert message.email == "person.test@example.com"


@pytest.mark.django_db
def test_names_in_other_scripts_are_accepted(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(parent_name="రమేష్ కుమార్"))
    assert response.status_code == 201


# --- validation ----------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"parent_name": ""}, "parent_name"),
        ({"parent_name": "A"}, "parent_name"),
        ({"parent_name": "<script>x</script>"}, "parent_name"),
        ({"parent_name": "Robert'); DROP TABLE x;--"}, "parent_name"),
        ({"mobile": ""}, "mobile"),
        ({"mobile": "12345"}, "mobile"),
        ({"mobile": "5876543210"}, "mobile"),
        ({"email": "not-an-email"}, "email"),
        ({"student_class": 5}, "student_class"),
        ({"student_class": "ten"}, "student_class"),
        ({"board": "icse"}, "board"),
        ({"subject": "history"}, "subject"),
        ({"message": "x" * 1001}, "message"),
        ({"message": "http://a.example http://b.example http://c.example"}, "message"),
        ({"privacy_acknowledged": False}, "privacy_acknowledged"),
    ],
)
def test_enquiry_validation_errors(enabled, overrides, field):
    response = post(ENQUIRY_URL, enquiry_payload(**overrides))
    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "invalid"
    assert field in body["errors"]
    assert parent_enquiries().count() == 0


@pytest.mark.django_db
def test_errors_never_echo_submitted_values(enabled):
    secret = "ZZ-unique-value-ZZ"
    response = post(
        ENQUIRY_URL,
        enquiry_payload(board=secret, subject=secret, student_class=secret, email=secret),
    )
    assert response.status_code == 400
    assert secret not in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"name": ""}, "name"),
        ({"role": "teacher"}, "role"),
        ({"email": ""}, "email"),
        ({"mobile": "000"}, "mobile"),
        ({"category": "sales"}, "category"),
        ({"message": "too short"}, "message"),
        ({"message": "x" * 2001}, "message"),
        ({"privacy_acknowledged": "no"}, "privacy_acknowledged"),
    ],
)
def test_contact_validation_errors(enabled, overrides, field):
    response = post(CONTACT_URL, contact_payload(**overrides))
    assert response.status_code == 400
    assert field in response.json()["errors"]
    assert contact_messages().count() == 0


@pytest.mark.django_db
def test_control_characters_are_removed(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(message="Line one\x07\x1b\nLine two"))
    assert response.status_code == 201
    assert parent_enquiries().get().message == "Line one\nLine two"


@pytest.mark.django_db
def test_null_characters_are_rejected(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(message="bad\x00value"))
    assert response.status_code == 400
    assert "message" in response.json()["errors"]
    assert parent_enquiries().count() == 0


# --- request protection -----------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("origin", [None, "https://evil.example", "http://localhost:3001"])
def test_untrusted_or_missing_origin_is_forbidden(enabled, origin):
    response = post(ENQUIRY_URL, enquiry_payload(), origin=origin)
    assert response.status_code == 403
    assert response.json() == {"status": "forbidden"}


@pytest.mark.django_db
def test_missing_form_header_is_forbidden(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(), header=False)
    assert response.status_code == 403


@pytest.mark.django_db
def test_form_encoded_body_is_refused(enabled):
    response = client().post(
        ENQUIRY_URL,
        data={"parent_name": "Test Parent"},
        HTTP_ORIGIN=ORIGIN,
        HTTP_X_ACADEMY_FORM="1",
    )
    assert response.status_code == 415
    assert parent_enquiries().count() == 0


@pytest.mark.django_db
def test_oversized_body_is_refused(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(message="x" * 9000))
    assert response.status_code == 413


@pytest.mark.django_db
def test_honeypot_rejects(enabled):
    response = post(ENQUIRY_URL, enquiry_payload(website="https://spam.example"))
    assert response.status_code == 400
    assert response.json() == {"status": "rejected"}
    assert parent_enquiries().count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("token", ["", "forged-token", None, 123])
def test_invalid_timing_token_rejects(enabled, token):
    response = post(ENQUIRY_URL, enquiry_payload(form_token=token))
    assert response.status_code == 400
    assert response.json() == {"status": "rejected"}


@pytest.mark.django_db
def test_too_fast_submission_rejects():
    with override_settings(
        ACADEMY_FORMS=forms_settings(MIN_FILL_SECONDS=60), CSRF_TRUSTED_ORIGINS=[ORIGIN]
    ):
        response = post(ENQUIRY_URL, enquiry_payload())
    assert response.status_code == 400
    assert response.json() == {"status": "rejected"}


@pytest.mark.django_db
def test_get_is_not_allowed_on_submission_endpoint(enabled):
    response = client().get(ENQUIRY_URL, HTTP_ORIGIN=ORIGIN, HTTP_X_ACADEMY_FORM="1")
    assert response.status_code == 405


# --- rate limiting -------------------------------------------------------------------------


@pytest.mark.django_db
def test_burst_rate_limit():
    rates = {"burst": "2/min", "sustained": "100/hour"}
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES=rates), CSRF_TRUSTED_ORIGINS=[ORIGIN]
    ):
        codes = [post(CONTACT_URL, contact_payload()).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert contact_messages().count() == 2


@pytest.mark.django_db
def test_sustained_rate_limit_counts_invalid_attempts():
    rates = {"burst": "100/min", "sustained": "3/hour"}
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES=rates), CSRF_TRUSTED_ORIGINS=[ORIGIN]
    ):
        codes = [post(ENQUIRY_URL, enquiry_payload(mobile="1")).status_code for _ in range(3)]
        last = post(ENQUIRY_URL, enquiry_payload())
    assert codes == [400, 400, 400]
    assert last.status_code == 429
    assert last.json() == {"status": "rate_limited"}
    assert parent_enquiries().count() == 0


# --- references -------------------------------------------------------------------------------


@pytest.mark.django_db
def test_references_are_unique_and_unguessable(enabled):
    refs = {post(CONTACT_URL, contact_payload()).json()["reference"] for _ in range(3)}
    assert len(refs) == 3
    for ref in refs:
        assert len(ref) == len("MSG-") + 8
