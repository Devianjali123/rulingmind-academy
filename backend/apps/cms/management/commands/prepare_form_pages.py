"""Prepare the CMS pages of the six forms. A DRY RUN unless --apply is given.

    python manage.py prepare_form_pages                       # dry run: reads only
    python manage.py prepare_form_pages --apply --fingerprint <value from the dry run>

The dry run shows every page it would create or correct and checks that the
database was not changed. A real run needs the fingerprint of the reviewed
dry run and the owner's approval. Nothing is ever published.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.cms import form_pages, importer


class Command(BaseCommand):
    help = "Prepare the six form pages (dry run: nothing is written)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true", help="REALLY write. Needs --fingerprint."
        )
        parser.add_argument(
            "--fingerprint", default="", help="Fingerprint of the reviewed dry run."
        )

    def handle(self, *args, **options):
        if options["fingerprint"] and not options["apply"]:
            raise CommandError("--fingerprint is only used together with --apply.")
        if options["apply"] and not options["fingerprint"]:
            raise CommandError("--apply needs the --fingerprint of the reviewed dry run.")
        try:
            if options["apply"]:
                pages = form_pages.apply(options["fingerprint"])
                for page in pages:
                    self.stdout.write(f"  {page.path}: draft saved (not published)")
                self.stdout.write(
                    self.style.SUCCESS(f"Done: {len(pages)} page(s). Nothing published.")
                )
            else:
                self._dry_run()
        except (form_pages.PreparationRefused, importer.ImportRefused) as error:
            raise CommandError(str(error)) from None

    def _dry_run(self):
        self.stdout.write("DRY RUN: nothing will be written to the database.")
        with importer.read_only():
            before = importer.table_counts()
            plan = form_pages.plan()
        with importer.read_only():
            after = importer.table_counts()
        for change in plan.changes:
            verb = "CREATE " if change.action == "create" else "CORRECT"
            self.stdout.write(f"  {verb} {change.path:<20} {change.title}")
            for line in change.summary:
                self.stdout.write(f"          {line}")
        created = sum(c.action == "create" for c in plan.changes)
        corrected = len(plan.changes) - created
        self.stdout.write(
            f"A real run would create {created} unpublished page(s) and save a new draft "
            f"version of {corrected} existing page(s). Nothing would be published."
        )
        if before != after:
            raise CommandError("The database changed during the dry run. Stop and investigate.")
        self.stdout.write(f"Database unchanged by this dry run ({len(before)} tables checked).")
        self.stdout.write(f"Fingerprint: {plan.fingerprint}")
