"""Form Field Manager FM-4: the Admin field manager endpoint.

GET /api/admin/cms/forms/<form>/fields/ shows the draft and published field lists
and the rules; PUT saves ONLY the field list to the page draft, through the normal
draft save: Super Admin only (P-A), checked, versioned and audited; nothing is
published. Publishing stays the two-person review with the privacy confirmation.

Synthetic accounts and the six prepared form pages, in the guarded test database.
"""

from __future__ import annotations

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import form_pages
from apps.cms.form_fields import CORE_PARTS, MAX_EXTRA
from apps.cms.form_wording import FORM_FIELDS, FORM_TITLES
from apps.cms.models import Page
from apps.core.tests.query_budget import count

from .helpers import action, approve_all, in_review
from .test_form_pages import website  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db

URL = "/api/admin/cms/forms/{}/fields/"
FORM = "enquiry"


@pytest.fixture
def prepared(website):  # noqa: F811
    """The six complete form pages, as prepared in development (4A-4)."""
    form_pages.apply(form_pages.plan().fingerprint)
    return {page.path: page for page in Page.objects.filter(kind=Page.Kind.FORM)}


def client_for(role: str):
    return signed_in(make_admin(role, f"manager-{role}@example.test"))


@pytest.fixture
def admin():
    return client_for("super_admin")


@pytest.fixture
def other_admin():
    return signed_in(make_admin("super_admin", "manager-second@example.test"))


def core(form=FORM) -> list[dict]:
    return [
        {"id": f"c-{n.replace('_', '-')}", "field": n, "type": "core", "group": CORE_PARTS[form][n]}
        for n in FORM_FIELDS[form]
    ]


def extra(key="x_school", kind="text", label="School name", group="parent", **more):
    if kind in ("text", "textarea"):
        more.setdefault("maxLength", 100)
    return {"id": key.replace("_", "-"), "field": key, "type": kind, "group": group,
            "label": label, **more}  # fmt: skip


def page_of(form=FORM) -> Page:
    page = next(
        p for p in Page.objects.filter(kind=Page.Kind.FORM).order_by("id")
        if any(s.get("content", {}).get("form") == form for s in p.draft_content["sections"])
    )  # fmt: skip
    page.refresh_from_db()
    return page


def put_fields(client, items, form=FORM, lock=None):
    page = page_of(form)
    body = {"lockVersion": page.lock_version if lock is None else lock, "fields": items}
    return client.send("put", URL.format(form), body)


def without_fields(document: dict) -> dict:
    """The document with every form field list taken out."""
    sections = [
        {**s, "content": {k: v for k, v in s["content"].items() if k != "fields"}}
        for s in document["sections"]
    ]
    return {**document, "sections": sections}


# --- reading -----------------------------------------------------------------------------------


def test_super_admin_sees_the_form_as_built_in_code(prepared, admin):
    response = admin.get(URL.format(FORM))
    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["title"] == FORM_TITLES[FORM] and body["mayEdit"] is True
    assert body["draftIsDefault"] is True and body["published"] is None
    assert [i["field"] for i in body["draft"]] == list(FORM_FIELDS[FORM])
    assert all(i["type"] == "core" and i["visible"] for i in body["draft"])
    core_info = {c["field"]: c for c in body["core"]}
    assert core_info["email"]["optional"] is True
    assert core_info["parent_name"]["optional"] is False
    assert core_info["student_class"]["alwaysShown"] is True
    assert core_info["programme"]["alwaysShown"] is True
    assert [p["group"] for p in body["parts"]] == ["parent", "student"]
    assert body["rules"]["maxExtra"] == MAX_EXTRA == 8
    assert body["rules"]["textTotal"] == 1500
    assert body["locked"] == {}


def test_student_enquiry_offers_no_email_or_phone_type(prepared, admin):
    rules = admin.get(URL.format("student-enquiry")).json()["rules"]
    kinds = [t["value"] for t in rules["types"]]
    assert "email" not in kinds and "phone" not in kinds
    assert rules["studentContactHelp"]


@pytest.mark.parametrize(("role", "may_edit"), [("publisher", False), ("editor", False),
                                                ("viewer", False)])  # fmt: skip
def test_other_cms_roles_only_read(prepared, role, may_edit):
    response = client_for(role).get(URL.format(FORM))
    assert response.status_code == 200
    assert response.json()["mayEdit"] is may_edit


def test_enquiry_manager_has_no_access(prepared):
    client = client_for("enquiry_manager")
    assert client.get(URL.format(FORM)).status_code == 403
    assert put_fields(client, core()).status_code == 403


def test_signed_out_and_unknown_forms(prepared, admin):
    from django.test import Client

    assert Client().get(URL.format(FORM)).status_code in (401, 403)
    assert admin.get(URL.format("no-such-form")).status_code == 404


# --- saving ------------------------------------------------------------------------------------


def test_super_admin_saves_only_the_field_list_to_the_draft(prepared, admin):
    page = page_of()
    before = page.draft_content
    published_before = page.published_revision_id
    items = [*core(), extra()]
    response = put_fields(admin, items)
    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["saved"] is True and body["draftIsDefault"] is False
    assert [i["field"] for i in body["draft"]] == [i["field"] for i in items]
    page.refresh_from_db()
    assert page.published_revision_id == published_before  # nothing published
    # Everything else of the page is as before (wording approval may be withdrawn).
    after = without_fields(page.draft_content)
    for old, new in zip(without_fields(before)["sections"], after["sections"], strict=True):
        assert old["content"] == new["content"]
    event = AuditEvent.objects.filter(action=actions.CONTENT_SAVED).latest("id")
    assert "form-fields" in event.changed_fields
    assert "School name" not in str(event.changed_fields)


def test_saving_the_same_list_again_changes_nothing(prepared, admin):
    assert put_fields(admin, [*core(), extra()]).status_code == 200
    response = put_fields(admin, [*core(), extra()])
    assert response.status_code == 200 and response.json()["saved"] is False


@pytest.mark.parametrize("role", ["publisher", "editor"])
def test_only_a_super_admin_may_change_fields(prepared, role):
    page = page_of()
    before = page.draft_content
    response = put_fields(client_for(role), [*core(), extra()])
    assert response.status_code == 403
    assert response.json()["code"] == "form_fields_super_admin"
    assert AuditEvent.objects.filter(action=actions.FORM_FIELDS_REFUSED).exists()
    page.refresh_from_db()
    assert page.draft_content == before


def test_viewer_cannot_save(prepared):
    assert put_fields(client_for("viewer"), [*core(), extra()]).status_code == 403


def test_the_rules_are_checked_on_save(prepared, admin):
    page = page_of()
    before = page.draft_content
    nine = [extra(f"x_f{n}", label=f"Field {n}", maxLength=10) for n in range(MAX_EXTRA + 1)]
    response = put_fields(admin, [*core(), *nine])
    assert response.status_code == 400
    messages = [e["message"] for e in response.json()["errors"]]
    assert any("at most 8 additional fields" in m for m in messages)
    assert all(e["path"].startswith("sections[") for e in response.json()["errors"])
    page.refresh_from_db()
    assert page.draft_content == before


def test_blocked_information_is_refused(prepared, admin):
    response = put_fields(admin, [*core(), extra("x_dob", label="Date of birth")])
    assert response.status_code == 400


def test_a_stale_version_is_refused(prepared, admin):
    page = page_of()
    response = put_fields(admin, [*core(), extra()], lock=page.lock_version - 1)
    assert response.status_code == 409


def test_a_bad_request_is_refused(prepared, admin):
    page = page_of()
    body = {"lockVersion": page.lock_version, "fields": "x"}
    response = admin.send("put", URL.format(FORM), body)
    assert response.status_code == 400


def test_saving_takes_a_page_out_of_review(prepared, admin):
    in_review(page_of())
    assert put_fields(admin, [*core(), extra()]).status_code == 200
    assert page_of().review_state == Page.Review.NONE


# --- publishing stays the two-person review ----------------------------------------------------


def test_publish_needs_a_second_person_and_the_privacy_confirmation(prepared, admin, other_admin):
    items = [*core(), extra()]
    assert put_fields(admin, items).status_code == 200
    page = page_of()
    approve_all(page)
    in_review(page)
    assert action(admin, page, "publish", privacyConfirmed=True).status_code == 403  # own changes
    response = action(other_admin, page, "publish")
    assert response.status_code == 409
    assert response.json()["code"] == "privacy_confirmation_required"
    assert action(other_admin, page, "publish", privacyConfirmed=True).status_code == 200

    body = admin.get(URL.format(FORM)).json()
    assert [i["field"] for i in body["published"]] == [i["field"] for i in items]
    assert body["locked"] == {"x_school": {"type": "text", "choices": []}}
    # A published field cannot be removed or change its type; it may be switched off.
    assert put_fields(admin, core()).status_code == 400
    assert put_fields(admin, [*core(), extra(kind="textarea")]).status_code == 400
    assert put_fields(admin, [*core(), extra(visible=False)]).status_code == 200


# --- query budget ------------------------------------------------------------------------------


def test_reading_stays_within_budget(prepared, admin):
    """FM-4 measurement (2026-12-27): reading a form's field list; worst case + 2."""
    first = count(admin, URL.format(FORM))
    assert put_fields(admin, [*core(), extra(), extra("x_two", label="Second")]).status_code == 200
    more = count(admin, URL.format(FORM))
    assert first.status == more.status == 200
    assert more.queries == first.queries  # no growth with more fields
    assert more.queries <= READ_LIMIT
    assert not more.writes


#: Measured 6 queries with the code list and with a saved list of two additional fields.
READ_LIMIT = 8
