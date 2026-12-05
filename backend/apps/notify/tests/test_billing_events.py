# ruff: noqa: F811, RUF001
"""P4.1: invoice, renewal, expiry and end-of-life notifications are data (rules + templates)."""

import re
from datetime import timedelta

import pytest
from django.core.management import call_command

from apps.compliance import cycles, jobs
from apps.core import events
from apps.notify import services
from apps.notify.models import Message
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _seeds(masters):
    call_command("seed_templates", verbosity=0)
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def owner_account(issued, django_user_model):
    owner = issued["owner"]
    owner.email = "owner@example.com"
    owner.save()
    return django_user_model.objects.create_user(
        "owner@example.com", None, user_type="CITIZEN", person=owner, preferred_language="bn"
    )


def deliver(code, **payload):
    log = events.emit(code, payload=payload)
    services.handle_event(log.pk)
    return list(Message.objects.filter(event=log))


def test_renewal_due_reaches_the_owner_in_their_language_with_the_amount(issued, owner_account):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = reg.cycles.get(cycle_no=2)
    msgs = deliver(
        "renewal.due", registration_id=reg.pk, cycle_id=cycle.pk, days_left=30,
        due_on=start.isoformat(),
    )  # fmt: skip
    by_channel = {m.channel: m for m in msgs}
    # X8.2: a text message is always English; the e-mail and the in-app text follow the
    # recipient's own language.
    assert set(by_channel) == {"EMAIL", "IN_APP", "SMS"}
    assert by_channel["EMAIL"].language == "bn" and by_channel["IN_APP"].language == "bn"
    assert by_channel["SMS"].language == "en"
    body = by_channel["EMAIL"].body
    assert reg.plate_no_bn in body and "৳ ৫,৭৫০.০০" in body and "২" in body
    assert by_channel["IN_APP"].link.endswith("/citizen/dues")
    owner_account.preferred_language = "en"
    owner_account.save()
    again = deliver(
        "renewal.due",
        registration_id=reg.pk,
        cycle_id=cycle.pk,
        days_left=7,
        due_on=start.isoformat(),
    )
    assert (
        all(m.language == "en" for m in again)
        and "৳ 5,750.00" in {m.channel: m for m in again}["EMAIL"].body
    )


def test_overdue_expiry_and_life_ending_notify_the_owner(issued, owner_account):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = reg.cycles.get(cycle_no=2)
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=2))
    over = Message.objects.filter(event_code="renewal.overdue", channel="IN_APP")
    assert over.count() == 0  # the job's event dispatches after commit (no subscriber in this test)
    msgs = deliver(
        "renewal.overdue", registration_id=reg.pk, cycle_id=cycle.pk, due_on=start.isoformat()
    )
    assert {m.channel for m in msgs} == {"EMAIL", "IN_APP", "SMS"}
    assert "বকেয়া" in {m.channel: m for m in msgs}["EMAIL"].subject
    jobs.end_of_life(reg.economic_life_end - timedelta(days=30))
    from apps.core.models import EventLog

    warn = EventLog.objects.filter(code="registration.life_ending").first()
    assert warn is not None
    life = deliver("registration.life_ending", **warn.payload)
    assert {m.channel for m in life} == {"EMAIL", "IN_APP", "SMS"}
    assert not re.search(r"\b\d{10,17}\b", " ".join(m.body for m in life))


def test_the_expired_certificate_notice_names_the_certificate(issued, owner_account, person):
    from apps.compliance.models import FitnessCertificate

    reg = issued["reg"]
    cert = FitnessCertificate.objects.filter(vehicle=reg.vehicle).first()
    assert cert is not None
    msgs = deliver("fitness.expired", certificate_id=cert.pk, vehicle_id=reg.vehicle_id)
    assert {m.channel for m in msgs} == {"EMAIL", "IN_APP", "SMS"}
    assert cert.cert_no in {m.channel: m for m in msgs}["EMAIL"].body


def test_invoice_created_only_announces_what_is_still_to_pay(issued, owner_account):
    from apps.finance import invoices
    from apps.finance.enums import InvoiceKind

    actor, owner = issued["world"].actor, issued["owner"]
    unpaid = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], payer_person=owner
    )
    msgs = deliver("invoice.created", invoice_id=unpaid.pk)
    assert {m.channel for m in msgs} == {"EMAIL", "IN_APP", "SMS"}
    assert unpaid.invoice_no in {m.channel: m for m in msgs}["EMAIL"].subject
    paid = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], payer_person=owner
    )
    invoices.mock_pay(actor=actor, invoice_id=paid.pk)
    assert deliver("invoice.created", invoice_id=paid.pk) == []
    renewal = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.RENEWAL, lines=[("RENEW_4P", 1)], payer_person=owner
    )
    assert deliver("invoice.created", invoice_id=renewal.pk) == []  # renewals have their reminders
    assert deliver("invoice.created", invoice_id="00000000-0000-0000-0000-000000000000") == []
