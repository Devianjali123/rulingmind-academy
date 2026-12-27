"""Phase 1 must not change the public site's backend behaviour."""

from __future__ import annotations

import pytest
from django.conf import settings
from django.test import Client


def test_forms_remain_disabled():
    assert settings.ACADEMY_FORMS["ENABLED"] is False


@pytest.mark.django_db
def test_form_submissions_still_refused_while_disabled():
    response = Client().post(
        "/api/forms/enquiry/",
        data="{}",
        content_type="application/json",
        HTTP_ORIGIN=settings.CSRF_TRUSTED_ORIGINS[0] if settings.CSRF_TRUSTED_ORIGINS else "",
        HTTP_X_ACADEMY_FORM="1",
    )
    assert response.status_code in (403, 503)
    if settings.CSRF_TRUSTED_ORIGINS:
        assert response.json() == {"status": "disabled"}


@pytest.mark.django_db
def test_public_endpoints_do_not_get_admin_headers():
    response = Client().get("/api/forms/config/")
    assert response.status_code == 200
    assert "X-Request-ID" not in response
    assert "X-Robots-Tag" not in response


def test_admin_middleware_placement():
    middleware = settings.MIDDLEWARE
    assert middleware.index(
        "apps.adminconsole.middleware.AdminSessionMiddleware"
    ) > middleware.index("django.contrib.auth.middleware.AuthenticationMiddleware")
