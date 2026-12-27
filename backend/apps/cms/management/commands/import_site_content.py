"""Import the current website into the CMS. A DRY RUN unless --apply is given.

    python manage.py import_site_content                     # dry run
    python manage.py import_site_content --report file.md    # dry run + report

The dry run only reads. A real import additionally needs the fingerprint
printed by the reviewed dry run, empty CMS tables and the owner's approval.
"""

from __future__ import annotations

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.cms import importer
from apps.cms.import_report import render


class Command(BaseCommand):
    help = "Check the current website content for import (dry run: nothing is written)."

    def add_arguments(self, parser):
        parser.add_argument("--report", help="Write the detailed report to this file.")
        parser.add_argument("--data", default=str(importer.DATA_FILE), help="Export file to read.")
        parser.add_argument(
            "--apply", action="store_true", help="REALLY import. Needs --fingerprint."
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
            data = importer.load_export(Path(options["data"]))
            changed = importer.changed_sources(data)
            if options["apply"]:
                self._apply(data, changed, options["fingerprint"])
            else:
                self._dry_run(data, changed, options["report"])
        except importer.ImportRefused as error:
            raise CommandError(str(error)) from None

    def _dry_run(self, data, changed, report_path):
        self.stdout.write("DRY RUN: nothing will be written to the database.")
        analysis = importer.analyse(data)
        with importer.read_only():
            before = importer.table_counts()
            busy = importer.occupied()
        with importer.read_only():
            after = importer.table_counts()
        for page in analysis.pages:
            state = f"{len(page.issues)} problem(s)" if page.issues else "accurate"
            self.stdout.write(f"  {page.path:<26}{page.kind:<10}{len(page.sections):>3}  {state}")
        records = data["records"]
        self.stdout.write(
            f"Pages: {len(analysis.pages)}. "
            + ", ".join(f"{name}: {len(rows)}" for name, rows in records.items())
            + "."
        )
        issues = analysis.all_issues
        for issue in issues:
            self.stdout.write(self.style.WARNING(f"  - {issue}"))
        if changed:
            self.stdout.write(
                self.style.WARNING(
                    f"{len(changed)} website file(s) changed since the export. "
                    "Run: node tools/content-export/export.mjs"
                )
            )
        if busy:
            self.stdout.write(self.style.WARNING(f"Already holds rows: {', '.join(busy)}"))
        if report_path:
            text = render(analysis, changed=changed, before=before, after=after, busy=busy)
            Path(report_path).write_text(text, encoding="utf-8", newline="\n")
            self.stdout.write(f"Report written to {report_path}")
        self.stdout.write(f"Problems: {len(issues)}. Fingerprint: {analysis.fingerprint}")
        self.stdout.write("DRY RUN finished. Nothing was imported.")

    def _apply(self, data, changed, fingerprint):
        if changed:
            raise importer.ImportRefused("The website changed since the export. Export it again.")
        counts = importer.run_import(data, fingerprint=fingerprint)
        self.stdout.write(self.style.SUCCESS("Imported as unpublished drafts."))
        for name, count in counts.items():
            self.stdout.write(f"  {name}: {count}")
