# ruff: noqa: RUF001  (Bangla digits)
"""X2.4: every status value the Blue Book prints has a Bangla word, and the display helpers give
Bangla digits and money. A new enum value without a word fails here, not on a printed page."""

import re

from apps.compliance.enums import CertStatus, CycleStatus
from apps.enforcement.enums import AccidentStatus, CaseStatus
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.fleet import bluebook_labels as L
from apps.fleet import bluebook_view
from apps.fleet.enums import RegistrationStatus, Shift
from apps.workflow.enums import ApplicationType

BANGLA = re.compile(r"[ঀ-৿]")


def test_every_status_value_has_a_bangla_word():
    pairs = (
        (L.REGISTRATION_STATUS, RegistrationStatus),
        (L.CERT_STATUS, CertStatus),
        (L.CYCLE_STATUS, CycleStatus),
        (L.INVOICE_STATUS, InvoiceStatus),
        (L.INVOICE_KIND, InvoiceKind),
        (L.CASE_STATUS, CaseStatus),
        (L.ACCIDENT_STATUS, AccidentStatus),
        (L.SHIFT, Shift),
    )
    for table, enum in pairs:
        missing = set(enum.values) - set(table)
        assert not missing, f"{enum.__name__}: no Bangla word for {sorted(missing)}"
        assert all(BANGLA.search(word) for word in table.values()), enum.__name__
    assert set(L.SERVICE_TYPE) <= set(ApplicationType.values)  # a renamed type is caught here
    assert all(BANGLA.search(word) for word in L.SERVICE_TYPE.values())


def test_an_unknown_value_shows_as_stored_never_empty():
    assert L.word(L.CASE_STATUS, "SOMETHING_NEW") == "SOMETHING_NEW"


def test_money_digits_and_dates_are_bangla():
    assert bluebook_view._money("1234.50") == "৳ ১,২৩৪.৫০"
    assert bluebook_view._money("0.00") == "৳ ০.০০"
    assert bluebook_view._money("") == ""
    assert bluebook_view._date("2026-12-02") == "২ ডিসেম্বর ২০২৬"
    assert bluebook_view._date("") == ""
    assert bluebook_view._text("01712344521") == "০১৭১২৩৪৪৫২১"
    assert bluebook_view._text(None) == ""
