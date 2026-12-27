r"""python manage.py media_backup "C:\path\to\a\new\folder"

Copies all image files to a new folder and verifies the copy. The database
is not included: make the MySQL backup at the same time and keep both
together. To restore: put the MySQL backup back, copy the content of
``media`` back into backend/media, then run ``media_check``.
"""

import hashlib
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.media_library import storage


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Command(BaseCommand):
    help = "Copy all image files to a new folder and verify the copy."

    def add_arguments(self, parser):
        parser.add_argument("folder", help="A new folder outside the media folder.")

    def handle(self, *args, folder, **options):
        source, target = storage.root().resolve(), Path(folder).resolve()
        if target.exists():
            raise CommandError("This folder already exists. Choose a new one.")
        if target.is_relative_to(source):
            raise CommandError("Choose a folder outside the media folder.")
        files = sorted(p for p in source.rglob("*") if p.is_file()) if source.is_dir() else []
        (target / "media").mkdir(parents=True)
        lines = []
        for path in files:
            name = path.relative_to(source).as_posix()
            copy = target / "media" / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, copy)
            checksum = digest(path)
            if digest(copy) != checksum:
                raise CommandError(f"The copy of {name} is not identical. Try again.")
            lines.append(f"{checksum} *media/{name}\n")
        (target / "SHA256SUMS.txt").write_text("".join(lines), encoding="utf-8", newline="\n")
        self.stdout.write(self.style.SUCCESS(f"{len(files)} files copied and verified."))
