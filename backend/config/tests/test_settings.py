"""Settings safety tests."""

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from config.settings.test import SAFE_TEST_DATABASE_PREFIX, assert_safe_test_database_name


def test_database_engine_and_charset():
    db = settings.DATABASES["default"]
    assert db["ENGINE"] == "django.db.backends.mysql"
    assert db["OPTIONS"]["charset"] == "utf8mb4"
    assert db["TEST"]["CHARSET"] == "utf8mb4"


def test_test_database_name_is_safe():
    name = settings.DATABASES["default"]["TEST"]["NAME"]
    assert name == "test_rulingmind_academy_dev"
    assert name.startswith(SAFE_TEST_DATABASE_PREFIX)


@pytest.mark.parametrize(
    "bad_name",
    ["rulingmind_academy_dev", "rulingmind_skills", "test_rulingmind_skills", "", None],
)
def test_guard_rejects_unsafe_names(bad_name):
    with pytest.raises(ImproperlyConfigured):
        assert_safe_test_database_name(bad_name)


def test_custom_user_model_configured():
    assert settings.AUTH_USER_MODEL == "accounts.User"


def test_api_is_secure_by_default():
    rf = settings.REST_FRAMEWORK
    assert rf["DEFAULT_PERMISSION_CLASSES"] == ["rest_framework.permissions.IsAuthenticated"]
    assert rf["DEFAULT_RENDERER_CLASSES"] == ["rest_framework.renderers.JSONRenderer"]


def test_debug_is_off_in_tests():
    assert settings.DEBUG is False


def test_secret_key_comes_from_environment():
    assert settings.SECRET_KEY
    assert "insecure" not in settings.SECRET_KEY
