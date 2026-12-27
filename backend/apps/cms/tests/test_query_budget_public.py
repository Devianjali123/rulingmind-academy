"""Query budgets of the public website API (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.
Strict for every public request: no database write, no sign-in or session table, and a
malformed page address costs no query at all.

The two growing limits below (testimonial photos) protect today's behaviour only; they do
not approve that pattern as optimal.
"""

import pytest
from django.test import Client

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.models import Page
from apps.cms.tests.helpers import make_page, valid_document
from apps.cms.tests.test_public_api import live, make_testimonial, with_testimonials
from apps.core.tests.query_budget import (
    Budget,
    count,
    import_website,
    person_photo,
    picture,
    picture_page,
    private_media,
)

pytestmark = pytest.mark.django_db

CONTENT_PAGES = [
    "/", "/about", "/admissions", "/callback-request", "/contact", "/enquiry", "/enquiry/class",
    "/enquiry/course", "/enquiry/student", "/faculty", "/faq", "/privacy-policy", "/programmes",
    "/subjects/mathematics", "/subjects/science", "/teaching-method", "/terms",
]  # fmt: skip
CLASS_PAGES = [
    "/class-6",
    "/class-7",
    "/class-8",
    "/class-9",
    "/class-10",
    "/class-11",
    "/class-12",
]
BOARD_PAGES = ["/class-10/ap-ssc", "/class-10/cbse", "/class-10/telangana-ssc"]

# Measured worst-case count + 2 (Step A: site 2, content page 6, class page 7, board page 8,
# picture page 7, live 2, image 2, testimonial photo 5).
FLAT = {"site": 4, "content page": 8, "class page": 9, "board page": 10, "picture page": 9,
        "live": 4, "image": 4, "testimonial photo": 7}  # fmt: skip


def page(path: str) -> str:
    return f"/api/public/pages/?path={path}"


def live_check(path: str) -> str:
    return f"/api/public/live/?path={path}"


def image(uid: str, size: str = "medium") -> str:
    return f"/api/public/media/{uid}/1/{size}/"


def measure(public, banner, photo):
    found = {"site": count(public, "/api/public/site/")}
    kinds = (
        ("content page", CONTENT_PAGES),
        ("class page", CLASS_PAGES),
        ("board page", BOARD_PAGES),
        ("picture page", ["/synthetic-custom"]),
    )
    for kind, paths in kinds:
        for path in paths:
            found[f"{kind} {path}"] = count(public, page(path))
    found["live /"] = count(public, live_check("/"))
    found["live not found"] = count(public, live_check("/no-such-page"))
    found["image"] = count(public, image(banner["id"]))
    etag = public.get(image(banner["id"]))["ETag"]
    found["image not modified"] = count(public, image(banner["id"]), HTTP_IF_NONE_MATCH=etag)
    found["testimonial photo"] = count(public, image(photo["id"], "square"))
    return found


def test_public_api_stays_within_its_query_budget(settings, tmp_path):
    private_media(settings, tmp_path)
    import_website()
    editor = signed_in(make_admin("super_admin"))
    banner = picture(editor, 0)
    picture_page(editor, "/synthetic-custom", [banner])
    photo = person_photo(editor, 0)
    voices = [make_testimonial(photo_media_uid=photo["id"], photo_media_version=1)]
    voices += [make_testimonial() for _ in range(2)]
    voices_page = live(
        make_page("/synthetic-voices", content=with_testimonials(*[t.reference for t in voices]))
    )
    public = Client()
    normal = measure(public, banner, photo)
    voices_normal = count(public, page("/synthetic-voices"))

    # Worst case: many more live pages and pictures, more testimonials with photos.
    images = [picture(editor, n) for n in range(1, 9)]
    for n in range(15):
        picture_page(editor, f"/synthetic-pictures-{n:02d}", images)
    more = [make_testimonial(photo_media_uid=person_photo(editor, n)["id"], photo_media_version=1)
            for n in range(1, 6)]  # fmt: skip
    live(voices_page, with_testimonials(*[t.reference for t in voices + more]))
    worst = measure(public, banner, photo)
    voices_worst = count(public, page("/synthetic-voices"))

    budget = Budget()
    for name in normal:
        kind = name.rsplit(" /", 1)[0] if " /" in name else name
        limit = FLAT.get(kind) or FLAT["live" if name.startswith("live") else "image"]
        status = 304 if name == "image not modified" else 200
        budget.flat(name, normal[name], worst[name], limit, status)
        budget.public(name, normal[name])
        budget.public(name, worst[name])

    # Growing (N+1), measured: 8 + 2 per testimonial with a photo -> limit (8 + 2) + 2 per photo.
    for found, photos in ((voices_normal, 1), (voices_worst, 6)):
        budget.at_most(f"page with {photos} testimonial photos", found, 10 + 2 * photos)
        budget.public("page with testimonial photos", found)
    budget.check()


def test_missing_and_malformed_addresses(settings, tmp_path):
    """A malformed address costs no query; a missing one only the one look-up."""
    private_media(settings, tmp_path)
    import_website()
    public = Client()
    budget = Budget()
    for name, url, limit, status in (
        ("page malformed", page("../etc"), 0, 404),
        ("page malformed (too long)", page("/" + "a" * 250), 0, 404),
        ("image malformed id", image("not-a-picture"), 0, 404),
        ("image unknown size", image("0" * 32, "huge"), 0, 404),
        ("page not found", page("/no-such-page"), 1, 404),
        ("image not used", image("0" * 32), 1, 404),
    ):
        found = count(public, url)
        budget.at_most(name, found, limit, status)
        budget.public(name, found)
    # The live check always answers "ready" too (one read of the site areas); the malformed
    # address itself is never looked up: no page query at all.
    found = count(public, live_check("../etc"))
    budget.at_most("live malformed", found, 1)
    budget.public("live malformed", found)
    if found.tables.get("cms_page"):
        budget.problems.append("live malformed: the malformed address was looked up")
    budget.check()


def test_testimonial_photo_check_grows_only_as_measured(settings, tmp_path):
    """One photo shared by k published testimonials, none on a live page (every one is checked).

    Measured: 4 + k queries -> limit (4 + 2) + k. Protects today's behaviour only."""
    private_media(settings, tmp_path)
    import_website()
    editor = signed_in(make_admin("super_admin"))
    shared = person_photo(editor, 0)
    holder = live(make_page("/synthetic-photo-holder", content=valid_document()))
    assert Page.objects.filter(pk=holder.pk, published_revision__isnull=False).exists()
    public = Client()
    budget = Budget()
    made = 0
    for k in (1, 6):
        while made < k:
            make_testimonial(photo_media_uid=shared["id"], photo_media_version=1)
            made += 1
        found = count(public, image(shared["id"], "square"))
        budget.at_most(f"photo shared by {k}, not shown", found, 6 + k, status=404)
        budget.public("photo check", found)
    budget.check()
