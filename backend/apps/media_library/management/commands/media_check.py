"""python manage.py media_check

Compares the Media Library with the files on disk. Reads only: nothing is
changed, deleted or repaired. Use it after copying or restoring a backup.
"""

import hashlib

from django.core.management.base import BaseCommand, CommandError

from apps.media_library import storage
from apps.media_library.models import MediaVersion


class Command(BaseCommand):
    help = "Check that every image file exists and is undamaged (changes nothing)."

    def handle(self, *args, **options):
        missing, damaged, known, files = [], [], set(), 0
        for version in MediaVersion.objects.select_related("asset"):
            known.add(version.folder_path)
            for size, expected in version.files.items():
                files += 1
                label = f"{version.asset.name} (version {version.number}, {size})"
                path = storage.path_of(version.folder_path, size)
                if not path.is_file():
                    missing.append(label)
                elif hashlib.sha256(path.read_bytes()).hexdigest() != expected["sha256"]:
                    damaged.append(label)
        extra = [
            folder
            for folder in storage.root().glob("??/*")
            if folder.is_dir() and f"{folder.parent.name}/{folder.name}" not in known
        ]
        self.stdout.write(f"{len(known)} image versions, {files} files checked.")
        for title, names in (("Missing", missing), ("Damaged", damaged)):
            for name in names:
                self.stdout.write(f"{title}: {name}")
        if extra:
            self.stdout.write(f"{len(extra)} folder(s) on disk do not belong to any image.")
        if missing or damaged:
            raise CommandError(f"{len(missing)} missing and {len(damaged)} damaged files.")
        self.stdout.write(self.style.SUCCESS("All image files are complete."))
