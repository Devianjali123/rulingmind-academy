"""Phase 2D C3: the live check the website asks before showing a page in CMS mode.

Synthetic data only, in the protected test database.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.test import Client

from apps.audit.models import AuditEvent
from apps.cms import public
from apps.cms.models import RESERVED_PREFIXES, Page
from apps.cms.tests.helpers import make_page, valid_document
from apps.cms.tests.test_public_api import DETAILS, area_live, live, site_live
from apps.cms.views import CORE_PATHS

pytestmark = pytest.mark.django_db

LIVE = "/api/public/live/"
FRONTEND = Path(__file__).resolve().parents[4] / "frontend" / "src"


def check(path=None, client=None, **params):
    if path is not None:
        params["path"] = path
    return (client or Client()).get(LIVE, params)


def test_a_published_page_is_live_and_the_site_ready():
    site_live()
    live(make_page("/test-page", content=valid_document()))
    response = check("/test-page")
    assert response.status_code == 200
    assert response.json() == {"live": True, "ready": True}


def test_missing_draft_only_and_malformed_paths_are_not_live():
    site_live()
    make_page("/draft-only", content=valid_document())
    for path in (
        "/no-such-page",
        "/draft-only",
        "../etc/passwd",
        "/Upper",
        "/x/",
        "//x",
        "/" + "a" * 250,
        "",
        "/a%20b",
    ):
        response = check(path)
        assert response.status_code == 200, path
        assert response.json() == {"live": False, "ready": True}, path
    assert check().json() == {"live": False, "ready": True}


def test_unpublishing_is_seen_at_once():
    site_live()
    page = live(make_page("/test-page", content=valid_document()))
    assert check("/test-page").json()["live"] is True
    page.published_revision = None
    page.save()
    assert check("/test-page").json()["live"] is False


def test_not_ready_until_header_footer_and_valid_details_are_published():
    assert check("/").json() == {"live": False, "ready": False}
    for key, content in (("header", {"x": 1}), ("footer", {"x": 1})):
        area_live(key, content)
        assert public.site_ready() is False
    bad = {**DETAILS, "portal": {**DETAILS["portal"], "address": "https://example.com"}}
    area_live("details", bad)
    assert public.site_ready() is False
    area_live("details", DETAILS)
    assert public.site_ready() is True


def test_ready_matches_the_site_api_answer():
    assert public.site_ready() == public.site()["ready"] is False
    site_live()
    assert public.site_ready() == public.site()["ready"] is True


def test_two_answers_only_no_internal_details_no_cookies_no_writes():
    site_live()
    page = live(make_page("/test-page", content=valid_document()))
    before = AuditEvent.objects.count(), Page.objects.count()
    response = check("/test-page", draft="1", preview="1")
    assert response.content == b'{"live":true,"ready":true}'
    assert page.path == "/test-page"
    assert response["Cache-Control"] == "no-store"
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert not response.cookies
    assert (AuditEvent.objects.count(), Page.objects.count()) == before


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_reading_only(method):
    response = getattr(Client(), method)(LIVE, {"path": "/"})
    assert response.status_code == 405
    assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_head_is_allowed():
    assert Client().head(LIVE, {"path": "/"}).status_code == 200


def test_custom_pages_address_is_reserved():
    assert "/custom-pages" in RESERVED_PREFIXES


def _frontend_core_paths() -> set[str]:
    text = (FRONTEND / "lib" / "cms" / "routes.ts").read_text(encoding="utf-8")
    block = re.search(r"export const CORE_PATHS: readonly string\[\] = \[(.*?)\];", text, re.S)
    assert block, "CORE_PATHS list not found in routes.ts"
    return set(re.findall(r'"(/[^"]*)"', block.group(1)))


def _route_folders() -> set[str]:
    site = FRONTEND / "app" / "(site)"
    found = set()
    for page in site.rglob("page.tsx"):
        parts = page.parent.relative_to(site).parts
        if parts and parts[0] == "custom-pages":
            continue
        found.add("/" + "/".join(parts))
    return found


def test_the_website_core_list_matches_the_backend_and_the_route_folders():
    frontend = _frontend_core_paths()
    assert len(frontend) == 27
    assert frontend == _route_folders()
    # The four form pages (4A-4) have their own route folders; the backend's list predates them
    # (their addresses are taken by their own page records, so no custom page can use them).
    assert frontend - CORE_PATHS == {
        "/enquiry/student",
        "/enquiry/course",
        "/enquiry/class",
        "/callback-request",
    }
    assert CORE_PATHS <= frontend
