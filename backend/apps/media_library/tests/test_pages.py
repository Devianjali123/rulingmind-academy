"""Images on website pages: choosing, replacing, and nothing changing by itself."""

from __future__ import annotations

import json
import threading

import pytest
from django.core.management import call_command
from django.db import connection

from apps.academics.models import ClassLevel
from apps.adminconsole.tests.helpers import make_admin, signed_in
from apps.cms import importer
from apps.cms.models import Page, PageRevision
from apps.cms.sections import validate_document
from apps.cms.tests.helpers import make_page, page_url, save
from apps.media_library.models import MediaAsset, MediaVersion

from .helpers import URL, act, detail, document_with, make_live, media_of, picture, send, upload

pytestmark = pytest.mark.django_db


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def import_website():
    data = importer.load_export()
    importer.run_import(data, fingerprint=importer.analyse(data).fingerprint)


def replace(client, image, pages=(), data=None, **fields):
    rows = [{"id": page.pk, "lockVersion": page.lock_version} for page in pages]
    return send(
        client,
        f"{URL}{image['id']}/replace/",
        data or picture(color=(200, 0, 0)),
        lockVersion=image["lockVersion"],
        pages=json.dumps(rows),
        **fields,
    )


# --- the page document ------------------------------------------------------------


def test_the_23_pages_are_unchanged_by_this_stage():
    """Pages without uploaded images are stored exactly as before."""
    import_website()
    assert Page.objects.count() == 23
    for page in Page.objects.all():
        cleaned, errors, _ = validate_document(page.draft_content, page.kind)
        assert not errors and cleaned == page.draft_content
        assert '"media"' not in json.dumps(page.draft_content)


def test_an_uploaded_image_takes_the_place_of_artwork(editor):
    image, page = upload(editor), make_page()
    document = document_with(image)
    document["sections"][0]["content"]["image"]["illustration"] = "about"
    assert save(editor, page, document).status_code == 200
    page.refresh_from_db()
    stored = page.draft_content["sections"][0]["content"]["image"]
    assert stored == {
        "illustration": "",
        "alt": "A description",
        "media": {"id": image["id"], "version": 1},
    }
    document["sections"][0]["content"]["image"] = {"illustration": "about", "media": None}
    save(editor, page, document)
    page.refresh_from_db()
    stored = page.draft_content["sections"][0]["content"]["image"]
    assert stored == {"illustration": "about", "alt": ""}


@pytest.mark.parametrize(
    "media",
    [
        {"id": "0" * 32, "version": 1},
        {"id": "REAL", "version": 2},
        {"id": "REAL", "version": True},
        {"id": "REAL"},
        {"id": "REAL", "version": 1, "src": "https://example.com/x.png"},
        {"id": "https://example.com/x.png", "version": 1},
        "https://example.com/x.png",
        ["REAL"],
    ],
)
def test_only_images_of_the_library_are_accepted(editor, media):
    image, page = upload(editor), make_page()
    document = document_with(image)
    value = json.loads(json.dumps(media).replace("REAL", image["id"]))
    document["sections"][0]["content"]["image"]["media"] = value
    response = save(editor, page, document)
    assert response.status_code == 400
    assert response.json()["errors"][0]["path"] == "sections[0].content.image.media"


def test_the_editor_receives_the_names_of_the_images(editor):
    image, page = upload(editor, name="Hill"), make_page()
    assert editor.get(page_url(page)).json()["images"] == {}
    save(editor, page, document_with(image))
    assert editor.get(page_url(page)).json()["images"] == {
        image["id"]: {"name": "Hill", "altText": "", "current": 1}
    }


def test_an_image_in_the_bin_cannot_be_chosen(editor):
    publisher = signed_in(make_admin("publisher"))
    image, page = upload(editor), make_page()
    save(editor, page, document_with(image))
    number = page.revisions.first().number
    save(editor, page, document_with())
    act(publisher, image, "bin")
    assert "recycle bin" in save(editor, page, document_with(image)).content.decode()
    page.refresh_from_db()
    url = page_url(page, f"revisions/{number}/restore/")
    response = editor.post(url, {"lockVersion": page.lock_version})
    assert response.status_code == 400 and "recycle bin" in response.content.decode()
    act(publisher, detail(publisher, image), "restore")
    assert editor.post(url, {"lockVersion": page.lock_version}).status_code == 200
    assert media_of(page) == [{"id": image["id"], "version": 1}]


# --- where an image is used -------------------------------------------------------


def test_uses_name_the_page_section_and_version(editor):
    image = upload(editor)
    page, other = make_page("/class-6", "class"), make_page("/class-7", "class")
    save(editor, page, document_with(image, image))
    make_live(page)
    save(editor, page, document_with(image))
    uses = detail(editor, image)["uses"]
    assert [use["path"] for use in uses] == ["/class-6"]
    assert len(uses[0]["draft"]) == 1 and len(uses[0]["live"]) == 2
    assert uses[0]["draft"][0]["version"] == 1
    assert uses[0]["draft"][0]["section"].endswith(": Part 0")
    other.refresh_from_db()
    assert other.lock_version == 1


# --- replacing --------------------------------------------------------------------


def test_replacing_changes_only_the_ticked_drafts(editor):
    image = upload(editor)
    pages = [make_page(f"/class-{n}", "class") for n in (6, 7, 8)]
    for page in pages:
        assert save(editor, page, document_with(image)).status_code == 200
        page.refresh_from_db()
    live = make_live(pages[0])
    response = replace(editor, image, [pages[0], pages[2]])
    assert response.status_code == 200, response.content
    assert response.json()["updatedPages"] == 2
    assert response.json()["image"]["current"]["number"] == 2
    assert [media_of(page)[0]["version"] for page in pages] == [2, 1, 2]
    live.refresh_from_db()
    assert live.content["sections"][0]["content"]["image"]["media"]["version"] == 1
    assert pages[0].has_unpublished_changes
    assert [r.kind for r in pages[2].revisions.all()] == ["save", "save"]
    for number in (1, 2):  # both pictures can still be shown
        assert editor.get(f"{URL}{image['id']}/file/{number}/full/").status_code == 200


def test_replacing_is_all_or_nothing(editor):
    image = upload(editor)
    pages = [make_page(f"/class-{n}", "class") for n in (6, 7)]
    for page in pages:
        save(editor, page, document_with(image))
        page.refresh_from_db()
    Page.objects.filter(pk=pages[1].pk).update(lock_version=9)  # someone else saved
    response = replace(editor, image, pages)
    assert (response.status_code, response.json()["code"]) == (409, "edit_conflict")
    assert media_of(pages[0])[0]["version"] == 1
    assert MediaVersion.objects.count() == 1
    unused = make_page("/class-8", "class")
    assert replace(editor, image, [unused]).json()["code"] == "not_used"
    assert replace(editor, image, data=picture()).json()["code"] == "same_picture"
    assert replace(editor, image, rightsConfirmed="false").status_code == 400
    assert replace(editor, {**image, "lockVersion": 7}).json()["code"] == "edit_conflict"
    assert MediaVersion.objects.count() == 1


def test_a_page_in_review_must_be_submitted_again(editor):
    image, page = upload(editor), make_page()
    save(editor, page, document_with(image))
    Page.objects.update(review_state="in_review")
    page.refresh_from_db()
    assert detail(editor, image)["uses"][0]["inReview"] is True
    replace(editor, image, [page])
    page.refresh_from_db()
    assert page.review_state == "none"


def test_going_back_to_an_earlier_picture(editor):
    image, page = upload(editor), make_page()
    save(editor, page, document_with(image))
    page.refresh_from_db()
    image = replace(editor, image, [page]).json()["image"]
    page.refresh_from_db()
    rows = [{"id": page.pk, "lockVersion": page.lock_version}]
    response = act(editor, image, "versions/1/use", pages=rows)
    assert response.status_code == 200 and response.json()["updatedPages"] == 1
    assert media_of(page)[0]["version"] == 1
    image = response.json()["image"]
    assert act(editor, image, "versions/1/use").json()["code"] == "same_picture"
    assert act(editor, image, "versions/5/use").status_code == 404


def test_old_page_versions_keep_the_old_picture(editor):
    image, page = upload(editor), make_page()
    save(editor, page, document_with(image))
    page.refresh_from_db()
    replace(editor, image, [page])
    first = page.revisions.order_by("number").first()
    page.refresh_from_db()
    url = page_url(page, f"revisions/{first.number}/restore/")
    assert editor.post(url, {"lockVersion": page.lock_version}).status_code == 200
    assert media_of(page)[0]["version"] == 1


# --- independence and timing ------------------------------------------------------


def test_one_class_does_not_affect_the_others(editor):
    import_website()
    image = upload(editor)
    others = Page.objects.exclude(path="/class-9").order_by("pk")
    before = list(others.values())
    page = Page.objects.get(path="/class-9")
    document = page.draft_content
    document["sections"][0]["content"]["image"] = {
        "alt": "",
        "media": {"id": image["id"], "version": 1},
    }
    assert save(editor, page, document).status_code == 200
    page.refresh_from_db()
    replace(editor, image, [page])
    assert list(others.values()) == before
    assert Page.objects.filter(published_revision=None).count() == 23
    assert ClassLevel.objects.count() == 7


@pytest.mark.django_db(transaction=True)
def test_deleting_waits_for_a_page_that_is_being_saved(monkeypatch):
    """Someone adds the image to a page at the same moment as it is deleted."""
    call_command("migrate", "accounts", "0002", verbosity=0)  # rebuild the role groups
    call_command("migrate", verbosity=0)
    editor = signed_in(make_admin("editor"))
    publisher = signed_in(make_admin("publisher"))
    image, page = upload(editor), make_page()
    saving, finish = threading.Event(), threading.Event()
    from apps.cms import services

    original = services.add_revision

    def slow(*args, **kwargs):
        saving.set()
        assert finish.wait(20)
        return original(*args, **kwargs)

    monkeypatch.setattr(services, "add_revision", slow)
    answers = {}

    def run(name, call):
        def work():
            try:
                answers[name] = call().status_code
            finally:
                connection.close()

        thread = threading.Thread(target=work)
        thread.start()
        return thread

    first = run("save", lambda: save(editor, page, document_with(image), lock=1))
    assert saving.wait(20)
    second = run("delete", lambda: act(publisher, image, "bin"))
    second.join(1.5)
    assert second.is_alive(), "the deletion must wait for the page"
    finish.set()
    first.join(20)
    second.join(20)
    assert answers == {"save": 200, "delete": 409}
    assert MediaAsset.objects.get().binned_at is None
    assert PageRevision.objects.count() == 1
