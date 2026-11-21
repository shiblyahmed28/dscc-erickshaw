from django.apps import AppConfig


class FleetConfig(AppConfig):
    name = "apps.fleet"
    label = "fleet"
    verbose_name = "যানবাহন ও নিবন্ধন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.geo import services as geo_services

        from . import timeline
        from .models import Registration

        timeline.register()
        # once a registration uses a zone's area code the code can no longer change (P1.3 hook)
        geo_services.register_area_code_check(
            lambda zone: Registration.objects.filter(op_zone=zone).exists()
        )
