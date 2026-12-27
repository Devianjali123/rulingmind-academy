"""Checks for the shared rate-limit settings (Stage 10 Item 4, owner decisions
RL5, RL6, RL12 and RL15).

Plain Python with no Django import, so production settings can call it while
they load. It reads only the two values it is given and never contacts Redis:
a brief Redis outage must not stop the server from starting (RL3 handles
outages). Messages never repeat the address or any part of it, because the
address holds the Redis password.

The address must name the dedicated Redis user as well as its password (R3,
2026-12-26): without a user name, the Redis client signs in as the "default"
user, which the approved Redis permissions switch off, so every request would
quietly fall back to per-process limits. The user name is read as the client
reads it (from the address, otherwise from ``?username=``), and "default" is
refused.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

SCHEMES = ("redis", "rediss", "unix")
LOCAL_HOSTS = ("127.0.0.1", "::1", "localhost")
PREFIX_PATTERN = re.compile(r"^rma-[a-z]+$")


def redis_settings_problems(url: str, prefix: str) -> list[str]:
    """What is wrong with the shared rate-limit settings (empty list: nothing)."""
    problems: list[str] = []
    if not PREFIX_PATTERN.match(prefix or ""):
        problems.append(
            "ACADEMY_RATE_LIMIT_KEY_PREFIX must be 'rma-' followed by lower-case letters, "
            "naming the environment (for example rma-prod or rma-staging)"
        )
    if not url:
        problems.append("ACADEMY_RATE_LIMIT_REDIS_URL is not set")
        return problems
    try:
        parts = urlsplit(url)
        host = parts.hostname
        query = parse_qs(parts.query)  # blank values are dropped: "?username=" counts as missing
        username = unquote(parts.username) if parts.username else (query.get("username") or [""])[0]
        password = parts.password or (query.get("password") or [""])[0]
    except ValueError:
        problems.append("ACADEMY_RATE_LIMIT_REDIS_URL cannot be read")
        return problems
    if parts.scheme not in SCHEMES:
        problems.append(
            "ACADEMY_RATE_LIMIT_REDIS_URL must start with redis://, rediss:// or unix://"
        )
        return problems
    if parts.scheme == "redis" and host not in LOCAL_HOSTS:
        problems.append(
            "a Redis server on another machine must be reached with rediss:// (TLS); "
            "redis:// is allowed only for 127.0.0.1, ::1 or localhost"
        )
    if not username:
        problems.append(
            "ACADEMY_RATE_LIMIT_REDIS_URL must name the dedicated Redis user "
            "(the default Redis user is switched off)"
        )
    elif username == "default":
        problems.append(
            "ACADEMY_RATE_LIMIT_REDIS_URL must not use the Redis user 'default', "
            "which is switched off; use the dedicated user"
        )
    if not password:
        problems.append(
            "ACADEMY_RATE_LIMIT_REDIS_URL must sign in with the Redis user's password "
            "(the default Redis user is switched off)"
        )
    return problems


def require_shared_rate_limits(url: str, prefix: str) -> None:
    """Production start-up: refuse to start without valid settings (RL5, RL15)."""
    problems = redis_settings_problems(url, prefix)
    if problems:
        raise RuntimeError(
            "Shared rate limits are not configured: "
            + "; ".join(problems)
            + ". See docs/architecture.md section 4.13c."
        )
