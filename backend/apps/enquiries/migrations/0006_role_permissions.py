"""Grant the enquiry permissions to the Admin Console role groups
(owner decisions E1 and E2, 2026-12-22):

    Super Admin      view, change, delete
    Enquiry Manager  view, change
    Publisher        none
    Editor           none
    Viewer           none

These are Django's own permissions for enquiries_submission; no new
permission is invented. "delete" is reserved for Super Admin, but nothing
uses it yet: permanent deletion is not implemented (owner decision E8).

Only group permissions change; no users or enquiries are created. Reversing
removes exactly these permissions from the groups.
"""

from django.db import migrations

NAMES = {
    "view_submission": "Can view submission",
    "change_submission": "Can change submission",
    "delete_submission": "Can delete submission",
}
GRANTS = {
    "Super Admin": ["view_submission", "change_submission", "delete_submission"],
    "Enquiry Manager": ["view_submission", "change_submission"],
}


def grant(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(app_label="enquiries", model="submission")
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
    ours = Permission.objects.filter(content_type__app_label="enquiries", codename__in=NAMES)
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.remove(*ours)


class Migration(migrations.Migration):
    dependencies = [
        ("enquiries", "0005_notes_and_history"),
        ("accounts", "0003_admin_roles"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, revoke)]
