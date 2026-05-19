from django.apps import AppConfig


class CloudAccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.cloud_accounts"

    def ready(self):
        import apps.cloud_accounts.signals  # noqa: F401
