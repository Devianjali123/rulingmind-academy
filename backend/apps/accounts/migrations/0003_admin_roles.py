"""Create the five Admin Console role groups with their Phase 1 permissions.

System roles only: no user accounts are created. Reversing this migration
removes the groups (and therefore every role assignment).
"""

from django.db import migrations

ROLE_PERMISSIONS = {
    "Super Admin": ["access_admin_console", "manage_admin_users", "view_all_audit_events"],
    "Publisher": ["access_admin_console"],
    "Editor": ["access_admin_console"],
    "Enquiry Manager": ["access_admin_console"],
    "Viewer": ["access_admin_console"],
}
PERMISSION_NAMES = {
    "access_admin_console": "Can sign in to the Admin Console",
    "manage_admin_users": "Can manage admin users, roles and access",
    "view_all_audit_events": "Can view every audit log event",
}


def create_roles(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    Group = apps.get_model("auth", "Group")
    # Permissions are normally created after migrate; create them now so the
    # groups can reference them (post_migrate later finds them and skips).
    user_type, _ = ContentType.objects.get_or_create(app_label="accounts", model="user")
    permissions = {
        codename: Permission.objects.get_or_create(
            content_type=user_type, codename=codename, defaults={"name": name}
        )[0]
        for codename, name in PERMISSION_NAMES.items()
    }
    for group_name, codenames in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        group.permissions.set([permissions[c] for c in codenames])


def remove_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=ROLE_PERMISSIONS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_admin_security"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(create_roles, remove_roles)]
