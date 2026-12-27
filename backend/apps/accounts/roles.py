"""Admin Console roles (approved in Phase 0).

Each role is a Django ``Group`` created by migration ``accounts.0003``. A staff
user has exactly one role group; the role decides permissions and whether MFA
is mandatory. The permission table is fixed (read-only in the console).

* Super Admin      - full access, including users, roles and the full audit log
* Publisher        - edit, review, publish and unpublish content (Phase 2+)
* Editor           - create, edit and submit content; never publish (Phase 2+)
* Enquiry Manager  - enquiries only: view, assign, change status, add notes
* Viewer           - read-only

MFA is mandatory for every role (owner decision, 2026-12-21).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    key: str
    name: str  # Group.name (unique)
    mfa_required: bool
    permissions: tuple[str, ...]  # "app_label.codename"


CONSOLE = "accounts.access_admin_console"
MANAGE_USERS = "accounts.manage_admin_users"
VIEW_ALL_AUDIT = "accounts.view_all_audit_events"

# Website CMS and academic structure (Phase 2A; granted by migration cms.0002).
VIEW_CMS = "cms.view_cms"
EDIT_CONTENT = "cms.edit_content"
PUBLISH_CONTENT = "cms.publish_content"
MANAGE_PAGES = "cms.manage_pages"
MANAGE_NAVIGATION = "cms.manage_navigation"
MANAGE_SETTINGS = "cms.manage_settings"
VIEW_ACADEMICS = "academics.view_academics"
MANAGE_ACADEMICS = "academics.manage_academics"

# Media Library (Phase 2B Stage 7; granted by migration media.0002). Viewing
# needs VIEW_CMS; choosing the logo needs MANAGE_SETTINGS.
MANAGE_MEDIA = "media.manage_media"
BIN_MEDIA = "media.bin_media"
PURGE_MEDIA = "media.purge_media"

# Enquiries (Stage 4B-1; granted by migration enquiries.0006). Django's own
# permissions for enquiries_submission (owner decisions E1, E2: 2026-12-22).
# DELETE_ENQUIRIES is reserved for Super Admin; nothing uses it yet, because
# permanent deletion is not implemented (owner decision E8).
VIEW_ENQUIRIES = "enquiries.view_submission"
CHANGE_ENQUIRIES = "enquiries.change_submission"
DELETE_ENQUIRIES = "enquiries.delete_submission"

# Testimonials (Stage 5-1; granted by migration testimonials.0002; owner
# decision T1, 2026-12-22). Editors prepare; a different Publisher or Super
# Admin approves and publishes (two-person rule, enforced in Stage 5-2).
VIEW_TESTIMONIALS = "testimonials.view_testimonial"
EDIT_TESTIMONIALS = "testimonials.edit_testimonial"
PUBLISH_TESTIMONIALS = "testimonials.publish_testimonial"
WITHDRAW_TESTIMONIAL_CONSENT = "testimonials.record_consent_withdrawal"

SUPER_ADMIN = Role(
    "super_admin",
    "Super Admin",
    True,
    (
        CONSOLE,
        MANAGE_USERS,
        VIEW_ALL_AUDIT,
        VIEW_CMS,
        EDIT_CONTENT,
        PUBLISH_CONTENT,
        MANAGE_PAGES,
        MANAGE_NAVIGATION,
        MANAGE_SETTINGS,
        VIEW_ACADEMICS,
        MANAGE_ACADEMICS,
        MANAGE_MEDIA,
        BIN_MEDIA,
        PURGE_MEDIA,
        VIEW_ENQUIRIES,
        CHANGE_ENQUIRIES,
        DELETE_ENQUIRIES,
        VIEW_TESTIMONIALS,
        EDIT_TESTIMONIALS,
        PUBLISH_TESTIMONIALS,
        WITHDRAW_TESTIMONIAL_CONSENT,
    ),
)
PUBLISHER = Role(
    "publisher",
    "Publisher",
    True,
    (
        CONSOLE,
        VIEW_CMS,
        EDIT_CONTENT,
        PUBLISH_CONTENT,
        MANAGE_NAVIGATION,
        VIEW_ACADEMICS,
        MANAGE_ACADEMICS,
        MANAGE_MEDIA,
        BIN_MEDIA,
        VIEW_TESTIMONIALS,
        EDIT_TESTIMONIALS,
        PUBLISH_TESTIMONIALS,
        WITHDRAW_TESTIMONIAL_CONSENT,
    ),
)
EDITOR = Role(
    "editor",
    "Editor",
    True,
    (
        CONSOLE,
        VIEW_CMS,
        EDIT_CONTENT,
        VIEW_ACADEMICS,
        MANAGE_MEDIA,
        VIEW_TESTIMONIALS,
        EDIT_TESTIMONIALS,
        WITHDRAW_TESTIMONIAL_CONSENT,
    ),
)
ENQUIRY_MANAGER = Role(
    "enquiry_manager", "Enquiry Manager", True, (CONSOLE, VIEW_ENQUIRIES, CHANGE_ENQUIRIES)
)
VIEWER = Role("viewer", "Viewer", True, (CONSOLE, VIEW_CMS, VIEW_ACADEMICS, VIEW_TESTIMONIALS))

ROLES: tuple[Role, ...] = (SUPER_ADMIN, PUBLISHER, EDITOR, ENQUIRY_MANAGER, VIEWER)
ROLES_BY_KEY = {role.key: role for role in ROLES}
ROLES_BY_NAME = {role.name: role for role in ROLES}


def role_of(user) -> Role | None:
    """The user's single admin role, or None (no role, or an ambiguous setup).

    Only active staff accounts can hold an admin role. Two role groups at once
    is treated as no role, so a configuration mistake never widens access.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    if not (user.is_active and user.is_staff and getattr(user, "role", None) == "staff"):
        return None
    cached = getattr(user, "_admin_role_cache", None)
    if cached is None:
        names = list(user.groups.filter(name__in=ROLES_BY_NAME).values_list("name", flat=True))
        cached = ROLES_BY_NAME[names[0]] if len(names) == 1 else False
        user._admin_role_cache = cached
    return cached or None


def can_approve_wording(user) -> bool:
    """Only a Super Admin or a Publisher may mark website wording as approved.

    Decided by role, separately from the permission to publish pages.
    """
    return role_of(user) in (SUPER_ADMIN, PUBLISHER)


def can_export_reports(user) -> bool:
    """Only a Super Admin or a Publisher may export a report (CSV, print/PDF).

    Decided by role (owner decision, Reports plan 2026-12-21), with no extra
    database permission. The report's own permissions still apply, and the
    admin activity report keeps its rule: everyone's events for a Super Admin,
    one's own for anyone else.
    """
    return role_of(user) in (SUPER_ADMIN, PUBLISHER)


def clear_role_cache(user) -> None:
    for attr in ("_admin_role_cache", "_perm_cache", "_group_perm_cache", "_user_perm_cache"):
        if hasattr(user, attr):
            delattr(user, attr)
