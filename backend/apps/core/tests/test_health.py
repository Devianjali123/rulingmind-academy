"""Health endpoint tests. The database check is replaced with a stub, so these
tests never connect to MySQL."""

import json

import pytest
from django.conf import settings
from django.urls import reverse

URL = "/api/health/"


@pytest.fixture
def db_ok(monkeypatch):
    monkeypatch.setattr("apps.core.views.check_database", lambda: True)


@pytest.fixture
def db_down(monkeypatch):
    monkeypatch.setattr("apps.core.views.check_database", lambda: False)


def test_url_is_under_api():
    assert reverse("core:health") == URL


def test_healthy(client, db_ok):
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "application": "ok", "database": "ok"}
    assert response["Cache-Control"] == "no-store"
    assert response["Content-Type"].startswith("application/json")


def test_database_unavailable_returns_503(client, db_down):
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == {
        "status": "error",
        "application": "ok",
        "database": "unavailable",
    }


def test_response_never_exposes_configuration(client, db_down):
    body = json.dumps(client.get(URL).json()).lower()
    db = settings.DATABASES["default"]
    for secret_or_detail in (db["NAME"], db["USER"], db["HOST"], "mysql", "password"):
        if secret_or_detail:
            assert str(secret_or_detail).lower() not in body
    if db["PASSWORD"]:
        assert db["PASSWORD"].lower() not in body


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_only_get_is_allowed(client, db_ok, method):
    assert getattr(client, method)(URL).status_code == 405


def test_no_authentication_required(client, db_ok):
    # No login and no session: still reachable.
    assert client.get(URL).status_code == 200
