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

        from apps.finance import invoices

        from . import hooks

        invoices.register_paid_hook(hooks.invoice_paid)
        invoices.register_reversed_hook(hooks.invoice_reversed)
        profiles.register_vehicle_blocks_provider(hooks.vehicle_dues)
        profiles.register_person_renewals_provider(hooks.person_renewals)
        invoices.register_manual_cancel_guard(hooks.guard_renewal_invoice)
