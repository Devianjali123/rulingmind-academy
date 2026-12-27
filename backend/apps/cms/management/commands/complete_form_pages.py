"""Add the banner, side panel and closing band to the four newer form-page drafts.
A DRY RUN unless --apply is given (Phase 2D, correction C1).

    python manage.py complete_form_pages                       # dry run: reads only
    python manage.py complete_form_pages --apply --fingerprint <value from the dry run>

What changes is described in apps/cms/form_page_sections.py. A real run needs
the fingerprint of the reviewed dry run, a fresh verified backup and the
owner's approval. Nothing is ever published and no form is switched on.
"""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.cms import form_page_sections as fps
from apps.cms import importer


def _text(value) -> str:
    return json.dumps(value, ensure_ascii=False)


class Command(BaseCommand):
    help = "Complete the four newer form-page drafts (dry run: nothing is written)."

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
                pages = fps.apply(options["fingerprint"])
                for page in pages:
                    self.stdout.write(f"  {page.path}: completed draft saved (not published)")
                self.stdout.write(
                    self.style.SUCCESS(f"Done: {len(pages)} page(s). Nothing published.")
                )
            else:
                self._dry_run()
        except (fps.CompletionRefused, importer.ImportRefused) as error:
            raise CommandError(str(error)) from None

    def _show(self, change: fps.Change):
        w = self.stdout.write
        page, before, after = change.page, change.before, change.document
        published = "none (unpublished)" if page.published_revision_id is None else "unchanged"
        w("")
        w(f"PAGE {page.path}  (version {page.lock_version}, published version: {published})")
        w("  Section order now:   " + ", ".join(s["type"] for s in before["sections"]))
        w("  Section order after: " + ", ".join(s["type"] for s in after["sections"]))
        hero, form, cta = after["sections"]
        h = hero["content"]
        w("  1. NEW banner (hero), wording: draft")
        w(f"       eyebrow:      {h['eyebrow']}")
        w(f"       MAIN HEADING: {h['title']}")
        w(f"       introduction: {h['intro']}")
        w("       highlights:   " + "; ".join(x["text"] for x in h["highlights"]))
        w("       buttons:      " + "; ".join(f"{x['label']} -> {x['href']}" for x in h["links"]))
        w(f"       illustration: {h['image']['illustration']} (decorative), pattern {h['pattern']}")
        old = next(s for s in before["sections"] if s["type"] == "form_section")["content"]
        new = form["content"]
        w(f"  2. EXISTING form section '{new['heading']}': four fields filled")
        for key in fps.FILLED:
            w(f"       {key}")
            w(f"         now:   {_text(old.get(key))}")
            if key == "points":
                for point in new[key]:
                    w(f"         after: [{point['icon']}] {point['title']}: {point['text']}")
            else:
                w(f"         after: {_text(new.get(key))}")
        same = {k: v for k, v in new.items() if k not in fps.FILLED} == {
            k: v for k, v in old.items() if k not in fps.FILLED
        }
        w(f"       every other field of the form section unchanged: {'yes' if same else 'NO'}")
        c = cta["content"]
        w("  3. NEW closing band (cta_band), wording: draft")
        w(f"       eyebrow: {c['eyebrow']}")
        w(f"       heading: {c['heading']}")
        w(f"       text:    {c['text']}")
        w("       buttons: " + "; ".join(f"{x['label']} -> {x['href']}" for x in c["links"]))
        w(f"       learning portal line: {c['portalText'] if c.get('showPortal') else '(none)'}")
        rest = {k: v for k, v in after.items() if k != "sections"} == {
            k: v for k, v in before.items() if k != "sections"
        }
        w(f"  SEO title and description, breadcrumb: unchanged: {'yes' if rest else 'NO'}")

    def _dry_run(self):
        self.stdout.write("DRY RUN: nothing will be written to the database.")
        with importer.read_only():
            before = importer.table_counts()
            plan = fps.plan()
        with importer.read_only():
            after = importer.table_counts()
        for change in plan.changes:
            self._show(change)
        self.stdout.write("")
        self.stdout.write(
            f"A real run would save a new draft version of {len(plan.changes)} page(s), "
            "with an audit entry each. Nothing would be published; no form is switched on."
        )
        if before != after:
            raise CommandError("The database changed during the dry run. Stop and investigate.")
        self.stdout.write(f"Database unchanged by this dry run ({len(before)} tables checked).")
        self.stdout.write(f"Fingerprint: {plan.fingerprint}")
