# ruff: noqa: F811
"""P4.1 Block B: the application-stage invoice, the FEE_PAID gate, request invoices."""

import pytest
from django.core.management import call_command

from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import FeeType, Invoice
from apps.workflow import billing, requests, services
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    person,
    submitted,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def fees_on():
    call_command("seed_fees", verbosity=0)


def test_a_counter_submission_raises_the_invoice_and_the_receipt_marks_it_paid(world, fees_on):
    app = submitted(world)
    invoice = billing.application_invoice(app)
    assert invoice is not None and invoice.kind == InvoiceKind.APPLICATION
    # R4.1: 15 % VAT on every line, and the first plate and card print fees on the same invoice
    assert [(line.code, line.line_total) for line in invoice.lines.all()] == [
        ("FORM", 115),
        ("REG_4P", 11500),
        ("PLATE_PRINT", 115),
        ("CARD_PRINT", 115),
    ]
    assert invoice.status == InvoiceStatus.PAID and invoice.paid_channel == "COUNTER"
    assert invoice.payments.get().reference == "R-1001"  # the paper receipt (P4.2)
    assert invoice.paid_ref.startswith("PAY-") and invoice.payer_person == app.applicant_person
    assert billing.fee_cleared(app)


def test_a_two_passenger_vehicle_pays_the_two_passenger_registration_fee(world, fees_on):
    app = world.fill(world.draft("NEW"))
    form = dict(app.form_data)
    form["vehicle"] = {
        **form["vehicle"],
        "summary": {**form["vehicle"].get("summary", {}), "capacity": 2},
    }
    app.form_data = form
    app.save()
    assert [c for c, _ in billing.application_lines(app)] == [
        "FORM",
        "REG_2P",
        "PLATE_PRINT",
        "CARD_PRINT",
    ]


def test_only_active_fees_are_billed(world):
    call_command("seed_fees", verbosity=0)
    FeeType.objects.filter(code="FORM").update(is_active=False)
    from django.core.cache import cache

    cache.clear()
    app = world.fill(world.draft("NEW"))
    assert [c for c, _ in billing.application_lines(app)] == ["REG_4P", "PLATE_PRINT", "CARD_PRINT"]


def test_the_invoice_is_not_duplicated(world, fees_on, person):
    app = submitted(world)
    again = billing.ensure_application_invoice(actor=world.actor, app=app)
    assert again == billing.application_invoice(app) and Invoice.objects.count() == 1


def test_withdrawing_an_unpaid_application_cancels_its_invoice(world, fees_on):
    app = world.fill(world.draft("NEW"))
    services.move_to_awaiting_payment(actor=world.actor, application=app)
    invoice = billing.application_invoice(app)
    assert invoice is not None and invoice.status == InvoiceStatus.UNPAID
    services.withdraw_draft(actor=world.actor, application=app, reason="changed my mind")
    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.CANCELLED and invoice.cancel_reason == "changed my mind"
    assert billing.application_invoice(app) is None


def test_duplicate_plate_invoice_when_the_fee_is_active_else_the_flag(issued, fees_on):
    reg, actor = issued["reg"], issued["world"].actor
    off = requests.create_request(
        actor=actor, type="DUPLICATE_PLATE", registration=reg, data={"reason": "LOST"}
    )
    assert "FEE_PENDING_DSCC" in off.flags and not Invoice.objects.filter(application=off).exists()
    FeeType.objects.filter(code="DUP_PLATE").update(is_active=True, amount="500.00")
    from django.core.cache import cache

    cache.clear()
    Application = type(off)
    Application.objects.filter(pk=off.pk).update(state="WITHDRAWN")
    on = requests.create_request(
        actor=actor,
        type="DUPLICATE_PLATE",
        registration=reg,
        data={"reason": "LOST", "fee_receipt_no": "R-77"},
    )
    invoice = Invoice.objects.get(application=on)
    assert invoice.kind == InvoiceKind.REQUEST and invoice.total == 575  # 500 + 15 % VAT
    assert invoice.registration_id == reg.pk and invoice.status == InvoiceStatus.PAID
    assert invoice.payments.get().reference == "R-77" and "FEE_PENDING_DSCC" not in on.flags


def test_a_scanned_receipt_without_a_number_still_records_the_counter_payment(world, fees_on):
    from apps.workflow.tests.factories import app_file

    app = world.fill(world.draft("NEW"))
    docs = dict(app.form_data["documents"])
    docs["receipt_no"] = ""
    docs["items"] = [*docs["items"], {"key": "fee_receipt", "file_id": str(app_file().pk)}]
    app.form_data = {**app.form_data, "documents": docs}
    app.save()
    app = services.submit_application(actor=world.actor, application=app)
    invoice = billing.application_invoice(app)
    assert invoice is not None and invoice.status == InvoiceStatus.PAID
    assert invoice.paid_channel == "COUNTER"
    assert invoice.payments.get().reference.startswith("SCAN-")
    assert app.state == "SUBMITTED"


def _rule(code, value):
    from apps.core import rules
    from apps.core.models import RegulatoryRule

    RegulatoryRule.objects.filter(code=code).update(value=value)
    rules.bump_version()


def test_the_first_plate_and_card_print_fees_follow_the_setting(world, fees_on):
    app = world.fill(world.draft("NEW"))
    assert [c for c, _ in billing.application_lines(app)][-2:] == ["PLATE_PRINT", "CARD_PRINT"]
    _rule("FIRST_ISSUE_PRINT_FEES", False)
    assert [c for c, _ in billing.application_lines(app)] == ["FORM", "REG_4P"]


def test_print_fees_never_stand_alone_and_an_inactive_one_is_skipped(world, fees_on):
    from django.core.cache import cache

    app = world.fill(world.draft("NEW"))
    FeeType.objects.filter(code="CARD_PRINT").update(is_active=False)
    cache.clear()
    assert [c for c, _ in billing.application_lines(app)] == ["FORM", "REG_4P", "PLATE_PRINT"]
    FeeType.objects.filter(code__in=["FORM", "REG_4P", "REG_2P"]).update(is_active=False)
    cache.clear()
    assert billing.application_lines(app) == [] and not billing.fee_due(app)
