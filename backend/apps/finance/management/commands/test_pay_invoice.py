"""Development helper (R4.2): pay an invoice with the mock gateway and show its Mushak-6.3.

    python manage.py test_pay_invoice --last          pay the most recent unpaid invoice
    python manage.py test_pay_invoice INV-2026-000012  pay a named one

Refuses outside ``DEBUG`` and ``PAYMENT_MODE=mock``. Nothing here is used in production.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.finance import invoices, mushak
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.finance.models import Invoice, Mushak63


class Command(BaseCommand):
    help = "Dev only: mock-pay an invoice and print its Mushak-6.3 serial (makes the PDF now)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("invoice_no", nargs="?", default="")
        parser.add_argument("--last", action="store_true", help="the most recent unpaid invoice")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG or settings.PAYMENT_MODE != "mock":
            raise CommandError(
                "test_pay_invoice needs DEBUG=true and PAYMENT_MODE=mock (dev only)."
            )
        qs = Invoice.objects.filter(status__in=OPEN_INVOICE_STATUSES)
        if options["invoice_no"]:
            invoice = qs.filter(invoice_no=options["invoice_no"]).first()
        elif options["last"]:
            invoice = qs.order_by("-created_at").first()
        else:
            raise CommandError("Give an invoice number or --last.")
        if invoice is None:
            raise CommandError("No unpaid invoice found.")
        with transaction.atomic():
            paid = invoices.mock_pay(actor=None, invoice_id=invoice.pk)
        row = Mushak63.objects.filter(invoice=paid).first()
        if row is None:
            self.stdout.write(f"{paid.invoice_no} paid; no Mushak-6.3 (it carries no VAT).")
            return
        row = mushak.generate_pdf(row)  # the PDF normally follows the commit; make it now
        pdf_key = row.pdf.object_key if row.pdf else "-"
        bin_state = "set" if row.supplier_bin else "PENDING"
        self.stdout.write(
            f"{paid.invoice_no} paid ({paid.total}); Mushak-6.3 {row.serial}; "
            f"BIN {bin_state}; pdf {pdf_key}"
        )
