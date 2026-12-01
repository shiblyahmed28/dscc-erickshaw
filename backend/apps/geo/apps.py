from django.apps import AppConfig


class GeoConfig(AppConfig):
    name = "apps.geo"
    label = "geo"
    verbose_name = "ভূগোল"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core import files
        from apps.core.enums import FilePurpose
        from apps.iam.scoping import register_scope_validator

        from .access import may_read_garage_photo
        from .models import OpZone, Ward

        files.register_access_rule(str(FilePurpose.GARAGE_PHOTO), may_read_garage_photo)
        register_scope_validator(
            "OP_ZONE",
            lambda ids: OpZone.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
        register_scope_validator(
            "WARD",
            lambda ids: Ward.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
