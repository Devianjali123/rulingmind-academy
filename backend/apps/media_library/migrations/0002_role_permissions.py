"""Grant the Media Library permissions to the Admin Console role groups:

    Super Admin      upload/edit/replace, recycle bin, permanent deletion
    Publisher        upload/edit/replace, recycle bin
    Editor           upload/edit/replace
    Enquiry Manager  none
    Viewer           none (viewing needs only "view website content")

Only group permissions change; no users or images are created. Reversing
removes exactly these permissions from the groups.
"""

from django.db import migrations

NAMES = {
    "manage_media": "Can upload, edit and replace images",
    "bin_media": "Can move images to the recycle bin and restore them",
    "purge_media": "Can delete images permanently",
}
GRANTS = {
    "Super Admin": ["manage_media", "bin_media", "purge_media"],
    "Publisher": ["manage_media", "bin_media"],
    "Editor": ["manage_media"],
}


def grant(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(app_label="media", model="mediaasset")
    found = {
        codename: Permission.objects.get_or_create(
            content_type=content_type, codename=codename, defaults={"name": name}
        )[0]
        for codename, name in NAMES.items()
    }
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.add(*[found[codename] for codename in GRANTS[group.name]])


def revoke(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ours = Permission.objects.filter(content_type__app_label="media", codename__in=NAMES)
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.remove(*ours)


class Migration(migrations.Migration):
    dependencies = [
        ("media", "0001_initial"),
        ("accounts", "0003_admin_roles"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, revoke)]
