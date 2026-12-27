"""Stage 10 Item 2: the report-only CSP, Permissions-Policy and CORP on Django's answers.
The health check's database test is replaced with a stub, so these tests never connect to MySQL."""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory

from apps.core.security_headers import (
    API_CSP,
    CSP_HEADER,
    PERMISSIONS_POLICY,
    REPORT_ONLY,
    SecurityHeadersMiddleware,
)

URL = "/api/health/"
FRONTEND = Path(settings.BASE_DIR).parent / "frontend"
FRONTEND_POLICY = FRONTEND / "src" / "lib" / "security-headers.ts"


@pytest.fixture
def db_ok(monkeypatch):
    monkeypatch.setattr("apps.core.views.check_database", lambda: True)


def run(view_response: HttpResponse) -> HttpResponse:
    return SecurityHeadersMiddleware(lambda request: view_response)(RequestFactory().get("/api/x/"))


def test_report_only_mode_is_on():
    # D9: enforcement needs a separate owner approval.
    assert REPORT_ONLY is True
    assert CSP_HEADER == "Content-Security-Policy-Report-Only"


def test_api_answer_gets_the_report_only_policy(client, db_ok):
    response = client.get(URL)
    assert response.status_code == 200
    assert response[CSP_HEADER] == "default-src 'none'; base-uri 'none'; form-action 'none'"
    assert "Content-Security-Policy" not in response  # nothing is enforced
    assert response["Permissions-Policy"] == PERMISSIONS_POLICY
    assert response["Cross-Origin-Resource-Policy"] == "same-origin"


def test_frame_ancestors_not_sent_while_report_only_and_frames_still_denied(client, db_ok):
    response = client.get(URL)
    assert "frame-ancestors" not in response[CSP_HEADER]
    assert response["X-Frame-Options"] == "DENY"


def test_existing_headers_unchanged(client, db_ok):
    response = client.get(URL)
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Referrer-Policy"] == "same-origin"
    assert response["Cache-Control"] == "no-store"
    assert "Strict-Transport-Security" not in response  # HSTS: production settings over HTTPS only


def test_an_enforced_policy_set_by_a_view_is_kept_without_a_report_only_one():
    view = HttpResponse(b"x")
    view["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response = run(view)
    assert response["Content-Security-Policy"] == "default-src 'none'; sandbox"
    assert CSP_HEADER not in response


def test_headers_set_by_a_view_are_never_replaced():
    view = HttpResponse(b"x")
    view[CSP_HEADER] = "default-src 'self'"
    view["Permissions-Policy"] = "camera=(self)"
    view["Cross-Origin-Resource-Policy"] = "cross-origin"
    response = run(view)
    assert response[CSP_HEADER] == "default-src 'self'"
    assert response["Permissions-Policy"] == "camera=(self)"
    assert response["Cross-Origin-Resource-Policy"] == "cross-origin"


def test_never_sends_hsts():
    assert "Strict-Transport-Security" not in run(HttpResponse(b"x"))


def test_policy_allows_nothing():
    assert API_CSP.startswith("default-src 'none'")
    assert "unsafe" not in API_CSP


def test_middleware_placement():
    middleware = settings.MIDDLEWARE
    assert middleware.index("apps.core.security_headers.SecurityHeadersMiddleware") == (
        middleware.index("django.middleware.security.SecurityMiddleware") + 1
    )


def test_permissions_policy_matches_the_website():
    source = FRONTEND_POLICY.read_text(encoding="utf-8")
    block = re.search(r"PERMISSIONS_POLICY = \[(.*?)\]\.join", source, re.S)
    assert block, "PERMISSIONS_POLICY not found in frontend/src/lib/security-headers.ts"
    website = ", ".join(re.findall(r'"([^"]+)"', block.group(1)))
    assert website == PERMISSIONS_POLICY


def test_permissions_policy_has_no_unrecognised_feature():
    # Edge and Chrome 159 log "Unrecognized feature" for it on every page; it protects nothing.
    assert "browsing-topics" not in PERMISSIONS_POLICY


# --- Stage 10 Item 3: Cache-Control safety net --------------------------------------


def test_answer_without_cache_control_gets_no_store():
    assert run(HttpResponse(b"x"))["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "policy",
    ["public, max-age=0, must-revalidate", "no-store, private", "no-store", "max-age=60"],
)
def test_an_existing_cache_policy_is_never_replaced(policy):
    view = HttpResponse(b"x")
    view["Cache-Control"] = policy
    assert run(view)["Cache-Control"] == policy


def test_unknown_api_address_gets_no_store(client):
    response = client.get("/api/no-such-address-item3/")
    assert response.status_code == 404
    assert response["Cache-Control"] == "no-store"


def test_slash_redirect_gets_no_store(client, db_ok):
    response = client.get("/api/health")
    assert response.status_code in (301, 302, 308)
    assert response["Cache-Control"] == "no-store"


def test_views_keep_their_own_cache_policy(client, db_ok):
    assert client.get(URL)["Cache-Control"] == "no-store"  # health: set by the view
    admin = client.get("/api/admin/auth/session/")
    assert admin["Cache-Control"] == "no-store, private"  # AdminSessionMiddleware, unchanged
