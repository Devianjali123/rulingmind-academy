"""Made-up records for the report tests, in the guarded test database only.

Nothing here is real academic information: names such as "Test Board A" are
invented for the tests and never leave the temporary test database.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from apps.academics import models as m
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms.models import Page, checksum
from apps.cms.sections import empty_document

URL = "/api/admin/reports/"
ALL_REPORTS = (
    "academic-completeness",
    "class-offer",
    "programmes-courses",
    "batches-fees",
    "publishing",
    "media",
    "testimonials-consent",
    "admin-activity",
)
ROLES = ("super_admin", "publisher", "editor", "viewer", "enquiry_manager")

_clients: dict[str, object] = {}


def client_for(role: str):
    """One signed-in test account per role (created on first use)."""
    email = f"report-{role}@example.test"
    if email not in _clients:
        _clients[email] = signed_in(make_admin(role, email))
    return _clients[email]


def reset_clients() -> None:
    _clients.clear()


def report(client, key: str, **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return client.get(f"{URL}{key}/" + (f"?{query}" if query else ""))


def level(number: int, programme: m.Programme | None = None) -> m.ClassLevel:
    found, _ = m.ClassLevel.objects.get_or_create(
        number=number, defaults={"name": f"Class {number}", "programme": programme}
    )
    if programme and found.programme_id != programme.pk:
        found.programme = programme
        found.save()
    return found


def board(key: str, **extra) -> m.Board:
    return m.Board.objects.create(key=key, name=f"Test Board {key.upper()}", **extra)


def subject(key: str, description: str = "") -> m.Subject:
    return m.Subject.objects.create(
        key=key, name=f"Test Subject {key.upper()}", description=description
    )


def decide(lvl, *, boards=(), subjects=(), cells=()) -> None:
    """Record the boards, subjects and combinations of one class."""
    for item, status in boards:
        m.ClassBoard.objects.create(class_level=lvl, board=item, status=status)
    for item, status in subjects:
        m.ClassSubject.objects.create(class_level=lvl, subject=item, status=status)
    for b, s, status in cells:
        m.Offering.objects.create(class_level=lvl, board=b, subject=s, status=status)


def course(key: str, *offerings: m.Offering, active=True) -> m.Course:
    made = m.Course.objects.create(key=key, name=f"Test Course {key}", is_active=active)
    for offering in offerings:
        m.CourseOffering.objects.create(course=made, offering=offering)
    return made


def year(name="Test year") -> m.AcademicYear:
    return m.AcademicYear.objects.create(
        name=name, starts_on=dt.date(2027, 6, 1), ends_on=dt.date(2028, 3, 31)
    )


def batch(of: m.Course, name="Test batch", *, published=False, **extra) -> m.Batch:
    return m.Batch.objects.create(
        name=name,
        course=of,
        academic_year=extra.pop("academic_year", None) or year(f"Year for {name}"),
        is_published=published,
        **extra,
    )


def fee(*, course=None, batch=None, approved=False, amount="100.00") -> m.FeeItem:
    return m.FeeItem.objects.create(
        label="Test fee",
        course=course,
        batch=batch,
        amount=Decimal(amount),
        is_approved=approved,
    )


def class_page(lvl, *, sections=(), seo=None, kind=Page.Kind.CLASS, **links) -> Page:
    document = empty_document()
    document["sections"] = list(sections)
    if seo:
        document["seo"] = seo
    suffix = "-".join(str(v.pk) for v in links.values())
    return Page.objects.create(
        path=f"/report-test-{kind}-{lvl.number}" + (f"-{suffix}" if suffix else ""),
        kind=kind,
        title=f"Test {kind} page {lvl.number}",
        class_level=lvl,
        draft_content=document,
        draft_checksum=checksum(document),
        **links,
    )


def section(n: int, *, wording="draft", media_id=None, visible=True) -> dict:
    content = {"heading": f"Test part {n}", "body": []}
    if media_id:
        content["image"] = {"illustration": "", "alt": "x", "media": {"id": media_id, "version": 1}}
    return {
        "id": f"part-{n}",
        "type": "text_block",
        "visible": visible,
        "wording": wording,
        "content": content,
    }


def item(row: dict, key: str) -> dict:
    return next(i for i in row["items"] if i["key"] == key)
