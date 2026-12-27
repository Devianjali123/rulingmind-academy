"""R6 with made-up image records (no image files are written)."""

from __future__ import annotations

import pytest
from django.utils import timezone

from apps.media_library.models import MediaAsset, MediaVersion

from .helpers import class_page, client_for, level, report, section

pytestmark = pytest.mark.django_db


def asset(
    name, *, alt="A made-up description", people=False, binned=False, size=1000, kind="image"
):
    made = MediaAsset.objects.create(
        name=name, alt_text=alt, kind=kind, binned_at=timezone.now() if binned else None
    )
    MediaVersion.objects.create(
        asset=made,
        number=1,
        folder_path=f"test/{made.uid}/1",
        width=400,
        height=300,
        source_format="jpeg",
        source_sha256="0" * 64,
        total_bytes=size,
        files={},
        shows_people=people,
    )
    return made


def get(**params):
    response = report(client_for("viewer"), "media", **params)
    assert response.status_code == 200, response.content
    return response.json()


def test_used_unused_and_binned_images():
    used = asset("Used", size=300)
    asset("Unused", alt="", size=200)
    asset("Binned", binned=True, people=True, size=100)
    asset("Logo", kind="logo", size=50)
    class_page(level(6), sections=[section(1, media_id=used.uid)])

    body = get()
    assert body["counts"] == {
        "total": 3,
        "images": 2,
        "logos": 1,
        "used": 1,
        "unused": 2,
        "binned": 1,
        "missingAlt": 1,
        "showsPeople": 1,
        "storageBytes": 650,
        "currentBytes": 650,
    }
    states = {row["name"]: row["states"] for row in body["images"]}
    assert states["Used"] == ["used"]
    assert states["Unused"] == ["unused", "missing_alt"]
    assert states["Binned"] == ["binned", "shows_people"]  # never counted as unused
    assert {r["name"] for r in get(status="unused")["images"]} == {"Unused", "Logo"}
    assert [r["uses"] for r in get(status="used")["images"]] == [1]


def test_no_images_is_reported_as_none():
    body = get()
    assert body["images"] == [] and body["matching"] == 0
    assert body["counts"]["total"] == 0 and body["counts"]["storageBytes"] == 0
