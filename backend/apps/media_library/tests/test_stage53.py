"""Stage 5-3: Media Library additions (owner decisions M1-M5).

Source and licence details, default and per-place captions, the Banner and
Illustration kinds, testimonial photos (usage, protection, size, square crop)
and upload safety. Made-up pictures only, in the protected test database and
a temporary media folder.
"""

from __future__ import annotations

import hashlib
import io
import json

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from PIL import Image

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.tests.helpers import make_page, save
from apps.media_library import storage
from apps.media_library.models import MediaAsset, MediaVersion
from apps.testimonials.models import Testimonial

from .helpers import URL, act, detail, document_with, media_of, picture, send, upload

pytestmark = pytest.mark.django_db

T_BASE = "/api/admin/testimonials/"


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def person_photo(client, size=(600, 500), color=(90, 60, 40), **fields) -> dict:
    return upload(
        client,
        picture(size, color=color),
        name="Person photo",
        showsPeople="true",
        consentConfirmed="true",
        source="own_photo",
        **fields,
    )


def ref(image: dict) -> dict:
    return {"id": image["id"], "version": image["current"]["number"]}


def make_testimonial(client, **extra):
    body = {
        "personName": "Synthetic Person",
        "nameDisplay": "initials",
        "personRole": "student",
        "text": "Clear lessons every week.",
        **extra,
    }
    return client.post(T_BASE + "create/", body)


# --- M1: source and licence --------------------------------------------------------------------


def test_source_licence_credit_and_expiry_are_recorded(editor):
    image = upload(
        editor,
        source="licensed_stock",
        licenceDetails="Standard stock licence, web use",
        licenceEvidence="Invoice folder 2026",
        creditLine="Photo: Synthetic Stock",
        licenceExpires="2027-01-10",
    )
    assert image["source"] == "licensed_stock" and image["licensed"] is True
    assert image["creditLine"] == "Photo: Synthetic Stock"
    assert image["licenceExpires"] == "2027-01-10"


@pytest.mark.parametrize(
    "fields",
    [
        {"source": "licensed_stock"},
        {"source": "licensed_stock", "licenceDetails": "Some licence"},
        {"source": "licensed_stock", "licenceEvidence": "Invoice"},
    ],
)
def test_nothing_is_called_licensed_without_details_and_evidence(editor, fields):
    response = send(editor, URL, picture(), name="Stock", **fields)
    assert response.status_code == 400
    assert MediaAsset.objects.count() == 0


def test_the_database_refuses_licensed_stock_without_evidence(editor):
    image = upload(editor)
    with pytest.raises(IntegrityError), transaction.atomic():
        MediaAsset.objects.filter(uid=image["id"]).update(source="licensed_stock")


def test_licence_details_can_be_edited_but_not_emptied_for_licensed_stock(editor):
    image = upload(
        editor, source="licensed_stock", licenceDetails="Licence", licenceEvidence="Invoice"
    )
    refused = editor.patch(
        f"{URL}{image['id']}/", {"lockVersion": image["lockVersion"], "licenceEvidence": ""}
    )
    assert refused.status_code == 400 and "licenceEvidence" in refused.json()["fields"]
    changed = editor.patch(
        f"{URL}{image['id']}/",
        {"lockVersion": image["lockVersion"], "source": "staff", "licenceEvidence": ""},
    )
    assert changed.status_code == 200 and changed.json()["licensed"] is False


def test_images_from_before_stage_5_3_show_source_not_recorded(editor):
    image = upload(editor)
    # Uploads now need a source (Stage 5-5); an older image has none.
    MediaAsset.objects.filter(uid=image["id"]).update(source="")
    image = detail(editor, image)
    assert image["source"] == "" and image["sourceRecorded"] is False
    assert image["licensed"] is False


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"source": "found_online"}, "source"),
        ({"licenceExpires": "10/01/2027"}, "licenceExpires"),
        ({"licenceExpires": "2027-02-30"}, "licenceExpires"),
        ({"creditLine": "x" * 201}, "creditLine"),
        ({"defaultCaption": "x" * 301}, "defaultCaption"),
    ],
)
def test_bad_details_are_refused(editor, fields, field):
    response = send(editor, URL, picture(), name="Bad", **fields)
    assert response.status_code == 400 and field in response.json()["fields"]


def test_source_and_licence_reminder_filters(editor):
    upload(editor, picture(color=(1, 1, 1)), name="Old")
    MediaAsset.objects.filter(name="Old").update(source="")  # as uploaded before Stage 5-3
    upload(
        editor,
        picture(color=(2, 2, 2)),
        name="Ending",
        source="licensed_stock",
        licenceDetails="Licence",
        licenceEvidence="Invoice",
        licenceExpires="2020-01-01",
    )
    names = lambda q: [r["name"] for r in editor.get(f"{URL}?{q}").json()["results"]]  # noqa: E731
    assert names("source=none") == ["Old"]
    assert names("source=licensed_stock") == ["Ending"]
    assert names("licence=expiring") == ["Ending"]
    row = editor.get(f"{URL}?licence=expiring").json()["results"][0]
    assert row["licenceExpiring"] is True  # a reminder only: still in the library
    assert MediaAsset.objects.get(name="Ending").binned_at is None


# --- M2: captions ------------------------------------------------------------------------------


def test_default_caption_and_a_per_place_caption_that_does_not_overwrite_it(editor):
    image = upload(editor, defaultCaption="Our classroom")
    page = make_page()
    document = document_with(image)
    document["sections"][0]["content"]["image"]["media"]["caption"] = "  Class 9   revision  "
    assert save(editor, page, document).status_code == 200
    assert media_of(page)[0]["caption"] == "Class 9 revision"  # cleaned, kept on the page
    assert detail(editor, image)["defaultCaption"] == "Our classroom"  # unchanged


def test_a_bad_per_place_caption_is_refused(editor):
    image = upload(editor)
    page = make_page()
    for caption in ("x" * 301, 42):
        document = document_with(image)
        document["sections"][0]["content"]["image"]["media"]["caption"] = caption
        assert save(editor, page, document).status_code == 400


def test_replacing_keeps_the_per_place_caption(editor):
    image = upload(editor)
    page = make_page()
    document = document_with(image)
    document["sections"][0]["content"]["image"]["media"]["caption"] = "Kept"
    save(editor, page, document)
    page.refresh_from_db()
    response = send(
        editor,
        f"{URL}{image['id']}/replace/",
        picture(color=(200, 0, 0)),
        lockVersion=image["lockVersion"],
        pages=json.dumps([{"id": page.pk, "lockVersion": page.lock_version}]),
    )
    assert response.status_code == 200, response.content
    assert media_of(page)[0] == {"id": image["id"], "version": 2, "caption": "Kept"}


def test_caption_for_prefers_the_place():
    from apps.media_library.references import caption_for

    asset = MediaAsset(default_caption="Default")
    assert caption_for({"id": "x", "version": 1, "caption": "Here"}, asset) == "Here"
    assert caption_for({"id": "x", "version": 1}, asset) == "Default"


# --- M3: kinds ---------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["image", "logo", "banner", "illustration"])
def test_all_four_kinds_can_be_uploaded_and_filtered(editor, kind):
    image = upload(editor, kind=kind)
    assert image["kind"] == kind
    assert [r["id"] for r in editor.get(f"{URL}?kind={kind}").json()["results"]] == [image["id"]]


def test_an_unknown_kind_is_refused(editor):
    assert send(editor, URL, picture(), name="X", kind="poster").status_code == 400


@pytest.mark.parametrize(
    ("data", "name"),
    [
        (b"<svg xmlns='http://www.w3.org/2000/svg'><rect/></svg>", "banner.svg"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "a.png"),
        (b"<html><script>alert(1)</script></html>", "photo.jpg"),
        (b"\xff\xd8\xff\xe0 cut short", "photo.jpg"),
        (b"GIF89a" + b"\x00" * 40, "illustration.webp"),
    ],
    ids=["svg", "svg-as-png", "html-as-jpg", "damaged-jpeg", "gif-as-webp"],
)
def test_svg_disguised_and_damaged_files_are_refused_for_new_kinds(editor, data, name):
    from django.core.files.uploadedfile import SimpleUploadedFile

    for kind in ("banner", "illustration"):
        response = editor._track(
            editor.client.post(
                URL,
                {
                    "rightsConfirmed": "true",
                    "name": "Bad",
                    "kind": kind,
                    "file": SimpleUploadedFile(name, data, "image/png"),
                },
                HTTP_X_CSRFTOKEN=editor.token,
            )
        )
        assert response.status_code == 400, (kind, name)
    assert MediaAsset.objects.count() == 0


def test_oversized_files_are_refused(editor, settings):
    settings.MEDIA_LIBRARY = {**settings.MEDIA_LIBRARY, "MAX_BYTES": 1000}
    response = send(editor, URL, picture((900, 900)), name="Big", kind="banner")
    assert response.status_code == 400 and "MB or less" in response.json()["fields"]["file"][0]


# --- M4/M5: testimonial photos -----------------------------------------------------------------


def test_a_testimonial_photo_is_accepted_and_square_crops_are_made(editor):
    image = person_photo(editor, size=(900, 600))
    version = MediaVersion.objects.get()
    before = {
        size: hashlib.sha256(storage.path_of(version.folder_path, size).read_bytes()).hexdigest()
        for size in version.files
    }
    response = make_testimonial(editor, photo=ref(image))
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["photo"]["id"] == image["id"] and body["photo"]["width"] == 900
    square = editor.get(body["photo"]["files"]["square"])
    assert square.status_code == 200 and square["Content-Type"] == "image/webp"
    with Image.open(io.BytesIO(b"".join(square.streaming_content))) as made:
        assert made.size == (600, 600)
    small = editor.get(body["photo"]["files"]["squareSmall"])
    with Image.open(io.BytesIO(b"".join(small.streaming_content))) as made:
        assert made.size == (320, 320)
    after = {
        size: hashlib.sha256(storage.path_of(version.folder_path, size).read_bytes()).hexdigest()
        for size in version.files
    }
    assert after == before  # the original copies are kept unchanged
    call_command("media_check", verbosity=0)  # still complete and undamaged


@pytest.mark.parametrize(
    ("make", "words"),
    [
        (lambda c: person_photo(c, size=(399, 800)), "at least 400"),
        (lambda c: upload(c, picture((800, 800)), name="No people"), "not marked as showing"),
        (
            lambda c: upload(
                c,
                picture((800, 800)),
                name="Logo",
                kind="logo",
                showsPeople="true",
                consentConfirmed="true",
            ),
            "marked as an image",
        ),
    ],
    ids=["too-small", "no-people-consent", "logo"],
)
def test_unsuitable_photos_are_refused(editor, make, words):
    image = make(editor)
    response = make_testimonial(editor, photo=ref(image))
    assert response.status_code == 400 and words in response.json()["fields"]["photo"][0]
    assert Testimonial.objects.count() == 0


def test_a_photo_in_the_recycle_bin_or_unknown_is_refused(editor, admin):
    image = person_photo(editor)
    act(admin, image, "bin")
    assert make_testimonial(editor, photo=ref(image)).status_code == 400
    assert make_testimonial(editor, photo={"id": "f" * 32, "version": 1}).status_code == 400
    assert make_testimonial(editor, photo={"id": image["id"]}).status_code == 400


def test_no_photo_for_anyone_under_18(editor):
    image = person_photo(editor)
    refused = make_testimonial(
        editor, photo=ref(image), subjectIsMinor=True, consentGivenBy="parent_guardian"
    )
    assert refused.status_code == 400 and "under 18" in refused.json()["fields"]["photo"][0]
    t = make_testimonial(editor, photo=ref(image)).json()
    later = editor.post(
        f"{T_BASE}{t['reference']}/edit/",
        {"lockVersion": t["lockVersion"], "subjectIsMinor": True},
    )
    assert later.status_code == 400 and "photo" in later.json()["fields"]


def test_a_photo_in_use_by_a_testimonial_cannot_go_to_the_bin(editor, admin):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image)).json()
    shown = detail(editor, image)
    assert shown["testimonialUses"] == 1
    use = next(u for u in shown["uses"] if u["type"] == "testimonial")
    assert use == {
        "type": "testimonial",
        "reference": t["reference"],
        "title": f"Testimonial {t['reference']}",
        "status": "draft",
        "version": 1,
        "live": False,
        "withdrawn": False,
    }
    assert "Synthetic" not in json.dumps(shown)  # the reference only, never the person
    assert act(admin, shown, "bin").json()["code"] == "in_use"
    ids = [r["id"] for r in editor.get(f"{URL}?use=testimonial").json()["results"]]
    assert ids == [image["id"]]


def test_archived_and_withdrawn_testimonials_still_protect_their_photo(editor, admin):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image)).json()
    editor.post(f"{T_BASE}{t['reference']}/withdraw-consent/", {})
    assert Testimonial.objects.get().status == "archived"
    assert act(admin, detail(editor, image), "bin").json()["code"] == "in_use"


def test_testimonial_history_protects_a_photo_from_permanent_deletion(editor, admin):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image)).json()
    removed = editor.post(
        f"{T_BASE}{t['reference']}/edit/", {"lockVersion": t["lockVersion"], "photo": None}
    )
    assert removed.status_code == 200 and removed.json()["photo"] is None
    shown = detail(editor, image)
    assert shown["testimonialUses"] == 0 and shown["olderPageVersions"] >= 1
    act(admin, shown, "bin")
    refused = act(admin, detail(editor, image), "purge")
    assert refused.json()["code"] == "in_history"
    assert MediaAsset.objects.filter(uid=image["id"]).exists()


def test_restoring_an_older_testimonial_version_brings_back_its_photo(editor):
    image = person_photo(editor)
    t = make_testimonial(editor, photo=ref(image)).json()
    t = editor.post(
        f"{T_BASE}{t['reference']}/edit/", {"lockVersion": t["lockVersion"], "photo": None}
    ).json()
    back = editor.post(
        f"{T_BASE}{t['reference']}/history/1/restore/", {"lockVersion": t["lockVersion"]}
    )
    assert back.status_code == 200 and back.json()["photo"]["id"] == image["id"]


def test_square_crop_of_a_missing_file_is_reported(editor):
    image = person_photo(editor)
    version = MediaVersion.objects.get()
    storage.remove(version.folder_path)
    response = editor.get(f"{URL}{image['id']}/file/1/square/")
    assert response.status_code == 404


def test_a_viewer_can_see_squares_but_an_enquiry_manager_cannot(editor):
    image = person_photo(editor)
    viewer = signed_in(make_admin("viewer", "viewer@example.test"))
    assert viewer.get(f"{URL}{image['id']}/file/1/square/").status_code == 200
    manager = signed_in(make_admin("enquiry_manager", "em@example.test"))
    assert manager.get(f"{URL}{image['id']}/file/1/square/").status_code == 403


def test_squares_are_never_public():
    from apps.adminconsole.tests.helpers import AdminClient

    assert AdminClient().get(f"{URL}{'a' * 32}/file/1/square/").status_code == 401


# --- migration ---------------------------------------------------------------------------------


def _columns() -> set[str]:
    with connection.cursor() as cursor:
        return {
            c.name
            for c in connection.introspection.get_table_description(cursor, "media_mediaasset")
        }


NEW_COLUMNS = {
    "source",
    "licence_details",
    "licence_evidence",
    "credit_line",
    "licence_expires",
    "default_caption",
}


@pytest.mark.django_db(transaction=True)
def test_media_0003_rolls_back_only_when_nothing_would_be_lost():
    call_command("migrate", "accounts", "0002", verbosity=0)
    call_command("migrate", verbosity=0)
    try:
        MediaAsset.objects.create(name="Plain")
        call_command("migrate", "media", "0002", verbosity=0)  # nothing to lose
        assert not NEW_COLUMNS & _columns()
        call_command("migrate", "media", verbosity=0)
        assert NEW_COLUMNS <= _columns()
        MediaAsset.objects.create(name="Banner", kind="banner")
        with pytest.raises(RuntimeError, match="media.0003 rollback stopped"):
            call_command("migrate", "media", "0002", verbosity=0)
        assert NEW_COLUMNS <= _columns()  # nothing changed
        assert MediaAsset.objects.filter(kind="banner").exists()
    finally:
        MediaAsset.objects.all().delete()
        call_command("migrate", verbosity=0)
    assert NEW_COLUMNS <= _columns()
