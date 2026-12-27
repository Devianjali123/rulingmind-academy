"""Media Library storage (Phase 2B Stage 7; tables start EMPTY).

* ``MediaFolder``   one level of folders, named by the administrators.
* ``MediaAsset``    one image or logo: its name, description and place.
* ``MediaVersion``  append-only: the picture itself. Replacing an image adds a
                    version; pages name the exact version they show, so a
                    replacement never changes a live page by itself.

The picture files are on disk (apps.media_library.storage), never in the
database. Original uploads, their file names and hidden data such as the GPS
position of a photo are not kept.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


def new_uid() -> str:
    return uuid.uuid4().hex


class MediaFolder(models.Model):
    name = models.CharField(max_length=60, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class MediaAsset(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image", "Image"
        LOGO = "logo", "Logo"
        BANNER = "banner", "Banner"  # Stage 5-3 (M3)
        ILLUSTRATION = "illustration", "Illustration"  # Stage 5-3 (M3)

    class Source(models.TextChoices):
        """Where the picture came from (M1). Empty = not recorded yet (images
        uploaded before Stage 5-3)."""

        OWN_PHOTO = "own_photo", "Own photo"
        STAFF = "staff", "Staff"
        LICENSED_STOCK = "licensed_stock", "Licensed stock"
        OTHER = "other", "Other"

    uid = models.CharField(max_length=32, unique=True, default=new_uid, editable=False)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.IMAGE)
    description = models.CharField(max_length=500, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    # Source and licence (M1). "Licensed stock" needs the licence details and
    # where the evidence is kept, so nothing is called licensed without it.
    source = models.CharField(max_length=16, choices=Source.choices, blank=True)
    licence_details = models.CharField(max_length=300, blank=True)
    licence_evidence = models.CharField(
        max_length=200, blank=True, help_text="Where the licence evidence is kept."
    )
    credit_line = models.CharField(max_length=200, blank=True)
    # A reminder only: nothing expires, hides or is deleted automatically.
    licence_expires = models.DateField(null=True, blank=True)
    # Shown wherever the image is used, unless that place gives its own (M2).
    default_caption = models.CharField(max_length=300, blank=True)
    folder = models.ForeignKey(
        MediaFolder, on_delete=models.PROTECT, null=True, blank=True, related_name="assets"
    )
    current_version = models.PositiveIntegerField(default=1)
    lock_version = models.PositiveIntegerField(default=1)

    binned_at = models.DateTimeField(null=True, blank=True)
    binned_by = models.ForeignKey(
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
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["binned_at", "created_at"], name="media_bin_created")]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["image", "logo", "banner", "illustration"]),
                name="media_asset_kind",
            ),
            models.CheckConstraint(
                condition=Q(source__in=["", "own_photo", "staff", "licensed_stock", "other"]),
                name="media_asset_source",
            ),
            models.CheckConstraint(
                condition=~Q(source="licensed_stock")
                | (~Q(licence_details="") & ~Q(licence_evidence="")),
                name="media_licensed_needs_evidence",
            ),
        ]
        permissions = [
            ("manage_media", "Can upload, edit and replace images"),
            ("bin_media", "Can move images to the recycle bin and restore them"),
            ("purge_media", "Can delete images permanently"),
        ]

    def __str__(self) -> str:
        return self.name


class MediaVersion(models.Model):
    asset = models.ForeignKey(MediaAsset, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    folder_path = models.CharField(max_length=80, unique=True)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    transparent = models.BooleanField(default=False)
    source_format = models.CharField(max_length=8)
    source_sha256 = models.CharField(max_length=64, db_index=True)
    total_bytes = models.PositiveIntegerField()
    #: {"thumb": {"width", "height", "bytes", "sha256"}, ...}
    files = models.JSONField()
    shows_people = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    uploaded_by_email = models.CharField(max_length=254, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["asset", "number"], name="media_version_number_unique")
        ]

    def __str__(self) -> str:
        return f"{self.asset_id} v{self.number}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Image versions are append-only and cannot be changed.")
        super().save(*args, **kwargs)
