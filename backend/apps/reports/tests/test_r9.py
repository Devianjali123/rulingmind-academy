"""R9: testimonials and consent (Stage 5-6).

Synthetic testimonials in the guarded test database only. The report must
count correctly, follow the roles, and never carry a name, the words or a
consent detail, on screen, in the CSV file or in the print view.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms.models import Page, checksum
from apps.media_library.tests.helpers import make_live
from apps.testimonials.models import Status, Testimonial

from .helpers import ROLES, URL, client_for

pytestmark = pytest.mark.django_db

KEY = "testimonials-consent"
NAME = "Synthetic Person Example"
TEXT = "Synthetic words about clear and patient weekly lessons."
PRIVATE = (
    NAME,
    "S. P. E.",
    TEXT,
    "Synthetic Consent Giver",
    "Synthetic proof folder 4K",
    "Synthetic scope 9Z",
    "Synthetic withdrawal note",
    "A synthetic label",
)
CONSENT = {
    "consent_given_by": "self",
    "consent_giver_name": "Synthetic Consent Giver",
    "consent_date": "2026-12-01",
    "consent_method": "email",
    "consent_proof_reference": "Synthetic proof folder 4K",
    "consent_scope": "Synthetic scope 9Z",
}


def make(status=Status.DRAFT, *, consent=True, withdrawn=False, **extra) -> Testimonial:
    fields = {
        "person_name": NAME,
        "name_display": "initials",
        "person_role": "student",
        "text": TEXT,
        "status": Status.ARCHIVED if withdrawn else status,
        **(CONSENT if consent else {}),
        **extra,
    }
    if fields["status"] == Status.PUBLISHED:
        fields["published_at"] = timezone.now()
    if withdrawn:
        fields["consent_withdrawn_at"] = timezone.now()
        fields["consent_withdrawal_note"] = "Synthetic withdrawal note"
    return Testimonial.objects.create(**fields)


def on_page(*references, path="/r9-page", live=False) -> Page:
    content = {
        "seo": {"title": "R9", "description": ""},
        "breadcrumbs": [],
        "sections": [
            {
                "id": "voices",
                "type": "testimonials",
                "visible": True,
                "wording": "approved",
                "settings": {"layout": "cards"},
                "content": {
                    "testimonials": [
                        {"id": f"t{n}", "visible": True, "testimonial": r}
                        for n, r in enumerate(references)
                    ]
                },
            }
        ],
    }
    page = Page.objects.create(
        path=path,
        kind="standard",
        title="R9",
        draft_content=content,
        draft_checksum=checksum(content),
    )
    if live:
        make_live(page)
    return page


def get(role="super_admin", **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client_for(role).get(f"{URL}{KEY}/" + (f"?{query}" if query else ""))


def export(role, kind="csv", **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client_for(role).send(
        "post", f"{URL}{KEY}/export/" + (f"?{query}" if query else ""), {"format": kind}
    )


# --- who may open it --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "code"),
    [
        ("super_admin", 200),
        ("publisher", 200),
        ("editor", 200),
        ("viewer", 200),
        ("enquiry_manager", 403),
    ],
)
def test_who_may_open_r9(role, code):
    assert get(role).status_code == code
    listed = {r["key"] for r in client_for(role).get(URL).json()["results"]}
    assert (KEY in listed) is (code == 200)


def test_a_refusal_is_in_the_audit_log():
    before = AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count()
    response = get("enquiry_manager")
    assert response.status_code == 403 and response.json()["code"] == "forbidden"
    assert AuditEvent.objects.filter(action=actions.ACCESS_DENIED).count() == before + 1


@pytest.mark.parametrize(
    ("role", "code"),
    [
        ("super_admin", 200),
        ("publisher", 200),
        ("editor", 403),
        ("viewer", 403),
        ("enquiry_manager", 403),
    ],
)
def test_only_a_super_admin_or_publisher_may_export(role, code):
    make()
    assert export(role).status_code == code
    assert export(role, "print").status_code == code


# --- the counts -------------------------------------------------------------------------------


def test_an_empty_report_counts_zero():
    body = get().json()
    c = body["counts"]
    assert c["total"] == 0 and all(n == 0 for n in c["byStatus"].values())
    assert c["photos"] == {"total": 0, "shown": 0, "notShown": 0, "protected": 0, "problem": 0}
    assert body["testimonials"] == [] and body["reviewReminderDays"] == 30


def test_counts_by_status_consent_review_claims_and_requirements():
    today = timezone.localdate()
    published = make(Status.PUBLISHED, consent_review_date=today + timedelta(days=10))
    make(Status.DRAFT, consent=False)  # nothing about consent yet
    make(Status.IN_REVIEW, consent_review_date=today - timedelta(days=1))  # overdue
    make(Status.UNPUBLISHED, subject_is_minor=True, consent_given_by="")  # under 18
    make(Status.DRAFT, text="I came first in class this year.")  # possible claim
    make(withdrawn=True, consent_review_date=today)  # archived: no reminder
    make(Status.ARCHIVED, consent_review_date=today + timedelta(days=90))
    on_page(published.reference, live=True)
    c = get().json()["counts"]
    assert c["total"] == 7
    assert c["byStatus"] == {
        "draft": 2,
        "in_review": 1,
        "published": 1,
        "unpublished": 1,
        "archived": 2,
    }
    assert (c["consentComplete"], c["consentIncomplete"], c["consentWithdrawn"]) == (4, 2, 1)
    assert (c["reviewDue"], c["reviewOverdue"]) == (2, 1)
    assert c["possibleClaims"] == 1
    assert c["notYetPublished"] == 4
    assert c["missing"]["consentGivenBy"] == 2  # the draft without consent and the minor
    assert c["missing"]["consentProofReference"] == 1
    assert c["missing"]["guardianConsent"] == 1
    assert c["missing"]["claimExplanation"] == 1
    assert c["readyToPublish"] == 2  # in review, and the flagged draft (explained when publishing)
    assert c["pages"] == {"testimonialsOnPages": 1, "onLivePages": 1, "onPagesNotShown": 0}


def test_pages_that_still_name_a_testimonial_that_is_no_longer_shown():
    shown = make(Status.PUBLISHED)
    gone = make(withdrawn=True)
    hidden = make(Status.UNPUBLISHED)
    on_page(shown.reference, gone.reference, live=True)
    on_page(hidden.reference, path="/r9-draft")
    body = get().json()
    assert body["counts"]["pages"] == {
        "testimonialsOnPages": 3,
        "onLivePages": 2,
        "onPagesNotShown": 2,
    }
    rows = {r["reference"]: r for r in body["testimonials"]}
    assert rows[shown.reference]["shownNow"] and rows[shown.reference]["livePages"] == 1
    assert not rows[gone.reference]["shownNow"] and rows[gone.reference]["livePages"] == 1
    assert rows[hidden.reference]["pages"] == 1 and rows[hidden.reference]["livePages"] == 0


def test_photo_usage_shown_not_shown_protected_and_problem(monkeypatch):
    from apps.reports import testimonials as r9

    uid = "a" * 32
    make(Status.PUBLISHED, photo_media_uid=uid, photo_media_version=1)
    make(Status.DRAFT, photo_media_uid=uid, photo_media_version=1)
    make(withdrawn=True, photo_media_uid=uid, photo_media_version=1)
    make(Status.ARCHIVED, photo_media_uid=uid, photo_media_version=1)
    make(Status.PUBLISHED)
    monkeypatch.setattr(r9, "testimonial_photo_problem", lambda *_: (None, object()))
    photos = get().json()["counts"]["photos"]
    assert photos == {"total": 4, "shown": 1, "notShown": 1, "protected": 2, "problem": 0}
    monkeypatch.setattr(r9, "testimonial_photo_problem", lambda *_: ("gone", None))
    photos = get().json()["counts"]["photos"]
    assert photos == {"total": 4, "shown": 0, "notShown": 0, "protected": 2, "problem": 2}


def test_status_and_flag_filters():
    make(Status.PUBLISHED)
    make(Status.DRAFT, consent=False)
    make(withdrawn=True)
    assert get(status="published").json()["matching"] == 1
    assert get(status="consent_incomplete").json()["matching"] == 1
    assert get(status="consent_withdrawn").json()["matching"] == 1
    body = get(status="nonsense").json()
    assert body["matching"] == 3 and body["filters"] == {}


# --- privacy ------------------------------------------------------------------------------------


def test_no_names_words_or_consent_details_anywhere():
    t = make(Status.PUBLISHED, name_display="anonymous", display_label="A synthetic label")
    make(withdrawn=True)
    on_page(t.reference, live=True)
    screen = get().json()
    printed = export("publisher", "print").json()
    csv_text = export("super_admin").content.decode("utf-8-sig")
    for found in (json.dumps(screen), json.dumps(printed), csv_text):
        assert not any(secret in found for secret in PRIVATE)
    row = screen["testimonials"][0]
    assert set(row) == {
        "reference",
        "status",
        "states",
        "reviewOverdue",
        "photo",
        "missing",
        "pages",
        "livePages",
        "shownNow",
        "updatedAt",
    }


def test_the_csv_and_print_view_carry_the_same_rows_in_words():
    make(Status.UNPUBLISHED, subject_is_minor=True, consent_given_by="")
    response = export("super_admin", status="unpublished")
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[0][:2] == ["Reference", "Status"]
    assert rows[1][1] == "Unpublished"
    assert "Who gave consent" in rows[1][4] and "Parent or guardian consent" in rows[1][4]
    printed = export("publisher", "print", status="unpublished").json()
    assert [[str(c) for c in r] for r in printed["rows"]] == rows[1:]
    assert printed["filterWords"] == [{"name": "Status", "value": "Unpublished"}]
    event = AuditEvent.objects.filter(action=actions.REPORT_PRINTED).latest("id")
    assert event.target_id == KEY and "filter:status" in event.changed_fields
    assert "unpublished" not in json.dumps(event.changed_fields)


def test_opening_the_report_changes_nothing():
    t = make(Status.PUBLISHED)
    for role in ROLES[:4]:
        client_for(role)  # signing in is itself recorded, before the count
    before = list(Testimonial.objects.values())
    events = AuditEvent.objects.count()
    for role in ROLES[:4]:
        get(role)
    assert list(Testimonial.objects.values()) == before
    assert AuditEvent.objects.count() == events
    assert Testimonial.objects.get(pk=t.pk).lock_version == 1
