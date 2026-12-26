from django.apps import AppConfig


class RideConfig(AppConfig):
    """DSCC Ride (RD1, ``rideapp/docs/RIDE_SPEC.md``): hiring a licensed e-rickshaw at the fare
    set by DSCC. RD1.1 holds the tariff, the service areas, the landmarks and the fare quotes."""

    name = "apps.ride"
    label = "ride"
    verbose_name = "ই-রিকশা যাত্রা"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.settings_services import register_check

        from . import setting_checks

        register_check(setting_checks.KEYS, setting_checks.check)
