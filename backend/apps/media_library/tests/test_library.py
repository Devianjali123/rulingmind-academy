"""Media Library API: access, uploads, details, search, folders, recycle bin."""

from __future__ import annotations

import json

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.adminconsole.tests.helpers import AdminClient, make_admin, signed_in
from apps.audit.models import AuditEvent
from apps.cms.models import SiteArea
from apps.cms.tests.helpers import CMS, make_page, page_url, put, save, valid_document
from apps.media_library import storage
from apps.media_library.models import MediaAsset, MediaVersion

from .helpers import URL, act, detail, document_with, make_live, picture, send, upload

pytestmark = pytest.mark.django_db
ROLES = ("super_admin", "publisher", "editor", "viewer", "enquiry_manager")


@pytest.fixture
def admin():
    return signed_in(make_admin("super_admin"))


@pytest.fixture
def editor():
    return signed_in(make_admin("editor"))


def files_on_disk() -> list[str]:
    root = storage.root()
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


# --- access -----------------------------------------------------------------------


@pytest.mark.parametrize("role", ROLES)
def test_what_each_role_may_do(role):
    owner = signed_in(make_admin("super_admin", "owner@example.test"))
    image, spare, gone = (
        upload(owner, picture(color=(n * 80, 0, 0)), name=f"Image {n}") for n in range(3)
    )
    act(owner, gone, "bin")
    gone = detail(owner, gone)
    client = signed_in(make_admin(role))
    view = role != "enquiry_manager"
    manage = role in ("super_admin", "publisher", "editor")
    binning = role in ("super_admin", "publisher")
    one, file = f"{URL}{image['id']}/", f"{URL}{image['id']}/file/1/thumb/"
    results = {
        "list": (client.get(URL), view),
        "open": (client.get(one), view),
        "file": (client.get(file), view),
        "folders": (client.get(f"{URL}folders/"), view),
        "upload": (send(client, URL, picture(color=(9, 9, 9)), name="New"), manage),
        "edit": (client.patch(one, {"lockVersion": 1, "description": "x"}), manage),
        "replace": (
            send(client, f"{one}replace/", picture(color=(8, 8, 8)), lockVersion=2),
            manage,
        ),
        "use-version": (act(client, {**image, "lockVersion": 3}, "versions/1/use"), manage),
        "add-folder": (client.post(f"{URL}folders/", {"name": "Classes"}), manage),
        "bin": (act(client, spare, "bin"), binning),
        "restore": (act(client, gone, "restore"), binning),
        "purge": (act(client, gone, "purge"), role == "super_admin"),
    }
    for name, (response, allowed) in results.items():
        if name == "purge" and allowed:
            assert response.status_code == 409  # it was just restored, so not in the bin
        else:
            assert (response.status_code < 300) == allowed, (name, response.content)
            assert allowed or response.status_code == 403, name


def test_nothing_without_signing_in(editor):
    image = upload(editor)
    stranger = AdminClient()
    for url in ("", f"{image['id']}/", f"{image['id']}/file/1/full/", "folders/"):
        assert stranger.get(URL + url).status_code == 401
    assert send(stranger, URL, picture(), name="x").status_code == 401


def test_upload_needs_the_security_token(editor):
    editor.token = "wrong"
    assert send(editor, URL, picture(), name="x").json()["code"] == "csrf_failed"
    assert not MediaAsset.objects.exists()


def test_picture_response_is_locked_down(editor):
    image = upload(editor)
    response = editor.get(f"{URL}{image['id']}/file/1/thumb/")
    assert response["Content-Type"] == "image/webp"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in response["Content-Security-Policy"]
    assert "no-store" in response["Cache-Control"] and "noindex" in response["X-Robots-Tag"]
    for path in ("file/2/thumb/", "file/1/huge/", "file/1/..%2Ffull/"):
        assert editor.get(f"{URL}{image['id']}/{path}").status_code == 404


# --- uploading --------------------------------------------------------------------


def test_upload_stores_details_and_files(editor):
    folder = editor.post(f"{URL}folders/", {"name": "Classes"}).json()["id"]
    image = upload(
        editor, name="Maths lab", description="Two\nlines", altText="A lab", folder=str(folder)
    )
    assert (image["name"], image["description"]) == ("Maths lab", "Two\nlines")
    assert image["folder"] == {"id": folder, "name": "Classes"}
    assert (image["kind"], image["altText"], image["useCount"]) == ("image", "A lab", 0)
    version = MediaVersion.objects.get()
    assert files_on_disk() == sorted(f"{version.folder_path}/{n}.webp" for n in version.files)
    assert "photo.jpg" not in json.dumps(image)  # the file name is not kept


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"rightsConfirmed": "false"}, "rightsConfirmed"),
        ({"showsPeople": "true"}, "consentConfirmed"),
        ({"name": ""}, "name"),
        ({"name": "<b>bold</b>"}, "name"),
        ({"kind": "video"}, "kind"),
        ({"folder": "999"}, "folder"),
    ],
)
def test_refused_details(editor, fields, field):
    response = send(editor, URL, picture(), **{"name": "Test", **fields})
    assert response.status_code == 400
    assert list(response.json()["fields"]) == [field]
    assert not MediaAsset.objects.exists() and not files_on_disk()


def test_consent_is_recorded(editor):
    image = upload(editor, showsPeople="true", consentConfirmed="true")
    assert image["current"]["showsPeople"] is True
    assert image["current"]["uploadedBy"] == "editor@example.test"


def test_a_fake_image_is_refused(editor):
    response = send(editor, URL, b"<script>alert(1)</script>", name="Fake")
    assert response.status_code == 400 and "file" in response.json()["fields"]
    assert send(editor, URL, None, name="No file").status_code == 400
    assert not files_on_disk()


def test_the_same_picture_twice(admin):
    image = upload(admin, name="First")
    response = send(admin, URL, picture(), name="Second")
    assert response.status_code == 409 and "“First”" in response.json()["message"]
    act(admin, image, "bin")
    assert "recycle bin" in send(admin, URL, picture(), name="Second").json()["message"]
    assert send(admin, URL, picture(), name="Second", allowCopy="true").status_code == 201


def test_requests_that_are_too_large(editor, settings):
    response = send(editor, URL, b"0" * (6 * 1024 * 1024 + 1), name="Big")
    assert (response.status_code, response.json()["code"]) == (413, "too_large")
    response = send(editor, URL, b"0" * (5 * 1024 * 1024 + 1), name="Big")
    assert response.status_code == 400 and "5 MB" in response.json()["message"]


def test_the_library_has_a_limit(editor, settings):
    settings.MEDIA_LIBRARY = {**settings.MEDIA_LIBRARY, "MAX_TOTAL_BYTES": 10}
    assert send(editor, URL, picture(), name="x").json()["code"] == "library_full"
    assert not files_on_disk()


def test_upload_rate_is_per_person(editor, settings):
    settings.MEDIA_LIBRARY = {**settings.MEDIA_LIBRARY, "UPLOAD_RATE": "2/hour"}
    for n in range(2):
        upload(editor, picture(color=(n, n, n)))
    assert send(editor, URL, picture(), name="x").status_code == 429
    other = signed_in(make_admin("publisher"))
    assert send(other, URL, picture(), name="x").status_code == 201


def test_files_are_removed_when_the_database_fails(editor, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("stopped halfway")

    monkeypatch.setattr("apps.media_library.services.record", broken)
    with pytest.raises(RuntimeError):
        send(editor, URL, picture(), name="x")
    assert not MediaAsset.objects.exists() and not files_on_disk()


# --- finding and editing ----------------------------------------------------------


def names(client, query="") -> list[str]:
    return [row["name"] for row in client.get(f"{URL}?{query}").json()["results"]]


def test_search_filters_and_order(editor):
    folder = editor.post(f"{URL}folders/", {"name": "Classes"}).json()["id"]
    a = upload(editor, picture(color=(1, 0, 0)), name="Blackboard", folder=folder)
    upload(editor, picture(color=(2, 0, 0)), name="Campus", description="near the blackboard")
    upload(editor, picture(color=(3, 0, 0)), name="Crest", kind="logo")
    page = make_page()
    assert save(editor, page, document_with(a)).status_code == 200
    assert names(editor) == ["Crest", "Campus", "Blackboard"]
    assert (
        names(editor, "sort=oldest")
        == names(editor, "sort=name")
        == [
            "Blackboard",
            "Campus",
            "Crest",
        ]
    )
    assert names(editor, "q=BLACKBOARD") == ["Campus", "Blackboard"]
    assert names(editor, "q=%25") == []
    assert names(editor, "kind=logo") == ["Crest"]
    assert names(editor, f"folder={folder}") == names(editor, "use=used") == ["Blackboard"]
    assert names(editor, "folder=none") == names(editor, "use=unused") == ["Crest", "Campus"]
    assert names(editor, "period=week&q=crest") == ["Crest"]
    MediaAsset.objects.filter(name="Crest").update(created_at="2020-01-01T00:00:00Z")
    assert names(editor, "period=year") == ["Campus", "Blackboard"]
    assert editor.get(f"{URL}?folder=abc").status_code == 400


def test_pages_of_24(editor):
    first = upload(editor)
    version = MediaVersion.objects.get()
    for n in range(24):
        asset = MediaAsset.objects.create(name=f"Copy {n}")
        MediaVersion.objects.create(
            asset=asset,
            number=1,
            folder_path=f"{n:02x}/{n:032x}",
            width=1,
            height=1,
            source_format="PNG",
            source_sha256="",
            total_bytes=1,
            files=version.files,
        )
    one, two = (editor.get(f"{URL}?page={n}").json() for n in (1, 2))
    assert (len(one["results"]), len(two["results"])) == (24, 1)
    assert two["results"][0]["id"] == first["id"]
    assert (one["pages"], one["found"], one["total"]) == (2, 25, 25)
    assert editor.get(f"{URL}?page=99").json()["page"] == 2


def test_edit_details(editor):
    image = upload(editor)
    url = f"{URL}{image['id']}/"
    response = editor.patch(url, {"lockVersion": 1, "name": "New name", "altText": "Words"})
    assert response.json()["name"] == "New name" and response.json()["lockVersion"] == 2
    event = AuditEvent.objects.get(action="media.updated")
    assert event.changed_fields == ["alt_text", "name"] and event.target_label == "New name"
    assert editor.patch(url, {"lockVersion": 1, "name": "Late"}).json()["code"] == "edit_conflict"
    assert editor.patch(url, {"lockVersion": 2, "uid": "x"}).status_code == 400
    assert editor.patch(url, {"lockVersion": 2, "name": " "}).status_code == 400


def test_folders(admin):
    folder = admin.post(f"{URL}folders/", {"name": "Classes"}).json()["id"]
    assert admin.post(f"{URL}folders/", {"name": "classes"}).json()["fields"]["name"]
    assert admin.post(f"{URL}folders/", {"name": ""}).status_code == 400
    url = f"{URL}folders/{folder}/"
    assert admin.patch(url, {"name": "Class pages"}).json()["results"][0]["name"] == "Class pages"
    image = upload(admin, folder=folder)
    delete = {"HTTP_X_CSRFTOKEN": admin.token}
    assert admin.client.delete(url, **delete).json()["code"] == "folder_not_empty"
    admin.patch(f"{URL}{image['id']}/", {"lockVersion": 1, "folder": None})
    assert admin.client.delete(url, **delete).json() == {"results": []}
    editor = signed_in(make_admin("editor"))
    folder = editor.post(f"{URL}folders/", {"name": "Other"}).json()["id"]
    response = editor.client.delete(f"{URL}folders/{folder}/", HTTP_X_CSRFTOKEN=editor.token)
    assert response.status_code == 403


# --- recycle bin ------------------------------------------------------------------


def test_bin_restore_and_permanent_deletion(admin):
    image = upload(admin)
    assert act(admin, image, "purge").json()["code"] == "wrong_place"
    binned = act(admin, image, "bin").json()
    assert binned["binnedAt"] and names(admin) == [] and names(admin, "bin=1") == ["Test image"]
    assert files_on_disk()
    assert act(admin, binned, "bin").json()["code"] == "wrong_place"
    restored = act(admin, binned, "restore").json()
    assert restored["binnedAt"] is None and names(admin) == ["Test image"]
    binned = act(admin, restored, "bin").json()
    assert act(admin, restored, "purge").json()["code"] == "edit_conflict"


@pytest.mark.django_db(transaction=True)
def test_permanent_deletion_removes_the_files():
    from django.core.management import call_command as run

    run("migrate", "accounts", "0002", verbosity=0)  # rebuild the role groups
    run("migrate", verbosity=0)
    admin = signed_in(make_admin("super_admin"))
    kept = upload(admin, picture(color=(5, 5, 5)), name="Kept")
    image = act(admin, upload(admin), "bin").json()
    before = files_on_disk()
    assert act(admin, image, "purge").status_code == 200
    left = MediaVersion.objects.get()
    assert left.asset.uid == kept["id"] and len(files_on_disk()) < len(before)
    assert {name.rsplit("/", 1)[0] for name in files_on_disk()} == {left.folder_path}


def choose_logo(client, value):
    """Save a logo in the draft of Website details (made-up names)."""
    url = f"{CMS}/site/details/"
    content = {
        "names": {"siteName": "Test", "tagline": "Test"},
        "logos": {"onDark": value},
        "portal": {"label": "Test", "address": "https://learn.rulingmind.com"},
    }
    lock = client.get(url).json()["lockVersion"]
    return put(client, f"{url}draft/", {"lockVersion": lock, "content": content})


@pytest.mark.parametrize("where", ["draft", "live", "logo"])
def test_images_in_use_cannot_be_deleted(admin, where):
    image = upload(admin, picture(fmt="PNG"), kind="logo")
    page = make_page()
    if where == "logo":
        response = choose_logo(admin, {"media": {"id": image["id"], "version": 1}})
        assert response.status_code == 200, response.content
    else:
        save(admin, page, document_with(image))
        if where == "live":
            make_live(page)
            save(admin, page, document_with())
    assert act(admin, image, "bin").json()["code"] == "in_use"
    assert detail(admin, image)["useCount"] == 1
    assert MediaAsset.objects.get().binned_at is None


def test_images_in_older_page_versions_stay_in_the_bin(admin):
    image = upload(admin)
    page = make_page()
    save(admin, page, document_with(image))
    save(admin, page, document_with())
    assert detail(admin, image)["olderPageVersions"] == 1
    binned = act(admin, image, "bin").json()
    assert act(admin, binned, "purge").json()["code"] == "in_history"
    assert files_on_disk()


# --- audit, settings, backup ------------------------------------------------------


def test_audit_names_the_action_but_not_the_content(admin):
    secret = "Distinctive words 4K8"
    image = upload(admin, name="Crest", description=secret, altText=secret)
    binned = act(admin, image, "bin").json()
    act(admin, binned, "restore")
    folder = admin.post(f"{URL}folders/", {"name": "Classes"}).json()["id"]
    admin.patch(f"{URL}folders/{folder}/", {"name": "Other"})
    admin.client.delete(f"{URL}folders/{folder}/", HTTP_X_CSRFTOKEN=admin.token)
    events = AuditEvent.objects.filter(action__startswith="media.")
    assert set(events.values_list("action", flat=True)) == {
        "media.uploaded",
        "media.binned",
        "media.restored",
        "media.folder_created",
        "media.folder_renamed",
        "media.folder_deleted",
    }
    assert "Distinctive" not in json.dumps(list(AuditEvent.objects.values()), default=str)


def test_logo_setting(admin):
    logo = upload(admin, picture(fmt="PNG"), kind="logo", name="Crest")
    photo = upload(admin, picture(color=(4, 4, 4)), name="Photo")

    def stored():
        return admin.get(f"{CMS}/site/details/").json()["content"]["logos"]["onDark"]

    chosen = {"media": {"id": logo["id"], "version": 1}}
    assert choose_logo(admin, chosen).status_code == 200
    assert stored() == chosen
    use = detail(admin, logo)["uses"][0]
    assert (use["title"], use["draft"], use["live"]) == (
        "Website details and branding",
        [{"section": "Logo", "version": 1}],
        [],
    )
    response = admin.patch(f"{URL}{logo['id']}/", {"lockVersion": 1, "kind": "image"})
    assert response.json()["code"] == "in_use"
    for bad in (
        {"media": {"id": photo["id"], "version": 1}},
        {"media": {"id": logo["id"], "version": 2}},
        {"media": {"id": "0" * 32, "version": 1}},
        {"media": {"id": "../x", "version": 1}},
        {"id": logo["id"], "version": 1},
        "text",
    ):
        assert choose_logo(admin, bad).status_code == 400, bad
    publisher = signed_in(make_admin("publisher"))
    assert choose_logo(publisher, {}).status_code == 403
    assert choose_logo(admin, {}).status_code == 200 and stored() == {}
    # A kept version still names it, so it can go to the bin but not be destroyed.
    binned = act(admin, detail(admin, logo), "bin").json()
    assert act(admin, binned, "purge").json()["code"] == "in_history"
    assert SiteArea.objects.count() == 1


def test_backup_and_check(admin, tmp_path, capsys):
    upload(admin)
    call_command("media_check")
    target = tmp_path / "copy"
    call_command("media_backup", str(target))
    copied = [p for p in (target / "media").rglob("*") if p.is_file()]
    assert (
        len(copied)
        == len(files_on_disk())
        == len((target / "SHA256SUMS.txt").read_text().splitlines())
    )
    with pytest.raises(CommandError, match="already exists"):
        call_command("media_backup", str(target))
    with pytest.raises(CommandError, match="outside"):
        call_command("media_backup", str(storage.root() / "copy"))

    version = MediaVersion.objects.get()
    storage.path_of(version.folder_path, "full").write_bytes(b"damaged")
    storage.path_of(version.folder_path, "thumb").unlink()
    with pytest.raises(CommandError, match="1 missing and 1 damaged"):
        call_command("media_check")
    for path in copied:  # put the backup back
        (storage.root() / path.relative_to(target / "media")).write_bytes(path.read_bytes())
    call_command("media_check")


def test_calm_message_before_the_tables_exist(editor, monkeypatch):
    from django.db import ProgrammingError

    def missing(*args, **kwargs):
        raise ProgrammingError(1146, "Table 'media_mediaasset' doesn't exist")

    monkeypatch.setattr("apps.media_library.views.usage.current_uses", missing)
    response = editor.get(URL)
    assert (response.status_code, response.json()["code"]) == (503, "media_not_ready")
    assert "doesn't exist" not in response.json()["message"]


def test_everything_else_works_before_the_tables_exist(admin):
    """Until the migration is applied, no other screen may ask for the new tables."""
    page, document = make_page(), valid_document()
    document["seo"]["title"] = "New words"
    with CaptureQueriesContext(connection) as queries:
        for name in ("overview", "classes", "section-types", "pages", "site"):
            assert admin.get(f"/api/admin/cms/{name}/").status_code == 200
        assert admin.get(page_url(page)).status_code == 200
        assert admin.get(page_url(page, "preview/")).status_code == 200
        assert save(admin, page, document).status_code == 200
        assert admin.get("/api/admin/auth/session/").status_code == 200
    assert len(queries) > 20
    assert not [q["sql"] for q in queries if "`media_media" in q["sql"]]
