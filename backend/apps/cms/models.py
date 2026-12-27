"""Website CMS storage (Phase 2A: foundation only; tables start EMPTY).

* ``Page``          one row per website page. The editable draft is a whole-page
                    JSON document (see apps.cms.sections); the live version is
                    the published ``PageRevision`` it points to.
* ``PageRevision``  append-only snapshots: every draft save, submission,
                    publication, restore and import. All published (and
                    imported) revisions are kept; other revisions are trimmed
                    to the newest 100 per page.
* ``SiteArea`` / ``SiteAreaRevision``  the six site-wide areas (header, footer,
                    details, contact, search, legal; see apps.cms.site_areas)
                    with the same drafts, review, publishing and history.
* ``Menu`` / ``MenuItem`` / ``SiteSetting``  Phase 2A tables. They were never
                    used and are replaced by the areas (Stage 9).

Nothing here is read by the public website yet. Public routes switch
to this data only after an exact comparison with the current pages passes.
"""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from .sections import canonical_json, empty_document

PATH_VALIDATOR = RegexValidator(
    r"^/(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*)?$",
    "Use a path like /about or /class-10/cbse (lowercase, no trailing slash).",
)
# "/custom-pages" is where the website shows custom pages internally (Phase 2D C3).
RESERVED_PREFIXES = (
    "/admin",
    "/api",
    "/_next",
    "/static",
    "/media",
    "/draft",
    "/preview",
    "/custom-pages",
)


def checksum(document) -> str:
    return hashlib.sha256(canonical_json(document).encode()).hexdigest()


class Page(models.Model):
    class Kind(models.TextChoices):
        HOME = "home", "Homepage"
        STANDARD = "standard", "Standard page"
        CLASS = "class", "Class page"
        BOARD = "board", "Class and board page"
        SUBJECT = "subject", "Subject page"
        LEGAL = "legal", "Legal page"
        FORM = "form", "Form page"
        CUSTOM = "custom", "Custom page"

    class Review(models.TextChoices):
        NONE = "none", "Not submitted"
        IN_REVIEW = "in_review", "Waiting for review"
        CHANGES_REQUESTED = "changes_requested", "Changes requested"

    path = models.CharField(max_length=200, unique=True, validators=[PATH_VALIDATOR])
    kind = models.CharField(max_length=16, choices=Kind.choices)
    title = models.CharField(max_length=120, help_text="Name shown in the Admin Console.")
    is_system = models.BooleanField(
        default=False, help_text="Core website page: cannot be unpublished or deleted."
    )
    class_level = models.ForeignKey(
        "academics.ClassLevel", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    board = models.ForeignKey(
        "academics.Board", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    subject = models.ForeignKey(
        "academics.Subject", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    draft_content = models.JSONField(default=empty_document)
    draft_checksum = models.CharField(max_length=64, blank=True)
    lock_version = models.PositiveIntegerField(default=1)

    review_state = models.CharField(max_length=20, choices=Review.choices, default=Review.NONE)
    review_comment = models.CharField(max_length=1000, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    published_revision = models.ForeignKey(
        "PageRevision", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["path"]
        permissions = [
            ("view_cms", "Can view website content"),
            ("edit_content", "Can edit website content and submit it for review"),
            ("publish_content", "Can publish and unpublish website content"),
            ("manage_pages", "Can create and delete custom pages"),
            ("manage_navigation", "Can manage menus"),
            ("manage_settings", "Can manage site settings"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.path})"

    @property
    def has_unpublished_changes(self) -> bool:
        if self.published_revision_id is None:
            return True
        return self.draft_checksum != self.published_revision.checksum


class PageRevision(models.Model):
    class Kind(models.TextChoices):
        SAVE = "save", "Draft saved"
        SUBMIT = "submit", "Submitted for review"
        PUBLISH = "publish", "Published"
        RESTORE = "restore", "Restored from an earlier version"
        IMPORT = "import", "Imported from the current website"

    KEEP_ALWAYS = (Kind.PUBLISH, Kind.IMPORT)

    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    kind = models.CharField(max_length=16, choices=Kind.choices)
    content = models.JSONField()
    checksum = models.CharField(max_length=64)
    note = models.CharField(max_length=300, blank=True)
    restored_from = models.PositiveIntegerField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    author_email = models.CharField(max_length=254, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["page", "number"], name="cms_revision_number_unique")
        ]
        indexes = [models.Index(fields=["page", "kind", "number"], name="cms_revision_kind")]

    def __str__(self) -> str:
        return f"{self.page_id} #{self.number} ({self.kind})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Page revisions are append-only and cannot be changed.")
        super().save(*args, **kwargs)


class SiteArea(models.Model):
    """The draft and the published version of one site-wide area. The row is
    created by the first save; before that the area is empty."""

    key = models.CharField(max_length=20, unique=True)
    draft_content = models.JSONField(default=dict)
    draft_checksum = models.CharField(max_length=64, blank=True)
    lock_version = models.PositiveIntegerField(default=0)

    review_state = models.CharField(
        max_length=20, choices=Page.Review.choices, default=Page.Review.NONE
    )
    review_comment = models.CharField(max_length=1000, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    published_revision = models.ForeignKey(
        "SiteAreaRevision", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["pk"]

    def __str__(self) -> str:
        from .site_areas import BY_KEY

        return BY_KEY[self.key].label if self.key in BY_KEY else self.key

    @property
    def has_unpublished_changes(self) -> bool:
        if self.published_revision_id is None:
            return True
        return self.draft_checksum != self.published_revision.checksum


class SiteAreaRevision(models.Model):
    """Append-only versions of an area, kept like page versions."""

    area = models.ForeignKey(SiteArea, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    kind = models.CharField(max_length=16, choices=PageRevision.Kind.choices)
    content = models.JSONField()
    checksum = models.CharField(max_length=64)
    note = models.CharField(max_length=300, blank=True)
    restored_from = models.PositiveIntegerField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    author_email = models.CharField(max_length=254, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["area", "number"], name="cms_area_revision_number_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.area_id} #{self.number} ({self.kind})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Revisions are append-only and cannot be changed.")
        super().save(*args, **kwargs)


class Menu(models.Model):
    """Not used any more: see ``SiteArea``."""

    key = models.CharField(
        max_length=40,
        unique=True,
        validators=[RegexValidator(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", "Use lowercase and hyphens.")],
    )
    name = models.CharField(max_length=80)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["key"]

    def __str__(self) -> str:
        return self.name


class MenuItem(models.Model):
    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name="items")
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )
    label = models.CharField(max_length=80)
    href = models.CharField(max_length=500, blank=True, help_text="Empty for a group heading.")
    description = models.CharField(max_length=200, blank=True)
    active_prefix = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    open_in_new_tab = models.BooleanField(default=False)

    class Meta:
        ordering = ["menu", "parent_id", "sort_order", "id"]

    def __str__(self) -> str:
        return self.label


class SiteSetting(models.Model):
    """Not used any more: see ``SiteArea``."""

    key = models.CharField(max_length=60, unique=True)
    value = models.JSONField()
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["key"]

    def __str__(self) -> str:
        return self.key
