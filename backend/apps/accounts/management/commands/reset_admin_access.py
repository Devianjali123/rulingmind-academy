"""Break-glass recovery for an Admin Console account (interactive only).

    python manage.py reset_admin_access --email someone@example.com [--reset-mfa]
                                        [--reactivate] [--grant-super-admin]

For when no Super Admin can sign in (lost password, lost authenticator AND
recovery codes, locked out). Requires shell access to the server, which is
already the highest level of trust. It:

* sets a temporary password you type (hidden; must be changed at next sign-in),
* clears the sign-in lockout and signs the account out everywhere,
* optionally removes MFA (set up again at next sign-in), reactivates the
  account, or gives it the Super Admin role,
* writes an audit event. The password is never printed or logged.

See docs/admin-access-recovery.md.
"""

from __future__ import annotations

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts import roles
from apps.accounts.models import RecoveryCode, User, normalise_email
from apps.adminconsole import security
from apps.audit import actions
from apps.audit.service import record

from . import _prompts

CONFIRM_WORD = "RESET"


class Command(BaseCommand):
    help = "Break-glass: reset an admin account's password (and optionally MFA)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--reset-mfa", action="store_true", help="Remove MFA and codes.")
        parser.add_argument("--reactivate", action="store_true", help="Make the account active.")
        parser.add_argument(
            "--grant-super-admin",
            action="store_true",
            help="Give the account the Super Admin role.",
        )

    def handle(
        self,
        *args,
        email: str,
        reset_mfa: bool,
        reactivate: bool,
        grant_super_admin: bool,
        **options,
    ):
        _prompts.require_interactive()
        user = User.objects.filter(email=normalise_email(email), is_staff=True).first()
        if user is None:
            raise CommandError("No admin account has that email address. Nothing was changed.")
        try:
            self._reset(user, reset_mfa, reactivate, grant_super_admin)
        except (KeyboardInterrupt, EOFError):
            raise CommandError("Cancelled. Nothing was changed.") from None

    def _reset(self, user: User, reset_mfa: bool, reactivate: bool, grant: bool) -> None:
        steps = [
            "set a temporary password (must be changed at next sign-in)",
            "clear the sign-in lockout",
            "sign the account out everywhere",
        ]
        if reset_mfa:
            steps.append("remove MFA and recovery codes (set up again at next sign-in)")
        if reactivate:
            steps.append("reactivate the account")
        if grant:
            steps.append("give the account the Super Admin role")
        self.stdout.write("This will:")
        for step in steps:
            self.stdout.write(f"  - {step}")
        answer = _prompts.ask(f"Type {CONFIRM_WORD} to continue: ").strip()
        if answer != CONFIRM_WORD:
            raise CommandError("Not confirmed. Nothing was changed.")

        password = _prompts.ask_password(self, user, label="Temporary password")
        changed = ["password", "must_change_password", "security_stamp"]
        with transaction.atomic():
            user.set_password(password)
            user.must_change_password = True
            user.password_changed_at = timezone.now()
            user.rotate_security_stamp()
            if reactivate and not user.is_active:
                user.is_active = True
                changed.append("is_active")
            if user.role != User.Role.STAFF:
                user.role = User.Role.STAFF
            user.save()
            if reset_mfa:
                TOTPDevice.objects.filter(user=user).delete()
                RecoveryCode.objects.filter(user=user).delete()
                changed.append("mfa")
            if grant:
                user.groups.remove(*Group.objects.filter(name__in=roles.ROLES_BY_NAME))
                user.groups.add(Group.objects.get(name=roles.SUPER_ADMIN.name))
                changed.append("role")
            security.clear_failures(user.email)
            record(
                actions.BREAK_GLASS,
                actor=None,
                target=user,
                changed_fields=changed,
                reason="management_command",
            )
        del password
        self.stdout.write(self.style.SUCCESS("Access reset. Sign in and choose a new password."))
