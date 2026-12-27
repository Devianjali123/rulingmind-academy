"""Correct the length message of the six form-page drafts. A DRY RUN unless
--apply is given (Phase 2D, correction C2).

    python manage.py correct_form_messages                       # dry run: reads only
    python manage.py correct_form_messages --apply --fingerprint <value from the dry run>

What changes is described in apps/cms/form_message_corrections.py. A real run
needs the fingerprint of the reviewed dry run, a fresh verified backup and the
owner's approval. Nothing is ever published and no form is switched on.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.cms import form_message_corrections as fmc
from apps.cms import importer


class Command(BaseCommand):
    help = "Correct the length message of the six form drafts (dry run: nothing is written)."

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
                pages = fmc.apply(options["fingerprint"])
                for page in pages:
                    self.stdout.write(f"  {page.path}: corrected draft saved (not published)")
                self.stdout.write(
                    self.style.SUCCESS(f"Done: {len(pages)} page(s). Nothing published.")
                )
            else:
                self._dry_run()
        except (fmc.CorrectionRefused, importer.ImportRefused) as error:
            raise CommandError(str(error)) from None

    def _dry_run(self):
        w = self.stdout.write
        w("DRY RUN: nothing will be written to the database.")
        with importer.read_only():
            before = importer.table_counts()
            plan = fmc.plan()
        with importer.read_only():
            after = importer.table_counts()
        for change in plan.changes:
            page = change.page
            old = page.draft_content
            others_same = _without_key(old) == _without_key(change.document)
            w("")
            w(f"PAGE {page.path}  form {change.form}  (version {page.lock_version}, unpublished)")
            w(f"  messages.{fmc.KEY}")
            w(f"    now:   {change.old}")
            w(f"    after: {fmc.NEW}")
            w(f"  every other field of the page unchanged: {'yes' if others_same else 'NO'}")
        w("")
        w(
            f"A real run would save a new draft version of {len(plan.changes)} page(s), "
            "with an audit entry each. Nothing would be published; no form is switched on."
        )
        if before != after:
            raise CommandError("The database changed during the dry run. Stop and investigate.")
        w(f"Database unchanged by this dry run ({len(before)} tables checked).")
        w(f"Fingerprint: {plan.fingerprint}")


def _without_key(document: dict) -> dict:
    """The page with the corrected text taken out, to compare everything else."""
    import copy

    result = copy.deepcopy(document)
    for section in result.get("sections", []):
        messages = section.get("content", {}).get("messages")
        if isinstance(messages, dict):
            messages.pop(fmc.KEY, None)
    return result
