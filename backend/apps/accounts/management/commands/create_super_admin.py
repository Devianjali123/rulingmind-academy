"""Create a Super Admin for the Admin Console (interactive only).

    python manage.py create_super_admin

Asks for the email address, optional name and the password (hidden). The
password is checked against the project's password rules, never printed and
never logged. The account gets staff access and the Super Admin role; MFA is
set up at first sign-in.
"""

from __future__ import annotations

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.models import User, normalise_email
from apps.audit import actions
from apps.audit.service import record

from . import _prompts


class Command(BaseCommand):
    help = "Interactively create a Super Admin account for the Admin Console."

    def handle(self, *args, **options):
        _prompts.require_interactive()
        group = Group.objects.filter(name=roles.SUPER_ADMIN.name).first()
        if group is None:
            raise CommandError("The admin roles are missing. Run 'python manage.py migrate' first.")
        try:
            self._create(group)
        except (KeyboardInterrupt, EOFError):
            raise CommandError("Cancelled. No account was created.") from None

    def _create(self, group: Group) -> None:
        email = normalise_email(_prompts.ask("Email address for the new Super Admin: "))
        try:
            validate_email(email)
        except ValidationError:
            raise CommandError(
                "That is not a valid email address. No account was created."
            ) from None
        if User.objects.filter(email=email).exists():
            raise CommandError(
                "An account with this email address already exists. No account was created. "
                "(To recover access to an existing admin, see docs/admin-access-recovery.md.)"
            )
        first = _prompts.ask("First name (optional, press Enter to skip): ").strip()[:150]
        last = _prompts.ask("Last name (optional, press Enter to skip): ").strip()[:150]

        candidate = User(email=email, first_name=first, last_name=last)
        password = _prompts.ask_password(self, candidate)

        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=password,
                first_name=first,
                last_name=last,
                is_staff=True,
                is_superuser=False,  # access comes from the Super Admin role, not a bypass
                role=User.Role.STAFF,
                password_changed_at=timezone.now(),
            )
            user.groups.add(group)
            record(actions.USER_CREATED, actor=None, target=user, reason="management_command")
        del password

        self.stdout.write(self.style.SUCCESS("Super Admin account created."))
        self.stdout.write(
            "Next: open http://localhost:3000/admin/login, sign in, and set up your "
            "authenticator app when asked. Keep your recovery codes somewhere safe."
        )
