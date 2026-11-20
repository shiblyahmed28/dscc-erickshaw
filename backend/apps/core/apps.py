from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = "মূল কাঠামো"
    default_auto_field = "django.db.models.BigAutoField"
