"""Copy the present header, footer and site-wide values. A TRIAL unless --apply is given.

    python manage.py import_site_areas                     # trial, reads only
    python manage.py import_site_areas --report file.md    # trial + report

The real copy additionally needs the fingerprint printed by the reviewed
trial, areas without content and the owner's approval.
"""

from __future__ import annotations

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.cms import importer, site_import


class Command(BaseCommand):
    help = "Check the present header and footer for the CMS (trial: nothing is written)."

    def add_arguments(self, parser):
        parser.add_argument("--report", help="Write the complete report to this file.")
        parser.add_argument("--data", default=str(site_import.DATA_FILE), help="Export file.")
        parser.add_argument(
            "--apply", action="store_true", help="REALLY copy. Needs --fingerprint."
        )
        parser.add_argument("--fingerprint", default="", help="Fingerprint of the reviewed trial.")

    def handle(self, *args, **options):
        if options["fingerprint"] and not options["apply"]:
            raise CommandError("--fingerprint is only used together with --apply.")
        if options["apply"] and not options["fingerprint"]:
            raise CommandError("--apply needs the --fingerprint of the reviewed trial.")
        try:
            data = site_import.load(Path(options["data"]))
            changed = site_import.changed_sources(data)
            if options["apply"]:
                if changed:
                    raise importer.ImportRefused(
                        "The website changed since the export. Export it again."
                    )
                areas = site_import.run_import(data, fingerprint=options["fingerprint"])
                self.stdout.write(
                    self.style.SUCCESS(f"Copied as unpublished drafts: {', '.join(areas)}.")
                )
            else:
                self._trial(data, changed, options["report"])
        except importer.ImportRefused as error:
            raise CommandError(str(error)) from None

    def _trial(self, data, changed, report_path):
        self.stdout.write("TRIAL: nothing will be written to the database.")
        trial = site_import.analyse(data)
        with importer.read_only():
            before = importer.table_counts()
            site_import.look(trial)
        with importer.read_only():
            after = importer.table_counts()
        for issue in trial.issues:
            self.stdout.write(self.style.WARNING(f"  - {issue}"))
        if trial.occupied:
            self.stdout.write(
                self.style.WARNING(f"Already holds content: {', '.join(trial.occupied)}")
            )
        if changed:
            self.stdout.write(
                self.style.WARNING(
                    f"{len(changed)} website file(s) changed since the export. "
                    "Run: node tools/content-export/site-areas.mjs"
                )
            )
        if report_path:
            text = site_import.render(trial, changed=changed, before=before, after=after)
            Path(report_path).write_text(text, encoding="utf-8", newline="\n")
            self.stdout.write(f"Report written to {report_path}")
        self.stdout.write(f"Areas: {', '.join(trial.areas)}. Contact details are not copied.")
        self.stdout.write(f"Problems: {len(trial.issues)}. Fingerprint: {trial.fingerprint}")
        self.stdout.write("TRIAL finished. Nothing was copied.")
