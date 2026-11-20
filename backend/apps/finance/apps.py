from django.apps import AppConfig


class FinanceConfig(AppConfig):
    name = "apps.finance"
    label = "finance"
    verbose_name = "ফি ও রাজস্ব"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from . import fees  # noqa: F401  (connects the cache-invalidation signals)
