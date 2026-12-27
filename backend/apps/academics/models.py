"""Shared academic structure for the website CMS (Phase 2A).

These tables hold facts that several pages share (programmes, classes, boards,
subjects and what is offered), plus the structures for academic years,
delivery modes, courses, batches and fees.

Phase 2A creates the tables only. They stay EMPTY until the owner approves
the data: no programme, class, board, subject, year, batch, course or fee is
created by a migration, and nothing here is shown on the public website yet.

Safety rules carried by the models:
* a fee is never public unless it is marked approved (``FeeItem.is_approved``);
* a batch is never public unless it is published (``Batch.is_published``);
* rows used elsewhere are protected from deletion (``on_delete=PROTECT``).
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

KEY_VALIDATOR = RegexValidator(
    r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    "Use lowercase letters, numbers and single hyphens only.",
)
FIRST_CLASS, LAST_CLASS = 6, 12


class Tracked(models.Model):
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["sort_order", "id"]


class Programme(Tracked):
    key = models.CharField(max_length=40, unique=True, validators=[KEY_VALIDATOR])
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)

    class Meta(Tracked.Meta):
        permissions = [
            ("view_academics", "Can view academic structure"),
            ("manage_academics", "Can manage academic structure"),
        ]

    def __str__(self) -> str:
        return self.name


class ClassLevel(Tracked):
    number = models.PositiveSmallIntegerField(
        unique=True,
        validators=[MinValueValidator(FIRST_CLASS), MaxValueValidator(LAST_CLASS)],
    )
    name = models.CharField(max_length=40)
    programme = models.ForeignKey(
        Programme, on_delete=models.PROTECT, related_name="class_levels", null=True, blank=True
    )

    class Meta(Tracked.Meta):
        ordering = ["number"]

    def __str__(self) -> str:
        return self.name


class Board(Tracked):
    key = models.CharField(max_length=40, unique=True, validators=[KEY_VALIDATOR])
    name = models.CharField(max_length=120)
    short_name = models.CharField(max_length=40, blank=True)
    description = models.CharField(max_length=500, blank=True)

    def __str__(self) -> str:
        return self.name


class Subject(Tracked):
    key = models.CharField(max_length=40, unique=True, validators=[KEY_VALIDATOR])
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)

    def __str__(self) -> str:
        return self.name


class Availability(models.TextChoices):
    """Always a decision. "Not entered yet" is the absence of a record."""

    AVAILABLE = "available", "Available"
    PLANNED = "planned", "Planned"
    PAUSED = "paused", "Paused"
    NOT_OFFERED = "not_offered", "Not offered"


class ClassBoard(Tracked):
    """A board of ONE class: whether it is available there, and its place."""

    class_level = models.ForeignKey(ClassLevel, on_delete=models.PROTECT, related_name="boards")
    board = models.ForeignKey(Board, on_delete=models.PROTECT, related_name="classes")
    status = models.CharField(max_length=16, choices=Availability.choices)

    class Meta(Tracked.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["class_level", "board"], name="academics_classboard_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.class_level} · {self.board}"


class ClassSubject(Tracked):
    """A subject of ONE class: whether it is available there, and its place."""

    class_level = models.ForeignKey(ClassLevel, on_delete=models.PROTECT, related_name="subjects")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="classes")
    status = models.CharField(max_length=16, choices=Availability.choices)

    class Meta(Tracked.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["class_level", "subject"], name="academics_classsubject_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.class_level} · {self.subject}"


class Offering(Tracked):
    """One class + board + subject combination and whether it is offered."""

    Status = Availability

    class_level = models.ForeignKey(ClassLevel, on_delete=models.PROTECT, related_name="offerings")
    board = models.ForeignKey(Board, on_delete=models.PROTECT, related_name="offerings")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="offerings")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)

    class Meta(Tracked.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["class_level", "board", "subject"], name="academics_offering_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.class_level} · {self.board} · {self.subject}"


class AcademicYear(Tracked):
    name = models.CharField(max_length=20, unique=True, help_text="For example 2027–28.")
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta(Tracked.Meta):
        ordering = ["-starts_on"]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        if self.starts_on and self.ends_on and self.ends_on <= self.starts_on:
            raise ValidationError({"ends_on": "The end date must be after the start date."})
        # MySQL has no partial unique indexes, so "one current year" is checked here.
        if self.is_current:
            others = AcademicYear.objects.filter(is_current=True).exclude(pk=self.pk)
            if others.exists():
                raise ValidationError({"is_current": "Another academic year is already current."})


class DeliveryMode(Tracked):
    key = models.CharField(max_length=40, unique=True, validators=[KEY_VALIDATOR])
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)

    def __str__(self) -> str:
        return self.name


class Course(Tracked):
    key = models.CharField(max_length=60, unique=True, validators=[KEY_VALIDATOR])
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=1000, blank=True)
    # Replaced by ``offerings``. Migration 0003 moved its value there; always empty.
    offering = models.ForeignKey(
        Offering,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        editable=False,
    )
    offerings = models.ManyToManyField(
        Offering, through="CourseOffering", related_name="courses", blank=True
    )

    def __str__(self) -> str:
        return self.name


class CourseOffering(models.Model):
    """One subject (of one class and board) that a course covers."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="+")
    offering = models.ForeignKey(Offering, on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["course", "offering"], name="academics_courseoffering_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.course} · {self.offering}"


class Batch(Tracked):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        OPEN = "open", "Open for enquiries"
        FULL = "full", "Full"
        CLOSED = "closed", "Closed"

    name = models.CharField(max_length=120)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="batches")
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="batches"
    )
    delivery_mode = models.ForeignKey(
        DeliveryMode, on_delete=models.PROTECT, related_name="batches", null=True, blank=True
    )
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    timetable = models.JSONField(
        default=list, blank=True, help_text="Days and times: see resources.timetable()."
    )
    is_published = models.BooleanField(
        default=False, help_text="Only published batches may ever appear on the website."
    )

    class Meta(Tracked.Meta):
        verbose_name_plural = "batches"

    def __str__(self) -> str:
        return self.name

    def clean(self):
        if self.starts_on and self.ends_on and self.ends_on <= self.starts_on:
            raise ValidationError({"ends_on": "The end date must be after the start date."})


class FeeItem(Tracked):
    class Period(models.TextChoices):
        ONE_TIME = "one_time", "One time"
        MONTHLY = "monthly", "Per month"
        QUARTERLY = "quarterly", "Per quarter"
        TERM = "term", "Per term"
        ANNUAL = "annual", "Per year"

    label = models.CharField(max_length=120)
    course = models.ForeignKey(
        Course, on_delete=models.PROTECT, related_name="fees", null=True, blank=True
    )
    batch = models.ForeignKey(
        Batch, on_delete=models.PROTECT, related_name="fees", null=True, blank=True
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    currency = models.CharField(max_length=3, default="INR", editable=False)
    period = models.CharField(max_length=16, choices=Period.choices, default=Period.ONE_TIME)
    notes = models.CharField(max_length=500, blank=True)
    is_approved = models.BooleanField(
        default=False, help_text="Only approved fees may ever appear on the website."
    )

    def __str__(self) -> str:
        return self.label

    def clean(self):
        if (self.course_id is None) == (self.batch_id is None):
            raise ValidationError("Link the fee to either a course or a batch (exactly one).")


class AcademicRevision(models.Model):
    """One version in the history of an academic record (Phase 3).

    ``record_id`` is a plain number, not a link: the history stays when the
    record is deleted. Versions can only be added, never changed or removed."""

    class Kind(models.TextChoices):
        START = "start", "Before the first recorded change"
        CREATED = "created", "Added"
        CHANGED = "changed", "Changed"
        DELETED = "deleted", "Deleted"
        RESTORED = "restored", "Restored from an earlier version"

    resource = models.CharField(max_length=32, help_text="Kind of record, for example subjects.")
    record_id = models.PositiveBigIntegerField()
    number = models.PositiveIntegerField()
    kind = models.CharField(max_length=16, choices=Kind.choices)
    label = models.CharField(max_length=255)
    content = models.JSONField()
    names = models.JSONField(default=dict, help_text="Names of linked records at that time.")
    changed_fields = models.JSONField(default=list)
    restored_from = models.PositiveIntegerField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    author_email = models.CharField(max_length=254, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["resource", "record_id", "number"],
                name="academics_revision_number_unique",
            )
        ]

    def __str__(self) -> str:
        return f"{self.resource} {self.record_id} #{self.number} ({self.kind})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("The history is append-only and cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("The history is append-only and cannot be deleted.")
