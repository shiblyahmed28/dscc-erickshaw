from django.apps import AppConfig


class FinanceConfig(AppConfig):
    name = "apps.finance"
    label = "finance"
    verbose_name = "ফি ও রাজস্ব"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.fleet import profiles

        from . import (
            fees,  # noqa: F401  (connects the cache-invalidation signals)
            invoices,
            mushak,
            selectors,
        )

        invoices.register_paid_hook(mushak.on_invoice_paid)  # R4.2: inside the paid transaction
        invoices.register_reversed_hook(mushak.on_invoice_reversed)  # P4.2: a reversed payment
        profiles.register_person_totals_provider(
            lambda person, user: {"dues": selectors.person_dues(person, user)}
        )
