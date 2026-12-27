"""Query budgets of the Media Library screens, reading only (Stage 10 Item 5, PF8).

Limits from the PF8 Step A measurement (2026-12-26); see apps/core/tests/query_budget.py.
Flat requests: worst-case count + 2, and no growth between normal and worst-case data.
"""

import pytest

from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.core.tests.query_budget import Budget, count, picture, private_media
from apps.media_library.models import MediaAsset, MediaFolder

pytestmark = pytest.mark.django_db

URL = "/api/admin/media/"


def measure(admin, image):
    return {
        "list": count(admin, URL),
        "list page 2": count(admin, f"{URL}?page=2"),
        "folders": count(admin, f"{URL}folders/"),
        "image detail": count(admin, f"{URL}{image['id']}/"),
    }


def test_media_screens_stay_within_their_query_budget(settings, tmp_path):
    private_media(settings, tmp_path)
    user = make_admin("super_admin")
    admin = signed_in(user)
    first = picture(admin, 0)
    picture(admin, 1, (400, 300))
    normal = measure(admin, first)

    # Worst case: many more pictures, sorted into folders (more than one screen of them).
    folders = [
        MediaFolder.objects.create(name=f"Synthetic folder {n}", created_by=user) for n in range(10)
    ]
    for n in range(40):
        image = picture(admin, 100 + n, (400, 300))
        MediaAsset.objects.filter(uid=image["id"]).update(folder=folders[n % 10])
    worst = measure(admin, first)

    budget = Budget()
    # Measured worst-case count + 2 (Step A: list 14, folders 6, image detail 14).
    for name, limit in {"list": 16, "list page 2": 16, "folders": 8, "image detail": 16}.items():
        budget.flat(name, normal[name], worst[name], limit)
        budget.no_writes(name, normal[name])
        budget.no_writes(name, worst[name])
    budget.check()
