"""Phase 2D-2: public image delivery.

Synthetic images in a private temporary folder per test, and synthetic
records in the protected test database.
"""

from __future__ import annotations

import copy
import datetime

import pytest
from django.test import Client
from django.utils import timezone

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms import public_views
from apps.cms.tests.helpers import make_page
from apps.cms.tests.test_public_api import (
    DETAILS,
    FOOTER,
    HEADER,
    area_live,
    live,
    make_testimonial,
    page_json,
    with_testimonials,
)
from apps.media_library import services, storage
from apps.media_library.models import MediaAsset, MediaVersion

from .helpers import document_with, picture, send, upload

pytestmark = pytest.mark.django_db

BASE = "/api/public/media"


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def image_url(image: dict, size="medium", version=None) -> str:
    return f"{BASE}/{image['id']}/{version or image['current']['number']}/{size}/"


def an_image(client, **fields) -> dict:
    return upload(
        client, picture((900, 600)), source="own_photo", altText="Synthetic alt", **fields
    )


def page_with(image, path="/test-page", **options):
    return live(make_page(path, content=document_with(image, **options)))


def stored_file(image: dict, name: str) -> bytes:
    version = MediaVersion.objects.get(asset__uid=image["id"], number=image["current"]["number"])
    return storage.path_of(version.folder_path, name).read_bytes()


# --- what is served ------------------------------------------------------------------------------


def test_an_image_on_a_live_page_is_served_as_webp_with_safe_headers(editor):
    image = an_image(editor)
    page_with(image)
    for size in ("thumb", "medium", "large"):
        response = Client().get(image_url(image, size))
        assert response.status_code == 200
        assert response["Content-Type"] == "image/webp"
        # A picture smaller than a size has no copy of it: the next larger one is sent.
        version = MediaVersion.objects.get(asset__uid=image["id"])
        name = next(
            n
            for n in ("thumb", "medium", "large", "full")[
                ("thumb", "medium", "large").index(size) :
            ]
            if n in version.files
        )
        assert b"".join(response.streaming_content) == stored_file(image, name)
        assert response["Cache-Control"] == "public, max-age=0, must-revalidate"
        assert response["X-Content-Type-Options"] == "nosniff"
        assert response["Cross-Origin-Resource-Policy"] == "same-origin"
        assert response["Content-Security-Policy"] == "default-src 'none'; sandbox"
        assert response["X-Robots-Tag"] == "noindex, nofollow"
        assert response["ETag"]
        assert not response.cookies


def test_an_unchanged_image_answers_not_modified_after_the_check(editor):
    image = an_image(editor)
    page = page_with(image)
    first = Client().get(image_url(image))
    again = Client().get(image_url(image), HTTP_IF_NONE_MATCH=first["ETag"])
    assert again.status_code == 304
    page.published_revision = None
    page.save()
    # Never a 304 for an image that may no longer be shown.
    assert Client().get(image_url(image), HTTP_IF_NONE_MATCH=first["ETag"]).status_code == 404


def test_the_page_api_gives_the_public_address_caption_and_credit(editor):
    image = an_image(
        editor, defaultCaption="Synthetic default caption", creditLine="Synthetic credit"
    )
    page_with(image)
    media = page_json("/test-page").json()["content"]["sections"][0]["content"]["image"]["media"]
    assert media["src"] == f"{BASE}/{image['id']}/{image['current']['number']}"
    assert media["caption"] == "Synthetic default caption"
    assert media["credit"] == "Synthetic credit"
    assert media["width"] > 0 and media["height"] > 0
    assert "/api/admin/" not in str(media)


def test_a_caption_for_one_place_wins_over_the_default(editor):
    image = an_image(editor, defaultCaption="Synthetic default caption")
    document = document_with(image)
    document["sections"][0]["content"]["image"]["media"]["caption"] = "Synthetic own caption"
    live(make_page("/test-page", content=document))
    media = page_json("/test-page").json()["content"]["sections"][0]["content"]["image"]["media"]
    assert media["caption"] == "Synthetic own caption"


# --- what is refused -----------------------------------------------------------------------------


def test_an_image_used_only_by_a_draft_is_not_served(editor):
    image = an_image(editor)
    make_page("/test-page", content=document_with(image))
    assert Client().get(image_url(image)).status_code == 404


def test_an_image_in_a_hidden_section_or_on_an_unpublished_page_is_not_served(editor):
    image = an_image(editor)
    document = document_with(image)
    document["sections"][0]["visible"] = False
    live(make_page("/test-page", content=document))
    assert Client().get(image_url(image)).status_code == 404
    page = page_with(image, "/other-page")
    assert Client().get(image_url(image)).status_code == 200
    page.published_revision = None
    page.save()
    assert Client().get(image_url(image)).status_code == 404


def test_only_the_exact_version_the_live_page_uses(editor):
    image = an_image(editor)
    response = send(
        editor,
        f"/api/admin/media/{image['id']}/replace/",
        picture((800, 500), color=(200, 30, 30)),
        lockVersion=image["lockVersion"],
    )
    assert response.status_code == 200, response.content
    page_with(image, version=1)
    assert Client().get(image_url(image, version=1)).status_code == 200
    assert Client().get(image_url(image, version=2)).status_code == 404
    assert Client().get(image_url(image, version=3)).status_code == 404


def test_a_binned_image_is_not_served_and_leaves_the_page(editor):
    image = an_image(editor)
    page_with(image)
    MediaAsset.objects.filter(uid=image["id"]).update(binned_at=timezone.now())
    assert Client().get(image_url(image)).status_code == 404
    assert (
        page_json("/test-page").json()["content"]["sections"][0]["content"]["image"]["media"]
        is None
    )


def test_an_expired_licence_hides_the_image_without_binning_or_deleting_it(editor):
    image = an_image(editor)
    page_with(image)
    yesterday = timezone.localdate() - datetime.timedelta(days=1)
    MediaAsset.objects.filter(uid=image["id"]).update(licence_expires=yesterday)
    assert Client().get(image_url(image)).status_code == 404
    assert (
        page_json("/test-page").json()["content"]["sections"][0]["content"]["image"]["media"]
        is None
    )
    asset = MediaAsset.objects.get(uid=image["id"])
    assert asset.binned_at is None
    assert stored_file(image, "medium")  # the files are still there
    MediaAsset.objects.filter(uid=image["id"]).update(licence_expires=timezone.localdate())
    assert Client().get(image_url(image)).status_code == 200  # valid until the end of that day


@pytest.mark.parametrize(
    "url",
    [
        "/api/public/media/{id}/{n}/full/",
        "/api/public/media/{id}/{n}/original/",
        "/api/public/media/{id}/{n}/square/",
        "/api/public/media/{ID}/{n}/medium/",
        "/api/public/media/{id}x/{n}/medium/",
        "/api/public/media/..%2F..%2Fsettings/{n}/medium/",
        "/api/public/media/{id}/{n}/..%2Fmedium/",
        "/api/public/media/{id}/0/medium/",
        "/api/public/media/{id}/-1/medium/",
        "/api/public/media/{id}/{n}/",
        "/api/public/media/",
    ],
)
def test_other_sizes_and_malformed_addresses_are_not_found(editor, url):
    image = an_image(editor)
    page_with(image)
    n = image["current"]["number"]
    response = Client().get(url.format(id=image["id"], ID=image["id"].upper(), n=n))
    assert response.status_code == 404
    assert response.get("Content-Type", "").startswith("image/") is False


def test_the_private_media_folder_is_not_reachable_from_the_web(editor):
    image = an_image(editor)
    page_with(image)
    version = MediaVersion.objects.get(asset__uid=image["id"])
    for url in (
        f"/media/{version.folder_path}/medium.webp",
        f"/api/media/{version.folder_path}/medium.webp",
    ):
        assert Client().get(url).status_code == 404
    # The Admin Console address still needs a signed-in administrator.
    assert Client().get(f"/api/admin/media/{image['id']}/file/1/medium/").status_code in (401, 403)


def test_the_header_logo_is_served_only_while_published(editor):
    logo = upload(editor, picture((600, 200)), source="own_photo", kind="logo", altText="Logo")
    details = copy.deepcopy(DETAILS)
    details["logos"]["onDark"] = {"media": {"id": logo["id"], "version": 1}}
    area_live("header", copy.deepcopy(HEADER))
    area_live("footer", copy.deepcopy(FOOTER))
    area = area_live("details", copy.deepcopy(DETAILS), draft=details)
    assert Client().get(image_url(logo)).status_code == 404  # only in the draft
    area_live("details", details)
    assert Client().get(image_url(logo)).status_code == 200
    site = Client().get("/api/public/site/").json()
    assert site["details"]["logos"]["onDark"]["media"]["src"] == f"{BASE}/{logo['id']}/1"
    assert area.key == "details"


def test_a_rate_limit_per_client(editor, monkeypatch):
    image = an_image(editor)
    page_with(image)
    monkeypatch.setattr(public_views.MediaRateThrottle, "rate", "2/min")
    client = Client()
    codes = [client.get(image_url(image)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


# --- testimonial photos --------------------------------------------------------------------------


def person_photo(client) -> dict:
    return upload(
        client,
        picture((600, 500), color=(90, 60, 40)),
        name="Person photo",
        showsPeople="true",
        consentConfirmed="true",
        source="own_photo",
        altText="Synthetic person description",
    )


def with_photo(client, **extra):
    image = person_photo(client)
    services.ensure_square(MediaVersion.objects.get(asset__uid=image["id"], number=1))
    t = make_testimonial(photo_media_uid=image["id"], photo_media_version=1, **extra)
    return image, t


def test_the_photo_of_a_testimonial_on_a_live_page_is_served_square_only(editor):
    image, t = with_photo(editor)
    live(make_page("/test-page", content=with_testimonials(t.reference)))
    for size in ("square", "squaresm"):
        assert Client().get(image_url(image, size)).status_code == 200
    assert Client().get(image_url(image, "medium")).status_code == 404
    photo = page_json("/test-page").json()["shared"]["testimonials"]["t1"]["photo"]
    assert photo == {
        "id": image["id"],
        "version": 1,
        "altText": "Synthetic person description",
        "src": f"{BASE}/{image['id']}/1",
    }


def test_withdrawal_unpublishing_and_hiding_stop_the_photo_at_once(editor):
    from apps.testimonials.models import Status, Testimonial

    image, t = with_photo(editor)
    page = live(make_page("/test-page", content=with_testimonials(t.reference)))
    assert Client().get(image_url(image, "square")).status_code == 200
    Testimonial.objects.filter(pk=t.pk).update(status=Status.UNPUBLISHED)
    assert Client().get(image_url(image, "square")).status_code == 404
    Testimonial.objects.filter(pk=t.pk).update(status=Status.PUBLISHED)
    assert Client().get(image_url(image, "square")).status_code == 200
    Testimonial.objects.filter(pk=t.pk).update(
        status=Status.ARCHIVED,
        consent_withdrawn_at=timezone.now(),
        consent_withdrawal_note="Synthetic",
    )
    assert Client().get(image_url(image, "square")).status_code == 404
    assert page_json("/test-page").json()["shared"]["testimonials"] == {}
    assert page.path == "/test-page"


def test_a_photo_is_not_served_for_a_hidden_item_or_a_page_without_the_testimonial(editor):
    image, t = with_photo(editor)
    live(make_page("/test-page", content=with_testimonials(t.reference, hidden=(0,))))
    assert Client().get(image_url(image, "square")).status_code == 404
    make_page("/draft-page", content=with_testimonials(t.reference))
    assert Client().get(image_url(image, "square")).status_code == 404


def test_never_a_photo_of_someone_under_18(editor):
    """The database refuses a photo on an under-18 testimonial; the public
    check also asks for subject_is_minor=False, so neither alone is relied on."""
    from django.db import IntegrityError, transaction

    image, t = with_photo(editor)
    live(make_page("/test-page", content=with_testimonials(t.reference)))
    with pytest.raises(IntegrityError), transaction.atomic():
        type(t).objects.filter(pk=t.pk).update(
            subject_is_minor=True, consent_given_by="parent_guardian"
        )
    assert Client().get(image_url(image, "square")).status_code == 200


def test_an_expired_licence_also_hides_a_testimonial_photo(editor):
    image, t = with_photo(editor)
    live(make_page("/test-page", content=with_testimonials(t.reference)))
    MediaAsset.objects.filter(uid=image["id"]).update(
        licence_expires=timezone.localdate() - datetime.timedelta(days=3)
    )
    assert Client().get(image_url(image, "square")).status_code == 404
    assert page_json("/test-page").json()["shared"]["testimonials"]["t1"]["photo"] is None
