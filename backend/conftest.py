"""Project-wide pytest safety net.

Before every database-backed test, ask MySQL which database the connection is
actually using. If it is not a ``test_rulingmind_academy_*`` database, abort
the entire test run immediately, so tests can never read or modify the
development database or any other project's data.
"""

import os

import pytest
from django.db import connection

SAFE_PREFIX = "test_rulingmind_academy_"


@pytest.fixture(autouse=True)
def _guard_live_database(request):
    if request.node.get_closest_marker("django_db") is None:
        yield
        return
    request.getfixturevalue("django_db_setup")
    with connection.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        active = cursor.fetchone()[0]
    if not active or not active.startswith(SAFE_PREFIX):
        pytest.exit(
            f"ABORTED: tests attempted to use database '{active}', which is not a "
            f"'{SAFE_PREFIX}*' test database.",
            returncode=3,
        )
    yield


@pytest.fixture(autouse=True)
def _private_media_folder(request, settings):
    """Every test that touches images writes to its own temporary folder."""
    if "apps.media_library" in request.module.__name__:
        root = request.getfixturevalue("tmp_path") / "media"
        settings.MEDIA_LIBRARY = {**settings.MEDIA_LIBRARY, "ROOT": root}
    yield


@pytest.fixture(autouse=True)
def _fresh_cache():
    """Rate-limit counters live in the cache; never let them leak between tests."""
    from django.core.cache import cache

    from apps.core import ratelimit

    cache.clear()
    ratelimit.reset_shared_state()
    yield
    cache.clear()
    ratelimit.reset_shared_state()


@pytest.fixture(autouse=True)
def _rate_limit_store(request):
    """Optional: run any tests with the shared (Redis) rate-limit path.

    With ``ACADEMY_TEST_RATE_LIMIT_STORE=fakeredis`` every test gets its own
    empty imitation Redis (fakeredis, Stage 10 Item 4 RL13), so the existing
    rate-limit tests also check the Lua script. Without it (the default) tests
    use the per-process limiter, as production does during a Redis outage.
    A real Redis is never contacted.
    """
    if (
        os.environ.get("ACADEMY_TEST_RATE_LIMIT_STORE") != "fakeredis"
        or request.module.__name__ == "apps.core.tests.test_ratelimit"  # sets up its own
    ):
        yield
        return
    import fakeredis
    from django.core.cache import cache
    from django.test import override_settings

    from apps.core import ratelimit

    server = fakeredis.FakeServer()
    monkeypatch = request.getfixturevalue("monkeypatch")
    monkeypatch.setattr(ratelimit, "_connect", lambda config: fakeredis.FakeRedis(server=server))
    # Tests that empty the cache to reset rate limits empty the imitation Redis too.
    clear = cache.clear

    def clear_both():
        clear()
        fakeredis.FakeRedis(server=server).flushall()

    monkeypatch.setattr(cache, "clear", clear_both)
    from django.conf import settings

    shared = {
        **settings.ACADEMY_RATE_LIMIT,
        "REDIS_URL": "redis://rma-test:not-a-password@127.0.0.1:1/0",
    }
    with override_settings(ACADEMY_RATE_LIMIT=shared):
        ratelimit.reset_shared_state()
        yield
    ratelimit.reset_shared_state()
