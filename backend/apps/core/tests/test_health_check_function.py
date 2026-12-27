"""Tests for check_database() using a fake connection (no MySQL access)."""

import logging

import pytest

from apps.core import health


class _FakeCursor:
    def __init__(self, row=(1,), error=None):
        self._row, self._error = row, error

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql):
        if self._error:
            raise self._error

    def fetchone(self):
        return self._row


class _FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor


@pytest.fixture
def use_connection(monkeypatch):
    def _use(cursor):
        monkeypatch.setattr(health, "connections", {"default": _FakeConnection(cursor)})

    return _use


def test_returns_true_when_select_1_succeeds(use_connection):
    use_connection(_FakeCursor(row=(1,)))
    assert health.check_database() is True


def test_returns_false_on_unexpected_result(use_connection):
    use_connection(_FakeCursor(row=None))
    assert health.check_database() is False


def test_returns_false_and_hides_error_details(use_connection, caplog):
    mysql_error_text = "Access denied for user 'academy_user'@'localhost'"
    use_connection(_FakeCursor(error=RuntimeError(mysql_error_text)))
    with caplog.at_level(logging.WARNING):
        assert health.check_database() is False
    assert "RuntimeError" in caplog.text
    assert "academy_user" not in caplog.text
    assert "Access denied" not in caplog.text
