"""Form Field Manager FM-3: the public forms receive only PUBLISHED field lists.

GET /api/forms/options/ (answered only while the forms are on) carries, per form,
the published order of the shown fields and the switched-on additional fields with
their visible choices. Drafts, switched-off fields and hidden choices never reach a
visitor; with the forms off nothing about the field lists is sent. Every form takes
answers to its published additional fields, and the server checks them again.

Synthetic data only, in the guarded test database (no real page is ever published).
"""

from __future__ import annotations

import pytest
from django.core.cache import cache
from django.test import Client, override_settings

from apps.cms.form_fields import CORE_PARTS
from apps.cms.form_wording import FORM_FIELDS, MANAGED_LISTS
from apps.cms.models import Page, checksum
from apps.cms.tests.test_public_api import live
from apps.core.tests.query_budget import SIGN_IN_TABLES, count
from apps.enquiries import fields_runtime
from apps.enquiries.choices import STARTING_LISTS
from apps.enquiries.models import Submission

from .test_extra_fields import EXTRAS, core, document, extra, form_page
from .test_forms_api import ORIGIN, forms_settings, post
from .test_six_forms import OPTIONS_URL, URL, payload

pytestmark = pytest.mark.django_db

FORM = "class-enquiry"
#: test_six_forms payload name -> CMS form name
FORMS = {
    "contact": "contact",
    "student": "student-enquiry",
    "parent": "enquiry",
    "course": "course-enquiry",
    "class": "class-enquiry",
    "callback": "callback-request",
}
#: What a visitor's browser may receive about one additional field, and nothing more.
PUBLIC = set(fields_runtime.PUBLIC_KEYS)


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def enabled():
    """The forms on, for these tests only (as test_extra_fields)."""
    with override_settings(
        ACADEMY_FORMS=forms_settings(RATES={"burst": "1000/min", "sustained": "1000/hour"}),
        CSRF_TRUSTED_ORIGINS=[ORIGIN],
    ):
        yield


def options() -> dict:
    response = Client().get(OPTIONS_URL)
    assert response.status_code == 200
    return response.json()


def published_form(form: str, items: list[dict], path: str) -> Page:
    """A published form page with ``items`` and the form's managed choice lists (as a
    real form page has them: without them a managed drop-down would offer nothing)."""
    doc = document(items, form)
    content = doc["sections"][0]["content"]
    for name, (owner, field, _title) in MANAGED_LISTS.items():
        if owner == form:
            content[name] = [
                {"id": f"m-{value}", "value": value, "label": label, "visible": True}
                for value, label in STARTING_LISTS[(form, field)]
            ]
    page = Page.objects.create(path=path, kind=Page.Kind.FORM, title="Synthetic form",
                               draft_content=doc, draft_checksum=checksum(doc))  # fmt: skip
    return live(page)


def first_part(form: str) -> str:
    return next(iter(CORE_PARTS[form].values()))


def each_type(form: str) -> list[dict]:
    """One additional field of every type the form allows (child privacy: the Student
    Enquiry form takes no email or phone field)."""
    group = first_part(form)
    kinds = ["text", "textarea", "number", "select"]
    if form != "student-enquiry":
        kinds += ["email", "phone"]
    found = []
    for kind in kinds:
        more = {"maxLength": 100} if kind in ("text", "textarea") else {}
        if kind == "select":
            more["choices"] = [
                {"id": "o-a", "value": "alpha", "label": "Alpha", "visible": True},
                {"id": "o-b", "value": "beta", "label": "Beta (hidden)", "visible": False},
            ]
        found.append({**extra(f"x_{kind}", kind, f"Test {kind} field", **more), "group": group})
    return found


# --- what the options answer says ---------------------------------------------------------------


def test_with_the_forms_off_no_field_list_is_sent():
    form_page([*core(), *EXTRAS])
    body = options()
    assert body["enabled"] is False
    assert "fields" not in body
    assert "School name" not in str(body)


def test_without_a_published_list_no_form_has_one(enabled):
    assert options()["fields"] == {}


def test_a_draft_only_list_is_never_sent(enabled):
    doc = document([*core(), *EXTRAS])
    Page.objects.create(path="/enquiry/class", kind=Page.Kind.FORM, title="Draft only",
                        draft_content=doc, draft_checksum=checksum(doc))  # fmt: skip
    assert options()["fields"] == {}


def test_a_newer_draft_does_not_change_what_is_sent(enabled):
    page = form_page([*core(), *EXTRAS])
    before = options()["fields"]
    doc = document([*core(), *EXTRAS, extra("x_draft", "text", "Draft only field", maxLength=20)])
    page.draft_content, page.draft_checksum = doc, checksum(doc)
    page.save()
    after = options()["fields"]
    assert after == before
    assert "x_draft" not in str(after) and "Draft only field" not in str(after)


def test_published_list_order_extras_and_choices(enabled):
    page = form_page([*core(off=("board",)), *EXTRAS])
    listed = options()["fields"][FORM]
    revision = page.published_revision.number
    assert listed["fieldSet"] == f"p{page.pk}-r{revision}"
    # Every shown field in the published order; the switched-off ones left out.
    shown_core = [n for n in FORM_FIELDS[FORM] if n != "board"]
    shown_extra = [i["field"] for i in EXTRAS if i["visible"]]
    assert listed["order"] == shown_core + shown_extra
    assert "board" not in listed["order"] and "x_old" not in listed["order"]
    assert [e["field"] for e in listed["extras"]] == shown_extra
    for entry in listed["extras"]:
        allowed = PUBLIC | ({"choices"} if entry["type"] == "select" else set())
        assert set(entry) == allowed  # no ids, no visibility flags, nothing else
    heard = next(e for e in listed["extras"] if e["field"] == "x_heard")
    # The hidden choice "web" is left out.
    assert heard["choices"] == [{"value": "friend", "label": "From a friend"}]
    school = next(e for e in listed["extras"] if e["field"] == "x_school")
    assert school["required"] is True and school["maxLength"] == 50 and school["minLength"] == 2


def test_the_published_order_is_kept(enabled):
    items = [*core(), *EXTRAS[:2]]
    items.insert(0, items.pop(-1))  # x_notes first
    items.insert(3, items.pop(-1))  # x_school among the core fields
    form_page(items)
    expected = [i["field"] for i in items if i["visible"]]
    assert options()["fields"][FORM]["order"] == expected


def test_only_the_first_published_page_of_a_form_counts(enabled):
    first = form_page([*core(), EXTRAS[0]])
    form_page([*core(), EXTRAS[1]], path="/enquiry/class-copy")
    listed = options()["fields"][FORM]
    assert listed["fieldSet"].startswith(f"p{first.pk}-")
    assert [e["field"] for e in listed["extras"]] == ["x_school"]


def test_a_published_list_without_additional_fields_is_sent(enabled):
    form_page(core(off=("board",)))
    listed = options()["fields"][FORM]
    assert listed["extras"] == [] and "board" not in listed["order"]


# --- all six forms ----------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(FORMS))
def test_every_form_sends_and_takes_its_additional_fields(enabled, name):
    form = FORMS[name]
    items = each_type(form)
    published_form(form, [*core(form), *items], f"/synthetic/{name}")
    listed = options()["fields"][form]
    assert [e["type"] for e in listed["extras"]] == [i["type"] for i in items]
    answers = {
        "x_text": "Short answer",
        "x_textarea": "A longer answer",
        "x_number": "12",
        "x_select": "alpha",
        "x_email": "Extra@Example.com",
        "x_phone": "98765 43210",
    }
    keys = {i["field"] for i in items}
    data = payload(name, **{k: v for k, v in answers.items() if k in keys})
    response = post(URL[name], data)
    assert response.status_code == 201, response.json()
    stored = Submission.objects.get().extra_answers
    assert stored["x_number"]["value"] == 12 and stored["x_select"]["choiceLabel"] == "Alpha"
    if form != "student-enquiry":
        assert stored["x_email"]["value"] == "extra@example.com"
        assert stored["x_phone"]["value"] == "+919876543210"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("x_number", "1000000"),
        ("x_number", "-1"),
        ("x_number", "1.5"),
        ("x_select", "beta"),  # a hidden choice
        ("x_select", "gamma"),  # not a choice
        ("x_email", "not-an-email"),
        ("x_phone", "12345"),
        ("x_text", "x" * 101),
    ],
)
def test_the_server_refuses_wrong_answers(enabled, key, value):
    items = each_type("contact")
    published_form("contact", [*core("contact"), *items], "/synthetic/contact")
    data = payload("contact", **{key: value})
    response = post(URL["contact"], data)
    assert response.status_code == 400
    assert key in response.json()["errors"]
    assert value not in str(response.json())  # an error never repeats the value
    assert not Submission.objects.exists()


def test_a_required_additional_field_must_be_answered(enabled):
    items = [{**i, "required": i["field"] == "x_text"} for i in each_type("contact")]
    published_form("contact", [*core("contact"), *items], "/synthetic/contact")
    response = post(URL["contact"], payload("contact"))
    assert response.status_code == 400
    assert set(response.json()["errors"]) == {"x_text"}


def test_a_switched_off_field_is_not_taken(enabled):
    form_page([*core(), *EXTRAS])
    response = post(URL["class"], payload("class", x_school="Test School", x_old="Hidden"))
    assert response.status_code == 201, response.json()
    assert "x_old" not in Submission.objects.get().extra_answers


# --- query budget (forms ON) ------------------------------------------------------------------


def test_options_with_published_lists_stay_within_budget(enabled):
    """Measured with every form holding a published list (FM-3, 2026-12-27): reading
    the lists of all six forms is one query, however many forms have one."""
    published_form("contact", [*core("contact"), *each_type("contact")], "/synthetic/contact")
    one = count(Client(), OPTIONS_URL)
    for name, form in FORMS.items():
        if form != "contact":
            published_form(form, [*core(form), *each_type(form)], f"/synthetic/{name}")
    six = count(Client(), OPTIONS_URL)
    assert one.status == six.status == 200
    assert six.queries == one.queries  # no growth with more published lists
    assert six.queries <= OPTIONS_LIMIT
    assert not six.writes and not six.touched(SIGN_IN_TABLES)


#: FM-3 measurement (2026-12-27), forms on: 20 queries with no published list, with one
#: and with six (the field lists of all forms are read in one query). Worst case + 2, as PF8.
OPTIONS_LIMIT = 22
