"""Stages 4A-1 and 4A-2: client identification, the shared form rate limit
and one-use form tokens (the database's UNIQUE index is the authority; the
genuinely concurrent tests are in test_concurrency.py).

Synthetic data only; guarded test database (conftest.py). Addresses come from
the documentation ranges (RFC 5737).
"""

from __future__ import annotations

import logging

import pytest
from django.core.cache import cache
from django.db import DatabaseError
from django.test import override_settings

from apps.enquiries import protection
from apps.enquiries.models import Submission

from .test_forms_api import (
    CONFIG_URL,
    CONTACT_URL,
    ENQUIRY_URL,
    ORIGIN,
    client,
    contact_messages,
    contact_payload,
    enquiry_payload,
    forms_settings,
    parent_enquiries,
    post,
)

REAL = "203.0.113.77"
OTHER_REAL = "203.0.113.200"
PROXY = "192.0.2.10"
LIMIT = {"burst": "3/min", "sustained": "100/hour"}

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def limited(*, enabled: bool = True, proxies: int = 0):
    return override_settings(
        ACADEMY_FORMS=forms_settings(ENABLED=enabled, RATES=LIMIT),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
        TRUSTED_PROXY_COUNT=proxies,
    )


def _cache_keys() -> list[str]:
    store = getattr(cache, "_cache", None)
    assert store is not None, "these checks expect the local-memory test cache"
    return [str(key) for key in store]


# --- forwarded-IP spoofing ------------------------------------------------------------------


def test_spoofed_forwarded_for_cannot_escape_the_limit_without_trusted_proxies():
    with limited(proxies=0):
        codes = [
            post(
                CONTACT_URL,
                contact_payload(),
                REMOTE_ADDR=PROXY,
                HTTP_X_FORWARDED_FOR=f"198.51.100.{n}",  # a new fake address each time
            ).status_code
            for n in range(4)
        ]
    assert codes == [201, 201, 201, 429]
    assert contact_messages().count() == 3


def test_with_one_trusted_proxy_only_its_entry_counts():
    with limited(proxies=1):
        codes = [
            post(
                CONTACT_URL,
                contact_payload(),
                REMOTE_ADDR=PROXY,
                # left part written by the client, right part by the trusted proxy
                HTTP_X_FORWARDED_FOR=f"198.51.100.{n}, {REAL}",
            ).status_code
            for n in range(4)
        ]
        other = post(
            CONTACT_URL, contact_payload(), REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=OTHER_REAL
        )
    assert codes == [201, 201, 201, 429]
    assert other.status_code == 201  # a different real visitor is not blocked


def test_one_budget_is_shared_by_every_form():
    with limited():
        codes = [
            post(CONTACT_URL, contact_payload()).status_code,
            post(ENQUIRY_URL, enquiry_payload()).status_code,
            post(CONTACT_URL, contact_payload()).status_code,
            post(ENQUIRY_URL, enquiry_payload()).status_code,
        ]
    assert codes == [201, 201, 201, 429]


def test_posts_count_while_the_forms_are_switched_off():
    """Used to verify the proxy count on a real server without switching forms on."""
    with limited(enabled=False):
        codes = [post(CONTACT_URL, contact_payload()).status_code for _ in range(4)]
    assert codes == [503, 503, 503, 429]
    assert contact_messages().count() == 0


def test_reading_the_config_is_not_limited():
    with limited():
        codes = [client().get(CONFIG_URL).status_code for _ in range(10)]
    assert set(codes) == {200}


# --- no addresses anywhere ------------------------------------------------------------------


def test_cache_keys_hold_hashes_never_addresses_or_tokens(caplog):
    caplog.set_level(logging.DEBUG)
    token = protection.issue_token()
    with limited(proxies=1):
        post(
            CONTACT_URL,
            contact_payload(form_token=token),
            REMOTE_ADDR=PROXY,
            HTTP_X_FORWARDED_FOR=f"198.51.100.7, {REAL}",
        )
    keys = _cache_keys()
    assert keys, "the rate limit should be in the cache"
    for key in keys:
        for secret in (REAL, PROXY, "198.51.100.7", token):
            assert secret not in key
    stored = [str(value) for value in cache._cache.values()]
    for value in stored:
        assert REAL not in value and PROXY not in value
    for record in caplog.records:
        text = record.getMessage()
        assert REAL not in text and PROXY not in text and token not in text


def test_no_address_is_stored_with_a_submission():
    with limited(proxies=1):
        post(CONTACT_URL, contact_payload(), REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=REAL)
        post(ENQUIRY_URL, enquiry_payload(), REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=REAL)
    rows = list(Submission.objects.values())
    assert len(rows) == 2
    for row in rows:
        assert all(REAL not in str(v) and PROXY not in str(v) for v in row.values())


# --- one-use tokens -------------------------------------------------------------------------


def test_tokens_are_unique_even_within_one_second():
    tokens = {protection.issue_token() for _ in range(50)}
    assert len(tokens) == 50
    assert all(len(token) <= 200 for token in tokens)
    with override_settings(ACADEMY_FORMS=forms_settings()):  # no minimum fill time
        assert all(protection.token_is_valid(token) for token in tokens)


def test_a_resent_submission_is_not_saved_twice():
    token = protection.issue_token()
    with limited():
        first = post(CONTACT_URL, contact_payload(form_token=token))
        second = post(CONTACT_URL, contact_payload(form_token=token))
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {"status": "duplicate", "reference": first.json()["reference"]}
    assert second["Cache-Control"] == "no-store"
    assert contact_messages().count() == 1


def test_a_used_token_is_refused_even_with_other_content_or_another_form():
    token = protection.issue_token()
    with limited():
        assert post(CONTACT_URL, contact_payload(form_token=token)).status_code == 201
        changed = post(CONTACT_URL, contact_payload(form_token=token, name="Someone Else"))
        elsewhere = post(ENQUIRY_URL, enquiry_payload(form_token=token))
    assert changed.status_code == elsewhere.status_code == 409
    assert contact_messages().count() == 1
    assert parent_enquiries().count() == 0


def test_correcting_an_invalid_form_keeps_the_same_token_usable():
    token = protection.issue_token()
    with limited():
        wrong = post(CONTACT_URL, contact_payload(form_token=token, email="not-an-email"))
        right = post(CONTACT_URL, contact_payload(form_token=token))
    assert wrong.status_code == 400
    assert right.status_code == 201


def test_a_spam_rejection_does_not_use_up_the_token():
    token = protection.issue_token()
    with limited():
        trapped = post(CONTACT_URL, contact_payload(form_token=token, website="filled"))
        real = post(CONTACT_URL, contact_payload(form_token=token))
    assert trapped.status_code == 400 and trapped.json() == {"status": "rejected"}
    assert real.status_code == 201


def test_a_failed_save_leaves_the_token_usable(monkeypatch):
    """A database failure saves nothing, so the same form can simply be sent again."""
    token = protection.issue_token()
    original = Submission.save
    calls = {"n": 0}

    def flaky_save(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise DatabaseError("simulated outage")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Submission, "save", flaky_save)
    with limited():
        failed = post(CONTACT_URL, contact_payload(form_token=token))
        retried = post(CONTACT_URL, contact_payload(form_token=token))
    assert failed.status_code == 500 and failed.json() == {"status": "error"}
    assert retried.status_code == 201
    assert contact_messages().count() == 1


def test_a_replay_is_refused_by_the_database_even_with_the_cache_emptied():
    """No cache entry is needed: the UNIQUE index alone refuses the second copy."""
    token = protection.issue_token()
    with limited():
        first = post(CONTACT_URL, contact_payload(form_token=token))
        cache.clear()  # as after eviction or a restart
        replay = post(CONTACT_URL, contact_payload(form_token=token))
    assert replay.status_code == 409
    assert replay.json() == {"status": "duplicate", "reference": first.json()["reference"]}
    assert contact_messages().count() == 1


def test_duplicates_still_count_towards_the_rate_limit():
    token = protection.issue_token()
    with limited():
        codes = [post(CONTACT_URL, contact_payload(form_token=token)).status_code for _ in range(4)]
    assert codes == [201, 409, 409, 429]


def test_nothing_from_the_form_is_logged_for_a_duplicate(caplog):
    caplog.set_level(logging.DEBUG)
    token = protection.issue_token()
    with limited():
        post(CONTACT_URL, contact_payload(form_token=token))
        post(CONTACT_URL, contact_payload(form_token=token))
    text = " ".join(record.getMessage() for record in caplog.records)
    assert "Form contact duplicate refused." in text
    for value in ("Test Person", "person.test@example.com", "synthetic contact message"):
        assert value not in text
