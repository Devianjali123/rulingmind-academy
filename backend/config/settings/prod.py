"""Production settings (academy.rulingmind.com behind Nginx with HTTPS)."""

from apps.core.ratelimit_config import require_shared_rate_limits

from .base import *  # noqa: F403
from .base import ACADEMY_RATE_LIMIT, ALLOWED_HOSTS, DATABASES, env_int, env_str

DEBUG = False

DATABASES["default"]["CONN_MAX_AGE"] = env_int("DB_CONN_MAX_AGE", 60)

# HTTPS and cookies
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Required in production: fail fast if missing.
if not ALLOWED_HOSTS:
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must be set in production.")
env_str("DB_PASSWORD", required=True)
# Shared rate limits (RL5, RL15): the settings are checked; Redis is not contacted.
require_shared_rate_limits(
    ACADEMY_RATE_LIMIT["REDIS_URL"], env_str("ACADEMY_RATE_LIMIT_KEY_PREFIX", required=True)
)
