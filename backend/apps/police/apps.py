from django.apps import AppConfig


class PoliceConfig(AppConfig):
    name = "apps.police"
    label = "police"
    verbose_name = "পুলিশ"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.iam.scoping import register_scope_validator

        from .models import PoliceDivision

        register_scope_validator(
            "POLICE_DIVISION",
            lambda ids: (
                PoliceDivision.objects.filter(pk__in=ids, is_active=True).count() == len(ids)
            ),
        )
