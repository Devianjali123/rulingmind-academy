"""Client address for rate limits (apps.core.net) and the proxy-count check.

No database: requests are built with Django's RequestFactory. Addresses are
from the documentation ranges (RFC 5737 / RFC 3849).
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.test import RequestFactory, override_settings
from rest_framework.throttling import BaseThrottle

from apps.core import checks, net

REAL = "203.0.113.77"
PROXY = "192.0.2.10"
SPOOF = "198.51.100.9"


def request(remote: str = PROXY, forwarded: str | None = None):
    extra = {"REMOTE_ADDR": remote}
    if forwarded is not None:
        extra["HTTP_X_FORWARDED_FOR"] = forwarded
    return RequestFactory().get("/", **extra)


# --- which address counts -----------------------------------------------------------------


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_without_trusted_proxies_the_header_is_never_read():
    assert net.client_ip(request(forwarded=SPOOF)) == PROXY
    assert net.client_ip(request(forwarded=f"{SPOOF}, {REAL}")) == PROXY


@override_settings(TRUSTED_PROXY_COUNT=1)
def test_one_trusted_proxy_uses_the_entry_it_appended():
    # The left part was written by the client; only the right-most entry is trusted.
    assert net.client_ip(request(forwarded=f"{SPOOF}, 10.0.0.1, {REAL}")) == REAL
    assert net.client_ip(request(forwarded=REAL)) == REAL


@override_settings(TRUSTED_PROXY_COUNT=2)
def test_two_trusted_proxies_use_the_second_entry_from_the_right():
    assert net.client_ip(request(forwarded=f"{SPOOF}, {REAL}, 10.0.0.2")) == REAL


@override_settings(TRUSTED_PROXY_COUNT=2)
def test_too_few_entries_fall_back_to_the_connection():
    # A request that did not pass through every proxy cannot be trusted.
    assert net.client_ip(request(forwarded=REAL)) == PROXY
    assert net.client_ip(request()) == PROXY


@override_settings(TRUSTED_PROXY_COUNT=1)
@pytest.mark.parametrize(
    "header",
    ["not-an-ip", "203.0.113.77:443", "999.1.1.1", " , ", "", "203.0.113.77, <script>"],
)
def test_malformed_entries_fall_back_to_the_connection(header):
    assert net.client_ip(request(forwarded=header)) == PROXY


@override_settings(TRUSTED_PROXY_COUNT=-3)
def test_negative_count_is_treated_as_zero():
    assert net.trusted_proxy_count() == 0
    assert net.client_ip(request(forwarded=REAL)) == PROXY


@override_settings(TRUSTED_PROXY_COUNT="not a number")
def test_unreadable_count_is_treated_as_zero():
    assert net.trusted_proxy_count() == 0


# --- one bucket per client ----------------------------------------------------------------


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_ipv6_addresses_in_one_slash_64_share_a_bucket():
    one = net.rate_identity(request("2001:db8:1:2::1"))
    two = net.rate_identity(request("2001:db8:1:2:ffff:ffff:ffff:fffe"))
    other = net.rate_identity(request("2001:db8:1:3::1"))
    assert one == two == "2001:db8:1:2::/64"
    assert other != one


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_ipv4_mapped_ipv6_counts_as_ipv4():
    assert net.rate_identity(request("::ffff:203.0.113.77")) == REAL
    assert net.rate_identity(request(REAL)) == REAL


@override_settings(TRUSTED_PROXY_COUNT=0)
@pytest.mark.parametrize("remote", ["", "garbage", "unix:/tmp/socket"])
def test_unreadable_addresses_share_one_unknown_bucket(remote):
    assert net.rate_identity(request(remote)) == net.UNKNOWN


# --- what reaches the cache ---------------------------------------------------------------


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_rate_key_is_a_keyed_hash_without_the_address():
    key = net.rate_key(request(REAL), salt="tests.purpose")
    assert len(key) == 32 and all(ch in "0123456789abcdef" for ch in key)
    assert REAL not in key
    assert key == net.rate_key(request(REAL), salt="tests.purpose")  # stable
    assert key != net.rate_key(request(REAL), salt="tests.other")  # per purpose
    assert key != net.rate_key(request("203.0.113.78"), salt="tests.purpose")


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_rate_key_depends_on_the_secret_key():
    key = net.rate_key(request(REAL), salt="tests.purpose")
    with override_settings(SECRET_KEY="another-secret-key-for-this-test-only-" + "x" * 20):
        assert net.rate_key(request(REAL), salt="tests.purpose") != key


# --- settings and Django REST framework ----------------------------------------------------


def test_drf_never_trusts_the_whole_forwarded_header():
    """The old setting turned 0 into None, so DRF used the client's header as identity."""
    assert settings.REST_FRAMEWORK["NUM_PROXIES"] is not None
    assert settings.REST_FRAMEWORK["NUM_PROXIES"] == settings.TRUSTED_PROXY_COUNT
    assert "TRUSTED_PROXY_COUNT" not in settings.ADMIN_SECURITY  # one setting only
    if settings.TRUSTED_PROXY_COUNT == 0:
        drf = BaseThrottle()
        assert drf.get_ident(request(forwarded=SPOOF)) == PROXY


# --- deployment check ---------------------------------------------------------------------


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_deploy_check_warns_about_an_unverified_zero():
    warnings = checks.trusted_proxy_count_check(None)
    assert [w.id for w in warnings] == ["core.W001"]
    assert "never guess" in warnings[0].hint


@override_settings(TRUSTED_PROXY_COUNT=1)
def test_deploy_check_is_silent_once_a_count_is_set():
    assert checks.trusted_proxy_count_check(None) == []
