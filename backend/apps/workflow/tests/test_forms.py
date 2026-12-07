# ruff: noqa: F811
"""W5.2: Buy Form — the number on payment, counter cash, pay order, legacy paper forms, expiry,
the report and the fee split."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.finance import invoices
from apps.finance.models import Invoice, Payment
from apps.workflow import billing, forms, services, simulation
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import EventType, Flag, FormSource
from apps.workflow.models import Application, ApplicationStatus, FormPurchase
from apps.workflow.tests.factories import BASIC
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401  (no real storage)

pytestmark = pytest.mark.django_db

PAY_ORDER = {
    "order_no": "PO-77",
    "bank_name": "Janata Bank",
    "bank_branch": "Motijheel",
    "order_date": None,  # today, filled in by the test
}


@pytest.fixture(autouse=True)
def fees(db):
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def admin(person):
    return person("dscc_admin")


@pytest.fixture
def operator(person):
    return person("data_entry_operator")


def _set(code, value, actor):
    from apps.core import settings_registry, settings_store

    group = settings_registry.get_def(code).group
    settings_store.save_current(code, value, group=group, actor=actor)


def _order():
    return {**PAY_ORDER, "order_date": timezone.localdate()}


# ------------------------------------------------------------------ number on payment


def test_the_number_is_issued_only_when_the_form_fee_is_paid(world):
    app = world.unbought()
    assert app.application_no == "" and app.state == S.DRAFT
    invoice = billing.form_invoice(app)
    assert [line.code for line in invoice.lines.all()] == ["FORM"]  # the form fee only
    assert not FormPurchase.objects.filter(application=app).exists()

    bought = simulation.buy_form(app, world.actor)
    assert bought.application_no.startswith(f"APP-{timezone.localdate().year}-")
    assert bought.state == S.FORM_BOUGHT
    purchase = bought.form_purchase
    assert purchase.source == FormSource.ONLINE and purchase.invoice == invoice
    assert purchase.amount == invoice.total and purchase.valid_until is None
    assert [e.event for e in bought.events.all()] == [EventType.CREATED, EventType.FORM_BOUGHT]
    assert list(
        ApplicationStatus.objects.filter(application=bought).values_list("state", flat=True)
    ) == [S.FORM_BOUGHT]
    assert EventLog.objects.filter(code="form.bought").count() == 1


def test_a_second_paid_event_never_gives_a_second_number(world):
    bought = simulation.buy_form(world.unbought(), world.actor)
    number = bought.application_no
    forms.on_invoice_paid(billing.form_invoice(bought))
    bought.refresh_from_db()
    assert bought.application_no == number
    assert FormPurchase.objects.filter(application=bought).count() == 1
    assert EventLog.objects.filter(code="form.bought").count() == 1


def test_numbers_are_not_used_up_by_drafts(world):
    first = world.unbought()
    second = world.unbought()
    paid_second = simulation.buy_form(second, world.actor)
    paid_first = simulation.buy_form(first, world.actor)
    # the number follows the payment, not the creation
    assert paid_second.application_no.endswith("000001")
    assert paid_first.application_no.endswith("000002")


def test_form_one_is_not_filled_or_submitted_before_the_form_is_bought(world):
    app = world.unbought()
    for call in (
        lambda: services.save_step(
            actor=world.actor, application=app, step="declaration", data={"signed": True}
        ),
        lambda: services.submit_application(actor=world.actor, application=app),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "FORM_NOT_BOUGHT"


def test_no_active_form_fee_issues_the_number_at_once(world):
    from apps.finance.models import FeeType

    FeeType.objects.filter(code="FORM").update(is_active=False)
    app = world.unbought()
    assert app.state == S.FORM_BOUGHT and app.application_no
    assert billing.form_invoice(app) is None
    assert app.form_purchase.amount == 0


def test_a_failed_number_never_undoes_the_payment_and_can_be_retried(world, monkeypatch, admin):
    app = world.unbought()
    invoice = billing.form_invoice(app)

    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(forms, "_issue", broken)
    invoices.mock_pay(actor=world.actor, invoice_id=invoice.pk)
    invoice.refresh_from_db()
    app.refresh_from_db()
    assert invoice.status == "PAID" and Payment.objects.filter(invoice=invoice).exists()
    assert app.state == S.DRAFT and app.application_no == ""
    assert EventLog.objects.filter(code="application.form_number_failed").exists()

    monkeypatch.undo()
    fixed = forms.retry_number(actor=admin, application=app)
    assert fixed.state == S.FORM_BOUGHT and fixed.application_no


# ------------------------------------------------------------------ counter and pay order


def test_counter_cash_takes_the_fee_with_a_receipt_number(world, operator):
    app = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    with pytest.raises(BusinessRuleError) as e:
        forms.sell_at_counter(actor=operator, application=app, method="COUNTER", receipt_no=" ")
    assert e.value.code == "RECEIPT_REQUIRED"
    sold = forms.sell_at_counter(
        actor=operator, application=app, method="COUNTER", receipt_no="R-1001"
    )
    assert sold.state == S.FORM_BOUGHT and sold.application_no
    assert sold.form_purchase.source == FormSource.COUNTER
    payment = Payment.objects.get(invoice=billing.form_invoice(sold))
    assert payment.channel == "COUNTER" and payment.reference == "R-1001"
    with pytest.raises(BusinessRuleError) as again:
        forms.sell_at_counter(actor=operator, application=sold, method="COUNTER", receipt_no="R-2")
    assert again.value.code == "FORM_FEE_NOT_DUE"


def test_a_pay_order_is_recorded_once_with_its_details(world, operator):
    one = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    sold = forms.sell_at_counter(
        actor=operator, application=one, method="PAY_ORDER", pay_order=_order()
    )
    assert sold.form_purchase.source == FormSource.PAY_ORDER
    payment = Payment.objects.get(invoice=billing.form_invoice(sold))
    assert payment.bank_name == "Janata Bank" and payment.slip_no == "PO-77"
    two = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    with pytest.raises(BusinessRuleError) as e:
        forms.sell_at_counter(
            actor=operator, application=two, method="PAY_ORDER", pay_order=_order()
        )
    assert e.value.code == "PAY_ORDER_DUPLICATE"
    two.refresh_from_db()
    assert two.state == S.DRAFT and two.application_no == ""


def test_only_an_operator_of_the_payee_takes_the_form_fee(world, person):
    # X2.3: ``world.actor`` is a counter operator now (the factory grants it), so the user who
    # must be refused is one with no payment grants (a CRO)
    plain = person("cro")
    app = forms.start_form(actor=plain, type="NEW", channel="COUNTER", basic=BASIC)
    with pytest.raises(BusinessRuleError) as e:
        forms.sell_at_counter(actor=plain, application=app, method="COUNTER", receipt_no="R-9")
    assert e.value.code == "PAYEE_OPERATOR_REQUIRED"
    app.refresh_from_db()
    assert app.state == S.DRAFT and app.application_no == ""


def test_an_unknown_payment_method_is_refused(world, operator):
    app = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    with pytest.raises(BusinessRuleError) as e:
        forms.sell_at_counter(actor=operator, application=app, method="CASH_ON_DELIVERY")
    assert e.value.code == "FORM_METHOD_INVALID"


def test_the_counter_api_sells_the_form(world, operator):
    api = APIClient()
    api.force_authenticate(operator)
    made = api.post("/api/v1/workflow/drafts/", {"type": "NEW", "basic": BASIC}, format="json")
    assert made.status_code == 201 and made.json()["application_no"] == ""
    sold = api.post(
        f"/api/v1/workflow/drafts/{made.json()['id']}/sell/",
        {"method": "COUNTER", "receipt_no": "R-55"},
        format="json",
    )
    body = sold.json()
    assert sold.status_code == 200 and body["state"] == S.FORM_BOUGHT and body["application_no"]
    assert body["form_purchase"]["source"] == "COUNTER" and body["form_purchase"]["receipt_id"]
    assert body["basic"]["mobile"] == "+8801712344521"


# ------------------------------------------------------------------ legacy paper forms


def test_a_legacy_paper_form_gets_a_number_a_remark_and_the_flag_but_no_money(world, admin):
    before = Invoice.objects.count()
    app = forms.mark_legacy_paid(
        actor=admin, type="NEW", basic=BASIC, remark="Sold on paper, receipt book 12"
    )
    assert app.state == S.FORM_BOUGHT and app.application_no
    assert Flag.FORM_FEE_OUTSIDE_SYSTEM in app.flags
    purchase = app.form_purchase
    assert purchase.source == FormSource.LEGACY and purchase.amount == 0
    assert purchase.invoice is None and purchase.remark.startswith("Sold on paper")
    assert Invoice.objects.count() == before and not Payment.objects.exists()  # revenue untouched


def test_a_legacy_mark_needs_the_permission_and_a_remark(world, admin, operator):
    with pytest.raises(BusinessRuleError) as e:
        forms.mark_legacy_paid(actor=operator, type="NEW", basic=BASIC, remark="Paper form 12")
    assert e.value.code == "PERMISSION_DENIED"
    for remark in ("", "   ", "no"):
        with pytest.raises(BusinessRuleError) as bad:
            forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark=remark)
        assert bad.value.code == "LEGACY_REMARK_REQUIRED"
    assert not Application.objects.exists()


def test_the_legacy_api_is_permission_gated(world, admin, operator):
    body = {"type": "NEW", "basic": BASIC, "remark": "Receipt book 12"}
    denied = APIClient()
    denied.force_authenticate(operator)
    assert denied.post("/api/v1/workflow/drafts/legacy/", body, format="json").status_code == 403
    allowed = APIClient()
    allowed.force_authenticate(admin)
    made = allowed.post("/api/v1/workflow/drafts/legacy/", body, format="json")
    assert made.status_code == 201
    assert Flag.FORM_FEE_OUTSIDE_SYSTEM in made.json()["flags"]


def test_the_legacy_flag_and_purchase_stay_through_submit_without_a_new_invoice(world, admin):
    app = forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark="Paper form 77")
    app = services.submit_application(actor=world.actor, application=world.fill(app))
    assert Flag.FORM_FEE_OUTSIDE_SYSTEM in app.flags  # the wizard never removes it
    assert app.state == S.FITNESS_FEE_DUE
    form_step = app.workflow_steps.get(code="FORM_FEE")
    assert form_step.status == "DONE"
    assert not Invoice.objects.filter(application=app, lines__code="FORM").exists()


def test_the_report_lists_legacy_forms_for_those_who_may_see_them(world, admin, operator):
    legacy = forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark="Receipt book 12")
    simulation.buy_form(world.unbought(), world.actor)  # an ordinary purchase is not listed
    api = APIClient()
    api.force_authenticate(admin)
    res = api.get("/api/v1/reports/forms-outside-system/")
    assert res.status_code == 200
    rows = res.json()["results"]
    assert [r["application_no"] for r in rows] == [legacy.application_no]
    assert rows[0]["remark"] == "Receipt book 12"
    assert rows[0]["buyer_mobile"].endswith("01712344521")  # in full (ADR-X01)
    nobody = APIClient()
    nobody.force_authenticate(operator)
    assert nobody.get("/api/v1/reports/forms-outside-system/").status_code == 403


# ------------------------------------------------------------------ expiry


def test_a_bought_form_expires_by_setting_and_a_submitted_one_never_does(world, admin):
    assert simulation.buy_form(world.unbought(), world.actor).form_purchase.valid_until is None
    _set("FORM_EXPIRY_DAYS", 30, admin)
    open_form = simulation.buy_form(world.unbought(), world.actor)
    until = timezone.localdate() + timedelta(days=30)
    assert open_form.form_purchase.valid_until == until
    submitted = services.submit_application(
        actor=world.actor,
        application=world.fill(simulation.buy_form(world.unbought(), world.actor)),
    )
    late = until + timedelta(days=1)
    assert forms.expire_forms(until) == 0  # the last valid day
    assert forms.expire_forms(late) == 1
    open_form.refresh_from_db()
    submitted.refresh_from_db()
    assert open_form.state == S.CANCELLED and submitted.state == S.FITNESS_FEE_DUE
    assert EventLog.objects.filter(code="form.expired").count() == 1
    assert forms.expire_forms(late) == 0  # once


def test_the_form_never_expires_while_the_setting_is_zero(world):
    simulation.buy_form(world.unbought(), world.actor)
    assert forms.expire_forms(timezone.localdate() + timedelta(days=4000)) == 0


# ------------------------------------------------------------------ basic details


@pytest.mark.parametrize(
    ("basic", "code"),
    [
        ({"name_en": "", "name_bn": "", "mobile": "01712344521"}, "FORM_BASIC_NAME_REQUIRED"),
        ({"name_en": "A", "mobile": "12345"}, "FORM_BASIC_MOBILE_INVALID"),
        ({"name_en": "A", "mobile": "01712344521", "email": "nope"}, "FORM_BASIC_EMAIL_INVALID"),
    ],
)
def test_basic_details_are_checked(world, basic, code):
    with pytest.raises(BusinessRuleError) as e:
        services.start_draft(actor=world.actor, type="NEW", basic=basic)
    assert e.value.code == code
    assert not Application.objects.exists()


def test_basic_details_change_until_form_one_is_submitted(world):
    app = world.draft()
    changed = forms.update_basic(
        actor=world.actor, application=app, basic={**BASIC, "name_en": "RAHIM U."}
    )
    assert forms.basic_of(changed)["name_en"] == "RAHIM U."
    submitted = services.submit_application(actor=world.actor, application=world.fill(app))
    with pytest.raises(BusinessRuleError) as e:
        forms.update_basic(actor=world.actor, application=submitted, basic=BASIC)
    assert e.value.code == "APPLICATION_NOT_DRAFT"


def test_the_basic_details_audit_row_holds_the_full_values(world):
    """X2.1 / ADR-X01: staff and the audit log see the name, mobile and e-mail in full — the row
    of a change carries the old values in ``before`` and the new in ``after``, unmasked."""
    from apps.core.models import AuditLog

    app = world.draft()
    changed = {**BASIC, "name_en": "RAHIM UDDIN", "mobile": "01712344521", "email": "r@example.com"}
    forms.update_basic(actor=world.actor, application=app, basic=changed)
    row = AuditLog.objects.filter(entity="workflow.application_basic", entity_id=app.pk).get()
    assert row.after["name_en"] == "RAHIM UDDIN"
    # the mobile is stored in its international form, in full
    assert row.after["mobile"] == "+8801712344521"
    assert row.after["email"] == "r@example.com"
    assert row.before["mobile"] == "+8801712344521"
    for value in (row.before, row.after):
        assert "*" not in str(value.get("mobile", "")), "no masking in the audit log"


# ------------------------------------------------------------------ the fee split


def test_the_form_invoice_carries_only_the_form_fee(world):
    app = world.unbought()
    assert billing.application_lines(app) == [("FORM", 1)]


def test_the_registration_fee_is_its_own_invoice_after_the_fitness_countersign(world, admin):
    app = services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    # nothing for the registration fee was taken with the form or with Form-1
    assert not Invoice.objects.filter(application=app, lines__code__startswith="REG_").exists()
    done = simulation.run_to_end(app, payer=world.actor, officer=admin)
    assert done.state == S.COLLECTED
    reg = Invoice.objects.get(application=app, lines__code__startswith="REG_")
    assert reg.status == "PAID" and reg.lines.count() == 1
    history = list(ApplicationStatus.objects.filter(application=app).order_by("at", "id"))
    states = [row.state for row in history]
    # the fee was raised at its own stage, after the countersign, and paid after it was due
    assert states.index(S.FITNESS_COMPLETED) < states.index(S.REGISTRATION_FEE_DUE)
    assert states.index(S.REGISTRATION_FEE_DUE) < states.index(S.REGISTRATION_FEE_PAID)
    completed = history[states.index(S.FITNESS_COMPLETED)]
    assert reg.created_at >= completed.at
    assert done.formally_received_on == timezone.localdate()  # the clock counts from its payment
    assert done.workflow_steps.get(code="REG_FEE").status == "DONE"
    assert Invoice.objects.filter(application=app, lines__code="FORM").count() == 1


def test_the_receipt_shows_the_application_number(world, object_store):
    from apps.finance import receipts

    bought = simulation.buy_form(world.unbought(), world.actor)
    payment = Payment.objects.get(invoice=billing.form_invoice(bought))
    from apps.finance.models import Receipt

    receipt = Receipt.objects.get(payment=payment)
    captured = {}

    def fake_render(template, context, **kwargs):
        captured.update(context)
        raise RuntimeError("stop before the PDF")

    import apps.finance.receipts as module

    original = module.pdf.render
    module.pdf.render = fake_render
    try:
        with pytest.raises(RuntimeError):
            receipts.render_pdf(receipt)
    finally:
        module.pdf.render = original
    assert captured["application_no"] == bought.application_no
    assert captured["payer_en"] == "RAHIM UDDIN"  # no person yet: the basic details


def test_the_basic_mobile_is_shown_in_full_to_every_staff_reader(world, operator, admin):
    from types import SimpleNamespace

    from apps.workflow.serializers import DraftSerializer

    app = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)

    def shown(user):
        request = SimpleNamespace(user=user)
        return DraftSerializer(app, context={"request": request}).data["basic"]["mobile"]

    assert shown(operator) == "+8801712344521"  # the one who is entering it
    assert shown(admin) == "+8801712344521"
    assert shown(world.actor) == "+8801712344521"  # no field permission any more (ADR-X01)
