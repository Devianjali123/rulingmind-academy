"""Tests for the dependency-free .env loader."""

import os

import pytest
from django.core.exceptions import ImproperlyConfigured

from config import env


def test_special_characters_are_kept_exactly():
    tricky = r"""p#a$s'w"o=r\d!%&*()"""
    parsed = env.parse_env_text(f"DB_PASSWORD={tricky}\n")
    assert parsed["DB_PASSWORD"] == tricky


def test_comments_blank_lines_and_export():
    text = "# comment\n\nexport A=1\nB = two \n"
    assert env.parse_env_text(text) == {"A": "1", "B": "two"}


def test_matching_outer_quotes_are_removed_only():
    text = "A=\"  spaced  \"\nB='x'\nC=\"unbalanced'\n"
    assert env.parse_env_text(text) == {"A": "  spaced  ", "B": "x", "C": "\"unbalanced'"}


def test_no_interpolation():
    assert env.parse_env_text("A=$HOME\nB=${A}\n") == {"A": "$HOME", "B": "${A}"}


def test_invalid_line_is_rejected():
    with pytest.raises(ImproperlyConfigured):
        env.parse_env_text("this is not valid\n")


def test_real_environment_wins(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("RM_TEST_VAR=from_file\n", encoding="utf-8")
    monkeypatch.setenv("RM_TEST_VAR", "from_environment")
    env.load_env_file(env_file)
    assert os.environ["RM_TEST_VAR"] == "from_environment"


def test_missing_file_is_ignored(tmp_path):
    env.load_env_file(tmp_path / "does-not-exist.env")


def test_required_variable(monkeypatch):
    monkeypatch.delenv("RM_REQUIRED", raising=False)
    with pytest.raises(ImproperlyConfigured):
        env.env_str("RM_REQUIRED", required=True)
    monkeypatch.setenv("RM_REQUIRED", "")
    with pytest.raises(ImproperlyConfigured):
        env.env_str("RM_REQUIRED", required=True)


@pytest.mark.parametrize(("raw", "expected"), [("true", True), ("0", False), ("", False)])
def test_env_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("RM_BOOL", raw)
    assert env.env_bool("RM_BOOL") is expected


def test_env_bool_rejects_garbage(monkeypatch):
    monkeypatch.setenv("RM_BOOL", "maybe")
    with pytest.raises(ImproperlyConfigured):
        env.env_bool("RM_BOOL")


def test_env_list(monkeypatch):
    monkeypatch.setenv("RM_LIST", " a, b ,,c ")
    assert env.env_list("RM_LIST") == ["a", "b", "c"]
