"""The client's network address, used ONLY for rate limits.

One implementation for the whole backend (the Admin Console and the public
forms). Rules:

* An address only ever leaves this module as a keyed hash (``rate_key``),
  used as a short-lived cache key. It is never stored in the database,
  written to a log, put in the audit log or sent in a response.
* ``X-Forwarded-For`` is read only when ``settings.TRUSTED_PROXY_COUNT``
  (``DJANGO_NUM_PROXIES``) is above 0. Each trusted proxy appends the address
  it received the request from, so with n trusted proxies the n-th entry from
  the right is the client. Entries further left were written by the client
  and are ignored. With 0 the header is never read. A missing, short or
  malformed header falls back to ``REMOTE_ADDR``. The number must be verified
  against the real hosting set-up, never guessed (docs/architecture.md,
  "Client address and rate limits").
* For limits, an IPv6 address counts as its /64 network (one connection
  usually owns a whole /64, so changing the last part must not reset the
  limit), and an IPv4-mapped IPv6 address counts as the IPv4 address.
  Anything that is not a valid address shares a single "unknown" bucket, so
  odd input can never earn a fresh limit.
"""

from __future__ import annotations

import ipaddress

from django.conf import settings
from django.utils.crypto import salted_hmac

IPV6_LIMIT_PREFIX = 64
UNKNOWN = "unknown"


def trusted_proxy_count() -> int:
    try:
        count = int(getattr(settings, "TRUSTED_PROXY_COUNT", 0))
    except (TypeError, ValueError):
        return 0
    return max(count, 0)


def _address(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError:
        return None


def client_ip(request) -> str:
    """The client address as seen by the nearest trusted proxy (see module notes)."""
    remote = (request.META.get("REMOTE_ADDR") or "").strip()
    count = trusted_proxy_count()
    if count <= 0:
        return remote
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR") or ""
    hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
    if len(hops) < count:
        return remote
    candidate = hops[-count]
    if _address(candidate) is None:
        return remote
    return candidate


def rate_identity(request) -> str:
    """What one rate-limit bucket stands for: an IPv4 address or an IPv6 /64."""
    address = _address(client_ip(request))
    if address is None:
        return UNKNOWN
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        network = ipaddress.IPv6Network((int(address), IPV6_LIMIT_PREFIX), strict=False)
        return str(network)
    return str(address)


def rate_key(request, *, salt: str) -> str:
    """Keyed hash of the client's rate-limit identity, for a cache key only.

    ``salt`` names the purpose, so a key from one purpose is useless for
    another. The hash uses the server's SECRET_KEY.
    """
    return salted_hmac(salt, rate_identity(request), algorithm="sha256").hexdigest()[:32]
