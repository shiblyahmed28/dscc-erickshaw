from django.apps import AppConfig


class CitizenConfig(AppConfig):
    name = "apps.citizen"
    label = "citizen"
    verbose_name = "নাগরিক সেবা"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.finance import invoices

        from . import hooks

        invoices.register_paid_hook(hooks.invoice_paid)
