# Stage 4B-1 (approved 2026-12-22): two new, empty tables.
#
#   enquiries_enquirynote   internal staff notes, add-only (owner decision E5)
#   enquiries_enquiryevent  the handling history of each enquiry
#
# Both are deleted with their enquiry (cascade); the application never changes
# or deletes a row. No default Django permissions are created for them:
# access follows the enquiry permissions (granted in 0006).
#
# Backward: refuse while either table holds any row (a rollback must never
# delete notes or history), then drop both tables.

from django.conf import settings
from django.db import migrations, models
from django.utils import timezone


def refuse_if_notes_or_history_exist(apps, schema_editor):
    counts = {
        name: apps.get_model("enquiries", name).objects.count()
        for name in ("EnquiryNote", "EnquiryEvent")
    }
    if any(counts.values()):
        raise RuntimeError(
            "Rollback of enquiries.0005 stopped: the notes or history tables hold "
            f"rows ({counts}). Dropping them would delete staff work. Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("enquiries", "0004_staff_handling"),
    ]

    operations = [
        migrations.CreateModel(
            name="EnquiryNote",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("author_email", models.CharField(blank=True, max_length=254)),
                ("body", models.TextField()),
                ("created_at", models.DateTimeField(default=timezone.now, editable=False)),
                (
                    "author",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "submission",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="notes",
                        to="enquiries.submission",
                    ),
                ),
            ],
            options={
                "verbose_name": "enquiry note",
                "verbose_name_plural": "enquiry notes",
                "ordering": ["created_at", "id"],
                "default_permissions": (),
                "indexes": [
                    models.Index(
                        fields=["submission", "created_at"], name="enquiries_note_sub_idx"
                    )
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("body", ""), _negated=True),
                        name="enquiries_note_body_not_blank",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="EnquiryEvent",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("actor_email", models.CharField(blank=True, max_length=254)),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("status_changed", "Status changed"),
                            ("assigned", "Assigned"),
                            ("unassigned", "Unassigned"),
                            ("note_added", "Note added"),
                            ("marked_duplicate", "Marked as a duplicate"),
                            ("duplicate_cleared", "Duplicate mark removed"),
                            ("corrected", "Details corrected"),
                        ],
                        max_length=24,
                    ),
                ),
                ("from_value", models.CharField(blank=True, max_length=64)),
                ("to_value", models.CharField(blank=True, max_length=64)),
                ("fields", models.JSONField(blank=True, default=list)),
                ("occurred_at", models.DateTimeField(default=timezone.now, editable=False)),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "submission",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="events",
                        to="enquiries.submission",
                    ),
                ),
            ],
            options={
                "verbose_name": "enquiry event",
                "verbose_name_plural": "enquiry events",
                "ordering": ["occurred_at", "id"],
                "default_permissions": (),
                "indexes": [
                    models.Index(
                        fields=["submission", "occurred_at"], name="enquiries_event_sub_idx"
                    )
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "kind__in",
                                [
                                    "status_changed",
                                    "assigned",
                                    "unassigned",
                                    "note_added",
                                    "marked_duplicate",
                                    "duplicate_cleared",
                                    "corrected",
                                ],
                            )
                        ),
                        name="enquiries_event_kind_valid",
                    )
                ],
            },
        ),
        # Rollback guard: runs FIRST when migrating backwards.
        migrations.RunPython(migrations.RunPython.noop, refuse_if_notes_or_history_exist),
    ]
