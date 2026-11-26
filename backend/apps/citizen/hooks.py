"""Citizen portal reactions to payments (P4.2), wired in ``CitizenConfig.ready``."""

import logging

from django.db import transaction

from apps.core import events
from apps.core.exceptions import BusinessRuleError
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice
from apps.workflow import billing as workflow_billing
from apps.workflow import services as workflow_services

logger = logging.getLogger(__name__)


def invoice_paid(invoice: Invoice) -> None:
    """The form fee of an online application was paid: the application is submitted. A failure
    of the submission (for example the per-NID limit) never undoes the payment: the application
    stays a DRAFT with its paid invoice, an event is logged and the officer or citizen retries."""
    if invoice.status != InvoiceStatus.PAID or invoice.application_id is None:
        return
    app = invoice.application
    if app is None or not workflow_billing.awaiting_form_fee(app):
        return
    try:
        with transaction.atomic():  # a savepoint: only the submission is rolled back
            workflow_services.submit_application(actor=app.created_by, application=app)
    except BusinessRuleError as exc:
        logger.warning("application %s paid but not submitted: %s", app.application_no, exc.code)
        events.emit(
            "application.submit_after_payment_failed",
            payload={"application_id": app.pk, "code": exc.code},
            actor=None,
        )
