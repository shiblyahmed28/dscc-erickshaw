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


def test_the_form_fee_invoice_is_paid_when_the_form_is_bought(world, fees_on):
    app = submitted(world)
    invoice = billing.application_invoice(app)
    assert invoice is not None and invoice.kind == InvoiceKind.APPLICATION
    # W5.2: the form fee alone (the VAT-free form fee, W3.1); the registration fee is raised by its
    # own stage after the fitness countersign
    assert [(line.code, line.line_total) for line in invoice.lines.all()] == [("FORM", 100)]
    assert invoice.status == InvoiceStatus.PAID and invoice.paid_ref.startswith("PAY-")
    assert billing.form_invoice(app) == invoice and billing.fee_cleared(app)


def test_a_two_passenger_vehicle_pays_the_two_passenger_registration_fee(world, fees_on):
    from apps.workflow.engine import fee_code_of
    from apps.workflow.models import ApplicationStep

    app = world.fill(world.draft("NEW"))
    form = dict(app.form_data)
    form["vehicle"] = {
        **form["vehicle"],
        "summary": {**form["vehicle"].get("summary", {}), "capacity": 2},
    }
    app.form_data = form
    app.save()
    step = ApplicationStep(fee_code="REG_BY_SEATS")  # what the REG_FEE stage asks for
    assert fee_code_of(app, step) == "REG_2P"
    assert [c for c, _ in billing.application_lines(app)] == ["FORM"]  # not on the form invoice


def test_only_active_fees_are_billed(world):
    call_command("seed_fees", verbosity=0)
    FeeType.objects.filter(code="FORM").update(is_active=False)
    from django.core.cache import cache

    cache.clear()
    app = world.fill(world.draft("NEW"))
    assert billing.application_lines(app) == []  # the form fee is off; nothing else is billed here
    FeeType.objects.filter(code="FORM").update(is_active=True)
    cache.clear()
    assert [c for c, _ in billing.application_lines(app)] == ["FORM"]


def test_the_invoice_is_not_duplicated(world, fees_on, person):
    app = submitted(world)
    again = billing.ensure_application_invoice(actor=world.actor, app=app)
    # one application invoice (the fitness-fee stage raises its own, W5.1)
    assert again == billing.application_invoice(app)
    assert Invoice.objects.filter(kind="APPLICATION").count() == 1


def test_withdrawing_an_unpaid_application_cancels_its_invoice(world, fees_on):
    app = world.unbought()
    invoice = billing.application_invoice(app)
    assert invoice is not None and invoice.status == InvoiceStatus.UNPAID
    services.withdraw_draft(actor=world.actor, application=app, reason="changed my mind")
    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.CANCELLED and invoice.cancel_reason == "changed my mind"
    assert billing.application_invoice(app) is None


def test_duplicate_plate_invoice_when_the_fee_is_active_else_the_flag(issued, fees_on):
    reg, actor = issued["reg"], issued["world"].actor
    off = requests.create_request(
        actor=actor,
        type="DUPLICATE_PLATE",
        registration=reg,
        data={"reason": "LOST", "gd_number": "GD-1"},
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
        data={"reason": "LOST", "gd_number": "GD-1", "fee_receipt_no": "R-77"},
    )
    invoice = Invoice.objects.get(application=on)
    assert invoice.kind == InvoiceKind.REQUEST and invoice.total == 575  # 500 + 15 % VAT
    assert invoice.registration_id == reg.pk and invoice.status == InvoiceStatus.PAID
    assert invoice.payments.get().reference == "R-77" and "FEE_PENDING_DSCC" not in on.flags


def test_the_counter_wizard_no_longer_asks_for_the_fee_receipt(world, fees_on):
    from apps.workflow.tests.factories import documents_full

    app = world.draft("NEW")  # the receipt number was taken when the form was sold
    docs = documents_full()
    docs.pop("receipt_no", None)
    docs["items"] = [i for i in docs["items"] if i["key"] != "fee_receipt"]
    _, result = services.save_step(actor=world.actor, application=app, step="documents", data=docs)
    assert result.valid, result.errors


def test_the_first_plate_and_card_are_free_so_the_invoice_has_no_print_lines(world, fees_on):
    """W0.2: FIRST_ISSUE_PRINT_FEES is retired; print fees are only for a later reprint."""
    app = world.fill(world.draft("NEW"))
    assert [c for c, _ in billing.application_lines(app)] == ["FORM"]


def test_nothing_is_due_when_every_application_fee_is_inactive(world, fees_on):
    from django.core.cache import cache

    app = world.fill(world.draft("NEW"))
    FeeType.objects.filter(code__in=["FORM", "REG_4P", "REG_2P"]).update(is_active=False)
    cache.clear()
    assert billing.application_lines(app) == [] and not billing.fee_due(app)
