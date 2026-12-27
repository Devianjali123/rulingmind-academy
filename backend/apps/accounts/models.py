"""Custom user model for RULINGMIND Academy.

Created before the first migration (see docs/architecture.md section 9.1):

* login with email (no username);
* a ``role`` for staff and students, ready for future student login and
  Moodle single sign-on;
* email addresses are stored in lowercase, so uniqueness does not depend on
  letter case (MySQL compares case-insensitively anyway).

Admin Console security (Phase 1, docs/decisions/0003-admin-console-authentication.md):

* ``security_stamp`` is part of the session hash, so rotating it signs the
  user out of every session (password reset, role change, deactivation, MFA
  reset);
* ``must_change_password`` forces a new password after a temporary one;
* ``RecoveryCode`` stores one-time MFA recovery codes as keyed hashes only;
* ``LoginLockout`` counts failed sign-ins per hashed email address (no IP).
"""

from __future__ import annotations

import secrets

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.crypto import salted_hmac


def normalise_email(email: str) -> str:
    """Trim and lowercase the whole address."""
    return (email or "").strip().lower()


def new_security_stamp() -> str:
    return secrets.token_hex(16)


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields) -> User:
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=normalise_email(email), **extra_fields)
        user.set_password(password)  # None -> unusable password
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields) -> User:
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", User.Role.STUDENT)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields) -> User:
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.STAFF)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        STAFF = "staff", "Staff"
        STUDENT = "student", "Student"

    email = models.EmailField("email address", max_length=254, unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(
        default=False,
        help_text="Can sign in to the RULINGMIND Academy admin panel.",
    )
    date_joined = models.DateTimeField(default=timezone.now)
    must_change_password = models.BooleanField(
        default=False,
        help_text="The user must choose a new password at next sign-in.",
    )
    password_changed_at = models.DateTimeField(null=True, blank=True)
    security_stamp = models.CharField(
        max_length=32,
        default=new_security_stamp,
        editable=False,
        help_text="Changing this value signs the user out of every session.",
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["email"]
        permissions = [
            ("access_admin_console", "Can sign in to the Admin Console"),
            ("manage_admin_users", "Can manage admin users, roles and access"),
            ("view_all_audit_events", "Can view every audit log event"),
        ]

    def __str__(self) -> str:
        return self.email

    def _get_session_auth_hash(self, secret=None):
        """Session hash covering the password AND the security stamp.

        Django stores this hash in each session and compares it on every
        request; any change ends the session. Overrides the private helper so
        ``SECRET_KEY_FALLBACKS`` keeps working through Django's public methods.
        """
        return salted_hmac(
            "apps.accounts.User.session-auth-hash",
            f"{self.password}:{self.security_stamp}",
            secret=secret,
            algorithm="sha256",
        ).hexdigest()

    def rotate_security_stamp(self) -> None:
        """Sign the user out everywhere (caller saves the user)."""
        self.security_stamp = new_security_stamp()

    def clean(self) -> None:
        super().clean()
        self.email = normalise_email(self.email)

    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name


class RecoveryCode(models.Model):
    """One-time MFA recovery code. Only a keyed hash is stored; the code itself
    is shown to the user once and never again."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "MFA recovery code"
        verbose_name_plural = "MFA recovery codes"
        indexes = [models.Index(fields=["user", "used_at"], name="acc_recovery_user_used")]

    def __str__(self) -> str:  # never expose the hash
        return f"Recovery code {self.pk}"


class LoginLockout(models.Model):
    """Failed Admin Console sign-ins per email address.

    The address is stored only as a keyed hash, so unknown addresses typed at
    the login form are never kept. No IP address is stored.
    """

    email_hash = models.CharField(max_length=64, unique=True)
    failure_count = models.PositiveSmallIntegerField(default=0)
    last_failure_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "login lockout"
        verbose_name_plural = "login lockouts"

    def __str__(self) -> str:
        return f"Lockout {self.pk}"
