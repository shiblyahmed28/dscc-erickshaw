from django.apps import AppConfig


class ComplianceConfig(AppConfig):
    name = "apps.compliance"
    label = "compliance"
    verbose_name = "ফিটনেস ও পরিদর্শন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.fleet import profiles

        from . import eligibility

        profiles.register_vehicle_blocks_provider(eligibility.vehicle_blocks)
