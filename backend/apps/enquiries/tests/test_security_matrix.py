"""Stage 4B-7: one complete access matrix for every enquiry endpoint.

Every endpoint × every role, signed-out visitors, expired sessions, revoked
roles and requests without the CSRF token, plus a check that no personal
detail reaches a log line. Synthetic data only, in the protected test
database; nothing here touches the development database.
"""

from __future__ import annotations

import logging
import time

import pytest
from django.core.cache import cache

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.enquiries.models import (
    EnquiryEvent,
    EnquiryNote,
    PrivacyRequest,
    PrivacyStatus,
    Submission,
)

from .test_admin_actions import sample

pytestmark = pytest.mark.django_db

BASE = "/api/admin/enquiries/"
ROLES = ["super_admin", "enquiry_manager", "publisher", "editor", "viewer"]
ALLOWED = {"super_admin", "enquiry_manager"}


def _open_request(s: Submission, status: str = PrivacyStatus.UNVERIFIED, verifier=None) -> int:
    request = PrivacyRequest.objects.create(
        submission=s,
        requester="self",
        channel="other_channel",
        reason="incorrect_details",
        status=status,
        verification_method="email_on_record" if status == PrivacyStatus.VERIFIED else "",
        verified_by=verifier,
        verified_by_email=verifier.email if verifier else "",
    )
    return request.pk


def _requests(colleague):
    """(name, method, url, body, success status) for each endpoint, built on fresh data."""
    s, other = sample(), sample()
    unverified = sample()
    verified = sample()
    return [
        ("overview", "get", BASE + "overview/", None, 200),
        ("list", "get", BASE, None, 200),
        ("search", "post", BASE + "search/", {"q": "Private"}, 200),
        ("detail", "get", f"{BASE}{s.reference}/", None, 200),
        (
            "status",
            "post",
            f"{BASE}{s.reference}/status/",
            {"status": "closed", "lockVersion": 1},
            200,
        ),
        (
            "assignee",
            "post",
            f"{BASE}{other.reference}/assignee/",
            {"assignee": colleague.pk, "lockVersion": 1},
            200,
        ),
        ("notes", "post", f"{BASE}{s.reference}/notes/", {"body": "A note."}, 201),
        (
            "duplicate",
            "post",
            f"{BASE}{other.reference}/duplicate/",
            {"duplicateOf": s.reference, "lockVersion": 2},
            200,
        ),
        (
            "privacy record",
            "post",
            f"{BASE}{s.reference}/privacy-requests/",
            {"requester": "self", "channel": "other_channel", "reason": "other"},
            201,
        ),
        (
            "privacy verify",
            "post",
            f"{BASE}{unverified.reference}/privacy-requests/{_open_request(unverified)}/verify/",
            {"method": "email_on_record"},
            200,
        ),
        (
            "privacy decline",
            "post",
            f"{BASE}{unverified.reference}/privacy-requests/{PrivacyRequest.objects.get(submission=unverified).pk}/decline/",
            {"reason": "withdrawn"},
            200,
        ),
        (
            "privacy apply",
            "post",
            f"{BASE}{verified.reference}/privacy-requests/"
            f"{_open_request(verified, PrivacyStatus.VERIFIED, colleague)}/apply/",
            {"changes": {"name": "Corrected Parent"}, "lockVersion": 1},
            200,
        ),
    ]


def _send(client: AdminClient, method: str, url: str, body, **kwargs):
    return client.get(url) if method == "get" else client.post(url, body, **kwargs)


def _snapshot():
    return (
        list(
            Submission.objects.order_by("pk").values_list(
                "status", "assigned_to", "duplicate_of", "name", "lock_version"
            )
        ),
        EnquiryNote.objects.count(),
        EnquiryEvent.objects.count(),
        list(PrivacyRequest.objects.order_by("pk").values_list("status")),
    )


@pytest.mark.parametrize("role", ROLES)
def test_every_endpoint_for_every_role(role):
    user = make_admin(role)
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    client = signed_in(user)
    # In order: "duplicate" uses version 2 of `other`, which "assignee" has just changed.
    for name, method, url, body, ok in _requests(colleague):
        before = _snapshot()
        response = _send(client, method, url, body)
        if role in ALLOWED:
            assert response.status_code == ok, (name, response.status_code, response.content)
        else:
            assert response.status_code == 403, (role, name, response.status_code)
            assert _snapshot() == before, (role, name)


def test_signed_out_visitors_get_401_on_every_endpoint_and_change_nothing():
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    client = AdminClient()
    for name, method, url, body, _ in _requests(colleague):
        before = _snapshot()
        assert _send(client, method, url, body).status_code == 401, name
        assert _snapshot() == before, name


@pytest.mark.parametrize(
    ("label", "keys"),
    [
        ("idle", {"adm_seen_at": time.time() - 31 * 60}),
        ("absolute", {"adm_auth_at": time.time() - 8 * 3600 - 5}),
    ],
)
def test_an_expired_session_gets_401_on_every_endpoint(label, keys):
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    for name, method, url, body, _ in _requests(colleague):
        cache.clear()  # a fresh sign-in per endpoint; the sign-in rate limit is tested elsewhere
        client = signed_in(
            make_admin("super_admin", email=f"sa-{label}-{name.replace(' ', '-')}@example.test")
        )
        store = client.session()
        for key, value in keys.items():
            store[key] = value
        store.save()
        before = _snapshot()
        assert _send(client, method, url, body).status_code == 401, (label, name)
        assert _snapshot() == before, (label, name)


def test_a_role_revoked_mid_session_is_refused_on_every_endpoint():
    user = make_admin("enquiry_manager")
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    client = signed_in(user)
    assert client.get(BASE + "overview/").status_code == 200
    user.groups.clear()
    for name, method, url, body, _ in _requests(colleague):
        before = _snapshot()
        assert _send(client, method, url, body).status_code == 403, name
        assert _snapshot() == before, name


def test_every_change_needs_the_csrf_token():
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    client = signed_in(make_admin("super_admin"))
    for name, method, url, body, _ in _requests(colleague):
        if method == "get" or name == "search":
            continue
        before = _snapshot()
        assert _send(client, method, url, body, csrf=False).status_code == 403, name
        assert _snapshot() == before, name


def test_no_personal_detail_reaches_a_log_line(caplog):
    caplog.set_level(logging.DEBUG)
    colleague = make_admin("enquiry_manager", email="colleague@example.test")
    client = signed_in(make_admin("super_admin"))
    for _name, method, url, body, _ in _requests(colleague):
        _send(client, method, url, body)
    client.post(BASE + "search/", {"q": "+919876543210"})
    client.post(BASE + "search/", {"q": "parent.person@example.com"})
    client.get(BASE + "?q=Private")  # refused: search terms never go in the address
    text = "\n".join(r.getMessage() for r in caplog.records)
    for value in (
        "Private Parent",
        "Corrected Parent",
        "9876543210",
        "parent.person@example.com",
        "Kiran Student",
    ):
        assert value not in text, value
