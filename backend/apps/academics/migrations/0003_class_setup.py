"""Boards and subjects of each class, several subjects in one course, and days
and times of a batch.

Adds three empty tables and one column. A course that already names its one
subject keeps it: the link moves to the new table. Nothing else is changed."""

import django.db.models.deletion
from django.db import migrations, models

STATUS = [
    ("available", "Available"),
    ("planned", "Planned"),
    ("paused", "Paused"),
    ("not_offered", "Not offered"),
]


def move_links(apps, schema_editor):
    Course = apps.get_model("academics", "Course")
    Link = apps.get_model("academics", "CourseOffering")
    for course in Course.objects.exclude(offering=None):
        Link.objects.create(course=course, offering_id=course.offering_id)
    Course.objects.exclude(offering=None).update(offering=None)


def move_back(apps, schema_editor):
    """The old column holds one subject only: the first one is kept."""
    Course = apps.get_model("academics", "Course")
    Link = apps.get_model("academics", "CourseOffering")
    for link in Link.objects.order_by("-pk"):
        Course.objects.filter(pk=link.course_id).update(offering_id=link.offering_id)


def class_list(name, target):
    return migrations.CreateModel(
        name=f"Class{name}",
        fields=[
            (
                "id",
                models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                ),
            ),
            ("sort_order", models.PositiveSmallIntegerField(default=0)),
            ("is_active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("status", models.CharField(choices=STATUS, max_length=16)),
            (
                "class_level",
                models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name=f"{target}s",
                    to="academics.classlevel",
                ),
            ),
            (
                target,
                models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="classes",
                    to=f"academics.{target}",
                ),
            ),
        ],
        options={
            "ordering": ["sort_order", "id"],
            "abstract": False,
            "constraints": [
                models.UniqueConstraint(
                    fields=("class_level", target), name=f"academics_class{target}_unique"
                )
            ],
        },
    )


class Migration(migrations.Migration):
    dependencies = [("academics", "0002_history")]

    operations = [
        class_list("Board", "board"),
        class_list("Subject", "subject"),
        migrations.AlterField(
            model_name="offering",
            name="status",
            field=models.CharField(choices=STATUS, default="planned", max_length=16),
        ),
        migrations.CreateModel(
            name="CourseOffering",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "course",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="academics.course",
                    ),
                ),
                (
                    "offering",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="academics.offering",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("course", "offering"), name="academics_courseoffering_unique"
                    )
                ],
            },
        ),
        migrations.AlterField(
            model_name="course",
            name="offering",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="academics.offering",
            ),
        ),
        migrations.AddField(
            model_name="course",
            name="offerings",
            field=models.ManyToManyField(
                blank=True,
                related_name="courses",
                through="academics.CourseOffering",
                to="academics.offering",
            ),
        ),
        migrations.AddField(
            model_name="batch",
            name="timetable",
            field=models.JSONField(
                blank=True, default=list, help_text="Days and times: see resources.timetable()."
            ),
        ),
        migrations.RunPython(move_links, move_back),
    ]
