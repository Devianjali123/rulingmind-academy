from django.apps import AppConfig


class AdminConsoleConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.adminconsole"
    label = "adminconsole"
    verbose_name = "Admin Console"
