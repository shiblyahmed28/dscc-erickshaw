# ruff: noqa: F811  (the fixtures are imported from test_clarification)
"""X9.4: one ``next_action`` for every application: the state map is complete, the list, the
tracker and the dashboard agree, the answer changes when the citizen acts, the officer sees the
same tracker with who is waited for, and a citizen never sees another's."""

import json
import logging
from types import SimpleNamespace

import pytest

from apps.citizen import next_actions
from apps.workflow import approvals, simulation
from apps.workflow.enums import ApplicationState
from apps.workflow.models import Application

from .conftest import api
from .test_application import C
from .test_clarification import (  # noqa: F401  (fixtures)
    admin_officer,
    chain,
    online,
    reviewer,
    submitted_online,
)

pytestmark = pytest.mark.django_db


def test_every_state_has_a_mapped_code_and_a_catalogue_entry():
    missing = [s for s in ApplicationState.values if s not in next_actions.STATE_MAP]
    assert missing == [], f"states without a next-action mapping: {missing}"
    for code, party in next_actions.STATE_MAP.values():
        assert code in next_actions.CATALOGUE
        assert party in {"CITIZEN", "DSCC", "POLICE", "COMMITTEE", "NONE"}


def test_an_unmapped_state_waits_for_dscc_and_logs_a_warning(caplog):
    app = SimpleNamespace(state="SOMETHING_NEW", submitted_at=None, type="NEW", pk="x")
    with caplog.at_level(logging.WARNING):
        step = next_actions.next_action(app)
    assert step["code"] == "WAIT_DSCC" and step["blocking_party"] == "DSCC"
    assert step["button"] is None
    assert "SOMETHING_NEW" in caplog.text


def test_a_fee_due_shows_the_pay_button_on_the_list_the_tracker_and_the_dashboard(
    make_citizen, world
):
    citizen, app_id = submitted_online(make_citizen, world)
    c = api(citizen)
    row = next(r for r in c.get(f"{C}applications/").json() if r["id"] == app_id)
    step = row["next_step"]
    assert step["code"] == "PAY_FEE" and step["blocking_party"] == "CITIZEN"
    assert step["button"]["target"].startswith("/dues/") and step["button"]["target"].endswith(
        "/pay"
    )
    assert step["due_at"] and step["amount"]
    tr = c.get(f"{C}applications/{app_id}/tracker/").json()
    assert tr["next_step"] == step
    assert tr["waiting_for"]["party"] == "CITIZEN"
    assert {s["progress"] for s in tr["steps"]} <= {
        "DONE",
        "CURRENT",
        "PENDING",
        "SKIPPED",
        "FAILED",
    }
    assert any(s["progress"] == "CURRENT" for s in tr["steps"])
    todo = c.get(f"{C}actions/").json()
    assert [t["id"] for t in todo] == [app_id]
    assert todo[0]["next_step"]["code"] == "PAY_FEE"


def test_paying_changes_the_next_step_at_once(make_citizen, world, django_user_model):
    citizen, app_id = submitted_online(make_citizen, world)
    admin = admin_officer(django_user_model)
    c = api(citizen)
    before = c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]["code"]
    assert before == "PAY_FEE"
    assert simulation.pay(Application.objects.get(pk=app_id), admin)
    after = c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]
    assert after["code"] != "PAY_FEE"
    assert (
        after["code"] == "BOOK_APPOINTMENT"
        and after["button"]["target"] == f"/applications/{app_id}"
    )


def test_a_bank_slip_waiting_to_be_verified_is_not_asked_for_again(
    make_citizen, world, django_user_model
):
    """B-071: after the slip was sent the to-do list still said "pay now"."""
    from apps.finance import payments

    citizen, app_id = submitted_online(make_citizen, world)
    c = api(citizen)
    invoice = Application.objects.get(pk=app_id).invoices.get(status="UNPAID")
    sent = c.post(
        f"{C}invoices/{invoice.pk}/bank-deposit/",
        {
            "bank_name": "Sonali Bank",
            "bank_branch": "Motijheel",
            "slip_no": "S-71",
            "slip_date": "2026-11-01",
            "amount": str(invoice.balance),
        },
        format="json",
    )
    assert sent.status_code == 201
    step = c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]
    assert step["code"] == "WAIT_POLICE" and step["button"] is None  # the treasury's fee
    assert step["text_bn"] == next_actions.SLIP_SENT_TEXT["bn"] and step["amount"] is None
    assert c.get(f"{C}actions/").json() == [] and c.get(f"{C}home/").json()["todo"] == []
    due = c.get(f"{C}dues/").json()["items"]
    assert [(i["id"], i["slip_pending"]) for i in due] == [(str(invoice.pk), True)]
    # a slip the bank does not know: the fee is asked for again
    payments.verify_bank_deposit(
        actor=admin_officer(django_user_model),
        payment_id=invoice.payments.get().pk,
        approve=False,
        reason="Not on the statement",
    )
    assert c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]["code"] == "PAY_FEE"
    assert c.get(f"{C}dues/").json()["items"][0]["slip_pending"] is False


def test_the_dues_say_that_an_online_payment_waits_for_its_answer(make_citizen, world):
    """X18 B-115: the dues offered "pay" and did not mention the payment on its way."""
    from apps.finance import payments

    citizen, app_id = submitted_online(make_citizen, world)
    invoice = Application.objects.get(pk=app_id).invoices.get(status="UNPAID")
    paid = payments.start_online_payment(
        actor=citizen, invoice_id=invoice.pk, channel="BKASH", return_url="/citizen/x"
    )
    c = api(citizen)
    assert c.get(f"{C}dues/").json()["items"][0]["payment_pending"] is False  # not sent yet
    payments.mock_checkout_action(payment_no=paid.payment_no, outcome="DELAY")
    payments.confirm_with_query(paid.pk)
    row = c.get(f"{C}dues/").json()["items"][0]
    assert row["payment_pending"] is True and row["slip_pending"] is False


def test_waiting_for_the_office_is_not_on_the_citizens_to_do_list(online):
    o = online
    c = api(o["citizen"])
    tr = c.get(f"{C}applications/{o['id']}/tracker/").json()
    assert tr["next_step"]["code"] == "WAIT_DSCC" and tr["next_step"]["button"] is None
    assert tr["waiting_for"]["party"] == "DSCC"
    assert c.get(f"{C}actions/").json() == []
    text = json.dumps(tr, default=str)
    assert o["officer"].email not in text  # never a name or an address


def test_a_decided_application_no_longer_promises_a_decision_date(online):
    """X11 (I-37): the date is for a decision that is still to come."""
    o = online
    c = api(o["citizen"])
    row, detail, tr = (
        lambda: c.get(f"{C}applications/").json()[0]["sla_due_on"],
        lambda: c.get(f"{C}applications/{o['id']}/").json()["sla_due_on"],
        lambda: c.get(f"{C}applications/{o['id']}/tracker/").json()["clock"]["legal_due_on"],
    )
    assert row() == detail() == tr() is not None  # one date everywhere: the legal clock's
    Application.objects.filter(pk=o["id"]).update(decision="APPROVED", state="COLLECTED")
    assert (row(), detail(), tr()) == (None, None, None)


def test_a_returned_application_asks_the_citizen_to_answer(online):
    o = online
    approvals.return_for_correction(
        actor=o["officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    c = api(o["citizen"])
    step = c.get(f"{C}applications/{o['id']}/tracker/").json()["next_step"]
    assert step["code"] == "ANSWER_RETURN" and step["blocking_party"] == "CITIZEN"
    assert [t["id"] for t in c.get(f"{C}actions/").json()] == [o["id"]]


def test_another_citizen_gets_a_neutral_404_and_an_empty_list(online, make_citizen):
    o = online
    stranger = api(make_citizen())
    assert stranger.get(f"{C}applications/{o['id']}/tracker/").status_code == 404
    assert stranger.get(f"{C}actions/").json() == []


def test_the_officer_sees_the_same_tracker_and_who_is_waited_for(online, django_user_model):
    o = online
    admin = django_user_model.objects.get(email="dscc.admin@dscc.local")  # made by `online`
    body = api(admin).get(f"/api/v1/workflow/applications/{o['id']}/tracker/").json()
    citizen_view = api(o["citizen"]).get(f"{C}applications/{o['id']}/tracker/").json()
    assert body["next_step"] == citizen_view["next_step"]
    assert body["waiting_for"]["party"] == "DSCC" and body["waiting_for"]["since"]
    assert all("progress" in s for s in body["steps"])


def test_the_email_of_a_state_change_ends_with_the_next_step(online):
    from apps.notify import catalogue, defaults, rendering

    o = online
    approvals.return_for_correction(
        actor=o["officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    app = Application.objects.get(pk=o["id"])
    values = {**catalogue._application_context(app).values, "recipient_name": "Rahim"}
    mail = defaults.DEFAULTS["application.returned"][1]["EMAIL"]
    body_en = rendering.render(mail.body_en, values, "en")
    body_bn = rendering.render(mail.body_bn, values, "bn")
    assert body_en.endswith("Correct what was asked and submit again.")
    assert "Next step:" in body_en and "পরবর্তী ধাপ:" in body_bn
    assert "{{" not in body_en and "{{" not in body_bn


# ---------------------------------------------------------------- every type, every state (review)

ALL_TYPES = [t for t in __import__("apps.workflow.enums", fromlist=["x"]).ApplicationType.values]


@pytest.mark.parametrize("app_type", ALL_TYPES)
def test_every_application_type_has_a_next_step_and_a_tracker_in_every_state(app_type):
    """The walk of X9.4 §8: each application type in each of its states answers with a mapped
    code (never the fallback), a button only where the citizen has something to press, a target
    in the right portal area, and a tracker that names who is waited for."""
    from apps.workflow import tracker
    from apps.workflow.enums import LICENCE_TYPES

    for state in ApplicationState.values:
        app = Application.objects.create(type=app_type, state=state)
        step = next_actions.next_action(app)
        code, party = next_actions.STATE_MAP[state]
        # ADR-X53/X87: a driving application is ISSUED while only the learner permit exists
        if app_type == "DRIVING_LICENCE" and state == ApplicationState.ISSUED:
            code, party = "WAIT_DSCC", "DSCC"
        # B-069: re-inspection is off by default, so booking again would be refused
        if state == ApplicationState.FITNESS_FAILED:
            code, party = "WAIT_POLICE", "POLICE"
        if state == ApplicationState.DRAFT:
            assert step["code"] == "FILL_FORM"
        elif code == "PAY_FEE":  # no invoice is open here: the answer waits for the office
            assert step["code"] == "WAIT_DSCC" and step["button"] is None
        else:
            assert step["code"] == code and step["blocking_party"] == party
        assert step["text_bn"] and step["text_en"] and step["title_bn"] and step["title_en"]
        if step["button"] is not None:
            target = step["button"]["target"]
            if step["code"] == "DOWNLOAD_LICENCE":
                assert target == "/licences"
            elif app_type in LICENCE_TYPES:
                assert target == f"/licence-applications/{app.pk}"
            else:
                assert target in (f"/applications/{app.pk}", f"/apply/{app.pk}")
        else:
            assert step["blocking_party"] != "CITIZEN" or step["code"] == "WAIT_DSCC"
        built = tracker.build(app, for_citizen=True)
        assert built["next_step"]["code"] == step["code"]
        assert built["waiting_for"]["party"] == step["blocking_party"]
        assert {s["progress"] for s in built["steps"]} <= {
            "DONE", "CURRENT", "PENDING", "SKIPPED", "FAILED",
        }  # fmt: skip


def test_a_submitted_draft_waits_for_its_service_fee_and_an_open_invoice_gives_the_button():
    from apps.finance.models import Payee

    payee = Payee.objects.create(code="X94", name_bn="ডিএসসিসি", name_en="DSCC")
    from decimal import Decimal

    from apps.finance.enums import InvoiceStatus
    from apps.finance.models import Invoice

    app = Application.objects.create(
        type="OWNER_CHANGE", state=ApplicationState.DRAFT, submitted_at="2026-01-01T00:00:00Z"
    )
    assert next_actions.next_action(app)["code"] == "WAIT_DSCC"  # nothing open to pay yet
    inv = Invoice.objects.create(
        application=app,
        invoice_no="INV-X94",
        payee=payee,
        issue_date="2026-12-01",
        subtotal=Decimal("100.00"),
        status=InvoiceStatus.UNPAID,
        total=Decimal("100.00"),
        due_date="2026-12-31",
    )
    step = next_actions.next_action(app)
    assert step["code"] == "PAY_FEE" and step["amount"] == "100.00"
    assert step["button"]["target"] == f"/dues/{inv.pk}/pay"
    assert step["due_at"] == "2026-12-31" or str(step["due_at"]) == "2026-12-31"


def test_every_event_that_gets_the_next_step_declares_it_and_shows_it_in_both_languages():
    from apps.notify import catalogue, defaults

    for code in defaults.NEXT_STEP_EVENTS:
        assert "next_step" in catalogue.VARIABLES[code], code
        mail = defaults.DEFAULTS[code][1]["EMAIL"]
        assert "{{ next_step }}" in mail.body_en and "{{ next_step }}" in mail.body_bn, code
    # the licence applications and the inspection bookings are covered, not only registration
    assert {"driving.fee_due", "garage.licence_issued", "booking.confirmed"} <= set(
        defaults.NEXT_STEP_EVENTS
    )


def test_a_held_learner_permit_is_not_called_done():
    """Manual testing: after the learner permit the citizen read "done" with the exam to come."""
    app = Application.objects.create(type="DRIVING_LICENCE", state=ApplicationState.ISSUED)
    step = next_actions.next_action(app)
    assert step["code"] == "WAIT_DSCC" and "exam" in step["text_en"]
    other = Application.objects.create(type="GARAGE_LICENCE", state=ApplicationState.ISSUED)
    assert next_actions.next_action(other)["code"] == "DOWNLOAD_LICENCE"
