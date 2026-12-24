"""The Blue Book's "open fines" is what is still to pay: VAT in, part payments out."""

from decimal import Decimal
from types import SimpleNamespace

from apps.finance.enums import InvoiceStatus
from apps.fleet.bluebook_records import _owed


def case(status: str = "FILED", invoice: object = None) -> SimpleNamespace:
    return SimpleNamespace(status=status, fine_amount=Decimal("1000"), fine_invoice=invoice)


def invoice(status: str, balance: str) -> SimpleNamespace:
    return SimpleNamespace(status=status, balance=Decimal(balance))


def test_the_balance_of_an_open_invoice_is_owed():
    assert _owed(case(invoice=invoice(InvoiceStatus.UNPAID, "1150"))) == Decimal("1150")
    assert _owed(case(invoice=invoice(InvoiceStatus.PARTIAL, "150"))) == Decimal("150")


def test_nothing_is_owed_on_a_paid_or_cancelled_invoice():
    assert _owed(case(invoice=invoice(InvoiceStatus.PAID, "0"))) == 0
    assert _owed(case(invoice=invoice(InvoiceStatus.CANCELLED, "1150"))) == 0


def test_a_case_that_is_not_filed_owes_nothing():
    for status in ("SETTLED", "WITHDRAWN", "FORWARDED_TO_COURT"):
        assert _owed(case(status, invoice(InvoiceStatus.UNPAID, "1150"))) == 0


def test_a_filed_case_without_an_invoice_owes_its_fine():
    assert _owed(case()) == Decimal("1000")
