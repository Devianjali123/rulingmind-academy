"""Settings for automated tests (pytest).

Safety guard: tests may only ever use a database whose name starts with
``test_rulingmind_academy_``. Anything else stops the test run immediately,
so tests can never touch the development database or another project's data.
"""

import tempfile
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import ACADEMY_RATE_LIMIT, DATABASES, MEDIA_LIBRARY

SAFE_TEST_DATABASE_PREFIX = "test_rulingmind_academy_"


def assert_safe_test_database_name(name: str | None) -> None:
    if not name or not name.startswith(SAFE_TEST_DATABASE_PREFIX):
        raise ImproperlyConfigured(
            "Refusing to run tests: the test database name must start with "
            f"'{SAFE_TEST_DATABASE_PREFIX}'."
        )


assert_safe_test_database_name(DATABASES["default"]["TEST"]["NAME"])

# Tests never see the real image folder (pytest also gives each test its own).
MEDIA_LIBRARY = {**MEDIA_LIBRARY, "ROOT": Path(tempfile.gettempdir()) / "rulingmind-test-media"}

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

# Tests never reach a real Redis by accident: the per-process limiter is used
# unless a test supplies its own (imitation) Redis.
ACADEMY_RATE_LIMIT = {**ACADEMY_RATE_LIMIT, "REDIS_URL": "", "KEY_PREFIX": "rma-test"}

# Fast hashing for tests only (never used outside tests).
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
