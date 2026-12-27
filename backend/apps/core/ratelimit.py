"""Shared rate limits in Redis (Stage 10 Item 4; owner decisions RL1-RL17).

Every rate limit of the Academy (Admin sign-in, MFA, account actions, media
uploads, the public forms and public images) is built on ``SharedRateThrottle``
below. The limits, the requests that count and the cache-key meanings are
unchanged (RL10); only where the counting happens changes.

* **Shared and exact (RL1, RL2-B).** With ``ACADEMY_RATE_LIMIT["REDIS_URL"]``
  set, each decision is one Lua script run inside Redis: drop request times
  older than the window, count the rest, refuse at the limit, otherwise record
  this request. Redis runs a script as one step, so requests arriving
  together, from any number of server processes or servers, can never both
  see the same count. It is the same rule as Django REST framework's own
  limiter (an exact sliding log): refused requests are not recorded, and the
  wait is "oldest time + window - now". Times come from the Redis server
  clock, so several servers share one clock.
* **Keys (RL12).** ``<prefix>:rl:<existing key>``, for example
  ``rma-prod:rl:adm-ip:login:<hash>``. The existing key holds only a keyed
  hash of the client's address (apps.core.net) or an administrator's id, so
  no address, email address or token ever reaches Redis. A key expires one
  window after the last recorded request; nothing is cleaned up by hand.
* **Outages (RL3, RL4, RL14).** Short timeouts (0.25 s to connect, 0.25 s to
  answer) and no automatic retries (redis-py would otherwise retry 10 times).
  Any Redis error switches this server process to the previous limiter,
  unchanged (Django REST framework's sliding log in the per-process cache),
  for a pause of 30 seconds, then Redis is tried again. One warning per pause
  and one note on recovery are logged, naming only the kind of error, never
  the address, a key or the password. Programming errors are not caught.
* **Without the setting** (development and automated tests) the previous
  limiter is used, silently: exactly the behaviour before Item 4.
  Production refuses to start without valid settings (ratelimit_config).
"""

from __future__ import annotations

import logging
import os
import threading
import time

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle

logger = logging.getLogger("apps.core.ratelimit")

# KEYS[1] = rate-limit key (a sorted set of request times in microseconds)
# ARGV[1] = limit (requests), ARGV[2] = window (microseconds)
# Returns {1, 0} when allowed, {0, wait in microseconds} when refused.
SLIDING_LOG_LUA = """
local limit  = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local t      = redis.call('TIME')
local now    = tonumber(t[1]) * 1000000 + tonumber(t[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count  = redis.call('ZCARD', KEYS[1])
if count >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return {0, tonumber(oldest[2]) + window - now}
end
redis.call('ZADD', KEYS[1], now, string.format('%.0f-%.0f', now, count))
redis.call('PEXPIRE', KEYS[1], math.ceil(window / 1000))
return {1, 0}
"""


def rate_limit_settings() -> dict:
    return settings.ACADEMY_RATE_LIMIT


def shared_key(key: str) -> str:
    return f"{rate_limit_settings()['KEY_PREFIX']}:rl:{key}"


class _Shared:
    """Per-process connection and pause state (one per server process)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.client = None
        self.script = None
        self.signature: tuple | None = None
        self.paused_until = 0.0
        self.degraded = False


_shared = _Shared()


def reset_shared_state() -> None:
    """Forget the connection and any pause (tests; never needed in production)."""
    with _shared.lock:
        _shared.reset()


def _connect(config: dict):
    """A Redis client with the approved timeouts, no retries and a small pool."""
    import redis
    from redis.backoff import NoBackoff
    from redis.retry import Retry

    return redis.Redis.from_url(
        config["REDIS_URL"],
        socket_connect_timeout=config["CONNECT_TIMEOUT_SECONDS"],
        socket_timeout=config["READ_TIMEOUT_SECONDS"],
        retry=Retry(NoBackoff(), 0),
        retry_on_timeout=False,
        max_connections=config["MAX_CONNECTIONS"],
        health_check_interval=0,
        protocol=2,
        driver_info=None,  # no CLIENT SETINFO: the Redis user may run only what it needs
    )


def _script(config: dict):
    """The client and script for this process (made lazily, again after a fork)."""
    signature = (os.getpid(), config["REDIS_URL"])
    with _shared.lock:
        if _shared.signature != signature:
            _shared.client = _connect(config)
            _shared.script = _shared.client.register_script(SLIDING_LOG_LUA)
            _shared.signature = signature
        return _shared.script


def _pause(error: Exception, config: dict) -> None:
    seconds = config["RETRY_PAUSE_SECONDS"]
    with _shared.lock:
        _shared.paused_until = time.monotonic() + seconds
        _shared.degraded = True
    logger.warning(
        "Shared rate-limit store unavailable (%s); using per-process limits for %s seconds.",
        type(error).__name__,
        seconds,
    )


def _recovered() -> None:
    with _shared.lock:
        was_degraded, _shared.degraded = _shared.degraded, False
    if was_degraded:
        logger.info("Shared rate-limit store available again.")


def shared_decision(key: str, limit: int, duration: float) -> tuple[bool, float] | None:
    """Ask Redis: is one more request allowed? Returns (allowed, wait seconds),
    or None when the per-process limiter must decide (no Redis set, or paused)."""
    config = rate_limit_settings()
    if not config["REDIS_URL"]:
        return None
    if time.monotonic() < _shared.paused_until:
        return None
    from redis.exceptions import RedisError

    try:
        script = _script(config)
        allowed, wait = script(keys=[shared_key(key)], args=[int(limit), int(duration * 1_000_000)])
    except RedisError as error:
        _pause(error, config)
        return None
    _recovered()
    return bool(allowed), max(int(wait), 0) / 1_000_000


class SharedRateThrottle(SimpleRateThrottle):
    """Django REST framework limiter counted in Redis when configured.

    Subclasses keep their own ``get_cache_key`` and rate handling, exactly as
    before; this class only decides where the request is counted.
    """

    def allow_request(self, request, view):
        self._shared_wait = None
        if self.rate is None:
            return True
        key = self.get_cache_key(request, view)
        if key is None:
            return True
        decision = shared_decision(key, self.num_requests, self.duration)
        if decision is None:  # RL14: the per-process limiter used before Item 4
            return super().allow_request(request, view)
        allowed, self._shared_wait = decision
        return allowed

    def wait(self):
        if self._shared_wait is not None:
            return self._shared_wait
        return super().wait()
