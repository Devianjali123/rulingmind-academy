# Stage 4B-1 (approved 2026-12-22): fields for handling enquiries in the
# Admin Console. One table change only (enquiries_submission), like 0002.
#
# Adds: assigned_to (nullable link to a staff account), duplicate_of
# (nullable link to another enquiry, set by staff by hand), lock_version
# (database default 1, so rows inserted without it stay valid) and two
# indexes for exact mobile/email matching of possible duplicates.
#
# Forward:  refuse to run while enquiries_submission holds any row; on
#           2026-12-22 it held none and the public forms are switched off.
# Backward: refuse while any enquiry is assigned, marked as a duplicate or
#           changed by staff (that work would be lost), then remove the
#           columns and indexes. Enquiries themselves are never deleted.

from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def refuse_if_submissions_exist(apps, schema_editor):
    count = apps.get_model("enquiries", "Submission").objects.count()
    if count:
        raise RuntimeError(
            "enquiries.0004 stopped before changing anything: enquiries_submission "
            f"holds {count} row(s). Adding the staff-handling fields to a table "
            "with enquiries needs a separately approved step."
        )


def refuse_if_staff_work_exists(apps, schema_editor):
    handled = (
        apps.get_model("enquiries", "Submission")
        .objects.filter(
            Q(assigned_to__isnull=False) | Q(duplicate_of__isnull=False) | ~Q(lock_version=1)
        )
        .count()
    )
    if handled:
        raise RuntimeError(
            f"Rollback of enquiries.0004 stopped: {handled} enquiry(ies) have been "
            "assigned, marked as duplicates or changed by staff. Removing the fields "
            "would lose that work. Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("enquiries", "0003_remove_old_tables"),
    ]

    operations = [
        # Forward guard (its reverse does nothing).
        migrations.RunPython(refuse_if_submissions_exist, migrations.RunPython.noop),
        migrations.AddField(
            model_name="submission",
            name="assigned_to",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=models.deletion.SET_NULL,
                related_name="assigned_enquiries",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="submission",
            name="duplicate_of",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=models.deletion.SET_NULL,
                related_name="marked_duplicates",
                to="enquiries.submission",
            ),
        ),
        migrations.AddField(
            model_name="submission",
            name="lock_version",
            field=models.PositiveIntegerField(db_default=1, default=1, editable=False),
        ),
        migrations.AddIndex(
            model_name="submission",
            index=models.Index(fields=["mobile"], name="enquiries_sub_mobile_idx"),
        ),
        migrations.AddIndex(
            model_name="submission",
            index=models.Index(fields=["email"], name="enquiries_sub_email_idx"),
        ),
        # Rollback guard: runs FIRST when migrating backwards.
        migrations.RunPython(migrations.RunPython.noop, refuse_if_staff_work_exists),
    ]
