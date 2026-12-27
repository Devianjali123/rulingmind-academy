"""Deployment checks (``manage.py check --deploy``)."""

from __future__ import annotations

from django.core.checks import Tags, Warning, register

from . import net
from .ratelimit_config import redis_settings_problems


@register(Tags.security, deploy=True)
def trusted_proxy_count_check(app_configs, **kwargs):
    """Remind whoever deploys to verify the proxy count; never guess it.

    The right number depends on the real hosting set-up, so this check cannot
    know it. It warns about 0, the default, because behind a reverse proxy 0
    makes every visitor share one rate limit (the proxy's address).
    """
    if net.trusted_proxy_count() > 0:
        return []
    return [
        Warning(
            "DJANGO_NUM_PROXIES is 0, so X-Forwarded-For is never read.",
            hint=(
                "Correct only if Django is reached directly. Behind a reverse proxy "
                "every visitor would share one rate limit. Verify the real number of "
                "proxies with the steps in docs/architecture.md, 'Client address and "
                "rate limits'; never guess it."
            ),
            id="core.W001",
        )
    ]


@register(Tags.security, deploy=True)
def shared_rate_limit_check(app_configs, **kwargs):
    """Rate limits must be counted in the shared Redis store (Stage 10 Item 4).

    Production settings already refuse to start without it; this repeats the
    reminder for ``check --deploy`` under any settings. Redis is not contacted
    and the address (which holds the password) is never shown.
    """
    from django.conf import settings

    config = settings.ACADEMY_RATE_LIMIT
    problems = redis_settings_problems(config["REDIS_URL"], config["KEY_PREFIX"])
    if not problems:
        return []
    return [
        Warning(
            "Rate limits are counted per server process, not in the shared Redis store.",
            hint="; ".join(problems) + ". See docs/architecture.md section 4.13c.",
            id="core.W002",
        )
    ]
