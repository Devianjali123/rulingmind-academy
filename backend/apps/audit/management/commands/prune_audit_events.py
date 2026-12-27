"""Delete audit events older than the retention period (default 365 days).

    python manage.py prune_audit_events            # delete
    python manage.py prune_audit_events --dry-run  # count only

Run it daily (Task Scheduler / cron) once hosting is decided.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.audit import actions
from apps.audit.models import AuditEvent
from apps.audit.service import record


class Command(BaseCommand):
    help = "Delete audit events older than the retention period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only count.")

    def handle(self, *args, dry_run: bool = False, **options):
        days = settings.ADMIN_SECURITY["AUDIT_RETENTION_DAYS"]
        cutoff = timezone.now() - timedelta(days=days)
        old = AuditEvent.objects.filter(occurred_at__lt=cutoff)
        count = old.count()
        if dry_run:
            self.stdout.write(f"{count} audit event(s) older than {days} days would be deleted.")
            return
        # QuerySet.delete() bypasses the model's delete() guard on purpose.
        old.delete()
        if count:
            record(actions.AUDIT_PRUNED, reason=f"deleted_{count}"[:64])
        self.stdout.write(
            self.style.SUCCESS(f"Deleted {count} audit event(s) older than {days} days.")
        )
