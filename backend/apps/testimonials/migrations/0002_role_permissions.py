"""Grant the testimonial permissions to the Admin Console role groups
(owner decision T1, 2026-12-22):

    Super Admin      view, edit, publish, record consent withdrawal
    Publisher        view, edit, publish, record consent withdrawal
    Editor           view, edit, record consent withdrawal
    Viewer           view
    Enquiry Manager  none

Publishing also needs a second person (two-person rule); that check is made
by the services in Stage 5-2, not by these permissions.

Only group permissions change; no users or testimonials are created.
Reversing removes exactly these permissions from the groups.
"""

from django.db import migrations

NAMES = {
    "view_testimonial": "Can view testimonials and their consent records",
    "edit_testimonial": "Can prepare, edit and send testimonials for review",
    "publish_testimonial": "Can approve, publish and unpublish testimonials",
    "record_consent_withdrawal": "Can record that consent was withdrawn",
}
ALL = list(NAMES)
GRANTS = {
    "Super Admin": ALL,
    "Publisher": ALL,
    "Editor": ["view_testimonial", "edit_testimonial", "record_consent_withdrawal"],
    "Viewer": ["view_testimonial"],
}


def grant(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="testimonials", model="testimonial"
    )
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
    ours = Permission.objects.filter(content_type__app_label="testimonials", codename__in=NAMES)
    for group in Group.objects.filter(name__in=GRANTS):
        group.permissions.remove(*ours)


class Migration(migrations.Migration):
    dependencies = [
        ("testimonials", "0001_initial"),
        ("accounts", "0003_admin_roles"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, revoke)]
