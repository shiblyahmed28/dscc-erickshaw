from django.apps import AppConfig


class EnforcementConfig(AppConfig):
    name = "apps.enforcement"
    label = "enforcement"
    verbose_name = "আইন প্রয়োগ ও মামলা"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core import files
        from apps.core.enums import FilePurpose

        from . import selectors

        files.register_access_rule(str(FilePurpose.EVIDENCE), selectors.may_read_evidence)
        from apps.finance import invoices

        from . import services

        invoices.register_paid_hook(services.invoice_paid_hook)
        invoices.register_reversed_hook(services.invoice_reversed_hook)  # X1.3: re-open the case
        invoices.register_refunded_hook(services.invoice_refunded_hook)
        invoices.register_manual_cancel_guard(services.guard_fine_invoice)
        from apps.workflow import blocks as service_blocks

        from . import blocks

        service_blocks.register(blocks.check)  # X4.1: an unpaid fine may block services
        from apps.workflow import inspection_context

        from . import history

        inspection_context.register_history_provider(history.for_inspection)  # X4.2
