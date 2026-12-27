"""Query budgets (Stage 10 Item 5, PF8): count the database queries of one request.

Shared by the ``test_query_budget*.py`` files. The limits in those files come from
the PF8 Step A measurement (2026-12-26). How they were set:

* Flat requests (same count with normal and worst-case data): limit = the worst-case
  count measured + 2, and the count must not grow between normal and worst-case data.
* Growing requests (one or more extra queries per row: the N+1 pattern): limit =
  (measured fixed part + 2) + the measured cost per row. These limits only protect the
  current behaviour from getting worse. They do NOT mean the owner has approved those
  N+1 patterns as optimal; improving them needs separate approval.

Savepoints (from the test transaction) are not counted. Nothing here changes data.
"""

from __future__ import annotations

import collections
import re
from dataclasses import dataclass, field

from django.core.signals import request_finished
from django.db import close_old_connections, connection
from django.test.utils import CaptureQueriesContext

TABLE = re.compile(r"(?:FROM|JOIN|INTO|UPDATE)\s+`(\w+)`", re.IGNORECASE)
WRITES = ("INSERT", "UPDATE", "DELETE", "REPLACE")
SAVEPOINTS = ("SAVEPOINT", "RELEASE SAVEPOINT", "ROLLBACK TO SAVEPOINT")
# Tables a public (no sign-in) request must never touch.
SIGN_IN_TABLES = ("django_session", "accounts_", "auth_", "otp_")


@dataclass
class Counted:
    url: str
    status: int
    queries: int
    tables: collections.Counter = field(default_factory=collections.Counter)
    writes: list[str] = field(default_factory=list)

    def touched(self, prefixes) -> list[str]:
        return sorted(t for t in self.tables if t.startswith(tuple(prefixes)))


def count(client, url: str, *, post: dict | None = None, **headers) -> Counted:
    """Ask once to warm up, then once more while counting the queries."""

    def ask():
        response = client.post(url, post) if post is not None else client.get(url, **headers)
        if getattr(response, "streaming", False):
            b"".join(response.streaming_content)
        if hasattr(response, "close"):
            # As Django's test client does: closing a response must not close the database
            # connection, which would break the test's transaction.
            request_finished.disconnect(close_old_connections)
            try:
                response.close()
            finally:
                request_finished.connect(close_old_connections)
        return response

    ask()
    with CaptureQueriesContext(connection) as captured:
        response = ask()
    sqls = [
        q["sql"]
        for q in captured.captured_queries
        if not q["sql"].lstrip().upper().startswith(SAVEPOINTS)
    ]
    return Counted(
        url=url,
        status=response.status_code,
        queries=len(sqls),
        tables=collections.Counter(t for s in sqls for t in TABLE.findall(s)),
        writes=[s[:200] for s in sqls if s.lstrip().upper().startswith(WRITES)],
    )


class Budget:
    """Collects every problem first, so one failing run lists them all."""

    def __init__(self):
        self.problems: list[str] = []

    def at_most(self, name: str, found: Counted, limit: int, status=200) -> None:
        if found.status != status:
            self.problems.append(f"{name}: status {found.status}, expected {status} ({found.url})")
        if found.queries > limit:
            self.problems.append(f"{name}: {found.queries} queries, limit {limit} ({found.url})")

    def flat(self, name: str, normal: Counted, worst: Counted, limit: int, status=200) -> None:
        """Within the limit with both data sets, and no growth between them."""
        self.at_most(f"{name} (normal data)", normal, limit, status)
        self.at_most(f"{name} (worst-case data)", worst, limit, status)
        if worst.queries > normal.queries:
            self.problems.append(
                f"{name}: grows with data ({normal.queries} -> {worst.queries} queries)"
            )

    def no_writes(self, name: str, found: Counted) -> None:
        if found.writes:
            self.problems.append(f"{name}: writes to the database: {found.writes}")

    def public(self, name: str, found: Counted) -> None:
        """A public request: never writes, never reads sign-in or session tables."""
        self.no_writes(name, found)
        touched = found.touched(SIGN_IN_TABLES)
        if touched:
            self.problems.append(f"{name}: reads sign-in tables {touched}")

    def check(self) -> None:
        assert not self.problems, "Query budget exceeded:\n" + "\n".join(self.problems)


# --- synthetic test data (test database only) ----------------------------------------------------


def private_media(settings, tmp_path) -> None:
    """Pictures go to this test's own temporary folder; uploads are not rate limited while
    the test builds its data (the measured requests do not upload)."""
    settings.MEDIA_LIBRARY = {
        **settings.MEDIA_LIBRARY,
        "ROOT": tmp_path / "media",
        "UPLOAD_RATE": "100000/hour",
    }


def import_website() -> None:
    """Today's website content (as in development), every page and site area made live."""
    from apps.cms import form_page_sections, form_pages, importer, site_import
    from apps.cms.models import Page, PageRevision, SiteArea, SiteAreaRevision

    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)
    form_pages.apply(form_pages.plan().fingerprint)
    form_page_sections.apply(form_page_sections.plan().fingerprint)
    areas = site_import.load()
    site_import.run_import(areas, fingerprint=site_import.analyse(areas).fingerprint)
    for page in Page.objects.filter(published_revision__isnull=True):
        go_live(page, page.draft_content, PageRevision)
    for area in SiteArea.objects.all():
        go_live(area, area.draft_content, SiteAreaRevision)


def go_live(target, content, revisions):
    import copy

    from django.utils import timezone

    from apps.cms.models import PageRevision, checksum

    top = target.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    owner = {"page" if revisions is PageRevision else "area": target}
    target.published_revision = revisions.objects.create(
        **owner,
        number=top + 1,
        kind="publish",
        content=copy.deepcopy(content),
        checksum=checksum(content),
    )
    if hasattr(target, "published_at"):
        target.published_at = timezone.now()
    target.save()
    return target


def unique_picture(n: int, size=(1200, 700)) -> bytes:
    """A synthetic JPEG that differs from every other n (the library refuses duplicates)."""
    import io

    from PIL import Image, ImageDraw

    colour = ((n * 53) % 200 + 30, (n * 97) % 200 + 30, (n * 29) % 200 + 30)
    image = Image.new("RGB", size, colour)
    draw = ImageDraw.Draw(image)
    w, h = size[0] // 32, size[1] // 32
    for bit in range(10):
        x, y = (bit % 5) * 3 * w + w, (bit // 5) * 3 * h + h
        on = (n >> bit) & 1
        draw.rectangle([x, y, x + 2 * w, y + 2 * h], fill=(0, 0, 0) if on else (255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def picture(client, n: int, size=(1200, 700)) -> dict:
    from apps.media_library.tests.helpers import upload

    return upload(
        client,
        unique_picture(n, size),
        name=f"Synthetic picture {n}",
        source="licensed_stock",
        licenceDetails="Synthetic licence",
        licenceEvidence="Synthetic evidence",
        creditLine="Synthetic credit",
        defaultCaption=f"Synthetic caption {n}",
        altText=f"Synthetic picture description {n}",
    )


def person_photo(client, n: int) -> dict:
    """A photo that may be a testimonial photo (shows people, consent confirmed, square copies)."""
    from apps.media_library import services
    from apps.media_library.models import MediaVersion
    from apps.media_library.tests.helpers import upload

    image = upload(
        client,
        unique_picture(500 + n, (600, 500)),
        name=f"Synthetic person photo {n}",
        showsPeople="true",
        consentConfirmed="true",
        source="own_photo",
        altText=f"Synthetic person description {n}",
    )
    services.ensure_square(MediaVersion.objects.get(asset__uid=image["id"], number=1))
    return image


def picture_page(client, path: str, images, hidden=()):
    """A live custom page showing ``images`` (one section each); ``hidden`` image IDs sit in
    hidden sections."""
    import copy

    from apps.cms.models import PageRevision
    from apps.cms.tests.helpers import make_page, save, valid_document

    page = make_page(path, "custom")
    document = valid_document()
    document["seo"] = {"title": f"Synthetic {path}", "description": "Synthetic description."}
    base = document["sections"][1]
    document["sections"] = [document["sections"][0]]
    for k, image in enumerate(images):
        section = copy.deepcopy(base)
        section["id"] = f"intro{k}"
        section["content"]["image"] = {
            "illustration": "",
            "alt": f"Synthetic description {k}",
            "media": {"id": image["id"], "version": 1},
        }
        if image["id"] in hidden:
            section["visible"] = False
        document["sections"].append(section)
    response = save(client, page, document)
    assert response.status_code == 200, response.content
    page.refresh_from_db()
    return go_live(page, page.draft_content, PageRevision)
