from django.apps import AppConfig


class ReportsConfig(AppConfig):
    """Reports and analytics. Read-only: no tables of its own, no migrations."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reports"
    label = "reports"
    verbose_name = "Reports and analytics"
