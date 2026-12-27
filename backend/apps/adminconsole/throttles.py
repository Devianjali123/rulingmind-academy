"""Rate limits for the Admin API. Counted in the shared Redis store when it is
configured (required in production), otherwise per process: apps.core.ratelimit
and docs/architecture.md section 4.13c.

* ``AdminIPThrottle``: per client, keyed by a keyed hash of the IP address.
  The cache entry expires with the rate window (one minute).
* ``AdminUserThrottle``: per signed-in user for sensitive account actions.
"""

from __future__ import annotations

from apps.core.ratelimit import SharedRateThrottle

from .security import admin_settings, ip_rate_key


class _LazyRateThrottle(SharedRateThrottle):
    scope = "admin"

    def __init__(self):  # rate resolved per request (settings can change in tests)
        pass

    def rate_for(self, view) -> str:
        raise NotImplementedError

    def allow_request(self, request, view):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        self.rate = self.rate_for(view)
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class AdminIPThrottle(_LazyRateThrottle):
    def rate_for(self, view) -> str:
        return admin_settings()["RATES"][getattr(view, "ip_throttle_scope", "login")]

    def get_cache_key(self, request, view):
        scope = getattr(view, "ip_throttle_scope", "login")
        return f"adm-ip:{scope}:{ip_rate_key(request)}"


class AdminUserThrottle(_LazyRateThrottle):
    def rate_for(self, view) -> str:
        return admin_settings()["RATES"]["account"]

    def get_cache_key(self, request, view):
        user = request.user
        if user is None or not user.is_authenticated:
            return None
        return f"adm-user:{user.pk}"
