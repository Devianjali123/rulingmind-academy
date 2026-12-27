"""Public website submissions: one table for all six forms (Stage 4A).

Data minimisation (see docs/architecture.md, "Enquiry and contact forms"):

* only what is needed to reply is stored; no Aadhaar, passwords, payment
  details, school records, dates of birth or IP addresses;
* an enquiry about a student is made by a parent/guardian (the primary
  contact); the student's name is optional and no student contact details
  are collected;
* ``reference`` is a random public identifier; database ids are never shown;
* ``form_token_hash`` is the plain SHA-256 of the signed form token. Its
  UNIQUE index is the final authority against duplicate submissions (see
  apps.enquiries.storage); it is not personal data and is deleted with the
  row;
* ``created_at`` is indexed so a retention clean-up can be added once the
  retention period is approved.

Rows are created only through the public API (apps.enquiries.views). Staff
handling (Stage 4B): assignment, a manual duplicate link, add-only internal
notes (EnquiryNote) and a handling history (EnquiryEvent); only Super Admin
and Enquiry Manager hold the enquiry permissions. Nothing deletes enquiries:
permanent deletion and retention clean-up are not implemented (owner
decisions E7, E8). The forms stay
switched off (ACADEMY_FORMS_ENABLED) until the privacy and consent
arrangements are approved.
"""

from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
TOKEN_HASH_LENGTH = 64
TOKEN_HASH_PATTERN = r"^[0-9a-f]{64}$"  # noqa: S105 - a format rule, not a secret


def new_reference(prefix: str) -> str:
    return prefix + "-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


class SubmissionStatus(models.TextChoices):
    NEW = "new", "New"
    IN_PROGRESS = "in_progress", "In progress"
    CLOSED = "closed", "Closed"


class Form(models.TextChoices):
    """The six public forms (owner decision D1, 2026-12-21)."""

    CONTACT = "contact", "General Contact"
    STUDENT_ENQUIRY = "student_enquiry", "Student Enquiry"
    PARENT_ENQUIRY = "parent_enquiry", "Parent Enquiry"
    COURSE_ENQUIRY = "course_enquiry", "Course Enquiry"
    CLASS_ENQUIRY = "class_enquiry", "Class Enquiry"
    CALLBACK_REQUEST = "callback_request", "Callback Request"


#: Public reference prefix per form, e.g. "MSG-7K3QX9PA".
REFERENCE_PREFIX = {
    Form.CONTACT: "MSG",
    Form.STUDENT_ENQUIRY: "STU",
    Form.PARENT_ENQUIRY: "PAR",
    Form.COURSE_ENQUIRY: "CRS",
    Form.CLASS_ENQUIRY: "CLS",
    Form.CALLBACK_REQUEST: "CBK",
}


class Programme(models.TextChoices):
    FOUNDATION = "foundation", "Foundation (Classes 6–8)"
    EXCEL = "excel", "Excel (Classes 9–10)"
    ASPIRE = "aspire", "Aspire (Classes 11–12)"


CLASS_PROGRAMME = {
    6: Programme.FOUNDATION,
    7: Programme.FOUNDATION,
    8: Programme.FOUNDATION,
    9: Programme.EXCEL,
    10: Programme.EXCEL,
    11: Programme.ASPIRE,
    12: Programme.ASPIRE,
}


class Board(models.TextChoices):
    CBSE = "cbse", "CBSE"
    TELANGANA_SSC = "telangana-ssc", "Telangana SSC"
    AP_SSC = "ap-ssc", "AP SSC"
    NOT_APPLICABLE = "not-applicable", "Not applicable"


class Subject(models.TextChoices):
    MATHEMATICS = "mathematics", "Mathematics"
    SCIENCE = "science", "Science"
    BOTH = "both", "Both"
    OTHER = "other", "Other"


class ContactRole(models.TextChoices):
    PARENT_GUARDIAN = "parent_guardian", "Parent/Guardian"
    STUDENT_ADULT = "student_adult", "Student (18 or older)"
    OTHER = "other", "Other"


class ContactCategory(models.TextChoices):
    GENERAL = "general", "General question"
    ADMISSIONS = "admissions", "Admissions"
    PROGRAMMES = "programmes", "Programmes and subjects"
    LEARNING_PORTAL = "learning_portal", "Learning portal / Student Login"
    PRIVACY = "privacy", "Privacy request (correction or deletion)"
    OTHER = "other", "Other"


class Submission(models.Model):
    """One submission of any of the six forms.

    Which fields a form fills, and their rules, live in code (serializers);
    fields a form does not use stay blank. Choice values are stored as their
    keys (for example ``cbse``), never as links to other tables, so a
    submission never blocks a change to the academic records.
    """

    reference = models.CharField(max_length=16, unique=True, editable=False)
    form = models.CharField(max_length=24, choices=Form.choices)
    status = models.CharField(
        max_length=16, choices=SubmissionStatus.choices, default=SubmissionStatus.NEW
    )
    # The person to reply to (for a student enquiry: the parent or guardian).
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=24, blank=True)
    mobile = models.CharField(max_length=16, blank=True, help_text="Normalised as +91XXXXXXXXXX.")
    email = models.EmailField(max_length=254, blank=True)
    # About the student, where the form asks.
    student_name = models.CharField(max_length=100, blank=True)
    student_class = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=[(n, f"Class {n}") for n in CLASS_PROGRAMME]
    )
    programme = models.CharField(
        max_length=16, blank=True, help_text="Worked out by the server from the class."
    )
    board = models.CharField(max_length=60, blank=True)
    subject = models.CharField(max_length=60, blank=True)
    course = models.CharField(max_length=60, blank=True)
    topic = models.CharField(max_length=40, blank=True)
    preferred_time = models.CharField(max_length=40, blank=True)
    message = models.TextField(blank=True)
    # The text of each chosen option as shown when it was sent (labels are
    # editable in the CMS, so the stored key alone may later read differently).
    choice_labels = models.JSONField(default=dict, blank=True)
    # Form Field Manager (FM-2): answers to the published additional fields, each
    # with its label, type and required flag as shown when it was sent, so later
    # field changes never alter what an old answer means. Empty optional answers
    # are not stored. ``field_set`` names the published page version that was used.
    # Database defaults (as lock_version) keep rows inserted without them valid.
    extra_answers = models.JSONField(
        default=dict, db_default=models.Value({}, models.JSONField()), blank=True
    )
    field_set = models.CharField(max_length=80, blank=True, db_default="")
    # A record that the person ticked the guardian confirmation (Student
    # Enquiry). It is NOT treated as verified parental consent.
    guardian_confirmed = models.BooleanField(default=False)
    form_version = models.CharField(max_length=32, blank=True)
    privacy_acknowledged_at = models.DateTimeField()
    privacy_notice_version = models.CharField(max_length=32)
    # Plain SHA-256 (64 lowercase hex characters, ASCII) of the complete
    # signed form token. The UNIQUE index is the final authority: one row per
    # token, whatever the cache, the number of server processes or restarts.
    form_token_hash = models.CharField(
        max_length=TOKEN_HASH_LENGTH, editable=False, db_collation="ascii_bin"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    # Staff handling (Stage 4B-1). Never filled by the public forms.
    # Who is dealing with the enquiry. Only active accounts allowed to view
    # enquiries may be chosen (checked by the admin API, owner decision E4).
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_enquiries",
    )
    # Set by staff only, by hand: possible duplicates are shown, never merged
    # or linked automatically (owner decision E6). Nothing is deleted.
    duplicate_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="marked_duplicates",
    )
    # Raised by one on every staff change; a change based on an older number
    # is refused, so two people never overwrite each other's work.
    lock_version = models.PositiveIntegerField(default=1, db_default=1, editable=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "submission"
        verbose_name_plural = "submissions"
        constraints = [
            models.UniqueConstraint(
                fields=["form_token_hash"], name="enquiries_submission_token_uniq"
            ),
            models.CheckConstraint(
                condition=Q(form_token_hash__regex=TOKEN_HASH_PATTERN),
                name="enquiries_submission_token_hex64",
            ),
        ]
        indexes = [
            models.Index(
                fields=["form", "status", "created_at"], name="enquiries_sub_form_status_idx"
            ),
            # Exact-match lookups for possible duplicates (owner decision E6).
            models.Index(fields=["mobile"], name="enquiries_sub_mobile_idx"),
            models.Index(fields=["email"], name="enquiries_sub_email_idx"),
        ]

    def __str__(self) -> str:  # no personal data in the string form
        return self.reference


class _AppendOnly(models.Model):
    """Rows are added, never changed or deleted one by one.

    They disappear only together with their enquiry (database cascade).
    Permanent deletion of enquiries is not implemented (owner decision E8).
    """

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError(f"{self._meta.verbose_name} entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError(f"{self._meta.verbose_name} entries cannot be deleted.")


class EnquiryNote(_AppendOnly):
    """An internal staff note on an enquiry. Add-only (owner decision E5):
    a mistake is corrected by adding another note. Never shown publicly and
    never copied into the audit log."""

    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Kept so the note still says who wrote it if the account is removed.
    author_email = models.CharField(max_length=254, blank=True)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        verbose_name = "enquiry note"
        verbose_name_plural = "enquiry notes"
        ordering = ["created_at", "id"]
        default_permissions = ()  # access follows the enquiry permissions
        indexes = [
            models.Index(fields=["submission", "created_at"], name="enquiries_note_sub_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(body=""), name="enquiries_note_body_not_blank"),
        ]

    def __str__(self) -> str:
        return f"Note on {self.submission_id}"


class EnquiryEventKind(models.TextChoices):
    STATUS_CHANGED = "status_changed", "Status changed"
    ASSIGNED = "assigned", "Assigned"
    UNASSIGNED = "unassigned", "Unassigned"
    NOTE_ADDED = "note_added", "Note added"
    MARKED_DUPLICATE = "marked_duplicate", "Marked as a duplicate"
    DUPLICATE_CLEARED = "duplicate_cleared", "Duplicate mark removed"
    CORRECTED = "corrected", "Details corrected"
    # Privacy requests (Stage 4B-4). Values hold codes only, never details.
    PRIVACY_RECORDED = "privacy_recorded", "Privacy request recorded"
    PRIVACY_VERIFIED = "privacy_verified", "Privacy request verified"
    PRIVACY_DECLINED = "privacy_declined", "Privacy request declined"


class EnquiryEvent(_AppendOnly):
    """The handling history of one enquiry, shown on its detail screen.

    ``from_value``/``to_value`` hold only a status key, a staff email or an
    enquiry reference, never what the enquirer wrote; a correction lists the
    names of the changed fields in ``fields``, never their values. The audit
    log keeps its own, separate record.
    """

    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_email = models.CharField(max_length=254, blank=True)
    kind = models.CharField(max_length=24, choices=EnquiryEventKind.choices)
    from_value = models.CharField(max_length=64, blank=True)
    to_value = models.CharField(max_length=64, blank=True)
    fields = models.JSONField(default=list, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        verbose_name = "enquiry event"
        verbose_name_plural = "enquiry events"
        ordering = ["occurred_at", "id"]
        default_permissions = ()
        indexes = [
            models.Index(fields=["submission", "occurred_at"], name="enquiries_event_sub_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=EnquiryEventKind.values), name="enquiries_event_kind_valid"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} on {self.submission_id}"


class PrivacyRequester(models.TextChoices):
    SELF = "self", "The person themselves"
    PARENT_GUARDIAN = "parent_guardian", "Parent or guardian"
    OTHER = "other", "Other"


class PrivacyChannel(models.TextChoices):
    GENERAL_CONTACT = "general_contact", "A General Contact enquiry"
    OTHER_CHANNEL = "other_channel", "Another channel"


class PrivacyReason(models.TextChoices):
    INCORRECT_DETAILS = "incorrect_details", "Incorrect details"
    DETAILS_CHANGED = "details_changed", "Details changed"
    ENTERED_IN_ERROR = "entered_in_error", "Entered in error"
    OTHER = "other", "Other"


class PrivacyStatus(models.TextChoices):
    UNVERIFIED = "unverified", "Unverified"
    VERIFIED = "verified", "Verified"
    COMPLETED = "completed", "Completed"
    DECLINED = "declined", "Declined"


class VerificationMethod(models.TextChoices):
    """Owner decision P5. Neither method proves legal identity or parental
    authority; each only shows contact through a detail already on record."""

    EMAIL_ON_RECORD = "email_on_record", "Reply received from the email address on the enquiry"
    MOBILE_ON_RECORD = "mobile_on_record", "Confirmed through the mobile number on the enquiry"


class DeclineReason(models.TextChoices):
    COULD_NOT_BE_VERIFIED = "could_not_be_verified", "Could not be verified"
    WITHDRAWN = "withdrawn", "Request withdrawn by the person"
    NO_CHANGE_NEEDED = "no_change_needed", "No change needed (details already correct)"
    OTHER = "other", "Other"


def _one_of(field: str, choices: type[models.TextChoices], *, blank: bool = False) -> Q:
    values = [*choices.values, *([""] if blank else [])]
    return Q(**{f"{field}__in": values})


class PrivacyRequest(models.Model):
    """A request to correct the identity or contact details of one enquiry
    (owner decisions P1-P10, 2026-12-22).

    Holds no details of the requester beyond their relationship (P6), and
    never an old or new value of a corrected field (P10): only the names of
    the fields that were corrected. The optional staff note stays here and
    is never copied into the audit log or the history. At most one request
    per enquiry is open (unverified or verified) at a time (P9); a correction
    is applied only after verification, by a different person (P4).
    Requests are never deleted.
    """

    submission = models.ForeignKey(
        Submission, on_delete=models.CASCADE, related_name="privacy_requests"
    )
    requester = models.CharField(max_length=24, choices=PrivacyRequester.choices)
    channel = models.CharField(max_length=24, choices=PrivacyChannel.choices)
    # The General Contact enquiry the request arrived in, when it did.
    source = models.ForeignKey(
        Submission, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reason = models.CharField(max_length=24, choices=PrivacyReason.choices)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=16, choices=PrivacyStatus.choices, default=PrivacyStatus.UNVERIFIED
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    recorded_by_email = models.CharField(max_length=254, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)
    verification_method = models.CharField(
        max_length=24, blank=True, choices=VerificationMethod.choices
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    verified_by_email = models.CharField(max_length=254, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    completed_by_email = models.CharField(max_length=254, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    corrected_fields = models.JSONField(default=list, blank=True)  # names only
    declined_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    declined_by_email = models.CharField(max_length=254, blank=True)
    declined_at = models.DateTimeField(null=True, blank=True)
    decline_reason = models.CharField(max_length=24, blank=True, choices=DeclineReason.choices)

    class Meta:
        verbose_name = "privacy request"
        verbose_name_plural = "privacy requests"
        ordering = ["recorded_at", "id"]
        default_permissions = ()  # access follows the enquiry permissions
        indexes = [
            models.Index(fields=["submission", "status"], name="enquiries_privacy_sub_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=_one_of("requester", PrivacyRequester),
                name="enquiries_privacy_requester_valid",
            ),
            models.CheckConstraint(
                condition=_one_of("channel", PrivacyChannel),
                name="enquiries_privacy_channel_valid",
            ),
            models.CheckConstraint(
                condition=_one_of("reason", PrivacyReason), name="enquiries_privacy_reason_valid"
            ),
            models.CheckConstraint(
                condition=_one_of("status", PrivacyStatus), name="enquiries_privacy_status_valid"
            ),
            models.CheckConstraint(
                condition=_one_of("verification_method", VerificationMethod, blank=True),
                name="enquiries_privacy_method_valid",
            ),
            models.CheckConstraint(
                condition=_one_of("decline_reason", DeclineReason, blank=True),
                name="enquiries_privacy_decline_valid",
            ),
            # Verified and completed requests always say how they were verified;
            # declined ones always say why.
            models.CheckConstraint(
                condition=~Q(status__in=["verified", "completed"]) | ~Q(verification_method=""),
                name="enquiries_privacy_verified_has_method",
            ),
            models.CheckConstraint(
                condition=~Q(status="declined") | ~Q(decline_reason=""),
                name="enquiries_privacy_declined_has_reason",
            ),
        ]

    def __str__(self) -> str:
        return f"Privacy request {self.pk}"

    def delete(self, *args, **kwargs):
        raise RuntimeError("Privacy requests cannot be deleted.")
