"""Shared prompts for the admin management commands.

Passwords are read with ``getpass`` (nothing is shown while typing) and are
never printed, logged or stored anywhere except as Django's password hash.
"""

from __future__ import annotations

import getpass
import sys

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError


def is_interactive() -> bool:
    return sys.stdin.isatty()


def require_interactive() -> None:
    if not is_interactive():
        raise CommandError(
            "Run this command in an interactive terminal (PowerShell or a server shell). "
            "Passwords cannot be piped in or passed as arguments."
        )


def ask(prompt: str) -> str:
    return input(prompt)


def ask_password(command, user, *, label: str = "Password", attempts: int = 3) -> str:
    """Ask twice, validate with the project's password rules; return the password."""
    for _ in range(attempts):
        first = getpass.getpass(f"{label} (nothing appears while you type): ")
        second = getpass.getpass(f"Type the {label.lower()} again: ")
        if first != second:
            command.stderr.write("The two entries do not match. Please try again.")
            continue
        try:
            password_validation.validate_password(first, user)
        except ValidationError as exc:
            for message in exc.messages:
                command.stderr.write(f"- {message}")
            continue
        return first
    raise CommandError("No valid password was entered. Nothing was changed.")
