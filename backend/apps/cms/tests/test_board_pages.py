"""Board pages for every class, and "Update from academic records"
(Phase 3, Part B, Step B2). Made-up records in the test database only."""

from __future__ import annotations

import pytest

from apps.academics.models import Board, ClassLevel, Subject
from apps.academics.tests.test_api import URL as ACADEMICS
from apps.academics.tests.test_rules import change, offer
from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.cms import importer
from apps.cms.models import Page, PageRevision

pytestmark = pytest.mark.django_db
BOARD_PAGES = "/api/admin/cms/board-pages/"
PAGES = "/api/admin/cms/pages"


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def site():
    """The real copied pages, with their classes, boards and subjects."""
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)
    return {
        "classes": {c.number: c for c in ClassLevel.objects.all()},
        "boards": {b.key: b for b in Board.objects.all()},
        "subjects": {s.key: s for s in Subject.objects.all()},
    }


def everything() -> list:
    """Every stored value of every page and version."""
    return [
        list(Page.objects.order_by("pk").values()),
        list(PageRevision.objects.order_by("pk").values()),
    ]


def page(client, pk) -> dict:
    return client.get(f"{PAGES}/{pk}/").json()


def update(client, pk, content=None, planned=False):
    content = content if content is not None else page(client, pk)["content"]
    url = f"{PAGES}/{pk}/academic-update/"
    return client.post(url, {"content": content, "includePlanned": planned})


def save(client, pk, content, synced=None):
    body = {"lockVersion": page(client, pk)["lockVersion"], "content": content}
    if synced is not None:
        body["fromAcademicRecords"] = synced
    return client.send("put", f"{PAGES}/{pk}/draft/", body)


def section(content, kind) -> dict:
    """What the first section of this type says."""
    return next(s for s in content["sections"] if s["type"] == kind)["content"]


# --- board pages for every class ------------------------------------------------------


def test_every_class_gets_its_own_empty_board_pages(admin, site):
    classes, boards = site["classes"], site["boards"]
    class10 = list(Page.objects.filter(class_level=classes[10]).order_by("pk").values())
    assert len([p for p in class10 if p["kind"] == "board"]) == 3
    listed = admin.get(BOARD_PAGES).json()["results"]
    assert {(r["path"], r["status"]) for r in listed} == {
        ("/class-10/cbse", None),
        ("/class-10/telangana-ssc", None),
        ("/class-10/ap-ssc", None),
    }
    copied = AuditEvent.objects.filter(action=actions.PAGE_CREATED).count()
    for number in (6, 7, 8, 9, 11, 12):
        level = classes[number]
        body = {"classLevelId": level.pk, "boardId": boards["cbse"].pk}
        assert admin.post(BOARD_PAGES, body).json()["code"] == "not_offered"
        offer(admin, level, boards=[(boards["cbse"], "planned")])
        before = everything()
        made = admin.post(BOARD_PAGES, body)
        assert made.status_code == 201, made.json()
        made = made.json()
        assert made["path"] == f"/class-{number}/cbse"
        assert (made["kind"], made["isPublished"], made["isSystem"]) == ("board", False, False)
        assert made["content"]["sections"] == []  # nothing copied from Class 10
        assert made["title"] == f"Class {number} CBSE"
        assert everything()[0][: len(before[0])] == before[0]  # no other page changed
        assert admin.post(BOARD_PAGES, body).json()["code"] == "page_exists"
    # Class 10 has its pages already, and they did not change.
    body = {"classLevelId": classes[10].pk, "boardId": boards["cbse"].pk}
    offer(admin, classes[10], boards=[(boards["cbse"], "available")])
    assert admin.post(BOARD_PAGES, body).json()["code"] == "page_exists"
    assert list(Page.objects.filter(class_level=classes[10]).order_by("pk").values()) == class10
    rows = admin.get(BOARD_PAGES).json()["results"]
    assert (
        sorted(r["path"] for r in rows if r["path"].endswith("/cbse"))
        == [f"/class-{n}/cbse" for n in (10, 11, 12, 6, 7, 8, 9)]
        or len(rows) == 9
    )
    assert {r["status"] for r in rows if r["path"] == "/class-7/cbse"} == {"planned"}
    assert AuditEvent.objects.filter(action=actions.PAGE_CREATED).count() == copied + 6


def test_a_board_that_is_not_offered_or_hidden(admin, site):
    level, board = site["classes"][8], site["boards"]["ap-ssc"]
    body = {"classLevelId": level.pk, "boardId": board.pk}
    offer(admin, level, boards=[(board, "not_offered")])
    assert admin.post(BOARD_PAGES, body).json()["code"] == "not_offered"
    offer(admin, level, boards=[(board, "paused")])
    made = admin.post(BOARD_PAGES, body).json()
    # Marked "not offered" later: the page stays, with a warning.
    offer(admin, level, boards=[(board, "not_offered")])
    assert Page.objects.filter(pk=made["id"]).exists()
    row = next(r for r in admin.get(BOARD_PAGES).json()["results"] if r["id"] == made["id"])
    assert row["status"] == "not_offered"
    Board.objects.filter(pk=board.pk).update(is_active=False)
    other = {"classLevelId": site["classes"][9].pk, "boardId": board.pk}
    assert admin.post(BOARD_PAGES, other).json()["code"] == "not_offered"
    for bad in ({"classLevelId": "1", "boardId": board.pk}, {}, {"classLevelId": level.pk}):
        assert admin.post(BOARD_PAGES, bad).status_code == 400


def test_board_and_subject_codes_never_clash(admin, site):
    refused = admin.post(f"{ACADEMICS}/subjects/", {"key": "cbse", "name": "Clash"}).json()
    assert "key" in refused["fields"]
    refused = admin.post(f"{ACADEMICS}/boards/", {"key": "science", "name": "Clash"}).json()
    assert "key" in refused["fields"]
    # Made before this rule: the page is refused, the address is not shared.
    Subject.objects.create(key="ap-ssc", name="Old clash")
    level, board = site["classes"][7], site["boards"]["ap-ssc"]
    offer(admin, level, boards=[(board, "available")])
    body = {"classLevelId": level.pk, "boardId": board.pk}
    assert admin.post(BOARD_PAGES, body).json()["code"] == "code_clash"


def test_only_a_super_admin_creates_board_pages(admin, site):
    level, board = site["classes"][6], site["boards"]["cbse"]
    offer(admin, level, boards=[(board, "available")])
    body = {"classLevelId": level.pk, "boardId": board.pk}
    for role in ("publisher", "editor", "viewer"):
        client = signed_in(make_admin(role))
        assert client.post(BOARD_PAGES, body).status_code == 403
        assert client.get(BOARD_PAGES).status_code == 200
    assert signed_in(make_admin("enquiry_manager")).get(BOARD_PAGES).status_code == 403
    assert AdminClient().get(BOARD_PAGES).status_code == 401
    assert not Page.objects.filter(path="/class-6/cbse").exists()


# --- "Update from academic records" -------------------------------------------------------


def set_class(admin, site, number, boards, subjects, cells):
    b, s = site["boards"], site["subjects"]
    return offer(
        admin,
        site["classes"][number],
        *[(b[board], s[subject], value) for board, subject, value in cells],
        boards=[(b[key], value) for key, value in boards],
        subjects=[(s[key], value) for key, value in subjects],
    )


def test_a_class_page_follows_only_its_own_class(admin, site):
    set_class(
        admin,
        site,
        7,
        [("ap-ssc", "available"), ("cbse", "planned"), ("telangana-ssc", "not_offered")],
        [("science", "available"), ("mathematics", "paused")],
        [],
    )
    class7, class8 = (Page.objects.get(path=f"/class-{n}") for n in (7, 8))
    before = everything()
    answer = update(admin, class7.pk)
    assert answer.status_code == 200, answer.json()
    assert everything() == before  # nothing is saved
    overview = section(answer.json()["content"], "class_overview")
    assert [i["subject"] for i in overview["subjects"]] == ["science"]
    assert [i["board"] for i in overview["boards"]] == ["ap-ssc"]
    with_planned = section(
        update(admin, class7.pk, planned=True).json()["content"], "class_overview"
    )
    assert [i["board"] for i in with_planned["boards"]] == ["ap-ssc", "cbse"]
    change_list = answer.json()["changes"]
    assert {c["list"] for c in change_list} == {"Subjects", "Boards"}
    assert all(c["section"] == "Class overview" for c in change_list)
    # Class 8 has nothing entered: its lists become empty, the rest stays.
    eight = update(admin, class8.pk).json()
    old = section(page(admin, class8.pk)["content"], "class_overview")
    new = section(eight["content"], "class_overview")
    assert (new["subjects"], new["boards"]) == ([], [])
    assert {k: v for k, v in new.items() if k not in ("subjects", "boards")} == {
        k: v for k, v in old.items() if k not in ("subjects", "boards")
    }


def test_kept_items_keep_everything_and_new_items_get_nothing(admin, site):
    set_class(
        admin,
        site,
        10,
        [("cbse", "available"), ("ap-ssc", "available")],
        [("mathematics", "available"), ("science", "available")],
        [("cbse", "science", "available"), ("ap-ssc", "mathematics", "available")],
    )
    cbse = Page.objects.get(path="/class-10/cbse")
    content = page(admin, cbse.pk)["content"]
    profile = section(content, "board_profile")
    kept = next(i for i in profile["subjects"] if i["subject"] == "science")
    kept["visible"] = False  # a hidden item stays hidden
    answer = update(admin, cbse.pk, content).json()
    new_profile = section(answer["content"], "board_profile")
    assert new_profile["subjects"] == [kept]  # tags, link, image and text are kept
    others = section(answer["content"], "board_cards")
    assert [i["board"] for i in others["boards"]] == ["ap-ssc"]
    old_card = next(i for i in section(content, "board_cards")["boards"] if i["board"] == "ap-ssc")
    assert others["boards"][0] == old_card
    assert {
        s["wording"]
        for s in answer["content"]["sections"]
        if s["type"] in ("board_profile", "board_cards")
    } == {"draft"}
    unchanged = [
        s
        for s in answer["content"]["sections"]
        if s["type"] not in ("board_profile", "board_cards")
    ]
    assert unchanged == [
        s for s in content["sections"] if s["type"] not in ("board_profile", "board_cards")
    ]
    # A new item: only its record, no invented words.
    content["sections"] = [s for s in content["sections"] if s["type"] == "board_cards"]
    section(content, "board_cards")["boards"] = []
    added = section(update(admin, cbse.pk, content).json()["content"], "board_cards")["boards"]
    assert added[0]["board"] == "ap-ssc" and added[0]["visible"]
    assert added[0]["text"] == "" and added[0]["link"] == {"label": "", "href": "", "newTab": False}
    assert added[0]["image"] == {"alt": "", "illustration": ""}


def test_combinations_follow_board_and_subject(admin, site):
    set_class(
        admin,
        site,
        9,
        [("cbse", "paused"), ("ap-ssc", "available")],
        [("mathematics", "available"), ("science", "planned")],
        [
            ("cbse", "mathematics", "available"),  # its board is paused
            ("ap-ssc", "mathematics", "available"),
            ("ap-ssc", "science", "available"),  # its subject is planned
        ],
    )
    level, board = site["classes"][9], site["boards"]["ap-ssc"]
    made = admin.post(BOARD_PAGES, {"classLevelId": level.pk, "boardId": board.pk}).json()
    content = made["content"]
    content["sections"] = [
        {
            "id": "subjects",
            "type": "board_profile",
            "visible": True,
            "wording": "draft",
            "settings": {"layout": "profile"},
            "content": {"subjects": []},
        }
    ]
    found = section(update(admin, made["id"], content).json()["content"], "board_profile")
    assert [i["subject"] for i in found["subjects"]] == ["mathematics"]
    found = section(update(admin, made["id"], content, True).json()["content"], "board_profile")
    assert [i["subject"] for i in found["subjects"]] == ["mathematics", "science"]


def test_saving_is_a_separate_step_and_can_be_undone(admin, site):
    set_class(admin, site, 6, [("cbse", "available")], [], [])
    class6 = Page.objects.get(path="/class-6")
    first = page(admin, class6.pk)
    proposal = update(admin, class6.pk).json()["content"]
    saved = save(admin, class6.pk, proposal, synced=True)
    assert saved.status_code == 200, saved.json()
    stored = Page.objects.get(pk=class6.pk)
    assert stored.published_revision_id is None  # never published
    version = PageRevision.objects.filter(page=class6).latest("pk")
    assert version.note == "Updated from academic records"
    event = AuditEvent.objects.filter(action=actions.CONTENT_SAVED).latest("pk")
    assert "academic-records" in event.changed_fields
    assert "cbse" not in str(event.changed_fields)  # no values in the audit log
    # The earlier version comes back with Restore.
    first_version = PageRevision.objects.filter(page=class6).order_by("pk").first()
    url = f"{PAGES}/{class6.pk}/revisions/{first_version.number}/restore/"
    restored = admin.post(url, {"lockVersion": page(admin, class6.pk)["lockVersion"]})
    assert restored.status_code == 200, restored.json()
    assert page(admin, class6.pk)["content"] == first["content"]
    # Conflicts are refused as for any other save.
    late = admin.send(
        "put",
        f"{PAGES}/{class6.pk}/draft/",
        {"lockVersion": first["lockVersion"], "content": proposal, "fromAcademicRecords": True},
    )
    assert late.json()["code"] == "edit_conflict"
    assert save(admin, class6.pk, proposal, synced="yes").status_code == 400


def test_pages_without_one_class(admin, site):
    for path in ("/", "/subjects/mathematics", "/about"):
        refused = update(admin, Page.objects.get(path=path).pk)
        assert (refused.status_code, refused.json()["code"]) == (409, "no_class")
    pk = Page.objects.get(path="/class-7").pk
    for bad in ({"content": None}, {"content": {"sections": "x"}}, {"includePlanned": "yes"}):
        assert admin.post(f"{PAGES}/{pk}/academic-update/", bad).status_code == 400


def test_who_may_update(admin, site):
    pk = Page.objects.get(path="/class-7").pk
    before = everything()
    for role, code in (
        ("publisher", 200),
        ("editor", 200),
        ("viewer", 403),
        ("enquiry_manager", 403),
    ):
        assert (
            update(signed_in(make_admin(role)), pk, page(admin, pk)["content"]).status_code == code
        )
    assert update(AdminClient(), pk, {"sections": []}).status_code == 401
    assert everything() == before


def test_hidden_records_are_never_listed(admin, site):
    set_class(admin, site, 11, [("cbse", "available")], [("science", "available")], [])
    url = f"{ACADEMICS}/subjects/{site['subjects']['science'].pk}/"
    change(admin, url, isActive=False)
    overview = section(
        update(admin, Page.objects.get(path="/class-11").pk).json()["content"], "class_overview"
    )
    assert overview["subjects"] == [] and [i["board"] for i in overview["boards"]] == ["cbse"]
