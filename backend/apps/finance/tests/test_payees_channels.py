# ruff: noqa: F811
"""W3.1: payees, the channel master, every button paying in the mock, and who may record the
counter and pay-order payments of which payee."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import channels, invoices, payees, payments
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import FeeType, Invoice, Payee, PaymentChannel
from apps.finance.tests.test_payments import (  # noqa: F401  (fixtures and helpers)
    NEW_ONLINE,
    ONLINE,
    _env,
    actor,
    api,
    staff,
    start,
    through_checkout,
)

pytestmark = pytest.mark.django_db
F = "/api/v1/finance/"


def make(actor, code="REG_2P"):
    return invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[(code, 1)])


@pytest.fixture
def dscc_operator(django_user_model, grant):
    return staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_dscc"
    )


@pytest.fixture
def police_operator(django_user_model):
    """A real police operator: a user of the Police organisation holding the seeded role."""
    from django.core.management import call_command

    from apps.iam import access
    from apps.iam.models import Role, UserRole, organisation_of_kind

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    user = django_user_model.objects.create_user(
        "police-op@police.test",
        "pw-12345-test",
        user_type="STAFF",
        organisation=organisation_of_kind("POLICE"),
    )
    UserRole.objects.create(
        user=user, role=Role.objects.get(code="police_operator"), scope_type="ALL", scope_ids=[]
    )
    access.bump_user_version(user.pk)
    return user


# ------------------------------------------------------------------ payees


def test_fees_belong_to_a_payee_fitness_to_the_treasury_everything_else_to_dscc():
    got = {ft.code: ft.payee.code for ft in FeeType.objects.select_related("payee")}
    assert got["FITNESS"] == "GOB_TREASURY"
    assert {c for c, p in got.items() if p == "DSCC"} >= {
        "FORM", "REG_2P", "REG_4P", "RENEW_2P", "RENEW_4P", "PLATE_PRINT", "CARD_PRINT",
        "OWNER_INFO_CHANGE", "DUP_PLATE", "DUP_BLUE_BOOK", "TRANSFER", "LATE_RENEWAL",
    }  # fmt: skip
    assert set(Payee.objects.values_list("code", flat=True)) == {"DSCC", "GOB_TREASURY"}
    treasury = Payee.objects.get(code="GOB_TREASURY")
    assert treasury.name_en == "Government of Bangladesh treasury"
    assert payees.get("GOB_TREASURY").organisation.kind == "TREASURY"


def test_a_new_fee_version_without_a_payee_keeps_the_usual_one():
    old = FeeType.objects.get(code="FITNESS")
    FeeType.objects.filter(pk=old.pk).update(effective_to=old.effective_from + timedelta(days=399))
    new = FeeType.objects.create(
        code="FITNESS", name_bn="ক", name_en="Fitness", amount=Decimal("1200"),
        effective_from=old.effective_from + timedelta(days=400),
    )  # fmt: skip
    assert new.payee.code == "GOB_TREASURY"


def test_every_invoice_has_one_payee_taken_from_its_lines(actor):
    assert make(actor, "REG_2P").payee.code == "DSCC"
    assert make(actor, "FITNESS").payee.code == "GOB_TREASURY"
    two_dscc = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.APPLICATION, lines=[("FORM", 1), ("REG_2P", 1)]
    )
    assert two_dscc.payee.code == "DSCC"
    with pytest.raises(BusinessRuleError) as e:
        invoices.create_invoice(
            actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1), ("REG_2P", 1)]
        )
    assert e.value.code == "INVOICE_MIXED_PAYEES"
    assert not Invoice.objects.filter(lines__code="FITNESS", lines__invoice__lines__code="REG_2P")


def test_the_form_fee_is_not_subject_to_vat_by_default(actor):
    assert FeeType.objects.get(code="FORM").vat_applicable is False
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    assert inv.vat_total == 0 and inv.total == Decimal("100.00")


# ------------------------------------------------------------------ channels


def test_the_payment_page_lists_eleven_buttons_in_order_with_how_each_works():
    rows = channels.listing()
    assert [r["code"] for r in rows] == [
        "BKASH", "EKPAY", "JANATA", "DHAKA_BANK", "BRAC", "MTB", "COMMUNITY", "SHIMANTO",
        "DBBL_NEXUS", "COUNTER", "PAY_ORDER",
    ]  # fmt: skip
    by = {r["code"]: r for r in rows}
    assert by["BKASH"]["mode"] == "CHECKOUT" and by["BKASH"]["kind"] == "WALLET"
    assert by["JANATA"]["kind"] == "BANK" and by["DBBL_NEXUS"]["kind"] == "CARD"
    assert by["COUNTER"]["mode"] == "COUNTER" and by["PAY_ORDER"]["mode"] == "PAY_ORDER"
    assert all(r["name_bn"] and r["name_en"] and r["logo"] for r in rows)


@pytest.mark.parametrize("channel", ["BKASH", *NEW_ONLINE])
def test_each_button_pays_an_invoice_through_the_labelled_mock_checkout(actor, channel):
    inv = make(actor)
    p = start(actor, inv, channel)
    page = api().get(p.redirect_url.split("testserver")[1]).content.decode()
    name_en = PaymentChannel.objects.get(code=channel).name_en
    assert name_en in page  # the mock checkout is labelled with the channel
    through_checkout(p, "SUCCESS")
    inv.refresh_from_db()
    assert (
        p.status == "SUCCESS" and inv.status == InvoiceStatus.PAID and inv.paid_channel == channel
    )


def test_a_channel_switched_off_in_the_master_is_not_offered_and_cannot_be_paid(actor):
    PaymentChannel.objects.filter(code="EKPAY").update(is_active=False)
    assert "EKPAY" not in [r["code"] for r in channels.listing()]
    with pytest.raises(BusinessRuleError) as e:
        start(actor, make(actor), "EKPAY")
    assert e.value.code == "PAYMENT_CHANNEL_UNAVAILABLE"
    assert start(actor, make(actor), "BKASH").status == "INITIATED"


def test_channels_without_a_master_row_keep_the_old_behaviour(actor):
    assert "NAGAD" not in [r["code"] for r in channels.listing()]
    assert start(actor, make(actor), "NAGAD").status == "INITIATED"
    assert set(ONLINE) <= set(__import__("integrations.payments", fromlist=["x"]).ONLINE)


def test_a_bank_whose_adapter_is_not_enabled_is_not_offered_in_live_mode(settings):
    settings.PAYMENT_MODE = "live"
    assert [r["code"] for r in channels.listing() if r["mode"] == "CHECKOUT"] == []
    codes = [r["code"] for r in channels.listing()]
    assert "COUNTER" in codes and "PAY_ORDER" in codes  # recorded by an operator: always listed


def test_staff_and_citizens_get_the_same_buttons(dscc_operator, actor):
    staff_list = api(dscc_operator).get(F + "channels/").json()["channels"]
    assert [c["code"] for c in staff_list] == [r["code"] for r in channels.listing()]
    assert api().get(F + "channels/").status_code in (401, 403)


# ---------------------------------------------------------- recording by the payee's operator


def test_a_dscc_operator_records_dscc_fees_not_the_treasurys(dscc_operator, actor):
    own, theirs = make(actor, "REG_2P"), make(actor, "FITNESS")
    c = api(dscc_operator)
    ok = c.post(F + "payments/counter/", {"invoice_id": str(own.pk), "amount": str(own.total),
                                          "reference": "R-1"}, format="json")  # fmt: skip
    assert ok.status_code == 201
    no = c.post(F + "payments/counter/", {"invoice_id": str(theirs.pk), "amount": str(theirs.total),
                                          "reference": "R-2"}, format="json")  # fmt: skip
    assert no.status_code == 403 and no.json()["code"] == "PAYEE_OPERATOR_REQUIRED"
    theirs.refresh_from_db()
    assert theirs.status == InvoiceStatus.UNPAID


def test_a_police_operator_records_the_treasurys_fees_not_dsccs(police_operator, actor):
    own, theirs = make(actor, "FITNESS"), make(actor, "REG_2P")
    c = api(police_operator)
    body = {"invoice_id": str(own.pk), "amount": str(own.total), "reference": "R-3"}
    assert c.post(F + "payments/counter/", body, format="json").status_code == 201
    # a police operator does not even see the DSCC invoice
    listed = {r["invoice_no"] for r in c.get(F + "invoices/").json()["results"]}
    assert own.invoice_no in listed and theirs.invoice_no not in listed
    body = {"invoice_id": str(theirs.pk), "amount": str(theirs.total), "reference": "R-4"}
    assert c.post(F + "payments/counter/", body, format="json").status_code == 404


def test_the_super_admin_may_record_for_both_and_the_matrix_is_what_the_docs_say(
    django_user_model, actor, grant
):
    from django.core.management import call_command

    from apps.iam.models import Role

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)

    def held(code):
        return set(
            Role.objects.get(code=code).role_permissions.values_list("permission__code", flat=True)
        )

    assert {"payment.record_dscc", "payment.record_police"} <= held("super_admin")
    for code in ("finance_officer", "data_entry_operator", "collection_desk"):
        assert "payment.record_dscc" in held(code) and "payment.record_police" not in held(code)
    assert "payment.record_police" in held("police_operator")
    assert "payment.record_dscc" not in held("police_operator")


def test_the_payees_endpoint_tells_who_may_record_what(dscc_operator, police_operator):
    rows = {p["code"]: p for p in api(dscc_operator).get(F + "payees/").json()["payees"]}
    assert rows["DSCC"]["may_record"] is True and rows["GOB_TREASURY"]["may_record"] is False
    rows = {p["code"]: p for p in api(police_operator).get(F + "payees/").json()["payees"]}
    assert rows["DSCC"]["may_record"] is False and rows["GOB_TREASURY"]["may_record"] is True


# ------------------------------------------------------------------ pay order


def order(inv, **over):
    body = {
        "invoice_id": str(inv.pk),
        "order_no": "PO-778",
        "bank_name": "Sonali Bank",
        "bank_branch": "Gulshan",
        "order_date": str(timezone.localdate()),
        "amount": str(inv.total),
    }
    body.update(over)
    return body


def test_a_pay_order_is_recorded_by_the_payees_operator_and_pays_the_invoice(dscc_operator, actor):
    inv = make(actor)
    resp = api(dscc_operator).post(F + "payments/pay-order/", order(inv), format="json")
    assert resp.status_code == 201
    inv.refresh_from_db()
    pay = inv.payments.get()
    assert inv.status == InvoiceStatus.PAID and inv.paid_channel == "PAY_ORDER"
    assert (pay.bank_name, pay.bank_branch, pay.slip_no) == ("Sonali Bank", "Gulshan", "PO-778")
    assert pay.slip_date == timezone.localdate() and pay.status == "SUCCESS"
    assert pay.receipt.receipt_no
    assert AuditLog.objects.filter(entity="finance.payment", entity_id=str(pay.pk)).exists()


def test_a_pay_order_for_the_other_payee_is_refused(dscc_operator, police_operator, actor):
    dscc_inv, treasury_inv = make(actor, "REG_2P"), make(actor, "FITNESS")
    assert (
        api(police_operator)
        .post(F + "payments/pay-order/", order(dscc_inv), format="json")
        .status_code
        == 404  # not even visible to the police
    )
    refused = api(dscc_operator).post(F + "payments/pay-order/", order(treasury_inv), format="json")
    assert refused.status_code == 403 and refused.json()["code"] == "PAYEE_OPERATOR_REQUIRED"
    done = api(police_operator).post(F + "payments/pay-order/", order(treasury_inv), format="json")
    assert done.status_code == 201


def test_a_pay_order_needs_all_its_details_the_exact_amount_and_is_recorded_once(
    dscc_operator, actor
):
    inv = make(actor)
    c = api(dscc_operator)
    for bad in (
        {"order_no": " "},
        {"bank_branch": ""},
        {"order_date": str(timezone.localdate() + timedelta(days=2))},
    ):
        r = c.post(F + "payments/pay-order/", order(inv, **bad), format="json")
        assert r.status_code in (400, 422), bad
    short = c.post(F + "payments/pay-order/", order(inv, amount="1.00"), format="json")
    assert short.status_code == 422 and short.json()["code"] == "PAYMENT_AMOUNT_MISMATCH"
    assert c.post(F + "payments/pay-order/", order(inv), format="json").status_code == 201
    other = make(actor)
    again = c.post(F + "payments/pay-order/", order(other), format="json")
    assert again.status_code == 422 and again.json()["code"] == "PAY_ORDER_DUPLICATE"
    # the same number at another bank is another pay order
    assert (
        c.post(
            F + "payments/pay-order/", order(other, bank_name="Janata Bank"), format="json"
        ).status_code
        == 201
    )


def test_a_pay_order_scan_must_be_a_file_the_operator_uploaded(dscc_operator, actor):
    from apps.core.models import File

    inv = make(actor)
    stranger = File.objects.create(
        bucket="b", object_key="x/2.png", original_name="po.png", mime_type="image/png",
        size_bytes=1, sha256="0" * 64, purpose="PERSON_DOC", uploaded_by=actor,
    )  # fmt: skip
    r = api(dscc_operator).post(
        F + "payments/pay-order/", order(inv, scan_file_id=str(stranger.pk)), format="json"
    )
    assert r.status_code == 422 and r.json()["code"] == "FILE_NOT_FOUND"


def test_the_receipt_names_the_payee_in_bangla(dscc_operator, actor, pdf_html):
    from pypdf import PdfReader

    inv = make(actor, "REG_2P")
    api(dscc_operator).post(F + "payments/pay-order/", order(inv), format="json")
    receipt = inv.payments.get().receipt
    from apps.core import storage

    data = storage.read_object(receipt.file.object_key, max_bytes=10_000_000)
    import io

    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages)
    page = pdf_html("receipt")
    assert "প্রাপক" in page and inv.payee.name_bn in page
    assert "Payee" not in page and "Dhaka South City Corporation" not in page  # ADR-X89
    assert inv.invoice_no in text
    public = api().get(f"/api/v1/public/receipts/{receipt.token}/").json()
    assert public["payee"] == "DSCC" and public["channel"] == "PAY_ORDER"


def test_police_see_only_the_treasurys_invoices_and_payments(police_operator, dscc_operator, actor):
    mine, other = make(actor, "FITNESS"), make(actor, "REG_2P")
    seen = {r["invoice_no"] for r in api(police_operator).get(F + "invoices/").json()["results"]}
    assert mine.invoice_no in seen and other.invoice_no not in seen
    seen_dscc = {r["invoice_no"] for r in api(dscc_operator).get(F + "invoices/").json()["results"]}
    assert {mine.invoice_no, other.invoice_no} <= seen_dscc  # DSCC sees both


def test_payments_module_still_exposes_the_counter_path_without_the_payee_check(actor):
    """Services called by the system (no user, as billing does at submit) are not an operator
    action. Since X2.3 a staff user needs the counter and payee permissions (ADR-X26)."""
    inv = make(actor, "REG_2P")
    done = invoices.record_counter_payment(actor=None, invoice=inv, receipt_no="SYS-1")
    assert done.status == InvoiceStatus.PAID
    assert payments


# ------------------------------------------------------------------ review fixes (W3.1)


def _slip(inv, **over):
    from datetime import date

    body = {
        "invoice_id": str(inv.pk),
        "bank_name": "Sonali Bank",
        "bank_branch": "Gulshan",
        "slip_no": "S-1",
        "slip_date": date.today().isoformat(),
        "amount": str(inv.balance),
    }
    body.update(over)
    return body


def test_only_the_payees_people_verify_a_bank_slip_or_reverse_a_payment(
    django_user_model, grant, actor, police_operator
):
    treasury = make(actor, "FITNESS")
    slip = api(police_operator).post(F + "payments/bank-deposit/", _slip(treasury), format="json")
    assert slip.status_code == 201
    pid = slip.json()["id"]
    dscc_reconciler = staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_dscc",
        "reconciliation.manage", "payment.reverse",
    )  # fmt: skip
    refused = api(dscc_reconciler).post(
        F + f"payments/{pid}/verify/", {"approve": True}, format="json"
    )
    assert refused.status_code == 403 and refused.json()["code"] == "PAYEE_OPERATOR_REQUIRED"
    treasury_reconciler = staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_police",
        "reconciliation.manage", "payment.reverse",
    )  # fmt: skip
    ok = api(treasury_reconciler).post(
        F + f"payments/{pid}/verify/", {"approve": True}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["status"] == "SUCCESS"
    no = api(dscc_reconciler).post(F + f"payments/{pid}/reverse/", {"reason": "x"}, format="json")
    assert no.status_code == 403 and no.json()["code"] == "PAYEE_OPERATOR_REQUIRED"
    done = api(treasury_reconciler).post(
        F + f"payments/{pid}/reverse/", {"reason": "x"}, format="json"
    )
    assert done.status_code == 200 and done.json()["status"] == "REVERSED"


def test_mock_pay_follows_the_same_payee_rule(django_user_model, grant, actor, settings):
    settings.PAYMENT_MODE = "mock"
    dscc = staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_dscc"
    )
    own, theirs = make(actor, "REG_2P"), make(actor, "FITNESS")
    assert api(dscc).post(F + f"invoices/{own.pk}/mock-pay/").status_code == 200
    r = api(dscc).post(F + f"invoices/{theirs.pk}/mock-pay/")
    assert r.status_code == 403 and r.json()["code"] == "PAYEE_OPERATOR_REQUIRED"


def test_the_cash_service_checks_the_payee_unless_the_system_files_it(actor, django_user_model):
    inv = make(actor, "REG_2P")
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    with pytest.raises(BusinessRuleError) as e:
        payments.record_cash(actor=nobody, invoice_id=inv.pk, amount=inv.balance)
    assert e.value.code == "PAYEE_OPERATOR_REQUIRED" and e.value.status_code == 403
    inv.refresh_from_db()
    assert inv.status == InvoiceStatus.UNPAID
    payments.record_cash(actor=nobody, invoice_id=inv.pk, amount=inv.balance, enforce_payee=False)
    inv.refresh_from_db()
    assert inv.status == InvoiceStatus.PAID


def test_a_pay_order_date_in_the_future_has_its_own_message_and_a_race_is_a_duplicate(
    dscc_operator, actor, monkeypatch
):
    from django.db import IntegrityError

    inv = make(actor)
    late = order(inv, order_date=str(timezone.localdate() + timedelta(days=3)))
    r = api(dscc_operator).post(F + "payments/pay-order/", late, format="json")
    assert r.status_code == 422 and r.json()["code"] == "PAY_ORDER_DATE_INVALID"

    def lost_race(**kw):
        raise IntegrityError("duplicate key")

    monkeypatch.setattr(payments, "_record_pay_order", lost_race)
    r = api(dscc_operator).post(F + "payments/pay-order/", order(inv), format="json")
    assert r.status_code == 422 and r.json()["code"] == "PAY_ORDER_DUPLICATE"


def test_police_see_only_the_treasurys_mushaks_and_revenue(police_operator, dscc_operator, actor):
    from apps.finance import mushak, selectors
    from apps.finance.models import Mushak63

    for code in ("REG_2P", "FITNESS"):
        invoices.record_counter_payment(actor=actor, invoice=make(actor, code), receipt_no="R")
    police_rows = mushak.register_queryset(police_operator, {}, permission="page.revenue")
    assert set(police_rows.values_list("payee__code", flat=True)) <= {"GOB_TREASURY"}
    assert Mushak63.objects.filter(payee__code="DSCC").exists()
    scoped = selectors.payee_scope(police_operator, Invoice.objects.all())
    assert set(scoped.values_list("payee__code", flat=True)) == {"GOB_TREASURY"}
    assert selectors.payee_scope(dscc_operator, Invoice.objects.all()).count() == 2


def test_the_backfill_continues_the_treasurys_sequence_after_the_numbers_it_already_used(actor):
    """Mushaks already issued for the treasury keep their numbers; the treasury's own series then
    continues after the highest, so (payee, year, seq) never repeats."""
    import importlib

    from django.apps import apps

    from apps.core.models import NumberSequence
    from apps.finance import mushak
    from apps.finance.models import Mushak63

    mod = importlib.import_module("apps.finance.migrations.0011_w31_seed_payees_backfill")
    old = invoices.record_counter_payment(
        actor=actor, invoice=make(actor, "FITNESS"), receipt_no="O"
    )
    row = Mushak63.objects.get(invoice=old)
    Mushak63.objects.filter(pk=row.pk).update(seq=7)  # a number drawn from DSCC's old series
    NumberSequence.objects.filter(key=mushak.sequence_key("GOB_TREASURY", row.fiscal_year)).delete()
    mod.forwards(apps, None)
    key = mushak.sequence_key("GOB_TREASURY", row.fiscal_year)
    assert NumberSequence.objects.get(key=key).next_value == 8
    fresh = invoices.record_counter_payment(
        actor=actor, invoice=make(actor, "FITNESS"), receipt_no="N"
    )
    assert Mushak63.objects.get(invoice=fresh).seq == 8
    assert mushak.sequence_key("GOB_TREASURY", row.fiscal_year) == key
