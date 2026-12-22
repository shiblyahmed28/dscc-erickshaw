# ruff: noqa: F811
"""Audit of Phase W7: a regression test for every bug the audit found (W7.1 and W7.2)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import payments, refunds
from apps.finance.enums import RefundStatus
from apps.finance.models import Payment, Refund
from apps.fleet.models import DocumentHandover
from apps.iam.models import Otp
from apps.workflow import approvals, handover, issuance, regfee
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    senior_role,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_rejection import REASON_BN, REASON_EN
from apps.workflow.tests.test_w71 import (  # noqa: F401
    at_fee_stage,
    at_verification,
    fees,
    final_stage,
    set_setting,
)
from apps.workflow.tests.test_w72 import issued, last_code  # noqa: F401

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ W7.1


def test_a_payment_still_on_its_way_stops_the_deadline_job_from_cancelling(
    world, person, django_capture_on_commit_callbacks
):
    """A bank slip waiting for its verifier on the due date: cancelling the invoice would turn
    its later success into an unrefundable overpayment."""
    set_setting("REG_FEE_DEADLINE_DAYS", 5)
    set_setting("REG_FEE_AUTO_CANCEL", True)
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    invoice = app.invoices.get(lines__code__startswith="REG_")
    slip = Payment.objects.create(
        payment_no="PAY-TEST-OPEN", invoice=invoice, channel="BANK_SLIP", amount=invoice.total,
        status="PENDING",
    )  # fmt: skip
    day = timezone.localdate() + timedelta(days=30)
    assert regfee.run(day)["cancelled"] == 0
    app.refresh_from_db()
    assert app.state == S.REGISTRATION_FEE_DUE
    Payment.objects.filter(pk=slip.pk).update(status="FAILED")  # settled (failed): the job may act
    assert regfee.run(day)["cancelled"] == 1


def test_a_reversed_registration_fee_payment_sends_the_application_back_to_the_fee(
    world, person, django_capture_on_commit_callbacks
):
    """W7 audit follow-up (moved from "only the CRO's fee gate refuses"): a reversed fee takes the
    application back to "registration fee due" and closes the CRO's task, so nobody can decide on
    money that was taken back; paying again continues the chain (see CHANGELOG, TODO fixes)."""
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL
    paid = app.invoices.get(lines__code__startswith="REG_")
    payment = paid.payments.filter(status="SUCCESS").first()
    task = open_task(app, "cro")
    payments.reverse_payment(actor=person("dscc_admin"), payment_id=payment.pk, reason="bounced")
    app.refresh_from_db()
    task.refresh_from_db()
    assert app.state == S.REGISTRATION_FEE_DUE
    assert task.status == "CANCELLED"
    # the 30-working-day clock stops with the money (the human, 2026-12-22) ...
    assert app.formally_received_on is None and app.legal_due_on is None
    with pytest.raises(BusinessRuleError):  # a closed task cannot be approved
        approvals.approve(actor=person("cro"), task=task)
    with django_capture_on_commit_callbacks(execute=True):
        payments.record_success_direct(
            actor=person("dscc_admin"), invoice_id=paid.pk, channel="MOCK"
        )
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL
    assert app.formally_received_on == timezone.localdate()  # ... and starts again with the payment
    assert app.legal_due_on is not None
    assert open_task(app, "cro").pk != task.pk  # a new task for the CRO


def test_the_refund_request_covers_every_paid_instalment_and_what_is_left_of_a_partial_refund(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    paid = app.invoices.get(lines__code__startswith="REG_")
    first = paid.payments.filter(status="SUCCESS").first()
    # a partial manual refund of the first payment already exists
    partial = refunds._create(person("dscc_admin"), first, Decimal("100.00"), "goodwill", None)
    assert partial.amount == Decimal("100.00")
    with django_capture_on_commit_callbacks(execute=True):
        approvals.reject(
            actor=person("cro"),
            task=open_task(app, "cro"),
            reason_bn=REASON_BN,
            reason_en=REASON_EN,
        )
    asked = Refund.objects.filter(invoice=paid, status=RefundStatus.REQUESTED).exclude(
        pk=partial.pk
    )
    assert asked.count() == 1
    assert asked.get().amount == first.amount - Decimal("100.00")  # what was left, not nothing


def test_a_claimed_task_goes_back_to_the_role_when_the_garage_moves_the_zone(
    at_verification, person
):
    from apps.workflow import garage_change

    app, other = at_verification
    officer = person("officer")
    task = open_task(app, "officer")
    type(task).objects.filter(pk=task.pk).update(
        claimed_by=officer, claimed_until=timezone.now() + timedelta(hours=2)
    )
    garage_change.change_garage(actor=officer, application=app, garage_id=other.pk, reason="closer")
    task.refresh_from_db()
    assert task.claimed_by_id is None and task.claimed_until is None


def test_the_reminder_is_given_back_when_it_could_not_be_sent(
    world, person, django_capture_on_commit_callbacks
):
    from unittest import mock

    set_setting("REG_FEE_DEADLINE_DAYS", 10)
    set_setting("REG_FEE_REMINDER_DAYS", 3)
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    day = timezone.localdate() + timedelta(days=8)
    with (
        mock.patch("apps.workflow.regfee.events.emit", side_effect=RuntimeError("queue down")),
        pytest.raises(RuntimeError),
    ):
        regfee.run(day)
    app.refresh_from_db()
    assert app.reg_fee_reminded_on is None  # not lost: the next run sends it
    assert regfee.run(day)["reminded"] == 1


# ------------------------------------------------------------------ W7.2


def test_a_handover_checks_its_own_code_and_never_burns_another_code_of_the_owner(issued, person):
    desk = person("collection_desk")
    row = handover.start(actor=desk, registration=issued, channel="EMAIL")
    own = last_code()
    # another code of the same contact (e.g. a second vehicle's handover): newer than ours
    from apps.iam import otp

    Otp.objects.filter(purpose="HANDOVER").update(created_at=timezone.now() - timedelta(minutes=5))
    other = otp.issue(purpose="HANDOVER", channel="EMAIL", target="owner72@example.com")
    other_code = last_code()
    assert other_code != own or other.pk != row.otp_id
    wrong = "000000" if own != "000000" else "111111"
    with pytest.raises(BusinessRuleError):
        handover.verify(actor=desk, handover=row, code=wrong, items=["BLUE_BOOK"])
    other.refresh_from_db()
    assert other.attempts == 0 and other.consumed_at is None  # the other code is untouched
    done = handover.verify(actor=desk, handover=row, code=own, items=["BLUE_BOOK"])
    assert done.status == "DELIVERED"
    other.refresh_from_db()
    assert other.consumed_at is None  # and still unused


def test_too_many_wrong_codes_close_the_handover_for_good(issued, person):
    desk = person("collection_desk")
    row = handover.start(actor=desk, registration=issued, channel="EMAIL")
    good = last_code()
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(4):
        with pytest.raises(BusinessRuleError) as e:
            handover.verify(actor=desk, handover=row, code=wrong, items=["BLUE_BOOK"])
        assert e.value.code == "OTP_INVALID"
    with pytest.raises(BusinessRuleError) as last:
        handover.verify(actor=desk, handover=row, code=wrong, items=["BLUE_BOOK"])
    assert last.value.code == "HANDOVER_LOCKED"
    row.refresh_from_db()
    assert row.status == "CANCELLED" and row.wrong_tries == 5
    with pytest.raises(BusinessRuleError) as closed:
        handover.verify(actor=desk, handover=row, code=good, items=["BLUE_BOOK"])
    assert closed.value.code == "HANDOVER_NOT_OPEN"
    assert (
        AuditLog.objects.filter(
            entity="fleet.document_handover", entity_id=str(row.pk), after__wrong_code=True
        ).count()
        == 5
    )
    assert DocumentHandover.objects.filter(registration=issued).count() == 1  # kept, not deleted


def test_a_desk_officer_scoped_to_another_zone_cannot_touch_the_handover(issued, person, world):
    from apps.fleet.tests.factories import make_zone

    other = make_zone("Z7", "ঙ", "NG")
    outsider = person("collection_desk", zone=other)
    c = APIClient()
    c.force_authenticate(outsider)
    url = f"/api/v1/fleet/registrations/{issued.pk}/handover/"
    assert c.get(url).status_code == 404  # a registration outside the officer's zone
    inside = APIClient()
    inside.force_authenticate(person("collection_desk"))
    assert inside.get(url).status_code == 200


def test_the_collection_copy_on_a_running_application_gets_the_gate_from_the_seed(issued):
    from django.core.management import call_command

    from apps.workflow.models import ApplicationStep

    app = Application.objects.get(pk=issued.application_id)
    ApplicationStep.objects.filter(application=app, code="COLLECTION").update(gates=[])
    call_command("seed_policies", verbosity=0)
    step = ApplicationStep.objects.get(application=app, code="COLLECTION")
    assert "HANDED_OVER" in step.gates  # no longer clickable through on old rows


def test_the_quota_gate_checks_the_zone_issuance_will_use(
    world, person, django_capture_on_commit_callbacks
):
    from apps.fleet.tests.factories import make_ward, make_zone
    from apps.workflow import gates, zones

    other_zone = make_zone("Z6", "চ", "CH")
    other_zone.quota = 0  # the owner's-address zone is full, the garage's zone is not
    other_zone.save()
    owner_ward = make_ward(9, other_zone, x=90.70, y=23.95)
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    Application.objects.filter(pk=app.pk).update(registration_ward=owner_ward)
    app.refresh_from_db()
    assert zones.zone_of(app).pk == world.zone.pk and gates.quota_available(app) is True
    set_setting("ZONE_SOURCE", "OWNER_ADDRESS")
    assert zones.zone_of(app).pk == other_zone.pk and gates.quota_available(app) is False
    assert issuance.zone_source() == "OWNER_ADDRESS"
