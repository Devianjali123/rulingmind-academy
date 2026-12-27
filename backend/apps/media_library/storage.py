"""Picture files on disk.

``MEDIA_LIBRARY["ROOT"]`` is a private folder: no web server serves it. Each
version has its own folder with a random name; nothing in a path comes from
the person who uploads. Files are written completely before the database
refers to them, and removed only after the database has forgotten them.
"""

from __future__ import annotations

import re
import shutil
import uuid
from pathlib import Path

from django.conf import settings

FOLDER = re.compile(r"^[0-9a-f]{2}/[0-9a-f]{32}$")


def root() -> Path:
    return Path(settings.MEDIA_LIBRARY["ROOT"])


def _folder(folder_path: str) -> Path:
    if not FOLDER.match(folder_path):
        raise ValueError("Not a media folder.")
    return root() / folder_path


def write(copies: dict[str, bytes]) -> str:
    name = uuid.uuid4().hex
    folder_path = f"{name[:2]}/{name}"
    folder = _folder(folder_path)
    folder.mkdir(parents=True)
    try:
        for size, data in copies.items():
            (folder / f"{size}.webp").write_bytes(data)
    except OSError:
        remove(folder_path)
        raise
    return folder_path


def path_of(folder_path: str, size: str) -> Path:
    return _folder(folder_path) / f"{size}.webp"


def add_derived(folder_path: str, copies: dict[str, bytes]) -> None:
    """Add copies made from a version (square crops) to its folder, if they
    are not there yet. The version's own files are never changed."""
    folder = _folder(folder_path)
    for size, data in copies.items():
        target = folder / f"{size}.webp"
        if not target.exists():
            partial = folder / f".{size}.{uuid.uuid4().hex}.part"
            partial.write_bytes(data)
            partial.replace(target)


def remove(folder_path: str) -> None:
    folder = _folder(folder_path)
    shutil.rmtree(folder, ignore_errors=True)
    try:
        folder.parent.rmdir()  # only when it is empty
    except OSError:
        pass
