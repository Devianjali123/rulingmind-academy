"""Form Field Manager FM-1: the field list of each form in the CMS, its rules,
Super Admin only changes (owner decision P-A), the two-person rule and the
privacy confirmation at publishing.

Made-up accounts and the exported website content, in the guarded test
database only. The public forms do not read these lists in FM-1.
"""

from __future__ import annotations

from copy import deepcopy

import pytest
from django.conf import settings

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_fields, form_pages
from apps.cms.form_fields import CORE_PARTS, MAX_EXTRA, newly_collected, published_field_problems
from apps.cms.form_wording import FORM_FIELDS, FORM_GROUPS
from apps.cms.models import Page, checksum
from apps.cms.sections import validate_document

from .helpers import SECRET_WORDING, action, approve_all, in_review, page_url, save
from .test_form_pages import edit_form, errors_of, website  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db

PARENT = "/enquiry"
STUDENT = "/enquiry/student"


# --- building field lists ---------------------------------------------------------------------


def core(form: str) -> list[dict]:
    """Every core field of ``form``, in code order."""
    return [
        {"id": f"c-{name.replace('_', '-')}", "field": name, "type": "core",
         "group": CORE_PARTS[form][name]}
        for name in FORM_FIELDS[form]
    ]  # fmt: skip


def extra(key="x_address", kind="textarea", label="Address", group="parent", **settings_):
    """An additional field. Text fields get a 100-character limit unless one is given, so
    several fit within the 1,500-character total (owner decision S-A)."""
    if kind in ("text", "textarea"):
        settings_.setdefault("maxLength", 100)
    return {
        "id": key.replace("_", "-"),
        "field": key,
        "type": kind,
        "group": group,
        "label": label,
        **settings_,
    }


def choices(*values) -> list[dict]:
    return [{"id": f"o-{v}", "value": v, "label": v.title()} for v in values]


def with_fields(page, items) -> dict:
    return edit_form(page, lambda c: c.update(fields=items))


def problems(page, items) -> list[str]:
    _cleaned, errors, _refs = validate_document(with_fields(page, items), "form")
    return [e["message"] for e in errors]


def accepted(page, items) -> bool:
    found = problems(page, items)
    assert not found, found
    return True


def field_list(page) -> list | None:
    page.refresh_from_db()
    section = next(s for s in page.draft_content["sections"] if s["type"] == "form_section")
    return section["content"].get("fields")


@pytest.fixture
def prepared(website):  # noqa: F811
    """The six complete form pages, as prepared in development (4A-4)."""
    form_pages.apply(form_pages.plan().fingerprint)
    return {page.path: page for page in Page.objects.filter(kind=Page.Kind.FORM)}


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin", "fields-admin@example.test"))


@pytest.fixture
def other_admin():
    return signed_in(make_admin("super_admin", "fields-admin-2@example.test"))


@pytest.fixture
def publisher():
    return signed_in(make_admin("publisher", "fields-publisher@example.test"))


@pytest.fixture
def editor():
    return signed_in(make_admin("editor", "fields-editor@example.test"))


# --- the code tables --------------------------------------------------------------------------


def test_every_core_field_has_its_own_part():
    for form, names in FORM_FIELDS.items():
        assert set(CORE_PARTS[form]) == set(names)
        assert set(CORE_PARTS[form].values()) <= set(FORM_GROUPS[form])


def test_switchable_fields_come_from_the_server_rules():
    assert form_fields.optional_core("enquiry") == {"email", "student_name", "message"}
    assert form_fields.optional_core("student-enquiry") == {
        "board",
        "subject",
        "message",
        "guardian_email",
    }
    assert form_fields.optional_core("contact") == {"mobile"}
    for form in FORM_FIELDS:
        assert not form_fields.optional_core(form) & {"student_class", "programme"}


def test_the_page_editor_never_sees_the_field_list():
    from apps.cms.library import TYPES_BY_KEY

    form_section = TYPES_BY_KEY["form_section"]
    assert "fields" in dict(form_section.fields)  # still checked with the content
    described = [field["name"] for field in form_section.describe()["fields"]]
    assert "fields" not in described
    assert all(field["kind"] != "formFields" for field in form_section.describe()["fields"])


# --- existing pages stay exactly as they are ---------------------------------------------------


def test_existing_pages_are_unchanged_and_get_no_field_list(prepared):
    for page in Page.objects.all():
        cleaned, errors, _refs = validate_document(page.draft_content, page.kind)
        assert checksum(cleaned) == page.draft_checksum, page.path
        for section in cleaned["sections"]:
            if section["type"] == "form_section":
                assert "fields" not in section["content"]


def test_an_empty_list_is_left_out(prepared):
    cleaned, errors, _refs = validate_document(with_fields(prepared[PARENT], []), "form")
    assert not errors
    section = next(s for s in cleaned["sections"] if s["type"] == "form_section")
    assert "fields" not in section["content"]


# --- core fields ------------------------------------------------------------------------------


def test_each_form_accepts_its_core_fields(prepared):
    for path, page in prepared.items():
        form = next(
            s["content"]["form"]
            for s in page.draft_content["sections"]
            if s["type"] == "form_section"
        )
        assert accepted(page, core(form)), path


def test_core_fields_may_be_reordered_within_their_part(prepared):
    items = core("enquiry")
    items[0], items[2] = items[2], items[0]  # email before parent name
    assert accepted(prepared[PARENT], items)


def test_an_optional_core_field_may_be_switched_off(prepared):
    items = core("enquiry")
    next(i for i in items if i["field"] == "email")["visible"] = False
    assert accepted(prepared[PARENT], items)


@pytest.mark.parametrize("name", ["parent_name", "mobile", "board", "student_class", "programme"])
def test_a_needed_core_field_cannot_be_switched_off(prepared, name):
    items = core("enquiry")
    next(i for i in items if i["field"] == name)["visible"] = False
    assert "The form needs this field, so it cannot be switched off." in problems(
        prepared[PARENT], items
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            lambda i: i.update(type="text"),
            "This field is set by the academy's rules; its type stays.",
        ),
        (lambda i: i.update(group="student"), "This field stays in its own part of the form."),
        (lambda i: i.update(label="Name"), "Edit the wording of this field under Field wording."),
        (lambda i: i.update(required=True), "This field is set by the academy's rules."),
        (lambda i: i.update(maxLength=50), "This field is set by the academy's rules."),
    ],
)
def test_core_field_rules_stay_in_code(prepared, change, message):
    items = core("enquiry")
    change(items[0])  # parent_name
    assert message in problems(prepared[PARENT], items)


def test_every_core_field_is_listed_once(prepared):
    items = core("enquiry")
    missing = [i for i in items if i["field"] != "mobile"]
    assert "The field mobile is missing from the list." in problems(prepared[PARENT], missing)
    twice = [*items, {**items[1], "id": "again"}]
    assert "This field is listed twice." in problems(prepared[PARENT], twice)


# --- additional fields: types and limits -------------------------------------------------------


@pytest.mark.parametrize(
    "item",
    [
        extra("x_school", "text", "School name", maxLength=200, minLength=0),
        extra("x_school", "text", "School name", maxLength=1),
        extra("x_notes", "textarea", "Anything else", maxLength=1500, minLength=10),
        extra("x_email2", "email", "Second email"),
        extra("x_phone2", "phone", "Second mobile number"),
        extra("x_children", "number", "Number of children", min=0, max=999_999),
        extra("x_heard", "select", "How did you hear about us", choices=choices("friend", "web")),
        extra("x_address", "textarea", "Address", required=True),
    ],
)
def test_each_type_is_accepted_within_its_limits(prepared, item):
    assert accepted(prepared[PARENT], [*core("enquiry"), item])


@pytest.mark.parametrize(
    ("item", "message"),
    [
        (extra("x_a", "text", "A", maxLength=201), "Use a length from 1 to 200."),
        (extra("x_a", "text", "A", maxLength=0), "Use a length from 1 to 200."),
        (extra("x_a", "textarea", "A", maxLength=2001), "Use a length from 1 to 2,000."),
        (
            extra("x_a", "text", "A", maxLength=5, minLength=6),
            "The shortest answer cannot be longer than the longest.",
        ),
        (extra("x_a", "number", "A", max=1_000_000), "Use a number from 0 to 999,999."),
        (extra("x_a", "number", "A", min=-1), "Use a number from 0 to 999,999."),
        (extra("x_a", "number", "A", min=1.5), "Enter a whole number."),
        (
            extra("x_a", "number", "A", min=9, max=3),
            "The smallest number cannot be larger than the largest.",
        ),
        (extra("x_a", "number", "A", maxLength=5), form_fields.NOT_FOR_TYPE),
        (extra("x_a", "email", "A", min=1), form_fields.NOT_FOR_TYPE),
        (
            extra("x_a", "text", "A", choices=choices("one")),
            form_fields.NOT_FOR_TYPE,
        ),
        (extra("x_a", "select", "A"), "Show at least one choice."),
        (extra("x_a", "select", "A", choices=choices(*[f"c{n}" for n in range(21)])),
         "Use 20 items or fewer."),
        (extra("x_a", "select", "A", choices=choices("Bad Value")),
         form_fields.CHOICE_HELP),
        (extra("x_a", "select", "A", choices=[*choices("one"), *choices("one")]),
         "This value is used twice."),
        (extra("x_a", "text", ""), "This is required."),
        (extra("x_a", "text", "A", group="nowhere"), "This form has no such part."),
        (extra("x_a", "colour", "A"), "Choose one of the listed options."),
    ],
)  # fmt: skip
def test_settings_outside_the_limits_are_refused(prepared, item, message):
    assert message in problems(prepared[PARENT], [*core("enquiry"), item])


def test_hidden_choices_alone_are_not_enough(prepared):
    item = extra("x_a", "select", "A", choices=[{**c, "visible": False} for c in choices("one")])
    assert "Show at least one choice." in problems(prepared[PARENT], [*core("enquiry"), item])


@pytest.mark.parametrize("key", ["address", "x_", "x_Address", "x_" + "a" * 31, "mobile2", "x-a"])
def test_additional_keys_have_a_fixed_shape(prepared, key):
    found = problems(prepared[PARENT], [*core("enquiry"), extra(key, "text", "A")])
    assert any(m.startswith("This form has no such field.") for m in found), found


def test_a_core_field_of_another_form_is_not_a_core_field_here(prepared):
    item = {"id": "role", "field": "role", "type": "core", "group": "parent"}
    found = problems(prepared[PARENT], [*core("enquiry"), item])
    assert any(m.startswith("This form has no such field.") for m in found), found


def test_at_most_eight_additional_fields_switched_off_ones_included(prepared):
    eight = [extra(f"x_f{n}", "text", f"Field {n}") for n in range(MAX_EXTRA)]
    eight[0]["visible"] = False
    assert accepted(prepared[PARENT], [*core("enquiry"), *eight])
    nine = [*eight, extra("x_f9", "text", "Field 9")]
    assert "Use at most 8 additional fields (switched-off ones count too)." in problems(
        prepared[PARENT], [*core("enquiry"), *nine]
    )


def test_switched_on_text_fields_share_1500_characters(prepared):
    page = prepared[PARENT]
    two = [extra("x_a", "textarea", "A", maxLength=750), extra("x_b", "text", "B", maxLength=200)]
    assert accepted(page, [*core("enquiry"), *two])
    over = [*two, extra("x_c", "text", "C", maxLength=1)]
    message = (
        "Switched-on text fields may allow at most 1,500 characters in total (now 951). "
        "Lower their longest answers."
    )
    assert message not in problems(page, [*core("enquiry"), *two])
    assert accepted(page, [*core("enquiry"), extra("x_a", "textarea", "A", maxLength=1500)])
    fourth = extra("x_d", "textarea", "D", maxLength=550)
    assert "now 1,501" in " ".join(problems(page, [*core("enquiry"), *over, fourth]))


def test_a_long_text_field_without_its_own_limit_counts_2000(prepared):
    item = {**extra("x_a", "textarea", "A"), "maxLength": None}
    found = problems(prepared[PARENT], [*core("enquiry"), item])
    assert any("(now 2,000)" in m for m in found), found


def test_switched_off_and_other_fields_do_not_count(prepared):
    off = {**extra("x_a", "textarea", "A", maxLength=1500), "visible": False}
    others = [extra("x_n", "number", "N"), extra("x_e", "email", "E"), extra("x_p", "phone", "P")]
    on = extra("x_b", "textarea", "B", maxLength=1500)
    assert accepted(prepared[PARENT], [*core("enquiry"), off, *others, on])


# --- privacy safeguards -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "label",
    [
        "Date of birth",
        "DOB",
        "Aadhaar number",
        "PAN",
        "Passport number",
        "Password",
        "OTP",
        "UPI ID",
        "Card number",
        "Bank account number",
        "IFSC",
        "Health conditions",
        "Medical history",
        "Religion",
        "Caste",
    ],
)
def test_information_the_academy_does_not_collect_is_refused(prepared, label):
    item = extra("x_info", "text", label)
    assert form_fields.BLOCKED_HELP in problems(prepared[PARENT], [*core("enquiry"), item])


def test_blocked_words_are_found_in_help_and_choices_too(prepared):
    hidden_in_help = extra("x_info", "text", "More", help="Your date of birth")
    in_choice = extra("x_kind", "select", "Kind", choices=[{"id": "o", "value": "a",
                                                            "label": "Religion"}])  # fmt: skip
    for item in (hidden_in_help, in_choice):
        assert form_fields.BLOCKED_HELP in problems(prepared[PARENT], [*core("enquiry"), item])


@pytest.mark.parametrize(
    "item",
    [
        extra("x_mail", "email", "Another email", group="student"),
        extra("x_phone", "phone", "Another number", group="student"),
        extra("x_home", "textarea", "Home address", group="student"),
        extra("x_pin", "text", "PIN code", group="student"),
        extra("x_where", "text", "Your city", group="student"),
        extra("x_wa", "text", "WhatsApp", group="guardian"),
    ],
)
def test_student_enquiry_never_asks_for_student_contact_details(prepared, item):
    found = problems(prepared[STUDENT], [*core("student-enquiry"), item])
    assert form_fields.STUDENT_CONTACT_HELP in found


def test_student_enquiry_may_ask_other_questions(prepared):
    item = extra("x_school", "text", "School name", group="student")
    assert accepted(prepared[STUDENT], [*core("student-enquiry"), item])


# --- comparing with the published version ------------------------------------------------------


def document(items) -> dict:
    return {"sections": [{"type": "form_section", "content": {"form": "enquiry", "fields": items}}]}


def test_published_fields_are_switched_off_never_removed():
    live = document([*core("enquiry"), extra(kind="select", choices=choices("a", "b"))])
    assert published_field_problems(document(core("enquiry")), live) == [
        {
            "path": "sections[0].content.fields",
            "message": "The published field x_address cannot be removed: switch it off instead.",
        }
    ]
    off = deepcopy(live)
    off["sections"][0]["content"]["fields"][-1]["visible"] = False
    assert published_field_problems(off, live) == []
    retyped = document([*core("enquiry"), extra(kind="text")])
    assert any("cannot change" in p["message"] for p in published_field_problems(retyped, live))
    fewer = document([*core("enquiry"), extra(kind="select", choices=choices("a"))])
    assert any(
        "choice b of x_address" in p["message"] for p in published_field_problems(fewer, live)
    )
    assert published_field_problems(fewer, None) == []


def test_newly_collected_fields_are_listed():
    live = document([*core("enquiry"), extra()])
    assert newly_collected(live, live) == []
    assert newly_collected(None, document(core("enquiry"))) == []
    added = document([*core("enquiry"), extra(), extra("x_school", "text", "School")])
    assert [p["message"] for p in newly_collected(live, added)] == [
        "New information collected: School"
    ]
    required = document([*core("enquiry"), extra(required=True)])
    assert [p["message"] for p in newly_collected(live, required)] == ["Now required: Address"]
    off = document([*core("enquiry"), {**extra(), "visible": False}])
    assert newly_collected(off, live)[0]["message"] == "New information collected: Address"
    assert newly_collected(live, off) == []


# --- who may change the list (P-A) -------------------------------------------------------------


def refused():
    return AuditEvent.objects.filter(
        action=actions.FORM_FIELDS_REFUSED, outcome=AuditEvent.Outcome.DENIED
    )


def test_a_super_admin_may_change_the_field_list(prepared, admin):
    page = prepared[PARENT]
    items = [*core("enquiry"), extra()]
    response = save(admin, page, with_fields(page, items))
    assert response.status_code == 200, response.json()
    assert [i["field"] for i in field_list(page)] == [*FORM_FIELDS["enquiry"], "x_address"]
    saved = AuditEvent.objects.filter(action=actions.CONTENT_SAVED).latest("id")
    assert "form-fields" in saved.changed_fields


@pytest.mark.parametrize("role", ["publisher", "editor"])
def test_other_roles_cannot_change_the_field_list(prepared, role, request):
    client = request.getfixturevalue(role)
    page = prepared[PARENT]
    before = page.draft_checksum
    response = save(client, page, with_fields(page, [*core("enquiry"), extra()]))
    assert response.status_code == 403
    assert response.json()["code"] == "form_fields_super_admin"
    page.refresh_from_db()
    assert page.draft_checksum == before
    assert refused().count() == 1
    assert refused().get().reason == "role"


def test_wording_edits_by_an_editor_still_work(prepared, admin, editor):
    page = prepared[PARENT]
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200
    page.refresh_from_db()
    renamed = edit_form(page, lambda c: c.update(formIntro="New intro"))
    assert save(editor, page, renamed).status_code == 200
    assert [i["field"] for i in field_list(page)][-1] == "x_address"
    assert not refused().exists()


def test_refusals_never_log_the_field_wording(prepared, editor):
    page = prepared[PARENT]
    item = extra("x_school", "text", SECRET_WORDING)
    assert save(editor, page, with_fields(page, [*core("enquiry"), item])).status_code == 403
    assert SECRET_WORDING not in str(list(AuditEvent.objects.values()))


def test_restoring_a_field_change_needs_a_super_admin(prepared, admin, publisher):
    page = prepared[PARENT]
    page.refresh_from_db()
    first = page.revisions.order_by("-number").first().number  # before any field list
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200

    def restore(client):
        page.refresh_from_db()
        return client.post(
            page_url(page, f"revisions/{first}/restore/"), {"lockVersion": page.lock_version}
        )

    assert restore(publisher).status_code == 403
    assert field_list(page) is not None
    assert refused().count() == 1
    assert restore(admin).status_code == 200
    assert field_list(page) is None
    restored = AuditEvent.objects.filter(action=actions.CONTENT_RESTORED).latest("id")
    assert "form-fields" in restored.changed_fields


# --- publishing: two people and the privacy confirmation --------------------------------------


def ready(page) -> None:
    approve_all(page)
    in_review(page)


def test_the_super_admin_who_changed_the_fields_cannot_publish_them(prepared, admin):
    page = prepared[PARENT]
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200
    ready(page)
    response = action(admin, page, "publish", privacyConfirmed=True)
    assert response.status_code == 403
    assert response.json()["code"] == "own_changes"


@pytest.mark.parametrize("second", ["other_admin", "publisher"])
def test_a_second_person_publishes_after_confirming_the_privacy_notice(
    prepared, admin, second, request
):
    client = request.getfixturevalue(second)
    page = prepared[PARENT]
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200
    ready(page)
    response = action(client, page, "publish")
    assert response.status_code == 409
    assert response.json()["code"] == "privacy_confirmation_required"
    assert errors_of(response) == ["New information collected: Address"]
    page.refresh_from_db()
    assert page.published_revision_id is None

    response = action(client, page, "publish", privacyConfirmed=True)
    assert response.status_code == 200, response.json()
    event = AuditEvent.objects.filter(action=actions.CONTENT_PUBLISHED).latest("id")
    version = settings.ACADEMY_FORMS["PRIVACY_NOTICE_VERSION"]
    assert {"privacy-notice-confirmed", f"privacy-notice:{version}"} <= set(event.changed_fields)


def test_only_a_true_confirmation_counts(prepared, admin, publisher):
    page = prepared[PARENT]
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200
    ready(page)
    for value in ("yes", 1, None):
        response = action(publisher, page, "publish", privacyConfirmed=value)
        assert response.status_code == 409


def test_no_confirmation_is_asked_when_nothing_new_is_collected(prepared, admin, publisher):
    page = prepared[PARENT]
    items = core("enquiry")
    items[0], items[2] = items[2], items[0]
    assert save(admin, page, with_fields(page, items)).status_code == 200
    ready(page)
    assert action(publisher, page, "publish").status_code == 200
    event = AuditEvent.objects.filter(action=actions.CONTENT_PUBLISHED).latest("id")
    assert "privacy-notice-confirmed" not in event.changed_fields


def published_with_address(page, admin, publisher) -> None:
    assert save(admin, page, with_fields(page, [*core("enquiry"), extra()])).status_code == 200
    ready(page)
    assert action(publisher, page, "publish", privacyConfirmed=True).status_code == 200
    page.refresh_from_db()


def test_making_a_published_field_required_needs_the_confirmation(prepared, admin, other_admin):
    page = prepared[PARENT]
    published_with_address(page, admin, other_admin)
    required = [*core("enquiry"), extra(required=True)]
    assert save(admin, page, with_fields(page, required)).status_code == 200
    ready(page)
    response = action(other_admin, page, "publish")
    assert response.status_code == 409
    assert errors_of(response) == ["Now required: Address"]


def test_a_published_field_is_switched_off_not_removed(prepared, admin, publisher):
    page = prepared[PARENT]
    published_with_address(page, admin, publisher)
    response = save(admin, page, with_fields(page, core("enquiry")))
    assert response.status_code == 400
    assert errors_of(response) == [
        "The published field x_address cannot be removed: switch it off instead."
    ]
    off = [*core("enquiry"), {**extra(), "visible": False}]
    assert save(admin, page, with_fields(page, off)).status_code == 200
    ready(page)
    assert action(publisher, page, "publish").status_code == 200  # nothing new collected
