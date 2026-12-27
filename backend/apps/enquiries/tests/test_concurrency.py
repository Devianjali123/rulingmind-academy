"""Stage 4A-2: the database, not the cache, keeps one row per form token.

These tests make requests GENUINELY overlap:

* threads: each thread has its own database connection; all start together
  at a barrier, and every insert is held open (uncommitted) for a moment, so
  the other inserts reach the UNIQUE index while the first is still pending;
* separate processes: real child Python processes (concurrency_child.py),
  each with its own connection and its own empty cache, as separate server
  workers would have;
* cache independence: the cache switched off, emptied, overfilled, and a
  replay from a fresh process.

Synthetic data only. Every connection is checked to be the protected test
database before anything is written (conftest.py, and the child program).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, OperationalError, connection, connections
from django.test import override_settings

from apps.enquiries import protection, storage
from apps.enquiries.models import Form, Submission

from .test_forms_api import CONTACT_URL, ORIGIN, contact_payload, forms_settings, post

SAFE_PREFIX = "test_rulingmind_academy_"
HOLD_SECONDS = 0.4
BACKEND_DIR = Path(settings.BASE_DIR)
RATES = {"burst": "1000/min", "sustained": "1000/hour"}

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _forms_on():
    cache.clear()
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES=RATES), CSRF_TRUSTED_ORIGINS=[ORIGIN]
    ):
        yield
    cache.clear()


def _active_database() -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        return cursor.fetchone()[0]


@pytest.fixture
def held_inserts(monkeypatch):
    """Keep every insert open, uncommitted, for HOLD_SECONDS; record waits."""
    original = Submission.save
    record = {"lock_waits": []}

    def held_save(self, *args, **kwargs):
        started = time.monotonic()
        try:
            original(self, *args, **kwargs)
        except IntegrityError:
            record["lock_waits"].append(time.monotonic() - started)
            raise
        time.sleep(HOLD_SECONDS)

    monkeypatch.setattr(Submission, "save", held_save)
    return record


def _run_threads(count: int, payload_for) -> list:
    """Send ``count`` requests at once from ``count`` threads."""
    barrier = threading.Barrier(count)
    results: list = [None] * count
    databases: list = [None] * count

    def worker(index: int) -> None:
        try:
            databases[index] = _active_database()  # this thread's own connection
            if not databases[index].startswith(SAFE_PREFIX):
                return
            barrier.wait(timeout=30)
            response = post(CONTACT_URL, payload_for(index))
            results[index] = (response.status_code, response.json())
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert all(db and db.startswith(SAFE_PREFIX) for db in databases), databases
    assert all(result is not None for result in results), results
    return results


def _assert_one_saved(results: list, token: str) -> None:
    saved = [body for code, body in results if code == 201]
    duplicates = [body for code, body in results if code == 409]
    assert len(saved) == 1, results
    assert len(duplicates) == len(results) - 1, results
    reference = saved[0]["reference"]
    assert all(body == {"status": "duplicate", "reference": reference} for body in duplicates)
    row = Submission.objects.get()
    assert row.reference == reference
    assert row.form_token_hash == storage.token_hash(token)


# --- threads (one connection each) -----------------------------------------------------------


@pytest.mark.parametrize("count", [2, 8])
def test_simultaneous_requests_with_one_token_save_one_row(held_inserts, count):
    token = protection.issue_token()
    results = _run_threads(count, lambda _i: contact_payload(form_token=token))
    _assert_one_saved(results, token)
    # Proof of real overlap: the losing inserts WAITED on the first one's lock.
    assert len(held_inserts["lock_waits"]) == count - 1
    assert max(held_inserts["lock_waits"]) >= HOLD_SECONDS / 2


def test_simultaneous_requests_with_different_tokens_are_all_saved(held_inserts):
    tokens = [protection.issue_token() for _ in range(4)]
    results = _run_threads(4, lambda i: contact_payload(form_token=tokens[i]))
    assert [code for code, _body in results] == [201] * 4
    assert len({body["reference"] for _code, body in results}) == 4
    assert Submission.objects.count() == 4
    assert held_inserts["lock_waits"] == []


def test_a_rolled_back_first_insert_lets_the_waiting_one_save(monkeypatch):
    """If the first insert fails AFTER inserting, the waiting copy is saved."""
    original = Submission.save
    first = threading.Event()

    def save_then_fail_once(self, *args, **kwargs):
        original(self, *args, **kwargs)
        if not first.is_set():
            first.set()
            time.sleep(HOLD_SECONDS)
            raise OperationalError(2013, "simulated lost connection")

    monkeypatch.setattr(Submission, "save", save_then_fail_once)
    token = protection.issue_token()
    results = _run_threads(2, lambda _i: contact_payload(form_token=token))
    assert sorted(code for code, _body in results) == [201, 500]
    assert Submission.objects.count() == 1


# --- separate operating-system processes -----------------------------------------------------


def _start_children(tmp_path: Path, tokens: list[str], hold: float) -> list[dict]:
    test_db = _active_database()
    assert test_db.startswith(SAFE_PREFIX)
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test", "PYTHONUTF8": "1"}
    children = [
        subprocess.Popen(  # noqa: S603 - fixed program, arguments from this test
            [
                sys.executable,
                "-m",
                "apps.enquiries.tests.concurrency_child",
                test_db,
                token,
                str(tmp_path),
                str(index),
                str(hold),
            ],
            cwd=BACKEND_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        for index, token in enumerate(tokens)
    ]
    try:
        deadline = time.monotonic() + 90
        while not all((tmp_path / f"ready-{i}").exists() for i in range(len(tokens))):
            failed = [c for c in children if c.poll() not in (None, 0)]
            assert not failed, [c.stderr.read().decode(errors="replace")[-2000:] for c in failed]
            assert time.monotonic() < deadline, "child processes did not start"
            time.sleep(0.05)
        (tmp_path / "go").write_text("go", encoding="utf-8")
        for child in children:
            child.wait(timeout=90)
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
    for child in children:
        assert child.returncode == 0, child.stderr.read().decode(errors="replace")[-2000:]
    results = []
    for index in range(len(tokens)):
        result = json.loads((tmp_path / f"result-{index}.json").read_text(encoding="utf-8"))
        results.append((result["status_code"], result["body"]))
    return results


def test_separate_processes_with_one_token_save_one_row(tmp_path):
    token = protection.issue_token()
    results = _start_children(tmp_path, [token] * 3, hold=HOLD_SECONDS)
    _assert_one_saved(results, token)


def test_a_fresh_process_refuses_a_token_saved_earlier(tmp_path):
    """Like a replay after a server restart: new process, empty cache."""
    token = protection.issue_token()
    first = post(CONTACT_URL, contact_payload(form_token=token))
    assert first.status_code == 201
    [(code, body)] = _start_children(tmp_path, [token], hold=0)
    assert code == 409
    assert body == {"status": "duplicate", "reference": first.json()["reference"]}
    assert Submission.objects.count() == 1


# --- the cache plays no part -----------------------------------------------------------------


@pytest.mark.parametrize(
    "backend",
    [
        "django.core.cache.backends.dummy.DummyCache",  # remembers nothing
        "django.core.cache.backends.locmem.LocMemCache",
    ],
)
def test_duplicates_are_refused_whatever_the_cache(backend):
    with override_settings(CACHES={"default": {"BACKEND": backend, "LOCATION": "4a2"}}):
        token = protection.issue_token()
        first = post(CONTACT_URL, contact_payload(form_token=token))
        cache.clear()
        replay = post(
            CONTACT_URL,
            contact_payload(form_token=token, message="A different synthetic message, same token."),
        )
    assert first.status_code == 201
    assert replay.status_code == 409
    assert replay.json()["reference"] == first.json()["reference"]
    assert Submission.objects.count() == 1


def test_duplicates_are_refused_after_the_cache_overflows():
    token = protection.issue_token()
    first = post(CONTACT_URL, contact_payload(form_token=token))
    for index in range(400):  # past LocMemCache's 300 entries: older keys are culled
        cache.set(f"filler-{index}", index)
    replay = post(CONTACT_URL, contact_payload(form_token=token))
    assert replay.status_code == 409
    assert replay.json()["reference"] == first.json()["reference"]


# --- storage.save_submission edge cases ------------------------------------------------------


def _contact() -> Submission:
    from django.utils import timezone

    return Submission(
        form=Form.CONTACT,
        name="Test Person",
        privacy_acknowledged_at=timezone.now(),
        privacy_notice_version="test",
    )


def test_a_clashing_random_reference_is_retried_not_called_a_duplicate(monkeypatch):
    references = iter(["MSG-AAAAAAAA", "MSG-AAAAAAAA", "MSG-BBBBBBBB"])
    monkeypatch.setattr(storage, "new_reference", lambda _prefix: next(references))
    storage.save_submission(_contact(), protection.issue_token())
    second = storage.save_submission(_contact(), protection.issue_token())
    assert second.reference == "MSG-BBBBBBBB"
    assert Submission.objects.count() == 2


def test_endless_reference_clashes_give_up_without_saving(monkeypatch):
    monkeypatch.setattr(storage, "new_reference", lambda _prefix: "MSG-AAAAAAAA")
    storage.save_submission(_contact(), protection.issue_token())
    with pytest.raises(IntegrityError):
        storage.save_submission(_contact(), protection.issue_token())
    assert Submission.objects.count() == 1


def test_a_deadlock_is_retried(monkeypatch):
    original = Submission.save
    calls = {"n": 0}

    def deadlock_once(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OperationalError(1213, "simulated deadlock")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Submission, "save", deadlock_once)
    saved = storage.save_submission(_contact(), protection.issue_token())
    assert saved.pk is not None and calls["n"] == 2


def test_other_database_errors_are_raised_unchanged(monkeypatch):
    def broken(self, *args, **kwargs):
        raise OperationalError(2006, "simulated server gone away")

    monkeypatch.setattr(Submission, "save", broken)
    with pytest.raises(OperationalError):
        storage.save_submission(_contact(), protection.issue_token())
    assert Submission.objects.count() == 0
