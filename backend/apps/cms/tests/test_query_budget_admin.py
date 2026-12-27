"""Query budgets of the Admin Console website screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.

Growing (N+1) request, limit protects today's behaviour only and does not approve the
pattern as optimal: section types, 2 queries per testimonial with a photo (each photo is
checked one by one).

One fixed step, not per row: the page detail of a page with a history (more than one
version, and audit log entries) reads that history once: 8 -> 10 queries. Its ceiling of
12 still applies; it has no no-growth check.
"""

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.models import Page
from apps.cms.tests.helpers import make_page, valid_document
from apps.cms.tests.test_public_api import live, make_testimonial, with_testimonials
from apps.core.tests.query_budget import Budget, count, import_website, person_photo, private_media

pytestmark = pytest.mark.django_db

CMS = "/api/admin/cms"
# Measured worst-case count + 2.
FLAT = {
    "overview": ("overview/", 17),
    "subject pages": ("subject-pages/", 8),
    "board pages": ("board-pages/", 9),
    "classes": ("classes/", 9),
    "forms": ("forms/", 8),
    "pages": ("pages/", 8),
    "pages search": ("pages/?q=class", 8),
    "reviews": ("reviews/", 9),
    "site areas": ("site/", 8),
    "site header": ("site/header/", 9),
}
PAGE_SCREENS = {"detail": ("", 13), "checks": ("checks/", 15), "preview": ("preview/", 18),
                "revisions": ("revisions/", 9)}  # fmt: skip


def measure(admin, viewer):
    found = {name: count(admin, f"{CMS}/{url}") for name, (url, _limit) in FLAT.items()}
    class10 = Page.objects.get(path="/class-10")
    for name, (tail, _limit) in PAGE_SCREENS.items():
        found[f"page {name}"] = count(admin, f"{CMS}/pages/{class10.pk}/{tail}")
    voices = Page.objects.get(path="/synthetic-voices")
    found["page detail (testimonials)"] = count(admin, f"{CMS}/pages/{voices.pk}/")
    found["pages (viewer)"] = count(viewer, f"{CMS}/pages/")
    found["section types"] = count(admin, f"{CMS}/section-types/")
    return found


def test_website_screens_stay_within_their_query_budget(settings, tmp_path):
    private_media(settings, tmp_path)
    import_website()
    admin = signed_in(make_admin("super_admin"))
    viewer = signed_in(make_admin("viewer"))
    photo = person_photo(admin, 0)
    voices = [make_testimonial(photo_media_uid=photo["id"], photo_media_version=1)]
    voices += [make_testimonial() for _ in range(2)]
    voices_page = live(
        make_page("/synthetic-voices", content=with_testimonials(*[t.reference for t in voices]))
    )
    normal = measure(admin, viewer)

    # Worst case: more pages, a long history, more testimonials (5 more with photos).
    for n in range(20):
        live(make_page(f"/synthetic-extra-{n:02d}", content=valid_document()))
    class10 = Page.objects.get(path="/class-10")
    for _ in range(30):
        live(class10, class10.published_revision.content)
    more = [make_testimonial(photo_media_uid=person_photo(admin, n)["id"], photo_media_version=1)
            for n in range(1, 6)]  # fmt: skip
    more += [make_testimonial() for _ in range(15)]
    live(voices_page, with_testimonials(*[t.reference for t in voices + more]))
    worst = measure(admin, viewer)

    budget = Budget()
    limits = {name: limit for name, (_url, limit) in FLAT.items()}
    limits.update({f"page {name}": limit for name, (_tail, limit) in PAGE_SCREENS.items()})
    limits.update({"pages (viewer)": 8})
    for name, limit in limits.items():
        budget.flat(name, normal[name], worst[name], limit)
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    # One fixed step (page history and audit log read once, 8 -> 10): ceiling 12, no growth check.
    for found in (normal["page detail (testimonials)"], worst["page detail (testimonials)"]):
        budget.at_most("page detail (testimonials)", found, 12)
        budget.no_writes("page detail (testimonials)", found)
    # Growing (N+1), measured: 10 + 2 per testimonial with a photo -> limit (10 + 2) + 2 per photo.
    for found, photos in ((normal["section types"], 1), (worst["section types"], 6)):
        budget.at_most(f"section types with {photos} testimonial photos", found, 12 + 2 * photos)
        budget.no_writes("section types", found)
    budget.check()
