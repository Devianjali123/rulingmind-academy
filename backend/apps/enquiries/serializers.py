"""Server-side validation for the six public forms (Stage 4A-3).

Error messages are generic and never repeat the submitted value, so a
response can never echo personal data back.

Form Field Manager (FM-2): each form also checks the switched-on additional
fields of its PUBLISHED field list and ignores a switched-off optional core
field even if it is sent (apps.enquiries.fields_runtime). The core rules
below are unchanged.
"""

from __future__ import annotations

import re
import unicodedata

from rest_framework import serializers

from . import choices, fields_runtime
from .models import CLASS_PROGRAMME, Form, Submission

NAME_MAX = 100
ENQUIRY_MESSAGE_MAX = 1000
CONTACT_MESSAGE_MIN = 10
CONTACT_MESSAGE_MAX = 2000
MAX_LINKS_IN_MESSAGE = 2

# Letters (any script, e.g. Telugu), combining marks, spaces and . ' -
_NAME_ALLOWED_PUNCTUATION = set(" .'-")
_LINK_PATTERN = re.compile(r"(https?://|www\.)", re.IGNORECASE)
_MOBILE_PATTERN = re.compile(r"^[6-9]\d{9}$")

CHOICE_ERROR = {"invalid_choice": "Select a valid option.", "required": "This field is required."}


def clean_text(value: str, *, multiline: bool) -> str:
    """Normalise Unicode, drop control characters, collapse spacing."""
    value = unicodedata.normalize("NFC", value or "")
    allowed_controls = {"\n"} if multiline else set()
    value = "".join(
        ch
        for ch in value.replace("\r\n", "\n").replace("\r", "\n")
        if ch in allowed_controls or unicodedata.category(ch)[0] != "C"
    )
    if multiline:
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return re.sub(r"\s+", " ", value).strip()


def validate_person_name(value: str, *, required: bool) -> str:
    value = clean_text(value, multiline=False)
    if not value:
        if required:
            raise serializers.ValidationError("Enter a name.")
        return ""
    if len(value) < 2 or len(value) > NAME_MAX:
        raise serializers.ValidationError(f"Use between 2 and {NAME_MAX} characters.")
    for ch in value:
        if ch in _NAME_ALLOWED_PUNCTUATION:
            continue
        if unicodedata.category(ch)[0] not in ("L", "M"):
            raise serializers.ValidationError(
                "Use letters, spaces, full stops, apostrophes or hyphens only."
            )
    if not any(unicodedata.category(ch)[0] == "L" for ch in value):
        raise serializers.ValidationError("Enter a name.")
    return value


def normalise_mobile(value: str, *, required: bool) -> str:
    """Accept Indian mobile numbers: 10 digits starting 6-9, optional +91 / 91 / 0."""
    digits = re.sub(r"[\s\-()]", "", value or "")
    if not digits:
        if required:
            raise serializers.ValidationError("Enter a mobile number.")
        return ""
    if digits.startswith("+91"):
        digits = digits[3:]
    elif digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not _MOBILE_PATTERN.match(digits):
        raise serializers.ValidationError("Enter a valid 10-digit Indian mobile number.")
    return "+91" + digits


def validate_message(value: str, *, minimum: int, maximum: int) -> str:
    value = clean_text(value, multiline=True)
    if minimum and len(value) < minimum:
        raise serializers.ValidationError(f"Write at least {minimum} characters.")
    if len(value) > maximum:
        raise serializers.ValidationError(f"Use no more than {maximum} characters.")
    if len(_LINK_PATTERN.findall(value)) > MAX_LINKS_IN_MESSAGE:
        raise serializers.ValidationError("Please include no more than two links.")
    return value


# --- field builders ---------------------------------------------------------------------------


def _name_field(*, required: bool = True):
    return serializers.CharField(
        max_length=200, required=required, allow_blank=True, trim_whitespace=False
    )


def _mobile_field(*, required: bool = True):
    return serializers.CharField(max_length=32, required=required, allow_blank=True)


def _email_field(*, required: bool = False):
    if required:
        return serializers.EmailField(
            max_length=254,
            error_messages={
                "invalid": "Enter a valid email address.",
                "required": "Enter an email address.",
                "blank": "Enter an email address.",
            },
        )
    return serializers.EmailField(
        max_length=254,
        required=False,
        allow_blank=True,
        error_messages={"invalid": "Enter a valid email address."},
    )


def _choice_field(choices, *, required: bool = True):
    values = [value for value, _label in choices]
    if required:
        return serializers.ChoiceField(choices=values, error_messages=CHOICE_ERROR)
    return serializers.ChoiceField(
        choices=values,
        required=False,
        allow_blank=True,
        allow_null=True,
        error_messages=CHOICE_ERROR,
    )


def _key_field(*, required: bool = True):
    """A board, subject or course key, or a CMS-managed choice: checked in validate()."""
    return serializers.CharField(
        max_length=60,
        required=required,
        allow_blank=not required,
        error_messages={"required": "This field is required.", "blank": "Select an option."},
    )


def _message_field(*, required: bool):
    if required:
        return serializers.CharField(
            max_length=CONTACT_MESSAGE_MAX * 2,
            allow_blank=True,
            trim_whitespace=False,
            error_messages={"required": "Enter a message."},
        )
    return serializers.CharField(
        max_length=ENQUIRY_MESSAGE_MAX * 2, required=False, allow_blank=True, trim_whitespace=False
    )


# --- shared base ------------------------------------------------------------------------------


class _SubmissionSerializer(serializers.Serializer):
    """Common rules. Each form lists its fields and maps them to a Submission.

    Board, subject and course are checked in ``validate`` against the verified
    academic records (apps.enquiries.choices), for the chosen class where
    there is one. The programme is always worked out here from the class and
    never read from the request."""

    form: str = ""
    #: (field, kind) pairs checked against the academic records; kind is
    #: "board", "subject" or "course".
    academic_fields: tuple[tuple[str, str], ...] = ()
    #: (field, CMS form name, CMS drop-down) of choices managed in the CMS;
    #: only the visible choices of the published form page are accepted.
    managed_fields: tuple[tuple[str, str, str], ...] = ()
    class_field = "student_class"

    privacy_acknowledged = serializers.BooleanField(
        error_messages={"required": "Please confirm that you have read the privacy notice."}
    )

    def to_internal_value(self, data):
        found = fields_runtime.published(CMS_FORM[self.form])
        if found.off_core:
            # A switched-off optional field is never stored, whatever is sent.
            data = {**data, **{name: "" for name in found.off_core if name in data}}
        answers, extra_errors = fields_runtime.check_answers(data, found)
        try:
            value = super().to_internal_value(data)
        except serializers.ValidationError as error:
            if extra_errors and isinstance(error.detail, dict):
                raise serializers.ValidationError({**error.detail, **extra_errors}) from None
            raise
        if extra_errors:
            raise serializers.ValidationError(extra_errors)
        value["_extra"] = answers
        value["_field_set"] = found.field_set
        return value

    def validate_privacy_acknowledged(self, value: bool) -> bool:
        if value is not True:
            raise serializers.ValidationError(
                "Please confirm that you have read the privacy notice."
            )
        return value

    # Field rules shared by every form that has the field.
    def validate_email(self, value: str) -> str:
        return (value or "").strip().lower()

    def validate_student_name(self, value: str) -> str:
        return validate_person_name(value, required=self.fields["student_name"].required)

    def validate_student_class(self, value):
        return int(value) if value not in (None, "") else None

    def validate(self, attrs: dict) -> dict:
        labels: dict[str, str] = {}
        number = attrs.get(self.class_field)
        errors = {}
        for field, kind in self.academic_fields:
            value = attrs.get(field) or ""
            if not value:
                continue  # an optional field left empty
            if kind == "board":
                options = choices.boards_for_class(number) if number else []
            elif kind == "subject":
                options = choices.subjects_for_class(number) if number else []
            else:
                options = choices.courses(number)
            label = choices.label_for(options, value)
            if label is None:
                errors[field] = ["Select a valid option."]
            else:
                labels[field] = label
        for field, form, dropdown in self.managed_fields:
            value = attrs.get(field) or ""
            if not value:
                continue  # an optional field left empty
            label = choices.label_for(choices.managed(form, dropdown), value)
            if label is None:
                errors[field] = ["Select a valid option."]
            else:
                labels[field] = label
        if errors:
            raise serializers.ValidationError(errors)
        attrs["_labels"] = labels
        return attrs

    def submission_fields(self, data: dict) -> dict:  # pragma: no cover - per form
        raise NotImplementedError

    def to_model(self, *, acknowledged_at, notice_version: str) -> Submission:
        data = self.validated_data
        number = data.get(self.class_field)
        fields = self.submission_fields(data)
        if number:
            fields["student_class"] = number
            fields["programme"] = CLASS_PROGRAMME[number]  # derived, never trusted from input
        return Submission(
            form=self.form,
            choice_labels=data["_labels"],
            extra_answers=data.get("_extra", {}),
            field_set=data.get("_field_set", ""),
            privacy_acknowledged_at=acknowledged_at,
            privacy_notice_version=notice_version,
            **fields,
        )


# --- the six forms ----------------------------------------------------------------------------


class ContactSerializer(_SubmissionSerializer):
    """General Contact (/contact). Email required; no class or academic choices."""

    form = Form.CONTACT
    managed_fields = (("category", "contact", "category"),)

    name = _name_field()
    role = _choice_field(choices.ROLES)
    email = _email_field(required=True)
    mobile = _mobile_field(required=False)
    category = _key_field()
    message = _message_field(required=True)

    def validate_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=False)

    def validate_message(self, value: str) -> str:
        return validate_message(value, minimum=CONTACT_MESSAGE_MIN, maximum=CONTACT_MESSAGE_MAX)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["name"],
            "role": data["role"],
            "email": data["email"],
            "mobile": data.get("mobile", ""),
            "topic": data["category"],
            "message": data["message"],
        }


class StudentEnquirySerializer(_SubmissionSerializer):
    """Student Enquiry. Collects the PARENT OR GUARDIAN's contact details only:
    no phone number or email address of the student (most are under 18)."""

    form = Form.STUDENT_ENQUIRY
    academic_fields = (("board", "board"), ("subject", "subject"))

    student_name = _name_field()
    student_class = _choice_field(choices.CLASSES)
    board = _key_field(required=False)
    subject = _key_field(required=False)
    message = _message_field(required=False)
    guardian_name = _name_field()
    guardian_mobile = _mobile_field()
    guardian_email = _email_field(required=False)

    def validate_guardian_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_guardian_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=True)

    def validate_guardian_email(self, value: str) -> str:
        return (value or "").strip().lower()

    def validate_message(self, value: str) -> str:
        return validate_message(value, minimum=0, maximum=ENQUIRY_MESSAGE_MAX)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["guardian_name"],  # the person the academy replies to
            "mobile": data["guardian_mobile"],
            "email": data.get("guardian_email", ""),
            "student_name": data["student_name"],
            "board": data.get("board", ""),
            "subject": data.get("subject", ""),
            "message": data.get("message", ""),
        }


class EnquirySerializer(_SubmissionSerializer):
    """Parent Enquiry (/enquiry). Field names unchanged since Batch 2D."""

    form = Form.PARENT_ENQUIRY
    academic_fields = (("board", "board"), ("subject", "subject"))

    parent_name = _name_field()
    mobile = _mobile_field()
    email = _email_field(required=False)
    student_name = _name_field(required=False)
    student_class = _choice_field(choices.CLASSES)
    board = _key_field()
    subject = _key_field()
    message = _message_field(required=False)

    def validate_parent_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=True)

    def validate_message(self, value: str) -> str:
        return validate_message(value, minimum=0, maximum=ENQUIRY_MESSAGE_MAX)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["parent_name"],
            "mobile": data["mobile"],
            "email": data.get("email", ""),
            "student_name": data.get("student_name", ""),
            "board": data["board"],
            "subject": data["subject"],
            "message": data.get("message", ""),
        }


class CourseEnquirySerializer(_SubmissionSerializer):
    """Course Enquiry. The course must be offered for the class, if one is given."""

    form = Form.COURSE_ENQUIRY
    academic_fields = (("course", "course"),)

    name = _name_field()
    role = _choice_field(choices.ROLES)
    mobile = _mobile_field()
    email = _email_field(required=False)
    course = _key_field()
    student_class = _choice_field(choices.CLASSES, required=False)
    message = _message_field(required=False)

    def validate_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=True)

    def validate_message(self, value: str) -> str:
        return validate_message(value, minimum=0, maximum=ENQUIRY_MESSAGE_MAX)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["name"],
            "role": data["role"],
            "mobile": data["mobile"],
            "email": data.get("email", ""),
            "course": data["course"],
            "message": data.get("message", ""),
        }


class ClassEnquirySerializer(_SubmissionSerializer):
    """Class Enquiry. Message required."""

    form = Form.CLASS_ENQUIRY
    academic_fields = (("board", "board"),)

    name = _name_field()
    role = _choice_field(choices.ROLES)
    mobile = _mobile_field()
    email = _email_field(required=False)
    student_class = _choice_field(choices.CLASSES)
    board = _key_field(required=False)
    message = _message_field(required=True)

    def validate_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=True)

    def validate_message(self, value: str) -> str:
        return validate_message(value, minimum=CONTACT_MESSAGE_MIN, maximum=CONTACT_MESSAGE_MAX)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["name"],
            "role": data["role"],
            "mobile": data["mobile"],
            "email": data.get("email", ""),
            "board": data.get("board", ""),
            "message": data["message"],
        }


class CallbackRequestSerializer(_SubmissionSerializer):
    """Callback Request. Name, mobile and a preferred time; no email."""

    form = Form.CALLBACK_REQUEST
    managed_fields = (
        ("preferred_time", "callback-request", "preferred_time"),
        ("topic", "callback-request", "topic"),
    )

    name = _name_field()
    mobile = _mobile_field()
    preferred_time = _key_field()
    student_class = _choice_field(choices.CLASSES, required=False)
    topic = _key_field(required=False)

    def validate_name(self, value: str) -> str:
        return validate_person_name(value, required=True)

    def validate_mobile(self, value: str) -> str:
        return normalise_mobile(value, required=True)

    def submission_fields(self, data: dict) -> dict:
        return {
            "name": data["name"],
            "mobile": data["mobile"],
            "preferred_time": data["preferred_time"],
            "topic": data.get("topic") or "",
        }


#: Endpoint name -> serializer. The names are the API addresses.
FORM_SERIALIZERS = {
    "contact": ContactSerializer,
    "student-enquiry": StudentEnquirySerializer,
    "enquiry": EnquirySerializer,
    "course-enquiry": CourseEnquirySerializer,
    "class-enquiry": ClassEnquirySerializer,
    "callback-request": CallbackRequestSerializer,
}
#: Stored form name -> its CMS/API name (for example "class_enquiry" -> "class-enquiry").
CMS_FORM = {serializer.form: name for name, serializer in FORM_SERIALIZERS.items()}
