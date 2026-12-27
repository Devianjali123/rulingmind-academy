"""Stage 10 Item 4: shared rate limits (apps.core.ratelimit, ratelimit_config).

No real Redis is used (owner decision RL8). The Lua script runs against
fakeredis, an imitation Redis inside Python that executes the real Lua code
(RL13). Failures are produced with local sockets that refuse or never answer.
Real Redis, its permissions and several Gunicorn workers are tested later on
a Linux staging server.
"""

from __future__ import annotations

import logging
import random
import socket
import threading
import time
from pathlib import Path

import fakeredis
import pytest
from django.conf import settings as django_settings
from django.test import override_settings

from apps.adminconsole.tests.helpers import AdminClient
from apps.core import checks, ratelimit
from apps.core.ratelimit_config import redis_settings_problems, require_shared_rate_limits
from apps.enquiries.tests.test_forms_api import (
    CONTACT_URL,
    ORIGIN,
    contact_payload,
    forms_settings,
    post,
)

PASSWORD = "not-a-real-password-1234"  # noqa: S105 - made-up test value, never a real secret
URL = f"redis://rma-ratelimit:{PASSWORD}@127.0.0.1:6379/0"
MINUTE_US = 60_000_000


@pytest.fixture
def store(monkeypatch, settings):
    """An empty imitation Redis used through the real code path."""
    server = fakeredis.FakeServer()
    settings.ACADEMY_RATE_LIMIT = {**settings.ACADEMY_RATE_LIMIT, "REDIS_URL": URL}
    monkeypatch.setattr(ratelimit, "_connect", lambda config: fakeredis.FakeRedis(server=server))
    ratelimit.reset_shared_state()
    yield fakeredis.FakeRedis(server=server)
    ratelimit.reset_shared_state()


@pytest.fixture
def clock(monkeypatch):
    """Controls the imitation Redis's TIME (microseconds)."""
    import fakeredis.commands_mixins.server_mixin as server_mixin

    class Clock:
        now_us = 1_800_000_000_000_000

        def time(self):
            return self.now_us / 1_000_000

    fake = Clock()
    monkeypatch.setattr(server_mixin, "time", fake)
    return fake


def run_script(client, key, limit, window_us):
    script = client.register_script(ratelimit.SLIDING_LOG_LUA)
    allowed, wait = script(keys=[key], args=[limit, window_us])
    return bool(allowed), int(wait)


# --- the approved settings (RL4, RL12) ---------------------------------------------------


def test_the_approved_timeouts_pause_and_pool():
    config = django_settings.ACADEMY_RATE_LIMIT
    assert config["CONNECT_TIMEOUT_SECONDS"] == 0.25
    assert config["READ_TIMEOUT_SECONDS"] == 0.25
    assert config["RETRY_PAUSE_SECONDS"] == 30
    assert config["MAX_CONNECTIONS"] == 4


def test_tests_never_reach_a_real_redis_by_default():
    import os

    if os.environ.get("ACADEMY_TEST_RATE_LIMIT_STORE") == "fakeredis":
        pytest.skip("this run deliberately uses the imitation Redis everywhere")
    assert django_settings.ACADEMY_RATE_LIMIT["REDIS_URL"] == ""
    assert django_settings.ACADEMY_RATE_LIMIT["KEY_PREFIX"] == "rma-test"


def test_the_client_has_no_retries_and_the_approved_limits():
    """Built, not connected: making the client opens no connection."""
    client = ratelimit._connect({**django_settings.ACADEMY_RATE_LIMIT, "REDIS_URL": URL})
    pool = client.connection_pool
    options = pool.connection_kwargs
    assert options["socket_connect_timeout"] == 0.25
    assert options["socket_timeout"] == 0.25
    assert options["retry"].get_retries() == 0
    assert options["protocol"] == 2
    assert options.get("driver_info") is None  # no CLIENT SETINFO command
    assert pool.max_connections == 4
    assert options["health_check_interval"] == 0


def test_keys_name_the_environment():
    with override_settings(
        ACADEMY_RATE_LIMIT={**django_settings.ACADEMY_RATE_LIMIT, "KEY_PREFIX": "rma-prod"}
    ):
        assert ratelimit.shared_key("adm-ip:login:abc") == "rma-prod:rl:adm-ip:login:abc"


# --- start-up settings check (RL5, RL6, RL15) --------------------------------------------


VALID_URLS = [
    URL,
    f"redis://rma-ratelimit:{PASSWORD}@localhost:6379/0",
    f"redis://rma-ratelimit:{PASSWORD}@[::1]:6379/0",
    f"rediss://rma-ratelimit:{PASSWORD}@redis.internal.example:6380/0",
    f"unix://rma-ratelimit:{PASSWORD}@/run/redis/redis-server.sock?db=0",
    # R3: the user name is required, also when it is given in the query.
    f"unix:///run/redis/redis-server.sock?db=0&username=rma-ratelimit&password={PASSWORD}",
    f"redis://:{PASSWORD}@127.0.0.1:6379/0?username=rma-ratelimit",
]

NO_USER = "dedicated Redis user"  # the missing-user-name message (R3)


@pytest.mark.parametrize("url", VALID_URLS)
def test_valid_settings_pass(url):
    assert redis_settings_problems(url, "rma-prod") == []
    require_shared_rate_limits(url, "rma-staging")  # does not raise


@pytest.mark.parametrize(
    ("url", "prefix", "expected"),
    [
        ("", "rma-prod", "is not set"),
        (URL, "", "KEY_PREFIX"),
        (URL, "prod", "KEY_PREFIX"),
        (URL, "rma-Prod", "KEY_PREFIX"),
        (URL, "rma-prod:x", "KEY_PREFIX"),
        (f"http://u:{PASSWORD}@127.0.0.1:6379/0", "rma-prod", "must start with"),
        (f"redis://u:{PASSWORD}@redis.internal.example:6379/0", "rma-prod", "rediss://"),
        (f"redis://u:{PASSWORD}@203.0.113.5:6379/0", "rma-prod", "rediss://"),
        ("redis://127.0.0.1:6379/0", "rma-prod", "password"),
        ("redis://rma-ratelimit@127.0.0.1:6379/0", "rma-prod", "password"),
        ("redis://u:p@[bad:6379/0", "rma-prod", "cannot be read"),
        # R3: a user name is required, and "default" (switched off) is refused.
        (f"redis://:{PASSWORD}@127.0.0.1:6379/0", "rma-prod", NO_USER),
        (f"unix:///run/redis/redis-server.sock?db=0&password={PASSWORD}", "rma-prod", NO_USER),
        (f"redis://127.0.0.1:6379/0?username=&password={PASSWORD}", "rma-prod", NO_USER),
        (f"redis://default:{PASSWORD}@127.0.0.1:6379/0", "rma-prod", "'default'"),
        (
            f"unix:///run/redis/redis-server.sock?username=default&password={PASSWORD}",
            "rma-prod",
            "'default'",
        ),
    ],
)
def test_invalid_settings_are_refused_without_showing_the_address(url, prefix, expected):
    problems = redis_settings_problems(url, prefix)
    assert any(expected in problem for problem in problems), problems
    with pytest.raises(RuntimeError) as refused:
        require_shared_rate_limits(url, prefix)
    message = str(refused.value)
    assert PASSWORD not in message and "redis.internal.example" not in message
    assert "203.0.113.5" not in message
    assert "rma-ratelimit" not in message


@pytest.mark.parametrize(
    ("url", "user_name_problem", "password_problem"),
    [
        (f"redis://:{PASSWORD}@127.0.0.1:6379/0", True, False),  # missing user name only
        ("redis://rma-ratelimit@127.0.0.1:6379/0", False, True),  # missing password only
        ("redis://127.0.0.1:6379/0", True, True),  # missing both
    ],
)
def test_user_name_and_password_are_reported_separately(url, user_name_problem, password_problem):
    problems = redis_settings_problems(url, "rma-prod")
    user_name = [p for p in problems if NO_USER in p]
    password = [p for p in problems if "password" in p]
    assert len(user_name) == int(user_name_problem), problems
    assert len(password) == int(password_problem), problems
    assert not any(NO_USER in p and "password" in p for p in problems), problems
    assert len(problems) == int(user_name_problem) + int(password_problem), problems


@pytest.mark.parametrize("url", VALID_URLS)
def test_accepted_addresses_sign_in_as_the_named_user(url):
    """The check and the Redis client read the address the same way (R3).

    Building the client only reads the address: nothing connects to Redis.
    """
    client = ratelimit._connect({**django_settings.ACADEMY_RATE_LIMIT, "REDIS_URL": url})
    options = client.connection_pool.connection_kwargs
    assert options.get("username") == "rma-ratelimit"
    assert options.get("password") == PASSWORD


def test_production_settings_refuse_to_start_without_shared_rate_limits():
    """prod.py calls the check while loading (it is not imported here: that
    would read the server's environment file)."""
    source = Path(django_settings.BASE_DIR, "config", "settings", "prod.py").read_text(
        encoding="utf-8"
    )
    assert "from apps.core.ratelimit_config import require_shared_rate_limits" in source
    assert "require_shared_rate_limits(" in source.split("import require_shared_rate_limits", 1)[1]
    assert 'env_str("ACADEMY_RATE_LIMIT_KEY_PREFIX", required=True)' in source


def test_deploy_check_warns_while_rate_limits_are_per_process(settings):
    settings.ACADEMY_RATE_LIMIT = {**settings.ACADEMY_RATE_LIMIT, "REDIS_URL": ""}
    warnings = checks.shared_rate_limit_check(None)
    assert [w.id for w in warnings] == ["core.W002"]


def test_deploy_check_is_silent_with_valid_settings(settings):
    settings.ACADEMY_RATE_LIMIT = {
        **settings.ACADEMY_RATE_LIMIT,
        "REDIS_URL": URL,
        "KEY_PREFIX": "rma-prod",
    }
    assert checks.shared_rate_limit_check(None) == []


# --- the Lua script: exact sliding log (RL2-B) -------------------------------------------


def _drf_model(history: list[int], now: int, limit: int, window: int) -> tuple[bool, int]:
    """Django REST framework's SimpleRateThrottle rule, in whole microseconds."""
    while history and history[-1] <= now - window:
        history.pop()
    if len(history) >= limit:
        return False, window - (now - history[-1])
    history.insert(0, now)
    return True, 0


@pytest.mark.parametrize("seed", range(6))
def test_script_decides_exactly_like_the_previous_limiter(store, clock, seed):
    rng = random.Random(seed)  # noqa: S311 - repeatable test sequence, not security
    limit = rng.choice([1, 3, 10])
    # windows of a minute or more: the imitation Redis expires keys by the real clock
    window = rng.choice([MINUTE_US, 600_000_000, 3_600_000_000])
    history: list[int] = []
    for _ in range(400):
        clock.now_us += rng.choice(
            [0, 1, 7, window // 50, window // 7, window // 2, window, window + 1]
        )
        expected = _drf_model(history, clock.now_us, limit, window)
        assert run_script(store, "k", limit, window) == expected


def test_window_edge_matches_the_previous_limiter(store, clock):
    """A request exactly one window after the oldest counts again (DRF: <=)."""
    assert run_script(store, "edge", 1, MINUTE_US) == (True, 0)
    clock.now_us += MINUTE_US - 1
    assert run_script(store, "edge", 1, MINUTE_US) == (False, 1)
    clock.now_us += 1
    assert run_script(store, "edge", 1, MINUTE_US) == (True, 0)


def test_refused_requests_record_nothing(store, clock):
    for _ in range(3):
        run_script(store, "r", 3, MINUTE_US)
    before = store.zrange("r", 0, -1, withscores=True)
    for _ in range(20):
        clock.now_us += 1000
        assert run_script(store, "r", 3, MINUTE_US)[0] is False
    assert store.zrange("r", 0, -1, withscores=True) == before


def test_requests_in_the_same_microsecond_are_all_recorded(store, clock):
    assert [run_script(store, "same", 5, MINUTE_US)[0] for _ in range(6)] == [True] * 5 + [False]
    assert store.zcard("same") == 5


def test_keys_expire_one_window_after_the_last_recorded_request(store, clock):
    run_script(store, "ttl", 10, MINUTE_US)
    assert 59_000 <= store.pttl("ttl") <= 60_000
    run_script(store, "ttl-hour", 10, 3_600_000_000)
    assert 3_599_000 <= store.pttl("ttl-hour") <= 3_600_000


def test_at_most_limit_entries_are_kept(store, clock):
    for _ in range(50):
        clock.now_us += 10
        run_script(store, "cap", 10, MINUTE_US)
    assert store.zcard("cap") == 10


def test_simultaneous_requests_never_pass_the_limit(store):
    """Threads released together; each decision is one script run."""
    barrier = threading.Barrier(24)
    results: list[bool] = []
    lock = threading.Lock()

    def one():
        barrier.wait()
        decision = ratelimit.shared_decision("burst-key", 5, 60)
        with lock:
            results.append(decision[0])

    threads = [threading.Thread(target=one) for _ in range(24)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 5 and len(results) == 24
    assert store.zcard("rma-test:rl:burst-key") == 5


def test_shared_decision_returns_the_wait_in_seconds(store, clock):
    assert ratelimit.shared_decision("w", 1, 60) == (True, 0.0)
    clock.now_us += 15_000_000
    assert ratelimit.shared_decision("w", 1, 60) == (False, 45.0)


# --- the real limits on the shared path (RL10: values unchanged) --------------------------


@pytest.mark.django_db
def test_admin_sign_in_limit_is_counted_in_the_shared_store(store):
    client = AdminClient()
    codes = [
        client.login(f"user{i}@example.test", "wrong-password-123").status_code for i in range(11)
    ]
    assert codes[:10] == [400] * 10 and codes[10] == 429
    keys = [key.decode() for key in store.keys("*")]
    assert len(keys) == 1 and keys[0].startswith("rma-test:rl:adm-ip:login:")
    assert store.zcard(keys[0]) == 10
    # another "server process": a fresh connection to the same store sees the count
    ratelimit.reset_shared_state()
    assert AdminClient().login("x@example.test", "wrong-password-123").status_code == 429


@pytest.mark.django_db
def test_form_limit_while_switched_off_is_shared_and_holds_no_address(store):
    with override_settings(
        ACADEMY_FORMS=forms_settings(
            ENABLED=False, RATES={"burst": "3/min", "sustained": "10/hour"}
        ),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
        TRUSTED_PROXY_COUNT=1,
    ):
        codes = [
            post(
                CONTACT_URL,
                contact_payload(),
                REMOTE_ADDR="192.0.2.10",
                HTTP_X_FORWARDED_FOR=f"198.51.100.{n}, 203.0.113.77",  # left part is made up
            ).status_code
            for n in range(4)
        ]
    assert codes == [503, 503, 503, 429]
    keys = sorted(key.decode() for key in store.keys("*"))
    assert [key.split(":")[3] for key in keys] == ["burst", "sustained"]
    for key in keys:
        assert key.startswith("rma-test:rl:forms-rate:")
        for address in ("192.0.2.10", "198.51.100", "203.0.113.77"):
            assert address not in key
            for member in store.zrange(key, 0, -1):
                assert address not in member.decode()
    # Each limit decides on its own, as before Item 4: the per-minute limit refused
    # the 4th POST and recorded 3; the hourly limit allowed and recorded all 4.
    assert store.zcard(next(k for k in keys if ":burst:" in k)) == 3
    assert store.zcard(next(k for k in keys if ":sustained:" in k)) == 4


@pytest.mark.django_db
def test_the_previous_limiter_records_the_same_counts(settings):
    """The same four POSTs on the per-process limiter (no Redis): 3 and 4."""
    from django.core.cache import cache

    settings.ACADEMY_RATE_LIMIT = {**settings.ACADEMY_RATE_LIMIT, "REDIS_URL": ""}
    ratelimit.reset_shared_state()
    with override_settings(
        ACADEMY_FORMS=forms_settings(
            ENABLED=False, RATES={"burst": "3/min", "sustained": "10/hour"}
        ),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        codes = [post(CONTACT_URL, contact_payload()).status_code for _ in range(4)]
    assert codes == [503, 503, 503, 429]
    keys = [str(key) for key in cache._cache]
    lengths = {
        scope: len(cache.get(next(k for k in keys if f"forms-rate:{scope}:" in k).split(":", 2)[2]))
        for scope in ("burst", "sustained")
    }
    assert lengths == {"burst": 3, "sustained": 4}


@pytest.mark.django_db
def test_admin_reads_are_still_not_counted(store):
    client = AdminClient()
    for _ in range(15):
        client.get("/api/admin/auth/session/")
    assert store.keys("*") == []


# --- Redis unavailable (RL3, RL4, RL14) ----------------------------------------------------


class _SilentServer:
    """A local socket that accepts connections and never answers."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        self.accepted = 0
        self.open: list[socket.socket] = []
        self.running = True
        self.thread = threading.Thread(target=self._accept, daemon=True)
        self.thread.start()

    def _accept(self):
        self.sock.settimeout(0.1)
        while self.running:
            try:
                connection, _ = self.sock.accept()
            except OSError:
                continue
            self.accepted += 1
            self.open.append(connection)

    def close(self):
        self.running = False
        self.thread.join(1)
        for connection in self.open:
            connection.close()
        self.sock.close()


def _closed_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _real_client_settings(settings, port: int):
    settings.ACADEMY_RATE_LIMIT = {
        **settings.ACADEMY_RATE_LIMIT,
        "REDIS_URL": f"redis://rma-ratelimit:{PASSWORD}@127.0.0.1:{port}/0",
    }
    ratelimit.reset_shared_state()


def _no_secrets_in(caplog, port: int):
    for record in caplog.records:
        text = record.getMessage()
        assert PASSWORD not in text and "127.0.0.1" not in text and str(port) not in text
        assert "rma-test:rl" not in text


def test_redis_that_never_answers_costs_one_read_timeout_and_no_retry(settings, caplog):
    silent = _SilentServer()
    try:
        _real_client_settings(settings, silent.port)
        caplog.set_level(logging.INFO, logger="apps.core.ratelimit")
        started = time.monotonic()
        assert ratelimit.shared_decision("k", 10, 60) is None
        elapsed = time.monotonic() - started
        assert 0.2 <= elapsed < 0.9, elapsed  # 0.25 s read timeout, no retries
        assert silent.accepted == 1
        warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert len(warnings) == 1 and "TimeoutError" in warnings[0].getMessage()
        assert "30 seconds" in warnings[0].getMessage()
        _no_secrets_in(caplog, silent.port)
    finally:
        silent.close()


def test_closed_port_falls_back_quickly(settings, caplog):
    port = _closed_port()
    _real_client_settings(settings, port)
    caplog.set_level(logging.INFO, logger="apps.core.ratelimit")
    started = time.monotonic()
    assert ratelimit.shared_decision("k", 10, 60) is None
    assert time.monotonic() - started < 0.9  # at most the 0.25 s connect timeout
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    _no_secrets_in(caplog, port)


def test_during_the_pause_redis_is_not_tried_then_tried_again(settings, caplog, monkeypatch):
    silent = _SilentServer()
    try:
        _real_client_settings(settings, silent.port)
        caplog.set_level(logging.INFO, logger="apps.core.ratelimit")
        base = time.monotonic()
        monkeypatch.setattr(ratelimit.time, "monotonic", lambda: base)
        assert ratelimit.shared_decision("k", 10, 60) is None
        for _ in range(20):  # within the 30 s pause: no connection, no new warning
            assert ratelimit.shared_decision("k", 10, 60) is None
        assert silent.accepted == 1
        assert len(caplog.records) == 1
        monkeypatch.setattr(ratelimit.time, "monotonic", lambda: base + 29.9)
        assert ratelimit.shared_decision("k", 10, 60) is None and silent.accepted == 1
        monkeypatch.setattr(ratelimit.time, "monotonic", lambda: base + 30.1)
        assert ratelimit.shared_decision("k", 10, 60) is None  # tried again, still silent
        assert len([r for r in caplog.records if r.levelno == logging.WARNING]) == 2
    finally:
        silent.close()


def test_recovery_returns_to_the_shared_store_and_says_so_once(store, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="apps.core.ratelimit")
    import redis

    def broken(config):
        raise redis.exceptions.ConnectionError("Error connecting to 127.0.0.1:6379.")

    working = ratelimit._connect
    monkeypatch.setattr(ratelimit, "_connect", broken)
    base = time.monotonic()
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: base)
    assert ratelimit.shared_decision("k", 10, 60) is None
    monkeypatch.setattr(ratelimit, "_connect", working)
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: base + 31)
    assert ratelimit.shared_decision("k", 10, 60) == (True, 0.0)
    assert ratelimit.shared_decision("k", 10, 60) == (True, 0.0)
    levels = [r.levelno for r in caplog.records]
    assert levels == [logging.WARNING, logging.INFO]
    assert "available again" in caplog.records[1].getMessage()
    for record in caplog.records:
        assert "127.0.0.1" not in record.getMessage() and "6379" not in record.getMessage()


@pytest.mark.parametrize(
    "error",
    [
        "OutOfMemoryError",
        "NoPermissionError",
        "AuthenticationError",
        "ResponseError",
        "TimeoutError",
    ],
)
def test_every_redis_error_falls_back(store, monkeypatch, caplog, error):
    import redis

    exc = getattr(redis.exceptions, error)

    class Failing:
        def __call__(self, *args, **kwargs):
            raise exc("simulated")

    monkeypatch.setattr(ratelimit, "_script", lambda config: Failing())
    caplog.set_level(logging.WARNING, logger="apps.core.ratelimit")
    assert ratelimit.shared_decision("k", 10, 60) is None
    assert error in caplog.records[0].getMessage()


def test_programming_errors_are_not_hidden(store, monkeypatch):
    def bug(config):
        raise KeyError("a bug, not an outage")

    monkeypatch.setattr(ratelimit, "_script", bug)
    with pytest.raises(KeyError):
        ratelimit.shared_decision("k", 10, 60)


@pytest.mark.django_db
def test_sign_in_limit_still_applies_per_process_during_an_outage(settings, caplog):
    _real_client_settings(settings, _closed_port())
    caplog.set_level(logging.WARNING, logger="apps.core.ratelimit")
    client = AdminClient()
    codes = [
        client.login(f"user{i}@example.test", "wrong-password-123").status_code for i in range(11)
    ]
    assert codes[:10] == [400] * 10 and codes[10] == 429
    mine = [r for r in caplog.records if r.name == "apps.core.ratelimit"]
    assert len(mine) == 1  # one warning for the whole pause


@pytest.mark.django_db
def test_form_limit_still_applies_per_process_during_an_outage(settings):
    _real_client_settings(settings, _closed_port())
    with override_settings(
        ACADEMY_FORMS=forms_settings(
            ENABLED=False, RATES={"burst": "3/min", "sustained": "10/hour"}
        ),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        codes = [post(CONTACT_URL, contact_payload()).status_code for _ in range(4)]
    assert codes == [503, 503, 503, 429]


def test_without_a_url_nothing_is_tried_or_logged(settings, caplog, monkeypatch):
    settings.ACADEMY_RATE_LIMIT = {**settings.ACADEMY_RATE_LIMIT, "REDIS_URL": ""}
    ratelimit.reset_shared_state()

    def never(config):
        raise AssertionError("no connection may be made without a URL")

    monkeypatch.setattr(ratelimit, "_connect", never)
    caplog.set_level(logging.DEBUG, logger="apps.core.ratelimit")
    assert ratelimit.shared_decision("k", 10, 60) is None
    assert caplog.records == []
