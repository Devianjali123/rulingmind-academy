# Form Field Manager FM-2 (owner decisions 2026-12-27): additive only.
#
# Two new columns on enquiries_submission:
# * extra_answers: answers to the published additional fields, each with the
#   label, type and required flag shown when it was sent ({} for every
#   existing row);
# * field_set: which published page version the form used ("" for existing rows).
# Both have database defaults ({} and ""), as lock_version has, so rows inserted
# without them stay valid. No other table or column changes; existing values are untouched.
#
# Backward: refuse while any submission holds additional answers (a rollback
# must never delete them), then remove both columns.

from django.db import migrations, models


def refuse_if_answers_exist(apps, schema_editor):
    submissions = apps.get_model("enquiries", "Submission").objects
    holding = submissions.exclude(extra_answers={}).count()
    if holding:
        raise RuntimeError(
            "Rollback of enquiries.0008 stopped: "
            f"{holding} submission(s) hold additional answers. Nothing was changed."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0007_privacy_requests"),
    ]

    operations = [
        migrations.AddField(
            model_name="submission",
            name="extra_answers",
            field=models.JSONField(
                blank=True, db_default=models.Value({}, models.JSONField()), default=dict
            ),
        ),
        migrations.AddField(
            model_name="submission",
            name="field_set",
            field=models.CharField(blank=True, db_default="", max_length=80),
        ),
        # Last, so that going backward it runs first, before any column is removed.
        migrations.RunPython(migrations.RunPython.noop, refuse_if_answers_exist),
    ]
