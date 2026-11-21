from django.apps import AppConfig


class PersonConfig(AppConfig):
    name = "apps.person"
    label = "person"
    verbose_name = "ব্যক্তি নিবন্ধন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from . import timeline

        timeline.register()
