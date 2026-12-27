# Stage 4A-2 (approved 2026-12-21): one table for the six public forms.
#
# Forward:  check the two old tables are empty, then create enquiries_submission
#           with a UNIQUE index on form_token_hash (the database's guarantee of
#           one row per form token) and a check that it is 64 hex characters.
# Backward: refuse to drop enquiries_submission while it holds any row (so a
#           rollback can never delete submissions), then drop it.
#
# MySQL cannot roll back table changes, so this migration does one table change
# only; the old tables are removed separately in 0003.

from django.db import migrations, models


def refuse_if_old_tables_have_rows(apps, schema_editor):
    counts = {
        name: apps.get_model("enquiries", name).objects.count()
        for name in ("Enquiry", "ContactMessage")
    }
    if any(counts.values()):
        raise RuntimeError(
            "enquiries.0002 stopped before changing anything: the old tables hold "
            f"rows ({counts}). They must be reviewed and moved by a separately "
            "approved step first."
        )


def refuse_if_submissions_exist(apps, schema_editor):
    count = apps.get_model("enquiries", "Submission").objects.count()
    if count:
        raise RuntimeError(
            "Rollback of enquiries.0002 stopped: enquiries_submission holds "
            f"{count} row(s). Dropping it would delete them. Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0001_initial"),
    ]

    operations = [
        # Forward guard (its reverse does nothing).
        migrations.RunPython(refuse_if_old_tables_have_rows, migrations.RunPython.noop),
        migrations.CreateModel(
            name="Submission",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("reference", models.CharField(editable=False, max_length=16, unique=True)),
                (
                    "form",
                    models.CharField(
                        choices=[
                            ("contact", "General Contact"),
                            ("student_enquiry", "Student Enquiry"),
                            ("parent_enquiry", "Parent Enquiry"),
                            ("course_enquiry", "Course Enquiry"),
                            ("class_enquiry", "Class Enquiry"),
                            ("callback_request", "Callback Request"),
                        ],
                        max_length=24,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("new", "New"),
                            ("in_progress", "In progress"),
                            ("closed", "Closed"),
                        ],
                        default="new",
                        max_length=16,
                    ),
                ),
                ("name", models.CharField(max_length=100)),
                ("role", models.CharField(blank=True, max_length=24)),
                (
                    "mobile",
                    models.CharField(
                        blank=True, help_text="Normalised as +91XXXXXXXXXX.", max_length=16
                    ),
                ),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("student_name", models.CharField(blank=True, max_length=100)),
                (
                    "student_class",
                    models.PositiveSmallIntegerField(
                        blank=True,
                        choices=[
                            (6, "Class 6"),
                            (7, "Class 7"),
                            (8, "Class 8"),
                            (9, "Class 9"),
                            (10, "Class 10"),
                            (11, "Class 11"),
                            (12, "Class 12"),
                        ],
                        null=True,
                    ),
                ),
                (
                    "programme",
                    models.CharField(
                        blank=True,
                        help_text="Worked out by the server from the class.",
                        max_length=16,
                    ),
                ),
                ("board", models.CharField(blank=True, max_length=60)),
                ("subject", models.CharField(blank=True, max_length=60)),
                ("course", models.CharField(blank=True, max_length=60)),
                ("topic", models.CharField(blank=True, max_length=40)),
                ("preferred_time", models.CharField(blank=True, max_length=40)),
                ("message", models.TextField(blank=True)),
                ("choice_labels", models.JSONField(blank=True, default=dict)),
                ("guardian_confirmed", models.BooleanField(default=False)),
                ("form_version", models.CharField(blank=True, max_length=32)),
                ("privacy_acknowledged_at", models.DateTimeField()),
                ("privacy_notice_version", models.CharField(max_length=32)),
                (
                    "form_token_hash",
                    models.CharField(db_collation="ascii_bin", editable=False, max_length=64),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                "verbose_name": "submission",
                "verbose_name_plural": "submissions",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(
                        fields=["form", "status", "created_at"],
                        name="enquiries_sub_form_status_idx",
                    )
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("form_token_hash",), name="enquiries_submission_token_uniq"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("form_token_hash__regex", "^[0-9a-f]{64}$")),
                        name="enquiries_submission_token_hex64",
                    ),
                ],
            },
        ),
        # Rollback guard: runs FIRST when migrating backwards (operations are
        # reversed), before the table could be dropped.
        migrations.RunPython(migrations.RunPython.noop, refuse_if_submissions_exist),
    ]
