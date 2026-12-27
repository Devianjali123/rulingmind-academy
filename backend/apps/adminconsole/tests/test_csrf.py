"""CSRF is enforced on every state-changing Admin API request - before and
after sign-in - and requests from an untrusted Origin are refused."""

from __future__ import annotations

import pytest

from .helpers import (
    CONFIRM_URL,
    LOGIN_URL,
    LOGOUT_URL,
    MFA_DISABLE_URL,
    PASSWORD,
    PASSWORD_URL,
    PROFILE_URL,
    RECOVERY_URL,
    SETUP_URL,
    USERS_URL,
    VERIFY_URL,
    AdminClient,
    make_admin,
    signed_in,
)

pytestmark = pytest.mark.django_db

PUBLIC_POSTS = [LOGIN_URL, VERIFY_URL, SETUP_URL, CONFIRM_URL, LOGOUT_URL]
SIGNED_IN_POSTS = [PASSWORD_URL, RECOVERY_URL, MFA_DISABLE_URL, USERS_URL, LOGOUT_URL]


@pytest.mark.parametrize("url", PUBLIC_POSTS)
def test_anonymous_post_without_token_is_refused(url):
    response = AdminClient().post(url, {"email": "a@example.test", "password": "x"}, csrf=False)
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


@pytest.mark.parametrize("url", SIGNED_IN_POSTS)
def test_signed_in_post_without_token_is_refused(url):
    client = signed_in(make_admin("super_admin"))
    assert client.post(url, {}, csrf=False).status_code == 403


@pytest.mark.parametrize(
    "url_factory",
    [lambda u: PROFILE_URL, lambda u: f"{USERS_URL}{u.pk}/"],
)
def test_patch_without_token_is_refused(url_factory):
    admin = make_admin("super_admin")
    other = make_admin("viewer")
    client = signed_in(admin)
    response = client.patch(url_factory(other), {"firstName": "X"}, csrf=False)
    assert response.status_code == 403
    other.refresh_from_db()
    assert other.first_name == ""


@pytest.mark.parametrize("url", [f"{USERS_URL}1/reset-password/", f"{USERS_URL}1/reset-mfa/"])
def test_super_admin_actions_without_token_are_refused(url):
    client = signed_in(make_admin("super_admin"))
    assert client.post(url, csrf=False).status_code == 403


def test_wrong_token_is_refused():
    client = AdminClient()
    client.token = "x" * 64
    assert client.login("a@example.test", PASSWORD).status_code == 403


def test_untrusted_origin_is_refused_even_with_token(settings):
    settings.CSRF_TRUSTED_ORIGINS = ["http://localhost:3000"]
    user = make_admin("editor")
    client = AdminClient()
    bad = client.login(user.email, HTTP_ORIGIN="https://evil.example")
    assert bad.status_code == 403
    good = client.login(user.email, HTTP_ORIGIN="http://localhost:3000")
    assert good.status_code == 200
