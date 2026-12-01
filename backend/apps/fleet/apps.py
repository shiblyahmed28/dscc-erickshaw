from django.apps import AppConfig


class FleetConfig(AppConfig):
    name = "apps.fleet"
    label = "fleet"
    verbose_name = "যানবাহন ও নিবন্ধন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.geo import services as geo_services

        from . import selectors, timeline
        from .models import Registration

        timeline.register()
        from . import bluebook_events

        bluebook_events.register()  # X2.4: the Blue Book follows cases, fitness, dues and status
        from apps.person import selectors as person_selectors

        person_selectors.register_registration_counter(selectors.registrations_of_owner)
        # once a registration uses a zone's area code the code can no longer change (P1.3 hook)
        geo_services.register_area_code_check(
            lambda zone: Registration.objects.filter(op_zone=zone).exists()
        )
