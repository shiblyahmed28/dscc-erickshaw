from django.apps import AppConfig


class FleetConfig(AppConfig):
    name = "apps.fleet"
    label = "fleet"
    verbose_name = "যানবাহন ও নিবন্ধন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from . import timeline

        timeline.register()
