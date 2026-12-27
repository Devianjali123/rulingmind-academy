"""Shared Django settings for RULINGMIND Academy.

Environment-specific modules (dev, test, prod) import from here.
All secrets and connection details come from environment variables
(``backend/.env`` locally); nothing secret is hard-coded.
"""

from __future__ import annotations

from pathlib import Path

from config.env import env_bool, env_int, env_list, env_str, load_env_file

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # .../backend

load_env_file(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
SECRET_KEY = env_str("DJANGO_SECRET_KEY", required=True)
DEBUG = env_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.adminconsole",
    "apps.enquiries",
    "apps.academics",
    "apps.cms",
    "apps.media_library",
    "apps.testimonials",
    "apps.reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Stage 10 Item 2: report-only CSP, Permissions-Policy and CORP on every answer.
    "apps.core.security_headers.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Admin Console session timeouts and headers (/api/admin/ only).
    "apps.adminconsole.middleware.AdminSessionMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Database: MySQL (see docs/architecture.md section 4)
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env_str("DB_NAME", required=True),
        "USER": env_str("DB_USER", required=True),
        "PASSWORD": env_str("DB_PASSWORD"),
        "HOST": env_str("DB_HOST", "127.0.0.1"),
        "PORT": env_str("DB_PORT", "3306"),
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 0),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "charset": "utf8mb4",
            "connect_timeout": 5,
        },
        "TEST": {
            "NAME": "test_rulingmind_academy_dev",
            "CHARSET": "utf8mb4",
            "COLLATION": "utf8mb4_0900_ai_ci",
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication: custom user model (created before the first migration)
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Client address for rate limits (apps.core.net), used by the Admin Console
# and the public forms. The number of reverse proxies in front of Django that
# APPEND to X-Forwarded-For and that every request must pass through. 0 (the
# default) means the header is never read. Never guess this number: verify it
# against the real hosting set-up (docs/architecture.md, "Client address and
# rate limits"). Negative values are treated as 0.
# ---------------------------------------------------------------------------
TRUSTED_PROXY_COUNT = max(env_int("DJANGO_NUM_PROXIES", 0), 0)

# ---------------------------------------------------------------------------
# Django REST Framework: secure by default
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "UNAUTHENTICATED_USER": None,
    # Never None: DRF would then treat the whole client-supplied X-Forwarded-For
    # header as the client's identity. The Academy's own throttles use
    # apps.core.net instead; this only keeps DRF's default from trusting it.
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,
}

# ---------------------------------------------------------------------------
# Public enquiry and contact forms (apps.enquiries)
# Live collection is OFF unless ACADEMY_FORMS_ENABLED=True. Keep it off until
# the privacy notice and data-handling policy are approved.
# ---------------------------------------------------------------------------
ACADEMY_FORMS = {
    "ENABLED": env_bool("ACADEMY_FORMS_ENABLED", default=False),
    "PRIVACY_NOTICE_VERSION": env_str("ACADEMY_PRIVACY_NOTICE_VERSION", "draft-2026-12"),
    "MIN_FILL_SECONDS": env_int("ACADEMY_FORMS_MIN_FILL_SECONDS", 3),
    "MAX_TOKEN_AGE": env_int("ACADEMY_FORMS_MAX_TOKEN_AGE", 2 * 60 * 60),
    "RATES": {"burst": "3/min", "sustained": "10/hour"},
}

# ---------------------------------------------------------------------------
# Admin Console security (apps.adminconsole; docs/decisions/0003)
# Sessions live in the database, and the sign-in lockout is stored in the
# database, so both work across several server instances. Rate limits use
# Django's cache: per-process here; production needs a SHARED cache.
# ---------------------------------------------------------------------------
ADMIN_SECURITY = {
    "IDLE_TIMEOUT_SECONDS": 30 * 60,
    "ABSOLUTE_TIMEOUT_SECONDS": 8 * 60 * 60,
    "PENDING_LOGIN_SECONDS": 5 * 60,  # time allowed between password and MFA code
    "LOCKOUT_THRESHOLD": 5,  # failed sign-ins per email address ...
    "LOCKOUT_SECONDS": 15 * 60,  # ... within this window lock it for this long
    "MFA_MAX_ATTEMPTS": 5,  # wrong codes before the sign-in must start again
    "RECOVERY_CODE_COUNT": 10,
    "AUDIT_RETENTION_DAYS": 365,
    "RATES": {"login": "10/min", "mfa": "10/min", "account": "10/min"},
    "MAX_REQUEST_BYTES": 6 * 1024 * 1024,  # one 5 MB image plus its details
}

# ---------------------------------------------------------------------------
# Shared rate limits (apps.core.ratelimit; Stage 10 Item 4, decisions RL1-RL17)
# Every rate limit is counted in a dedicated Redis used only for these
# counters. Without a URL (development, tests) each server process counts on
# its own, as before. Production refuses to start without valid settings
# (prod.py). The URL holds the Redis user's password: it belongs only in the
# server's environment file, never in the code or a document.
# ---------------------------------------------------------------------------
ACADEMY_RATE_LIMIT = {
    "REDIS_URL": env_str("ACADEMY_RATE_LIMIT_REDIS_URL", ""),
    "KEY_PREFIX": env_str("ACADEMY_RATE_LIMIT_KEY_PREFIX") or "rma-dev",  # RL12
    "CONNECT_TIMEOUT_SECONDS": 0.25,  # RL4
    "READ_TIMEOUT_SECONDS": 0.25,  # RL4
    "RETRY_PAUSE_SECONDS": 30,  # RL4: per-process limits for this long after a Redis error
    "MAX_CONNECTIONS": 4,  # RL4: per server process
}

# ---------------------------------------------------------------------------
# Media Library (apps.media_library). The folder is private: no web server
# serves it, and pictures are sent only to signed-in administrators.
# ---------------------------------------------------------------------------
MEDIA_LIBRARY = {
    "ROOT": BASE_DIR / "media",
    "MAX_BYTES": 5 * 1024 * 1024,
    "MAX_PIXELS": 25_000_000,
    "MAX_TOTAL_BYTES": 2 * 1024 * 1024 * 1024,
    "MAX_FOLDERS": 100,
    "UPLOAD_RATE": "120/hour",  # per administrator
}

SESSION_COOKIE_AGE = ADMIN_SECURITY["ABSOLUTE_TIMEOUT_SECONDS"]
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# The Admin Console receives the CSRF token from /api/admin/auth/session/, so
# page scripts never need to read the cookie.
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

# django-otp (TOTP authenticator apps)
OTP_TOTP_ISSUER = "RULINGMIND Academy"
OTP_TOTP_THROTTLE_FACTOR = 1  # 1, 2, 4, 8 ... second delays after wrong codes

# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files (served under /api/ because Nginx routes /api/* to Django)
# ---------------------------------------------------------------------------
STATIC_URL = "api/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ---------------------------------------------------------------------------
# Logging: console only; never log secrets
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
