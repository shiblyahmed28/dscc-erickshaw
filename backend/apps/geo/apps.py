from django.apps import AppConfig


class GeoConfig(AppConfig):
    name = "apps.geo"
    label = "geo"
    verbose_name = "ভূগোল"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.iam.scoping import register_scope_validator

        from .models import OpZone, Ward

        register_scope_validator(
            "OP_ZONE",
            lambda ids: OpZone.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
        register_scope_validator(
            "WARD",
            lambda ids: Ward.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
