"""Stage 5-2: one access matrix for every testimonial endpoint.

Every endpoint × every role, signed-out visitors, expired sessions, a role
removed mid-session and requests without the CSRF token, plus checks that no
personal detail reaches a log line or an audit entry. Synthetic data only, in
the protected test database.
"""

from __future__ import annotations

import logging
import time

import pytest
from django.core.cache import cache

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.testimonials.models import Testimonial, TestimonialRevision

from .test_admin_api import BASE, CONSENT, payload

pytestmark = pytest.mark.django_db

ROLES = ["super_admin", "publisher", "editor", "viewer", "enquiry_manager"]
VIEW = {"super_admin", "publisher", "editor", "viewer"}
EDIT = {"super_admin", "publisher", "editor"}
PUBLISH = {"super_admin", "publisher"}
WITHDRAW = {"super_admin", "publisher", "editor"}
PRIVATE_NAME = "Synthetic Private Person"


def _make(author, status: str = "draft", **extra) -> Testimonial:
    t = Testimonial.objects.create(
        person_name=PRIVATE_NAME,
        name_display="full_name",
        person_role="student",
        text="Clear explanations every week.",
        created_by=author,
        **CONSENT_FIELDS,
        **extra,
    )
    TestimonialRevision.objects.create(
        testimonial=t, number=1, action="created", snapshot={"text": t.text}, created_by=author
    )
    if status != "draft":
        t.status = status
        t.save(update_fields=["status"])
    return t


CONSENT_FIELDS = {
    "consent_given_by": "self",
    "consent_giver_name": "Synthetic Consent Giver",
    "consent_date": "2026-12-01",
    "consent_method": "email",
    "consent_proof_reference": "Synthetic proof folder",
    "consent_scope": "Synthetic scope",
}


def _requests(author):
    """(name, method, url, body, success status, who may) on fresh data."""
    draft, review, published, archived = (
        _make(author),
        _make(author, "in_review"),
        _make(author, "published", published_at="2026-12-02T00:00:00Z"),
        _make(author, "archived"),
    )
    two = _make(author)
    TestimonialRevision.objects.create(
        testimonial=two, number=2, action="edited", snapshot={"text": "x"}, created_by=author
    )
    draft2, review2 = _make(author), _make(author, "in_review")

    def one(t, action=""):
        return f"{BASE}{t.reference}/" + (f"{action}/" if action else "")

    return [
        ("overview", "get", BASE + "overview/", None, 200, VIEW),
        ("list", "get", BASE, None, 200, VIEW),
        ("search", "post", BASE + "search/", {"q": "Synthetic"}, 200, VIEW),
        ("detail", "get", one(draft), None, 200, VIEW),
        ("history", "get", one(draft, "history"), None, 200, VIEW),
        ("create", "post", BASE + "create/", payload(), 201, EDIT),
        ("preview", "post", BASE + "preview/", {"text": "Hello"}, 200, EDIT),
        ("edit", "post", one(draft, "edit"), {"personRole": "other", "lockVersion": 1}, 200, EDIT),
        ("submit", "post", one(draft2, "submit"), {"lockVersion": 1}, 200, EDIT),
        ("return", "post", one(review2, "return"), {"lockVersion": 1}, 200, EDIT | PUBLISH),
        (
            "publish",
            "post",
            one(review, "publish"),
            {"lockVersion": 1, "confirmNoClaims": True},
            200,
            PUBLISH,
        ),
        ("unpublish", "post", one(published, "unpublish"), {"lockVersion": 1}, 200, PUBLISH),
        ("archive", "post", one(two, "archive"), {"lockVersion": 1}, 200, EDIT),
        ("restore", "post", one(archived, "restore"), {"lockVersion": 1}, 200, EDIT),
        (
            "restore revision",
            "post",
            one(two, "history/1/restore"),
            {"lockVersion": 1},
            None,  # 409 or 200 depending on order; only access is checked
            EDIT,
        ),
        ("withdraw", "post", one(draft, "withdraw-consent"), {}, 200, WITHDRAW),
    ]


def _send(client: AdminClient, method: str, url: str, body, **kwargs):
    return client.get(url) if method == "get" else client.post(url, body, **kwargs)


def _snapshot():
    return (
        list(
            Testimonial.objects.order_by("pk").values_list(
                "status", "person_role", "lock_version", "consent_withdrawn_at"
            )
        ),
        TestimonialRevision.objects.count(),
    )


@pytest.mark.parametrize("role", ROLES)
def test_every_endpoint_for_every_role(role):
    author = make_admin("editor", email="author@example.test")
    client = signed_in(make_admin(role, email=f"{role}-user@example.test"))
    for name, method, url, body, ok, allowed in _requests(author):
        before = _snapshot()
        response = _send(client, method, url, body)
        if role in allowed:
            if ok is not None:
                assert response.status_code == ok, (role, name, response.content)
            else:
                assert response.status_code != 403, (role, name)
        else:
            assert response.status_code == 403, (role, name, response.status_code)
            assert _snapshot() == before, (role, name)
            assert response.json()["code"] == "forbidden"


def test_signed_out_visitors_get_401_and_change_nothing():
    author = make_admin("editor", email="author@example.test")
    client = AdminClient()
    for name, method, url, body, *_ in _requests(author):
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
def test_an_expired_session_gets_401_everywhere(label, keys):
    author = make_admin("editor", email="author@example.test")
    for name, method, url, body, *_ in _requests(author):
        cache.clear()  # a fresh sign-in per endpoint (the sign-in limit is tested elsewhere)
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


def test_a_role_removed_mid_session_is_refused():
    author = make_admin("editor", email="author@example.test")
    user = make_admin("publisher", email="pub@example.test")
    client = signed_in(user)
    assert client.get(BASE + "overview/").status_code == 200
    user.groups.clear()
    for name, method, url, body, *_ in _requests(author):
        before = _snapshot()
        assert _send(client, method, url, body).status_code == 403, name
        assert _snapshot() == before, name


def test_every_change_needs_the_csrf_token():
    author = make_admin("editor", email="author@example.test")
    client = signed_in(make_admin("super_admin", email="sa@example.test"))
    for name, method, url, body, *_ in _requests(author):
        if method == "get" or name in ("search", "preview"):
            continue
        before = _snapshot()
        assert _send(client, method, url, body, csrf=False).status_code == 403, name
        assert _snapshot() == before, name


def test_no_personal_detail_reaches_logs_or_the_audit_log(caplog):
    caplog.set_level(logging.DEBUG)
    author = make_admin("editor", email="author@example.test")
    client = signed_in(make_admin("super_admin", email="sa@example.test"))
    for _name, method, url, body, *_ in _requests(author):
        _send(client, method, url, body)
    client.post(BASE + "search/", {"q": PRIVATE_NAME})
    client.post(BASE + "create/", payload(**CONSENT, personName="Another Private Name"))
    text = "\n".join(r.getMessage() for r in caplog.records)
    audit = "\n".join(
        f"{e.target_label} {e.reason} {e.changed_fields}" for e in AuditEvent.objects.all()
    )
    assert AuditEvent.objects.filter(action__startswith="testimonials.").count() >= 10
    for value in (
        PRIVATE_NAME,
        "Another Private Name",
        "Synthetic Consent Giver",
        "Synthetic proof folder",
        "Clear explanations",
    ):
        assert value not in text, value
        assert value not in audit, value


def test_no_public_testimonial_endpoint_exists():
    client = AdminClient()
    for path in ("/api/testimonials/", "/api/public/testimonials/", "/api/cms/testimonials/"):
        assert client.get(path).status_code == 404, path
