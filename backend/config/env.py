"""Minimal, dependency-free environment configuration.

Reads ``backend/.env`` (if present) into ``os.environ`` without overriding
variables that are already set by the real environment.

Parsing rules (deliberately simple so passwords are never altered):

* ``KEY=VALUE`` per line; blank lines and lines starting with ``#`` are ignored.
* Everything after the first ``=`` is the value: no variable interpolation,
  no escape sequences and no inline comments, so characters such as
  ``$ # ' " = \\`` are kept exactly as written.
* Surrounding whitespace is trimmed. If the value is wrapped in matching
  single or double quotes, only those outer quotes are removed.

Values are never logged or printed by this module.
"""

from __future__ import annotations

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured


def parse_env_text(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not key.replace("_", "").isalnum():
            raise ImproperlyConfigured("Invalid line in .env file (expected KEY=VALUE).")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def load_env_file(path: Path) -> None:
    """Load ``path`` into os.environ; real environment variables take priority."""
    if not path.is_file():
        return
    for key, value in parse_env_text(path.read_text(encoding="utf-8")).items():
        os.environ.setdefault(key, value)


def env_str(name: str, default: str | None = None, *, required: bool = False) -> str:
    value = os.environ.get(name)
    if value is None or (required and value == ""):
        if required:
            raise ImproperlyConfigured(f"Required environment variable {name} is not set.")
        return default if default is not None else ""
    return value


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    normalised = value.strip().lower()
    if normalised in {"1", "true", "yes", "on"}:
        return True
    if normalised in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"Environment variable {name} must be a boolean.")


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"Environment variable {name} must be an integer.") from exc


def env_list(name: str, default: list[str] | None = None) -> list[str]:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]
