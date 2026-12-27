"""Correct exact wording in form-page drafts. A DRY RUN unless --apply is given.

    python manage.py correct_form_wording                       # dry run: reads only
    python manage.py correct_form_wording --apply --fingerprint <value from the dry run>

The corrections are listed in apps/cms/form_corrections.py. A real run needs
the fingerprint of the reviewed dry run and the owner's approval. Nothing is
ever published.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.cms import form_corrections, importer


class Command(BaseCommand):
    help = "Correct wording in form-page drafts (dry run: nothing is written)."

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
                pages = form_corrections.apply(options["fingerprint"])
                for page in pages:
                    self.stdout.write(f"  {page.path}: corrected draft saved (not published)")
                self.stdout.write(
                    self.style.SUCCESS(f"Done: {len(pages)} page(s). Nothing published.")
                )
            else:
                self._dry_run()
        except (form_corrections.CorrectionRefused, importer.ImportRefused) as error:
            raise CommandError(str(error)) from None

    def _dry_run(self):
        self.stdout.write("DRY RUN: nothing will be written to the database.")
        with importer.read_only():
            before = importer.table_counts()
            plan = form_corrections.plan()
        with importer.read_only():
            after = importer.table_counts()
        for change in plan.changes:
            c = change.correction
            self.stdout.write(f"  CORRECT {c.path}  {c.form} form, field {c.field}, {c.key}:")
            self.stdout.write(f"          now:   {c.old}")
            self.stdout.write(f"          after: {c.new}")
            self.stdout.write(f"          why:   {c.why}")
        self.stdout.write(
            f"A real run would save a new draft version of {len(plan.changes)} page(s), "
            "with an audit entry each. Nothing would be published."
        )
        if before != after:
            raise CommandError("The database changed during the dry run. Stop and investigate.")
        self.stdout.write(f"Database unchanged by this dry run ({len(before)} tables checked).")
        self.stdout.write(f"Fingerprint: {plan.fingerprint}")
