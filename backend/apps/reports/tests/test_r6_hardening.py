"""Stage R-6: final checks of reports R1–R7 and their exports.

MFA on every report endpoint, hostile and invalid filters, date ranges, the
two-person rule as the reports see it, and a sweep of every role's answers for
IP addresses, secrets and other people's activity. Made-up records in the
guarded test database only.
"""

from __future__ import annotations

import datetime as dt
import json
import re

import pytest
from django.utils import timezone

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.cms.tests.helpers import action, approve_all, make_page, save, valid_document

from .helpers import ALL_REPORTS, ROLES, URL, client_for, report

pytestmark = pytest.mark.django_db

IPV4 = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
IPV6 = re.compile(r"\b(?:[0-9a-f]{1,4}:){2,7}[0-9a-f]{1,4}\b", re.I)
SECRET_KEYS = re.compile(
    r"^(ip|ip_?address|ip_?hash|password\w*|secret\w*|\w*token|session_?key|request_?id|user_?agent)$",
    re.I,
)
OPENS = {
    "super_admin": set(ALL_REPORTS),
    "publisher": set(ALL_REPORTS),
    "editor": set(ALL_REPORTS),
    "viewer": set(ALL_REPORTS),
    "enquiry_manager": {"admin-activity"},
}


def export(client, key, kind="csv", query=""):
    return client.send("post", f"{URL}{key}/export/{query}", {"format": kind})


def keys_of(value, found=None) -> set[str]:
    found = set() if found is None else found
    if isinstance(value, dict):
        for key, inner in value.items():
            found.add(str(key))
            keys_of(inner, found)
    elif isinstance(value, list):
        for inner in value:
            keys_of(inner, found)
    return found


# --- MFA on every report endpoint ------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
def test_password_alone_opens_no_report_and_exports_nothing(role):
    """Signed in with the password but not yet the MFA code: nothing is served."""
    user = make_admin(role, f"half-{role}@example.test")
    client = AdminClient()
    assert client.login(user.email).json()["state"] in ("mfa_required", "mfa_setup_required")
    assert client.get(URL).status_code == 401
    for key in ALL_REPORTS:
        assert client.get(f"{URL}{key}/").status_code == 401, key
        assert export(client, key).status_code in (401, 403), key


@pytest.mark.parametrize("role", ["super_admin", "publisher"])
def test_a_session_whose_mfa_is_gone_cannot_export(role):
    client = signed_in(make_admin(role, f"gone-{role}@example.test"))
    store = client.session()
    store["adm_mfa"] = "none"
    store.save()
    response = export(client, "media")
    assert response.status_code == 401
    assert response.json()["reason"] == "mfa_now_required"


# --- filters --------------------------------------------------------------------------------

HOSTILE = [
    {"class": "13"},
    {"class": "5"},
    {"class": "abc"},
    {"class": "9 OR 1=1"},
    {"programme": "-1"},
    {"board": "99999999999999"},
    {"subject": "0"},
    {"status": "<script>alert(1)</script>"},
    {"status": "' OR '1'='1"},
    {"kind": "nothing"},
    {"from": "2026-02-30", "to": "2026-03-01"},
    {"from": "yesterday", "to": "today"},
    {"from": "2026-01-01"},
    {"actor": "x"},
    {"role": "root"},
]


@pytest.mark.parametrize(
    "params", HOSTILE, ids=lambda p: "&".join(f"{k}={v}" for k, v in p.items())
)
def test_invalid_filters_are_ignored_never_an_error(params):
    client = client_for("super_admin")
    plain = {key: report(client, key).json() for key in ALL_REPORTS}
    for key in ALL_REPORTS:
        response = report(client, key, **params)
        assert response.status_code == 200, (key, params)
        applied = response.json()["filters"]
        for name in params:
            assert name not in applied, (key, name, applied)
        body = dict(response.json(), generatedAt=None)
        assert body == dict(plain[key], generatedAt=None), (key, params)
    for key in ("publishing", "admin-activity"):  # an unknown period: the default is used
        assert report(client, key, period="2y").json()["filters"] == {"period": "30d"}
    query = "?" + "&".join(f"{k}={v}" for k, v in params.items())
    for key in ALL_REPORTS:  # after the comparisons: each export is itself an audit event
        assert export(client, key, "print", query).status_code == 200, (key, params)


def test_date_ranges():
    today = timezone.localdate()
    client = client_for("super_admin")
    day = dt.timedelta(days=1)
    for key in ("publishing", "admin-activity"):
        cases = {
            # one day, today
            (today.isoformat(), today.isoformat()): (today, today),
            # exactly one year
            ((today - 364 * day).isoformat(), today.isoformat()): (today - 364 * day, today),
            # longer than a year: shortened to the last year of the range
            ((today - 800 * day).isoformat(), (today - 10 * day).isoformat()): (
                today - 374 * day,
                today - 10 * day,
            ),
        }
        for (start, end), (first, last) in cases.items():
            body = report(client, key, **{"from": start, "to": end}).json()
            assert body["filters"] == {"from": first.isoformat(), "to": last.isoformat()}, (
                key,
                start,
            )
            points = body["series" if key == "admin-activity" else "published"]["points"]
            assert points[0]["start"] == first.isoformat()
        for period, days in (("7d", 7), ("30d", 30), ("90d", 90), ("1y", 365)):
            body = report(client, key, period=period).json()
            assert body["filters"] == {"period": period}
            points = body["series" if key == "admin-activity" else "published"]["points"]
            assert points[0]["start"] == (today - (days - 1) * day).isoformat()


def test_a_bookmarked_address_gives_the_same_report():
    """Filters live in the address: the same address answers the same way."""
    client = client_for("publisher")
    address = f"{URL}publishing/?period=7d&kind=class&status=draft"
    first, second = client.get(address).json(), client.get(address).json()
    assert first["filters"] == {"period": "7d", "kind": "class", "status": "draft"}
    assert dict(first, generatedAt=None) == dict(second, generatedAt=None)


# --- two-person approval, as the reports see it -----------------------------------------------


def test_two_person_rule_holds_and_the_publishing_report_shows_it():
    author = signed_in(make_admin("super_admin", "author@example.test"))
    second = signed_in(make_admin("publisher", "second@example.test"))
    page = make_page("/r6-test-page")
    document = valid_document()
    document["sections"][0]["content"]["title"] = "Made-up title"
    assert save(author, page, document).status_code == 200
    approve_all(page)
    assert action(author, page, "submit").status_code == 200

    waiting = report(second, "publishing").json()["waiting"]
    assert [w["title"] for w in waiting if w["type"] == "page"] == [page.title]
    assert waiting[0]["submittedBy"] == "author@example.test"

    refused = action(author, page, "publish")
    assert refused.status_code == 403 and refused.json()["code"] == "own_changes"
    assert action(second, page, "publish").status_code == 200

    body = report(second, "publishing").json()
    steps = {a["action"]: a for a in body["activity"]}
    assert steps[actions.CONTENT_PUBLISH_REFUSED]["count"] == 1
    assert steps[actions.CONTENT_PUBLISH_REFUSED]["denied"] == 1
    assert steps[actions.CONTENT_PUBLISHED]["count"] == 1
    row = next(p for p in body["pages"] if p["id"] == page.pk)
    assert row["states"] == ["published"]
    assert not body["waiting"]


# --- nothing exposed ------------------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
def test_no_report_or_export_exposes_ip_secrets_or_others_activity(role):
    for other in ROLES:  # everyone does something first
        client_for(other).get(URL)
    client = client_for(role)
    me = f"report-{role}@example.test"
    others = {f"report-{r}@example.test" for r in ROLES} - {me}
    for key in ALL_REPORTS:
        response = report(client, key)
        if key not in OPENS[role]:
            assert response.status_code == 403
            continue
        bodies = [response.json()]
        if role in ("super_admin", "publisher"):
            bodies.append(export(client, key, "print").json())
            bodies.append(export(client, key).content.decode("utf-8"))
        for body in bodies:
            text = body if isinstance(body, str) else json.dumps(body)
            assert not IPV4.search(text), (role, key)
            assert not IPV6.search(text), (role, key)
            if not isinstance(body, str):
                assert not [k for k in keys_of(body) if SECRET_KEYS.search(k)], (role, key)
            if key == "admin-activity" and role != "super_admin":
                assert not [o for o in others if o in text], (role, key)
