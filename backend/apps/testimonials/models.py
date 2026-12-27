"""Testimonials (Stage 5-1): the data model only.

Owner decisions T1–T9 and M5 (2026-12-22). The tables start empty; nothing
here is shown on the public website (the public read API is Stage 2D).

The consent record is kept on the testimonial row itself, so MySQL can refuse
a published testimonial whose consent is incomplete or withdrawn, a photo of a
minor, or a minor's consent given by anyone but a parent or guardian.

Nothing is ever deleted automatically: there is no retention period, no
automatic expiry and no scheduled task (T6, T7). Testimonials and their
history cannot be deleted through these models at all.
"""

from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q

FIRST_CLASS, LAST_CLASS = 6, 12
TEXT_MAX = 600  # T9
REFERENCE_PREFIX = "TST"
REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
REFERENCE_PATTERN = r"^TST-[A-HJ-NP-Z2-9]{8}$"
MEDIA_UID_PATTERN = r"^[0-9a-f]{32}$"


def new_reference() -> str:
    return REFERENCE_PREFIX + "-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


class Status(models.TextChoices):
    """Draft → In review → Published → Unpublished. Archived is reachable from
    every state except Published (unpublish first); the services in Stage 5-2
    enforce the transitions."""

    DRAFT = "draft", "Draft"
    IN_REVIEW = "in_review", "In review"
    PUBLISHED = "published", "Published"
    UNPUBLISHED = "unpublished", "Unpublished"
    ARCHIVED = "archived", "Archived"


class NameDisplay(models.TextChoices):
    """How the person chose to be named (T4), recorded as part of consent."""

    FULL_NAME = "full_name", "Full name"
    FIRST_NAME_INITIAL = "first_name_initial", "First name and last initial"
    INITIALS = "initials", "Initials"
    ANONYMOUS = "anonymous", "Anonymous descriptive label"


class PersonRole(models.TextChoices):
    STUDENT = "student", "Student"
    PARENT_GUARDIAN = "parent_guardian", "Parent or guardian"
    OTHER = "other", "Other"


class ConsentGivenBy(models.TextChoices):
    """T3: a person under 18 needs a parent's or guardian's consent."""

    SELF = "self", "The person themselves"
    PARENT_GUARDIAN = "parent_guardian", "Parent or guardian"


class ConsentMethod(models.TextChoices):
    WRITTEN_FORM = "written_form", "Signed written form"
    EMAIL = "email", "Email"
    RECORDED_CALL = "recorded_call", "Recorded call"
    OTHER = "other", "Other (described in the proof reference)"


class RevisionAction(models.TextChoices):
    CREATED = "created", "Created"
    EDITED = "edited", "Edited"
    WORDING_CORRECTED = "wording_corrected", "Wording corrected with the person's approval"
    CONSENT_RECORDED = "consent_recorded", "Consent recorded or updated"
    SUBMITTED = "submitted", "Sent for review"
    RETURNED = "returned", "Returned to draft"
    PUBLISHED = "published", "Published"
    UNPUBLISHED = "unpublished", "Unpublished"
    ARCHIVED = "archived", "Archived"
    RESTORED = "restored", "Restored from the archive"  # Stage 5-2
    REVISION_RESTORED = "revision_restored", "Earlier version restored"  # Stage 5-2
    CONSENT_WITHDRAWN = "consent_withdrawn", "Consent withdrawn"


def _one_of(field: str, choices: type[models.TextChoices], *, blank: bool = False) -> Q:
    return Q(**{f"{field}__in": [*choices.values, *([""] if blank else [])]})


_PHOTO_SET = ~Q(photo_media_uid="")
_CONSENT_COMPLETE = (
    ~Q(consent_given_by="")
    & ~Q(consent_giver_name="")
    & Q(consent_date__isnull=False)
    & ~Q(consent_method="")
    & ~Q(consent_proof_reference="")
    & ~Q(consent_scope="")
)


class Testimonial(models.Model):
    __test__ = False  # not a pytest test class
    reference = models.CharField(max_length=12, unique=True, default=new_reference, editable=False)

    # Who it is from, and how they chose to be named (T4).
    person_name = models.CharField(max_length=120)
    name_display = models.CharField(max_length=20, choices=NameDisplay.choices)
    display_label = models.CharField(
        max_length=80, blank=True, help_text="Required when the person chose an anonymous label."
    )
    person_role = models.CharField(max_length=20, choices=PersonRole.choices)
    class_number = models.PositiveSmallIntegerField(null=True, blank=True)
    programme = models.ForeignKey(
        "academics.Programme",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="testimonials",
    )

    # The words, verbatim (T5), at most 600 characters (T9).
    text = models.CharField(max_length=TEXT_MAX)

    # Optional photo: a Media Library image (uid + version). Never for a minor
    # (T3, M5). The square crop is made in Stage 5-3.
    photo_media_uid = models.CharField(max_length=32, blank=True)
    photo_media_version = models.PositiveIntegerField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    lock_version = models.PositiveIntegerField(default=1, db_default=1, editable=False)

    # Consent (T2, T3). All five details are required before publication.
    subject_is_minor = models.BooleanField(default=False)
    consent_given_by = models.CharField(max_length=20, choices=ConsentGivenBy.choices, blank=True)
    consent_giver_name = models.CharField(max_length=120, blank=True)
    consent_date = models.DateField(null=True, blank=True)
    consent_method = models.CharField(max_length=20, choices=ConsentMethod.choices, blank=True)
    consent_proof_reference = models.CharField(
        max_length=200, blank=True, help_text="Where the proof is kept, not the proof itself."
    )
    consent_scope = models.CharField(max_length=300, blank=True)
    # A reminder only (T7): nothing expires or unpublishes automatically.
    consent_review_date = models.DateField(null=True, blank=True)
    # Withdrawal (T6): unpublished and archived at once; nothing is deleted.
    consent_withdrawn_at = models.DateTimeField(null=True, blank=True)
    consent_withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    consent_withdrawal_note = models.CharField(max_length=300, blank=True)

    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        default_permissions = ()
        permissions = [
            ("view_testimonial", "Can view testimonials and their consent records"),
            ("edit_testimonial", "Can prepare, edit and send testimonials for review"),
            ("publish_testimonial", "Can approve, publish and unpublish testimonials"),
            ("record_consent_withdrawal", "Can record that consent was withdrawn"),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="testimonial_status_created")]
        constraints = [
            models.CheckConstraint(
                condition=Q(reference__regex=REFERENCE_PATTERN), name="testimonial_reference_format"
            ),
            models.CheckConstraint(condition=_one_of("status", Status), name="testimonial_status"),
            models.CheckConstraint(
                condition=_one_of("name_display", NameDisplay), name="testimonial_name_display"
            ),
            models.CheckConstraint(
                condition=_one_of("person_role", PersonRole), name="testimonial_person_role"
            ),
            models.CheckConstraint(
                condition=_one_of("consent_given_by", ConsentGivenBy, blank=True),
                name="testimonial_consent_given_by",
            ),
            models.CheckConstraint(
                condition=_one_of("consent_method", ConsentMethod, blank=True),
                name="testimonial_consent_method",
            ),
            models.CheckConstraint(
                condition=~Q(person_name="") & ~Q(text=""), name="testimonial_name_and_text"
            ),
            models.CheckConstraint(
                condition=~Q(name_display=NameDisplay.ANONYMOUS) | ~Q(display_label=""),
                name="testimonial_anonymous_label",
            ),
            models.CheckConstraint(
                condition=Q(class_number__isnull=True)
                | Q(class_number__gte=FIRST_CLASS, class_number__lte=LAST_CLASS),
                name="testimonial_class_6_to_12",
            ),
            models.CheckConstraint(
                condition=(Q(photo_media_uid="") & Q(photo_media_version__isnull=True))
                | (
                    Q(photo_media_uid__regex=MEDIA_UID_PATTERN)
                    & Q(photo_media_version__isnull=False)
                ),
                name="testimonial_photo_reference",
            ),
            models.CheckConstraint(
                condition=~(Q(subject_is_minor=True) & _PHOTO_SET),
                name="testimonial_no_photo_of_minor",
            ),
            models.CheckConstraint(
                condition=~(Q(subject_is_minor=True) & Q(consent_given_by=ConsentGivenBy.SELF)),
                name="testimonial_minor_parent_consent",
            ),
            models.CheckConstraint(
                condition=~Q(status=Status.PUBLISHED)
                | (_CONSENT_COMPLETE & Q(consent_withdrawn_at__isnull=True)),
                name="testimonial_published_needs_consent",
            ),
            models.CheckConstraint(
                condition=Q(consent_withdrawn_at__isnull=True) | Q(status=Status.ARCHIVED),
                name="testimonial_withdrawn_is_archived",
            ),
            models.CheckConstraint(
                condition=~Q(status=Status.PUBLISHED) | Q(published_at__isnull=False),
                name="testimonial_published_at",
            ),
        ]

    def __str__(self) -> str:
        return self.reference

    def delete(self, *args, **kwargs):
        raise RuntimeError("Testimonials cannot be deleted; archive them instead.")


class TestimonialRevision(models.Model):
    """One entry per change, never changed or deleted (append-only).

    ``snapshot`` holds the testimonial's fields as they were after the change.
    A wording correction (T5) is recorded with the person's approval and a
    note. The author's name is kept even if their account is removed.
    """

    testimonial = models.ForeignKey(Testimonial, on_delete=models.PROTECT, related_name="revisions")
    number = models.PositiveIntegerField()
    action = models.CharField(max_length=24, choices=RevisionAction.choices)
    snapshot = models.JSONField()
    note = models.CharField(max_length=500, blank=True)
    person_approved_wording = models.BooleanField(default=False)
    # T8 review at publication (Stage 5-2 correction, owner approval 2026-12-22):
    # the second person confirms there is no mark, rank or achievement claim,
    # every time; if the wording was flagged they also say why it is not one.
    claims_confirmed = models.BooleanField(default=False)
    claims_flagged = models.BooleanField(default=False)
    claim_review_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_by_name = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["testimonial", "number"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["testimonial", "number"], name="testimonial_revision_number"
            ),
            models.CheckConstraint(
                condition=_one_of("action", RevisionAction), name="testimonial_revision_action"
            ),
            models.CheckConstraint(
                condition=~Q(action=RevisionAction.WORDING_CORRECTED)
                | (Q(person_approved_wording=True) & ~Q(note="")),
                name="testimonial_wording_correction_approved",
            ),
            models.CheckConstraint(
                condition=~Q(action=RevisionAction.PUBLISHED) | Q(claims_confirmed=True),
                name="testimonial_publish_claims_confirmed",
            ),
            models.CheckConstraint(
                condition=~(Q(claims_flagged=True) & Q(claim_review_reason="")),
                name="testimonial_flagged_claims_reason",
            ),
        ]

    __test__ = False  # not a pytest test class

    def __str__(self) -> str:
        return f"{self.testimonial_id} #{self.number}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Testimonial history entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Testimonial history entries cannot be deleted.")
