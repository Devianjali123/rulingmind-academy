# Stage 4B-4 (owner decisions P1-P10, 2026-12-22): privacy requests.
#
# 1. New, empty table enquiries_privacyrequest: one request to correct the
#    identity or contact details of one enquiry; requester relationship,
#    channel, reason, optional staff note, status (unverified, verified,
#    completed, declined), who recorded, verified, completed or declined it
#    and when, the verification method and the NAMES of corrected fields.
#    No old or new values, no requester contact details (P6, P10).
# 2. The history table (enquiries_enquiryevent) accepts three more kinds:
#    privacy_recorded, privacy_verified, privacy_declined.
#
# Backward: refuse while any privacy request or any history entry of the new
# kinds exists (a rollback must never delete them), then undo both steps.

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

NEW_KINDS = ["privacy_recorded", "privacy_verified", "privacy_declined"]


def refuse_if_privacy_records_exist(apps, schema_editor):
    requests = apps.get_model("enquiries", "PrivacyRequest").objects.count()
    events = apps.get_model("enquiries", "EnquiryEvent").objects.filter(kind__in=NEW_KINDS).count()
    if requests or events:
        raise RuntimeError(
            "Rollback of enquiries.0007 stopped: privacy requests or their history exist "
            f"({requests} request(s), {events} history entr(ies)). Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0006_role_permissions"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PrivacyRequest",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "requester",
                    models.CharField(
                        choices=[
                            ("self", "The person themselves"),
                            ("parent_guardian", "Parent or guardian"),
                            ("other", "Other"),
                        ],
                        max_length=24,
                    ),
                ),
                (
                    "channel",
                    models.CharField(
                        choices=[
                            ("general_contact", "A General Contact enquiry"),
                            ("other_channel", "Another channel"),
                        ],
                        max_length=24,
                    ),
                ),
                (
                    "reason",
                    models.CharField(
                        choices=[
                            ("incorrect_details", "Incorrect details"),
                            ("details_changed", "Details changed"),
                            ("entered_in_error", "Entered in error"),
                            ("other", "Other"),
                        ],
                        max_length=24,
                    ),
                ),
                ("note", models.CharField(blank=True, max_length=500)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("unverified", "Unverified"),
                            ("verified", "Verified"),
                            ("completed", "Completed"),
                            ("declined", "Declined"),
                        ],
                        default="unverified",
                        max_length=16,
                    ),
                ),
                ("recorded_by_email", models.CharField(blank=True, max_length=254)),
                (
                    "recorded_at",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                (
                    "verification_method",
                    models.CharField(
                        blank=True,
                        choices=[
                            (
                                "email_on_record",
                                "Reply received from the email address on the enquiry",
                            ),
                            (
                                "mobile_on_record",
                                "Confirmed through the mobile number on the enquiry",
                            ),
                        ],
                        max_length=24,
                    ),
                ),
                ("verified_by_email", models.CharField(blank=True, max_length=254)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("completed_by_email", models.CharField(blank=True, max_length=254)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("corrected_fields", models.JSONField(blank=True, default=list)),
                ("declined_by_email", models.CharField(blank=True, max_length=254)),
                ("declined_at", models.DateTimeField(blank=True, null=True)),
                (
                    "decline_reason",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("could_not_be_verified", "Could not be verified"),
                            ("withdrawn", "Request withdrawn by the person"),
                            ("no_change_needed", "No change needed (details already correct)"),
                            ("other", "Other"),
                        ],
                        max_length=24,
                    ),
                ),
                (
                    "submission",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="privacy_requests",
                        to="enquiries.submission",
                    ),
                ),
                (
                    "source",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="enquiries.submission",
                    ),
                ),
                (
                    "recorded_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "verified_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "completed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "declined_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "privacy request",
                "verbose_name_plural": "privacy requests",
                "ordering": ["recorded_at", "id"],
                "default_permissions": (),
                "indexes": [
                    models.Index(fields=["submission", "status"], name="enquiries_privacy_sub_idx")
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("requester__in", ["self", "parent_guardian", "other"])),
                        name="enquiries_privacy_requester_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("channel__in", ["general_contact", "other_channel"])),
                        name="enquiries_privacy_channel_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "reason__in",
                                [
                                    "incorrect_details",
                                    "details_changed",
                                    "entered_in_error",
                                    "other",
                                ],
                            )
                        ),
                        name="enquiries_privacy_reason_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("status__in", ["unverified", "verified", "completed", "declined"])
                        ),
                        name="enquiries_privacy_status_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("verification_method__in", ["email_on_record", "mobile_on_record", ""])
                        ),
                        name="enquiries_privacy_method_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "decline_reason__in",
                                [
                                    "could_not_be_verified",
                                    "withdrawn",
                                    "no_change_needed",
                                    "other",
                                    "",
                                ],
                            )
                        ),
                        name="enquiries_privacy_decline_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("status__in", ["verified", "completed"]), _negated=True),
                            models.Q(("verification_method", ""), _negated=True),
                            _connector="OR",
                        ),
                        name="enquiries_privacy_verified_has_method",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("status", "declined"), _negated=True),
                            models.Q(("decline_reason", ""), _negated=True),
                            _connector="OR",
                        ),
                        name="enquiries_privacy_declined_has_reason",
                    ),
                ],
            },
        ),
        migrations.RemoveConstraint(
            model_name="enquiryevent",
            name="enquiries_event_kind_valid",
        ),
        migrations.AlterField(
            model_name="enquiryevent",
            name="kind",
            field=models.CharField(
                choices=[
                    ("status_changed", "Status changed"),
                    ("assigned", "Assigned"),
                    ("unassigned", "Unassigned"),
                    ("note_added", "Note added"),
                    ("marked_duplicate", "Marked as a duplicate"),
                    ("duplicate_cleared", "Duplicate mark removed"),
                    ("corrected", "Details corrected"),
                    ("privacy_recorded", "Privacy request recorded"),
                    ("privacy_verified", "Privacy request verified"),
                    ("privacy_declined", "Privacy request declined"),
                ],
                max_length=24,
            ),
        ),
        migrations.AddConstraint(
            model_name="enquiryevent",
            constraint=models.CheckConstraint(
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
                            "privacy_recorded",
                            "privacy_verified",
                            "privacy_declined",
                        ],
                    )
                ),
                name="enquiries_event_kind_valid",
            ),
        ),
        # Rollback guard: runs FIRST when migrating backwards.
        migrations.RunPython(migrations.RunPython.noop, refuse_if_privacy_records_exist),
    ]
