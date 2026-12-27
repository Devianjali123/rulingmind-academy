"""R1–R4 with made-up records in the guarded test database."""

from __future__ import annotations

import json

import pytest

from apps.academics import models as m

from .helpers import (
    batch,
    board,
    class_page,
    client_for,
    course,
    decide,
    fee,
    item,
    level,
    report,
    section,
    subject,
)

pytestmark = pytest.mark.django_db

A, P, PA, N = "available", "planned", "paused", "not_offered"


def get(key, role="viewer", **params):
    response = report(client_for(role), key, **params)
    assert response.status_code == 200, response.content
    return response.json()


# --- R1 ----------------------------------------------------------------------


def test_with_nothing_entered_every_class_says_not_entered_yet():
    body = get("academic-completeness")
    assert [c["number"] for c in body["classes"]] == [6, 7, 8, 9, 10, 11, 12]
    for row in body["classes"]:
        assert row["summary"]["nothingEntered"] is True
        assert row["summary"]["entered"] == row["summary"]["partly"] == 0
        assert row["summary"]["notEntered"] == row["summary"]["counted"] == 14
        assert len(row["items"]) == 15
        assert {i["state"] for i in row["items"]} == {"not_entered", "no_place"}
        assert item(row, "class_subject_descriptions")["state"] == "no_place"
    # No score is invented: no percentages anywhere.
    assert "percent" not in json.dumps(body).lower()


def test_every_class_is_measured_on_its_own():
    nine = level(9, m.Programme.objects.create(key="test-programme", name="Test programme"))
    ba, bb = board("a"), board("b")
    s1, s2 = subject("one", "A made-up description"), subject("two")
    decide(
        nine,
        boards=[(ba, A), (bb, N)],
        subjects=[(s1, A), (s2, P)],
        cells=[(ba, s1, A)],
    )
    combo = m.Offering.objects.get(class_level=nine, board=ba, subject=s1)
    made = course("c9", combo)
    fee(course=made)  # private, not approved
    batch(made, published=True)
    class_page(
        nine,
        sections=[section(1, wording="approved"), section(2), section(3, visible=False)],
        seo={"title": "Made-up title", "description": ""},
    )
    class_page(nine, kind="board", board=ba)

    body = get("academic-completeness")
    rows = {c["number"]: c for c in body["classes"]}
    nine_row = rows[9]
    assert item(nine_row, "programme") == {
        "key": "programme",
        "label": "Programme linked",
        "state": "entered",
        "detail": {"name": "Test programme"},
    }
    assert item(nine_row, "boards")["detail"]["byStatus"] == {A: 1, N: 1}
    # Combinations: board A with subjects one and two; only one is decided.
    combos = item(nine_row, "combinations")
    assert combos["state"] == "partly"
    assert combos["detail"] == {"decided": 1, "expected": 2}
    assert item(nine_row, "subject_descriptions")["detail"] == {"described": 1, "subjects": 2}
    assert item(nine_row, "courses")["detail"] == {"count": 1}
    assert item(nine_row, "batches")["detail"] == {"count": 1, "published": 1}
    assert item(nine_row, "fees")["state"] == "partly"  # entered, but none approved
    wording = item(nine_row, "class_page")
    assert wording["state"] == "partly" and wording["detail"]["sections"] == 2
    assert item(nine_row, "class_page_published")["state"] == "not_entered"
    assert item(nine_row, "seo")["state"] == "partly"
    assert item(nine_row, "board_pages")["detail"] == {"made": 1, "expected": 1}
    assert item(nine_row, "subject_pages")["state"] == "not_entered"
    assert nine_row["summary"]["nothingEntered"] is False

    # The six other classes are untouched by what was entered for Class 9.
    for number in (6, 7, 8, 10, 11, 12):
        assert rows[number]["summary"]["nothingEntered"] is True, number


def test_an_approved_fee_and_a_finished_class_page_count_as_entered():
    ten = level(10)
    ba, s1 = board("a"), subject("one")
    decide(ten, boards=[(ba, A)], subjects=[(s1, A)], cells=[(ba, s1, A)])
    made = course("c10", m.Offering.objects.get(class_level=ten))
    fee(course=made, approved=True)
    class_page(
        ten,
        sections=[section(1, wording="approved", media_id="made-up-image")],
        seo={"title": "Made-up", "description": "Made-up"},
    )
    row = get("academic-completeness", **{"class": 10})["classes"][0]
    for key in ("combinations", "fees", "class_page", "seo", "images"):
        assert item(row, key)["state"] == "entered", key


def test_completeness_filters():
    prog = m.Programme.objects.create(key="test-programme", name="Test programme")
    level(7, prog)
    level(8)
    assert [c["number"] for c in get("academic-completeness", **{"class": 8})["classes"]] == [8]
    body = get("academic-completeness", programme=prog.pk)
    assert [c["number"] for c in body["classes"]] == [7]
    assert body["filters"] == {"programme": prog.pk}
    only = get("academic-completeness", status="no_place")["classes"]
    assert all([i["key"] for i in c["items"]] == ["class_subject_descriptions"] for c in only)


@pytest.mark.parametrize(
    "params",
    [{"class": 5}, {"class": 13}, {"class": "abc"}, {"class": "-1"}, {"status": "bogus"}],
)
def test_values_that_are_not_valid_are_ignored(params):
    body = get("academic-completeness", **params)
    assert body["filters"] == {}
    assert len(body["classes"]) == 7


# --- R2 ----------------------------------------------------------------------


def test_not_offered_is_kept_apart_from_not_entered_yet():
    six = level(6)
    ba, bb, bc = board("a"), board("b"), board("c")
    s1, s2 = subject("one"), subject("two")
    decide(six, boards=[(ba, A), (bb, N)], subjects=[(s1, PA)], cells=[(ba, s1, P)])
    body = get("class-offer")
    row = next(c for c in body["classes"] if c["number"] == 6)
    assert {r["name"]: r["status"] for r in row["boards"]} == {
        ba.name: A,
        bb.name: N,
        bc.name: "not_entered",
    }
    assert {r["name"]: r["status"] for r in row["subjects"]} == {
        s1.name: PA,
        s2.name: "not_entered",
    }
    assert [(c["board"], c["subject"], c["status"]) for c in row["combinations"]] == [
        (ba.name, s1.name, P)
    ]
    assert row["counts"]["boards"] == {A: 1, N: 1, "not_entered": 1}
    # A class with nothing recorded lists every board as not entered yet.
    seven = next(c for c in body["classes"] if c["number"] == 7)
    assert seven["isRecorded"] is False
    assert {r["status"] for r in seven["boards"]} == {"not_entered"}
    assert seven["combinations"] == []
    assert body["totals"]["boards"]["not_entered"] == 1 + 3 * 6


def test_class_offer_filters():
    six = level(6)
    ba, bb = board("a"), board("b")
    s1 = subject("one")
    decide(six, boards=[(ba, A), (bb, A)], subjects=[(s1, A)], cells=[(ba, s1, A)])
    row = get("class-offer", **{"class": 6, "board": bb.pk})["classes"][0]
    assert [r["id"] for r in row["boards"]] == [bb.pk]
    assert [(c["boardId"], c["status"]) for c in row["combinations"]] == [(bb.pk, "not_entered")]
    row = get("class-offer", **{"class": 6, "status": "not_entered"})["classes"][0]
    assert row["boards"] == [] and row["subjects"] == []
    assert [c["boardId"] for c in row["combinations"]] == [bb.pk]


# --- R3 ----------------------------------------------------------------------


def test_programmes_and_courses():
    prog = m.Programme.objects.create(key="test-programme", name="Test programme")
    eleven, twelve = level(11, prog), level(12)
    ba, s1, s2 = board("a"), subject("one"), subject("two")
    decide(eleven, boards=[(ba, A)], subjects=[(s1, A), (s2, A)])
    decide(twelve, boards=[(ba, A)], subjects=[(s1, A)])
    o1 = m.Offering.objects.create(class_level=eleven, board=ba, subject=s1)
    o2 = m.Offering.objects.create(class_level=eleven, board=ba, subject=s2)
    o3 = m.Offering.objects.create(class_level=twelve, board=ba, subject=s1)
    both = course("both", o1, o3)
    course("eleven", o2, active=False)
    course("empty")

    body = get("programmes-courses")
    assert body["programmes"] == [
        {
            "id": prog.pk,
            "name": "Test programme",
            "key": "test-programme",
            "isActive": True,
            "classes": [11],
            "courses": 2,
        }
    ]
    assert body["classesWithoutProgramme"] == [6, 7, 8, 9, 10, 12]
    rows = {c["key"]: c for c in body["courses"]}
    assert rows["both"]["classes"] == [11, 12] and rows["both"]["combinations"] == 2
    assert rows["eleven"]["subjects"] == [s2.name]
    assert body["counts"]["withoutSubjects"] == 1
    assert [c["key"] for c in get("programmes-courses", **{"class": 12})["courses"]] == ["both"]
    assert [c["key"] for c in get("programmes-courses", status="hidden")["courses"]] == ["eleven"]
    assert {c["key"] for c in get("programmes-courses", subject=s2.pk)["courses"]} == {"eleven"}
    assert {c["key"] for c in get("programmes-courses", **{"class": 11})["courses"]} == {
        "both",
        "eleven",
    }
    assert rows["both"]["id"] == both.pk


# --- R4 ----------------------------------------------------------------------


def test_batches_and_fees():
    eight, nine = level(8), level(9)
    ba, s1 = board("a"), subject("one")
    o8 = m.Offering.objects.create(class_level=eight, board=ba, subject=s1)
    o9 = m.Offering.objects.create(class_level=nine, board=ba, subject=s1)
    c8, c9 = course("c8", o8), course("c9", o9)
    b8 = batch(c8, "Batch eight", published=True, status=m.Batch.Status.OPEN)
    batch(c9, "Batch nine")
    fee(course=c8, approved=True, amount="1500.50")
    fee(batch=b8)

    body = get("batches-fees")
    assert body["counts"]["batches"] == 2 and body["counts"]["publishedBatches"] == 1
    assert body["counts"]["fees"] == 2 and body["counts"]["approvedFees"] == 1
    assert {f["amount"] for f in body["fees"]} == {"1500.50", "100.00"}
    assert {f["linkedTo"]["type"] for f in body["fees"]} == {"course", "batch"}

    eight_only = get("batches-fees", **{"class": 8})
    assert [b["name"] for b in eight_only["batches"]] == ["Batch eight"]
    assert len(eight_only["fees"]) == 2
    assert get("batches-fees", **{"class": 9})["fees"] == []

    public = get("batches-fees", status="public")
    assert [b["name"] for b in public["batches"]] == ["Batch eight"]
    assert [f["isApproved"] for f in public["fees"]] == [True]
    open_only = get("batches-fees", status="open")
    assert [b["name"] for b in open_only["batches"]] == ["Batch eight"]
    assert open_only["fees"] == []  # a batch status says nothing about fees
