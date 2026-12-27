"""Stage 5-5: Media Library screens, the backend parts they rely on.

A source is required for every new upload (owner decision on 5-3); older
images keep an empty source. Testimonial uses say whether consent was
withdrawn, and the image details count testimonial history entries
separately. Made-up pictures only, in the protected test database and a
temporary media folder. No migration is involved.
"""

from __future__ import annotations

import json

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.media_library.models import MediaAsset

from .helpers import URL, act, detail, picture, send, upload

pytestmark = pytest.mark.django_db

T_BASE = "/api/admin/testimonials/"


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def person_photo(client, **fields) -> dict:
    return upload(
        client,
        picture((600, 600), color=(70, 40, 30)),
        name="Person photo",
        showsPeople="true",
        consentConfirmed="true",
        **fields,
    )


def ref(image: dict) -> dict:
    return {"id": image["id"], "version": image["current"]["number"]}


def make_testimonial(client, **extra) -> dict:
    body = {
        "personName": "Synthetic Hidden Person",
        "nameDisplay": "initials",
        "personRole": "student",
        "text": "Clear lessons every week.",
        **extra,
    }
    response = client.post(T_BASE + "create/", body)
    assert response.status_code == 201, response.content
    return response.json()


# --- A. source required for new uploads ---------------------------------------------------------


@pytest.mark.parametrize("source", [None, ""])
def test_a_new_upload_without_a_source_is_refused(editor, source):
    fields = {} if source is None else {"source": source}
    body = {"rightsConfirmed": "true", "name": "No source", **fields}
    from .helpers import as_file

    body["file"] = as_file(picture())
    response = editor._track(editor.client.post(URL, body, HTTP_X_CSRFTOKEN=editor.token))
    assert response.status_code == 400
    assert "source" in response.json()["fields"]
    assert MediaAsset.objects.count() == 0  # nothing stored


@pytest.mark.parametrize("source", ["own_photo", "staff", "other"])
def test_each_source_is_accepted(editor, source):
    image = upload(editor, source=source)
    assert image["source"] == source and image["sourceRecorded"] is True
    assert image["licensed"] is False


def test_licensed_stock_needs_details_and_evidence_at_upload(editor):
    refused = send(editor, URL, picture(), name="Stock", source="licensed_stock")
    assert refused.status_code == 400
    assert {"licenceDetails", "licenceEvidence"} & set(refused.json()["fields"])
    image = upload(
        editor,
        source="licensed_stock",
        licenceDetails="Synthetic web licence",
        licenceEvidence="Synthetic invoice folder",
        creditLine="Photo: Synthetic Stock",
        licenceExpires="2027-03-01",
    )
    assert image["licensed"] is True and image["creditLine"] == "Photo: Synthetic Stock"


def test_an_older_image_without_a_source_can_still_be_edited(editor):
    image = upload(editor)
    MediaAsset.objects.filter(uid=image["id"]).update(source="")
    image = detail(editor, image)
    changed = editor.patch(
        f"{URL}{image['id']}/", {"lockVersion": image["lockVersion"], "name": "Renamed"}
    )
    assert changed.status_code == 200
    body = changed.json()
    assert body["name"] == "Renamed" and body["source"] == ""  # nothing filled in


def test_replacing_a_picture_keeps_the_source(editor):
    image = upload(editor, source="staff")
    replaced = send(
        editor,
        f"{URL}{image['id']}/replace/",
        picture(color=(5, 9, 200)),
        lockVersion=str(image["lockVersion"]),
    )
    assert replaced.status_code == 200, replaced.content
    assert replaced.json()["image"]["source"] == "staff"


# --- C. kinds ----------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["image", "logo", "banner", "illustration"])
def test_every_kind_can_be_uploaded(editor, kind):
    assert upload(editor, kind=kind)["kind"] == kind


def test_svg_is_still_refused(editor):
    from django.core.files.uploadedfile import SimpleUploadedFile

    svg = SimpleUploadedFile(
        "logo.svg",
        b'<svg xmlns="http://www.w3.org/2000/svg"><circle r="4"/></svg>',
        "image/svg+xml",
    )
    body = {"rightsConfirmed": "true", "name": "Vector", "source": "own_photo", "file": svg}
    response = editor._track(editor.client.post(URL, body, HTTP_X_CSRFTOKEN=editor.token))
    assert response.status_code == 400
    assert MediaAsset.objects.count() == 0


# --- D. testimonial uses -----------------------------------------------------------------------


def test_a_withdrawn_testimonial_use_says_so_without_the_person(editor, admin):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image))
    editor.post(f"{T_BASE}{t['reference']}/withdraw-consent/", {})
    shown = detail(editor, image)
    use = next(u for u in shown["uses"] if u["type"] == "testimonial")
    assert use["reference"] == t["reference"]
    assert use["status"] == "archived" and use["withdrawn"] is True and use["live"] is False
    text = json.dumps(shown)
    assert "Synthetic Hidden Person" not in text and "Clear lessons" not in text
    assert act(admin, shown, "bin").json()["code"] == "in_use"  # still protected


def test_testimonial_history_entries_are_counted_separately(editor):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image))
    shown = detail(editor, image)
    assert shown["olderTestimonialVersions"] == 1  # the "created" history entry
    assert shown["olderPageVersions"] >= shown["olderTestimonialVersions"]
    editor.post(f"{T_BASE}{t['reference']}/edit/", {"lockVersion": t["lockVersion"], "photo": None})
    shown = detail(editor, image)
    # The "edited" entry records the testimonial after the photo was removed.
    assert shown["testimonialUses"] == 0 and shown["olderTestimonialVersions"] == 1


def test_a_page_image_has_no_testimonial_history(editor):
    shown = detail(editor, upload(editor))
    assert shown["olderTestimonialVersions"] == 0 and shown["testimonialUses"] == 0


# --- permissions and audit ---------------------------------------------------------------------


@pytest.mark.parametrize("role", ["viewer", "enquiry_manager"])
def test_viewer_and_enquiry_manager_still_cannot_upload_or_change(role, editor):
    image = upload(editor)
    client = signed_in(make_admin(role))
    assert send(client, URL, picture(color=(3, 3, 3)), name="Nope").status_code == 403
    changed = client.patch(
        f"{URL}{image['id']}/", {"lockVersion": image["lockVersion"], "name": "Nope"}
    )
    assert changed.status_code == 403
    assert act(client, image, "bin").status_code == 403


def test_the_upload_audit_entry_has_no_licence_or_caption_text(editor):
    upload(
        editor,
        source="licensed_stock",
        licenceDetails="Synthetic secret licence words",
        licenceEvidence="Synthetic evidence place",
        defaultCaption="Synthetic caption words",
    )
    events = json.dumps(list(AuditEvent.objects.values()), default=str)
    for words in ("secret licence", "evidence place", "caption words"):
        assert words not in events
