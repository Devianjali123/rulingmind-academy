# Stage 4A-2 (approved 2026-12-21): remove the two tables that
# enquiries_submission replaces (enquiries_enquiry, enquiries_contactmessage).
#
# Forward:  refuse to remove them if either holds any row (nothing is changed),
#           then remove them. On 2026-12-21 both held 0 rows.
# Backward: recreate both tables, empty (nothing is lost: they were empty).
#
# Kept separate from 0002 because MySQL cannot roll back table changes: if
# this step stopped, 0002 would still be complete and correct.

from django.db import migrations


def refuse_if_old_tables_have_rows(apps, schema_editor):
    counts = {
        name: apps.get_model("enquiries", name).objects.count()
        for name in ("Enquiry", "ContactMessage")
    }
    if any(counts.values()):
        raise RuntimeError(
            "enquiries.0003 stopped before removing anything: the old tables hold "
            f"rows ({counts}). Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0002_submission"),
    ]

    operations = [
        migrations.RunPython(refuse_if_old_tables_have_rows, migrations.RunPython.noop),
        migrations.DeleteModel(name="ContactMessage"),
        migrations.DeleteModel(name="Enquiry"),
    ]
