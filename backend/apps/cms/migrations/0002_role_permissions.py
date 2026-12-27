"""Grant the website CMS and academic-structure permissions to the five
Admin Console role groups (fixed table, approved decision 15):

    Super Admin      everything
    Publisher        view, edit, publish, menus, academic view + manage
    Editor           view, edit, academic view
    Enquiry Manager  none
    Viewer           view, academic view

Only group permissions change; no users or content are created. Reversing
removes exactly these permissions from the groups.
"""

from django.db import migrations

CMS = {
    "view_cms": "Can view website content",
    "edit_content": "Can edit website content and submit it for review",
    "publish_content": "Can publish and unpublish website content",
    "manage_pages": "Can create and delete custom pages",
    "manage_navigation": "Can manage menus",
    "manage_settings": "Can manage site settings",
}
ACADEMICS = {
    "view_academics": "Can view academic structure",
    "manage_academics": "Can manage academic structure",
}
GRANTS = {
    "Super Admin": [*CMS, *ACADEMICS],
    "Publisher": [
        "view_cms",
        "edit_content",
        "publish_content",
        "manage_navigation",
        "view_academics",
        "manage_academics",
    ],
    "Editor": ["view_cms", "edit_content", "view_academics"],
    "Enquiry Manager": [],
    "Viewer": ["view_cms", "view_academics"],
}


def _permissions(apps):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    found = {}
    for (app_label, model), names in (("cms", "page"), CMS), (("academics", "programme"), ACADEMICS):
        content_type, _ = ContentType.objects.get_or_create(app_label=app_label, model=model)
        for codename, name in names.items():
            found[codename] = Permission.objects.get_or_create(
                content_type=content_type, codename=codename, defaults={"name": name}
            )[0]
    return found


def grant(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    permissions = _permissions(apps)
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.add(*[permissions[codename] for codename in GRANTS[group.name]])


def revoke(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ours = Permission.objects.filter(
        content_type__app_label__in=("cms", "academics"), codename__in=[*CMS, *ACADEMICS]
    )
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.remove(*ours)


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0001_initial"),
        ("academics", "0001_initial"),
        ("accounts", "0003_admin_roles"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, revoke)]
