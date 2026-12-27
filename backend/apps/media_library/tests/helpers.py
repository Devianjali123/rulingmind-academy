"""Made-up pictures and shortcuts for Media Library tests."""

from __future__ import annotations

import io

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.cms.models import Page, PageRevision, checksum

URL = "/api/admin/media/"


def picture(size=(400, 300), color=(16, 38, 77), fmt="JPEG", mode="RGB", **options) -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, fmt, **options)
    return out.getvalue()


def gradient(size=(3000, 2000), fmt="JPEG", **options) -> bytes:
    out = io.BytesIO()
    Image.radial_gradient("L").resize(size).convert("RGB").save(out, fmt, **options)
    return out.getvalue()


def as_file(data: bytes, name="photo.jpg", content_type="image/jpeg") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, data, content_type)


def send(client, url, data: bytes | None = None, **fields):
    """A multipart request, as the browser sends it."""
    # New uploads need a source (Stage 5-5); tests about a missing source pass source="".
    body = {"rightsConfirmed": "true", **({"source": "own_photo"} if url == URL else {}), **fields}
    if data is not None:
        body["file"] = as_file(data)
    return client._track(client.client.post(url, body, HTTP_X_CSRFTOKEN=client.token))


def upload(client, data: bytes | None = None, *, name="Test image", **fields) -> dict:
    response = send(client, URL, data or picture(), name=name, **fields)
    assert response.status_code == 201, response.content
    return response.json()


def act(client, image: dict, action: str, **data):
    return client.post(
        f"{URL}{image['id']}/{action}/", {"lockVersion": image["lockVersion"], **data}
    )


def detail(client, image: dict) -> dict:
    return client.get(f"{URL}{image['id']}/").json()


def document_with(*images: dict, version: int | None = None) -> dict:
    """A valid page whose text sections show the images."""
    return {
        "seo": {"title": "Test page", "description": ""},
        "breadcrumbs": [],
        "sections": [
            {
                "id": f"part-{n}",
                "type": "text_block",
                "visible": True,
                "wording": "draft",
                "content": {
                    "heading": f"Part {n}",
                    "body": [{"type": "paragraph", "children": [{"text": "Words"}]}],
                    "image": {
                        "illustration": "",
                        "alt": "A description",
                        "media": {
                            "id": image["id"],
                            "version": version or image["current"]["number"],
                        },
                    },
                },
            }
            for n, image in enumerate(images)
        ],
    }


def media_of(page: Page) -> list[dict]:
    page.refresh_from_db()
    return [s["content"]["image"].get("media") for s in page.draft_content["sections"]]


def make_live(page: Page) -> PageRevision:
    """As if the page had been published with its present draft."""
    page.refresh_from_db()
    top = page.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    page.published_revision = PageRevision.objects.create(
        page=page,
        number=top + 1,
        kind=PageRevision.Kind.PUBLISH,
        content=page.draft_content,
        checksum=checksum(page.draft_content),
    )
    page.save()
    return page.published_revision
