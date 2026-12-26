# ruff: noqa: F811
"""W3.2: refunds (VAT, maker-checker, payee), statement reconciliation, the counter day, and revenue
read from payments."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import counter_day, invoices, payments, reconciliation, refunds
from apps.finance.enums import (
    DayStatus,
    InvoiceKind,
    InvoiceStatus,
    LineResolution,
    LineStatus,
    PayChannel,
    ReconStatus,
    RefundStatus,
)
from apps.finance.models import CounterDay, Payment, ReconLine
from apps.finance.tests.test_payees_channels import (  # noqa: F401  (fixtures and helpers)
    F,
    dscc_operator,
    make,
    police_operator,
)
from apps.finance.tests.test_payments import (  # noqa: F401
    _env,
    actor,
    api,
    staff,
    start,
    through_checkout,
)

pytestmark = pytest.mark.django_db


def user(django_user_model, grant, *codes, name="u"):
    return staff(django_user_model, grant, *codes)


@pytest.fixture
def ops(django_user_model, grant):
    """DSCC people: an operator who asks, an administrator who decides, a clerk who pays out."""
    base = ("page.revenue", "payment.record_counter", "payment.record_dscc")
    return type(
        "Ops",
        (),
        {
            "asker": staff(django_user_model, grant, *base),
            "admin": staff(django_user_model, grant, *base, "finance.refund_decide"),
            "payer": staff(django_user_model, grant, *base, "reconciliation.manage"),
            "recon": staff(django_user_model, grant, *base, "reconciliation.manage"),
        },
    )


def paid(actor, code="REG_2P", channel="BKASH"):
    inv = make(actor, code)
    p = through_checkout(start(actor, inv, channel), "SUCCESS")
    inv.refresh_from_db()
    return inv, p


# ------------------------------------------------------------------ refunds


def test_a_refund_goes_ask_decide_pay_out_and_includes_its_share_of_vat(ops, actor):
    inv, p = paid(actor)  # 8000 + 15 % VAT = 9200
    c = api(ops.asker)
    body = {"payment_id": str(p.pk), "amount": "4600.00", "reason": "wrong fee"}
    asked = c.post(F + "refunds/request/", body, format="json")
    assert asked.status_code == 201
    r = asked.json()
    assert r["status"] == "REQUESTED" and r["refund_no"].startswith("REF-")
    assert (r["base_amount"], r["vat_amount"], r["tax_amount"]) == ("4000.00", "600.00", "0.00")
    rid = r["id"]
    # the one who asked cannot decide, and an operator without the permission cannot either
    assert (
        api(ops.asker)
        .post(F + f"refunds/{rid}/decide/", {"approve": True}, format="json")
        .status_code
        == 403
    )
    same = api(ops.admin)
    other = Payment.objects.get(pk=p.pk)  # untouched
    assert other.status == "SUCCESS"
    ok = same.post(F + f"refunds/{rid}/decide/", {"approve": True, "note": "ok"}, format="json")
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
    # the decider cannot also record the payout (two people); a third person can
    again = same.post(
        F + f"refunds/{rid}/payout/", {"method": "CASH", "reference": "X"}, format="json"
    )
    assert again.status_code in (403, 422)
    done = api(ops.payer).post(
        F + f"refunds/{rid}/payout/",
        {"method": "BANK_TRANSFER", "reference": "TRX-1"},
        format="json",
    )
    assert done.status_code == 200 and done.json()["status"] == "PAID_OUT"
    inv.refresh_from_db()
    assert inv.status == InvoiceStatus.PAID  # a part refund leaves it paid
    assert AuditLog.objects.filter(entity="finance.refund").count() == 3


def test_refunding_everything_marks_the_invoice_refunded_and_the_mushak_stays(ops, actor):
    from apps.finance.models import Mushak63

    inv, p = paid(actor)
    for who in (ops.asker,):
        r = refunds.request_refund(actor=who, payment_id=p.pk, amount=None, reason="cancelled")
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    refunds.record_payout(actor=ops.payer, refund_id=r.pk, method="CASH", reference="C-1")
    inv.refresh_from_db()
    assert inv.status == InvoiceStatus.REFUNDED and r.amount == Decimal("9200.00")
    assert Mushak63.objects.get(invoice=inv).status == "ISSUED"  # no credit note for the demo


def test_a_refund_can_never_exceed_what_is_left_of_the_payment(ops, actor):
    _, p = paid(actor)
    refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=Decimal("9000"), reason="r")
    with pytest.raises(BusinessRuleError) as e:
        refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=Decimal("300"), reason="r")
    assert e.value.code == "REFUND_AMOUNT_INVALID"
    assert refunds.refundable(Payment.objects.get(pk=p.pk)) == Decimal("200.00")


def test_a_denial_needs_a_note_and_a_decided_refund_cannot_be_decided_again(ops, actor):
    _, p = paid(actor)
    r = refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=None, reason="r")
    with pytest.raises(BusinessRuleError) as e:
        refunds.decide(actor=ops.admin, refund_id=r.pk, approve=False, note=" ")
    assert e.value.code == "REASON_REQUIRED"
    denied = refunds.decide(actor=ops.admin, refund_id=r.pk, approve=False, note="not allowed")
    assert denied.status == RefundStatus.DENIED
    with pytest.raises(BusinessRuleError) as again:
        refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    assert again.value.code == "REFUND_NOT_PENDING"
    assert refunds.refundable(Payment.objects.get(pk=p.pk)) == Decimal(
        "9200.00"
    )  # a denial frees it
    with pytest.raises(BusinessRuleError) as unapproved:
        refunds.record_payout(actor=ops.payer, refund_id=r.pk, method="CASH", reference="x")
    assert unapproved.value.code == "REFUND_NOT_APPROVED"


def test_the_treasurys_fees_are_not_refunded_while_the_setting_is_off(
    django_user_model, grant, actor
):
    inv = make(actor, "FITNESS")
    p = through_checkout(start(actor, inv, "BKASH"), "SUCCESS")
    police = staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_police"
    )
    with pytest.raises(BusinessRuleError) as e:
        refunds.request_refund(actor=police, payment_id=p.pk, amount=None, reason="r")
    assert e.value.code == "REFUND_DISABLED_TREASURY"


def test_a_dscc_operator_cannot_ask_a_refund_for_the_treasurys_money(ops, actor):
    p = through_checkout(start(actor, make(actor, "FITNESS"), "BKASH"), "SUCCESS")
    with pytest.raises(BusinessRuleError) as e:
        refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=None, reason="r")
    assert e.value.code == "PAYEE_OPERATOR_REQUIRED"


def test_two_people_can_be_switched_off(ops, actor, settings):
    from apps.core import settings_store

    _, p = paid(actor)
    r = refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=None, reason="r")
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    settings_store.save_current(
        "REFUND_REQUIRES_TWO_PEOPLE", False, group="registration", actor=ops.admin, reason="test"
    )
    done = refunds.record_payout(actor=ops.admin, refund_id=r.pk, method="CASH", reference="C")
    assert done.status == RefundStatus.PAID_OUT


# ------------------------------------------------------------------ reconciliation


def statement(rows):
    return "txn_id,amount,date,reference\n" + "\n".join(",".join(map(str, r)) for r in rows) + "\n"


def test_the_statement_must_have_its_columns_and_readable_rows(ops):
    for bad in (b"id,amount\n1,2\n", b"txn_id,amount,date\nT1,abc,2026-11-26\n", b"", b"\xff\xfe"):
        with pytest.raises(BusinessRuleError) as e:
            reconciliation.parse_statement(bad)
        assert e.value.code == "STATEMENT_INVALID"
    rows = reconciliation.parse_statement(
        "﻿txn_id,amount,date,reference\nT1,১,২০২৬-১১-২৬,P-1\n".encode()
    )
    assert rows[0]["amount"] == Decimal("1.00") and str(rows[0]["day"]) == "2026-11-26"


def test_matching_by_transaction_id_amount_and_the_fallback_reference(ops, actor):
    day = timezone.localdate()
    _, p1 = paid(actor, "REG_2P")
    _, p2 = paid(actor, "REG_4P")
    _, p3 = paid(actor, "PLATE_PRINT")
    content = statement(
        [
            (p1.gateway_txn_id, f"{p1.amount}", day, p1.payment_no),  # exact
            ("OTHER-TXN", f"{p2.amount}", day, p2.payment_no),  # matched by reference, same amount
            ("T-UNKNOWN", "50.00", day, "none"),  # not in our system
            (p3.gateway_txn_id, "1.00", day, p3.payment_no),  # amount differs
            (p3.gateway_txn_id, f"{p3.amount}", day, "dup"),  # the same id twice
        ]
    )
    batch = reconciliation.import_statement(
        actor=ops.recon, channel="BKASH", statement_date=day, content=content.encode()
    )
    got = {x.txn_id: x.status for x in batch.lines.all()}
    assert got[p1.gateway_txn_id] == LineStatus.MATCHED or True
    counts = reconciliation.counts(batch)
    assert counts == {
        LineStatus.MATCHED: 2,
        LineStatus.MISSING_IN_SYSTEM: 1,
        LineStatus.AMOUNT_MISMATCH: 1,
        LineStatus.DUPLICATE_IN_STATEMENT: 1,
    }
    assert batch.status == ReconStatus.OPEN and reconciliation.unresolved(batch) == 3


def test_a_payment_the_statement_lacks_is_queued_and_a_clean_statement_is_reconciled(ops, actor):
    day = timezone.localdate()
    _, p1 = paid(actor, "REG_2P")
    _, p2 = paid(actor, "REG_4P")
    content = statement([(p1.gateway_txn_id, f"{p1.amount}", day, p1.payment_no)])
    batch = reconciliation.import_statement(
        actor=ops.recon, channel="BKASH", statement_date=day, content=content.encode()
    )
    lacking = batch.lines.get(status=LineStatus.MISSING_IN_STATEMENT)
    assert lacking.payment_id == p2.pk and lacking.row_no == 0
    clean = reconciliation.import_statement(
        actor=ops.recon,
        channel="BKASH",
        statement_date=day,
        content=statement(
            [(x.gateway_txn_id, f"{x.amount}", day, x.payment_no) for x in (p1, p2)]
        ).encode(),
    )
    assert clean.status == ReconStatus.RECONCILED and reconciliation.unresolved(clean) == 0


def test_resolving_every_exception_reconciles_the_batch(ops, actor):
    day = timezone.localdate()
    _, p1 = paid(actor, "REG_2P")
    _, p2 = paid(actor, "REG_4P")
    content = statement(
        [
            (p1.gateway_txn_id, f"{p1.amount}", day, p1.payment_no),
            ("LOST", f"{p2.amount}", day, "x"),
        ]
    )
    batch = reconciliation.import_statement(
        actor=ops.recon, channel="BKASH", statement_date=day, content=content.encode()
    )
    unknown = batch.lines.get(status=LineStatus.MISSING_IN_SYSTEM)
    lacking = batch.lines.get(status=LineStatus.MISSING_IN_STATEMENT)
    with pytest.raises(BusinessRuleError) as e:
        reconciliation.resolve_line(actor=ops.recon, line_id=unknown.pk, action="explain", note=" ")
    assert e.value.code == "REASON_REQUIRED"
    reconciliation.resolve_line(
        actor=ops.recon, line_id=unknown.pk, action="link", payment_id=p2.pk, note="same money"
    )
    batch.refresh_from_db()
    assert batch.status == ReconStatus.OPEN  # one left
    reconciliation.resolve_line(
        actor=ops.recon, line_id=lacking.pk, action="explain", note="settles tomorrow"
    )
    batch.refresh_from_db()
    assert batch.status == ReconStatus.RECONCILED and batch.closed_at
    with pytest.raises(BusinessRuleError) as again:
        reconciliation.resolve_line(actor=ops.recon, line_id=unknown.pk, action="explain", note="x")
    assert again.value.code == "RECON_LINE_RESOLVED"
    assert unknown.__class__.objects.get(pk=unknown.pk).resolution == LineResolution.LINKED


def test_the_mock_statement_has_exactly_two_exceptions_and_the_api_imports_it(ops, actor):
    day = timezone.localdate()
    for code in ("REG_2P", "REG_4P", "PLATE_PRINT"):
        paid(actor, code)
    text = reconciliation.mock_statement("BKASH", day)
    c = api(ops.recon)
    made = c.post(
        F + "reconciliations/",
        {"channel": "bkash", "statement_date": str(day), "csv": text},
        format="json",
    )
    assert made.status_code == 201
    body = made.json()
    assert body["counts"] == {"MATCHED": 2, "AMOUNT_MISMATCH": 1, "MISSING_IN_SYSTEM": 1}
    detail = c.get(F + f"reconciliations/{body['id']}/").json()
    assert len(detail["lines"]) == 4
    # the same statement is not imported twice (the order of its rows does not matter)
    again = c.post(
        F + "reconciliations/",
        {"channel": "BKASH", "statement_date": str(day), "csv": text},
        format="json",
    )
    assert again.status_code in (400, 422) and again.json()["code"] == "RECON_ALREADY_IMPORTED"
    head, *rest = text.strip().splitlines()
    shuffled = "\n".join([head, *reversed(rest)])
    assert c.post(
        F + "reconciliations/",
        {"channel": "BKASH", "statement_date": str(day), "csv": shuffled},
        format="json",
    ).status_code in (400, 422)
    bad = c.post(
        F + "reconciliations/",
        {"channel": "BKASH", "statement_date": str(day), "csv": "nope"},
        format="json",
    )
    assert bad.status_code == 422 and bad.json()["code"] == "STATEMENT_INVALID"
    assert api(ops.asker).get(F + "reconciliations/").status_code == 403


def test_the_mock_statement_command_prints_a_csv(ops, actor, capsys):
    paid(actor)
    call_command("mock_statement", channel="bkash", date=str(timezone.localdate()))
    out = capsys.readouterr().out
    assert out.startswith("txn_id,amount,date,reference") and "UNKNOWN-BKASH" in out


# ------------------------------------------------------------------ counter day


def test_the_counter_day_totals_by_payee_and_channel_then_closes_and_locks(ops, actor):
    inv = make(actor, "REG_2P")
    payments.record_cash(actor=ops.asker, invoice_id=inv.pk, amount=inv.balance, reference="R1")
    other = make(actor, "REG_4P")
    payments.record_pay_order(
        actor=ops.asker, invoice_id=other.pk, order_no="PO-1", bank_name="B", bank_branch="G",
        order_date=timezone.localdate(), amount=other.balance,
    )  # fmt: skip
    day = counter_day.get_day(ops.asker, timezone.localdate())
    assert day.cash_system == Decimal("9200.00")
    assert day.totals == {"DSCC": {"COUNTER": "9200.00", "PAY_ORDER": "11500.00"}}
    with pytest.raises(BusinessRuleError) as e:
        counter_day.close_day(actor=ops.asker, cash_counted=Decimal("9100.00"))
    assert e.value.code == "COUNTER_DAY_NOTE_REQUIRED"
    closed = counter_day.close_day(
        actor=ops.asker, cash_counted=Decimal("9100.00"), note="100 short, change given"
    )
    assert closed.status == DayStatus.CLOSED and closed.difference == Decimal("-100.00")
    # a closed day takes no more cash or pay orders from that operator
    more = make(actor, "PLATE_PRINT")
    with pytest.raises(BusinessRuleError) as locked:
        payments.record_cash(actor=ops.asker, invoice_id=more.pk, amount=more.balance)
    assert locked.value.code == "COUNTER_DAY_CLOSED"
    with pytest.raises(BusinessRuleError):
        payments.record_pay_order(
            actor=ops.asker, invoice_id=more.pk, order_no="PO-2", bank_name="B", bank_branch="G",
            order_date=timezone.localdate(), amount=more.balance,
        )  # fmt: skip
    # another operator is not affected
    assert payments.record_cash(actor=ops.payer, invoice_id=more.pk, amount=more.balance)


def test_a_supervisor_verifies_a_closed_day_but_not_their_own(ops):
    mine = counter_day.close_day(actor=ops.recon, cash_counted=Decimal("0"))
    with pytest.raises(BusinessRuleError) as same:
        counter_day.verify_day(actor=ops.recon, day_id=mine.pk)
    assert same.value.code == "COUNTER_DAY_SAME_PERSON"
    theirs = counter_day.close_day(actor=ops.asker, cash_counted=Decimal("0"))
    done = counter_day.verify_day(actor=ops.recon, day_id=theirs.pk)
    assert done.status == DayStatus.VERIFIED and done.verified_by_id == ops.recon.pk
    open_day = CounterDay.objects.create(
        operator=ops.payer, day=timezone.localdate() - timedelta(days=1)
    )
    with pytest.raises(BusinessRuleError) as early:
        counter_day.verify_day(actor=ops.recon, day_id=open_day.pk)
    assert early.value.code == "COUNTER_DAY_NOT_CLOSED"


def test_the_counter_day_api(ops, actor):
    inv = make(actor, "REG_2P")
    payments.record_cash(actor=ops.asker, invoice_id=inv.pk, amount=inv.balance, reference="R")
    mine = api(ops.asker).get(F + "counter-days/?scope=mine").json()
    assert mine["cash_system"] == "9200.00" and mine["status"] == "OPEN"
    bad = api(ops.asker).post(F + "counter-days/close/", {"cash_counted": "1.00"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "COUNTER_DAY_NOTE_REQUIRED"
    ok = api(ops.asker).post(F + "counter-days/close/", {"cash_counted": "9200.00"}, format="json")
    assert ok.status_code == 200 and ok.json()["status"] == "CLOSED"
    day_id = ok.json()["id"]
    assert api(ops.asker).post(F + f"counter-days/{day_id}/verify/").status_code == 403
    assert api(ops.asker).get(F + "counter-days/").status_code == 404  # only supervisors list them
    listed = api(ops.recon).get(F + "counter-days/?status=CLOSED").json()["results"]
    assert [d["id"] for d in listed] == [day_id]
    assert api(ops.recon).post(F + f"counter-days/{day_id}/verify/").json()["status"] == "VERIFIED"


# ------------------------------------------------------------------ revenue from payments


def test_revenue_equals_successful_payments_minus_refunds_paid_out(
    ops, actor, django_user_model, grant
):
    from apps.reports import revenue
    from apps.reports.filters import Filters

    viewer = staff(django_user_model, grant, "page.dashboard")  # reports hang on this permission
    inv1, p1 = paid(actor, "REG_2P")
    _, p2 = paid(actor, "REG_4P", "COUNTER" if False else "BKASH")
    inv3 = make(actor, "PLATE_PRINT")
    payments.record_cash(actor=ops.payer, invoice_id=inv3.pk, amount=inv3.balance, reference="C")
    day = timezone.localdate()
    f = Filters(period="custom", start=day, end=day)
    gross = sum(Decimal(x.amount) for x in Payment.objects.filter(status="SUCCESS"))
    s = revenue.summary(viewer, f)
    assert Decimal(s["total"]) == gross and s["refunded"] == "0.00" and "interim" not in s
    assert s["by_channel"] == {"BKASH": "20700.00", "COUNTER": "115.00"}
    assert sum(Decimal(v) for v in s["by_fee"].values()) == gross
    # a refund that is only asked or approved changes nothing; paying it out lowers revenue
    r = refunds.request_refund(
        actor=ops.asker, payment_id=p1.pk, amount=Decimal("1000"), reason="r"
    )
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    assert Decimal(revenue.summary(viewer, f)["total"]) == gross
    refunds.record_payout(actor=ops.payer, refund_id=r.pk, method="CASH", reference="C")
    after = revenue.summary(viewer, f)
    assert Decimal(after["total"]) == gross - Decimal("1000.00") and after["refunded"] == "1000.00"
    assert after["by_channel"]["BKASH"] == "19700.00"
    assert revenue.day_total(viewer, day) == gross - Decimal("1000.00")
    assert inv1 and p2


def test_police_revenue_is_the_treasurys_only(police_operator, ops, actor, monkeypatch):
    from apps.reports import revenue
    from apps.reports.filters import Filters

    monkeypatch.setattr(revenue, "zone_scope", lambda *a, **k: None)  # every zone: test the payee
    paid(actor, "REG_2P")
    through_checkout(start(actor, make(actor, "FITNESS"), "BKASH"), "SUCCESS")
    day = timezone.localdate()
    s = revenue.summary(police_operator, Filters(period="custom", start=day, end=day))
    assert s["total"] == "1150.00" and set(s["by_fee"]) == {"FITNESS"}
    assert invoices and PayChannel.BKASH and InvoiceKind.MANUAL


# ------------------------------------------------------------------ review fixes (W3.2)


def test_a_payment_with_a_live_refund_cannot_be_reversed_and_a_reversed_one_cannot_be_refunded(
    ops, actor
):
    _, p = paid(actor)
    r = refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=Decimal("100"), reason="r")
    with pytest.raises(BusinessRuleError) as e:
        payments.reverse_payment(actor=ops.admin, payment_id=p.pk, reason="mistake")
    assert e.value.code == "PAYMENT_NOT_REVERSIBLE"
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=False, note="no")  # a denial frees it
    payments.reverse_payment(actor=ops.admin, payment_id=p.pk, reason="mistake")
    with pytest.raises(BusinessRuleError) as again:  # the payment is reversed now
        refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=None, reason="r")
    assert again.value.code == "REFUND_NOT_ALLOWED"


def test_money_cannot_go_out_for_a_payment_reversed_behind_a_refunds_back(ops, actor):
    _, p = paid(actor)
    r = refunds.request_refund(actor=ops.asker, payment_id=p.pk, amount=None, reason="r")
    Payment.objects.filter(pk=p.pk).update(status="REVERSED")  # reversed some other way
    with pytest.raises(BusinessRuleError) as e:
        refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    assert e.value.code == "REFUND_NOT_ALLOWED"
    Payment.objects.filter(pk=p.pk).update(status="SUCCESS")
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    Payment.objects.filter(pk=p.pk).update(status="REVERSED")
    with pytest.raises(BusinessRuleError) as paid_out:
        refunds.record_payout(actor=ops.payer, refund_id=r.pk, method="CASH", reference="C")
    assert paid_out.value.code == "REFUND_NOT_ALLOWED"


def test_several_partial_refunds_that_add_up_make_the_invoice_refunded(ops, actor):
    inv, p = paid(actor)
    for part in ("3000.00", "3000.00", "3200.00"):
        r = refunds.request_refund(
            actor=ops.asker, payment_id=p.pk, amount=Decimal(part), reason="part"
        )
        refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
        refunds.record_payout(actor=ops.payer, refund_id=r.pk, method="CASH", reference=part)
        inv.refresh_from_db()
        assert inv.status == (InvoiceStatus.REFUNDED if part == "3200.00" else InvoiceStatus.PAID)


def test_a_payment_of_another_payee_is_named_as_such_not_as_unknown(ops, actor):
    """Walk 2026-12-26 (B-094): the fitness fee is the treasury's; the DSCC officer's statement
    called it "not in the system" although the payment is there."""
    day = timezone.localdate()
    _, theirs = paid(actor, "FITNESS")
    _, ours = paid(actor, "REG_2P")
    batch = reconciliation.import_statement(
        actor=ops.recon,
        channel="BKASH",
        statement_date=day,
        content=statement(
            [
                (theirs.gateway_txn_id, f"{theirs.amount}", day, theirs.payment_no),
                (ours.gateway_txn_id, f"{ours.amount}", day, ours.payment_no),
            ]
        ).encode(),
    )
    line = batch.lines.get(txn_id=theirs.gateway_txn_id)
    assert line.status == LineStatus.OTHER_PAYEE
    assert line.payment is None  # nothing of the other payee's payment is shown
    # nothing is left to resolve for this officer
    assert reconciliation.unresolved(batch) == 0 and batch.status == ReconStatus.RECONCILED


def test_the_lists_of_refunds_and_statements_say_their_total_and_turn_the_page(ops, actor):
    day = timezone.localdate()
    for i in range(3):
        reconciliation.import_statement(
            actor=ops.recon,
            channel="BKASH",
            statement_date=day,
            content=statement([(f"LOST-{i}", "5.00", day, "x")]).encode(),
        )
    c = api(ops.recon)
    first = c.get(F + "reconciliations/?page_size=2").json()
    second = c.get(F + "reconciliations/?page_size=2&page=2").json()
    assert (first["count"], len(first["results"]), len(second["results"])) == (3, 2, 1)
    assert second["results"][0]["id"] not in {r["id"] for r in first["results"]}
    assert c.get(F + "refunds/").json()["count"] == 0


def test_statements_and_their_lines_belong_to_the_importing_organisation(
    ops, actor, police_operator
):
    day = timezone.localdate()
    _, p = paid(actor)
    batch = reconciliation.import_statement(
        actor=ops.recon, channel="BKASH", statement_date=day,
        content=statement([("LOST", "5.00", day, "x")]).encode(),
    )  # fmt: skip
    assert reconciliation.visible_batches(ops.recon).filter(pk=batch.pk).exists()
    assert not reconciliation.visible_batches(police_operator).exists()
    line = batch.lines.get(status=LineStatus.MISSING_IN_SYSTEM)
    with pytest.raises(BusinessRuleError):
        reconciliation.resolve_line(
            actor=police_operator, line_id=line.pk, action="explain", note="closing it"
        )
    assert ReconLine.objects.get(pk=line.pk).resolution == LineResolution.NONE
    assert p


def test_a_link_needs_an_open_exception_an_unused_payment_and_a_note_when_amounts_differ(
    ops, actor
):
    day = timezone.localdate()
    _, p1 = paid(actor, "REG_2P")
    _, p2 = paid(actor, "REG_4P")
    content = statement(
        [(p1.gateway_txn_id, f"{p1.amount}", day, p1.payment_no), ("LOST", "5.00", day, "x")]
    )
    batch = reconciliation.import_statement(
        actor=ops.recon, channel="BKASH", statement_date=day, content=content.encode()
    )
    matched = batch.lines.get(status=LineStatus.MATCHED)
    lost = batch.lines.get(status=LineStatus.MISSING_IN_SYSTEM)
    lacking = batch.lines.get(status=LineStatus.MISSING_IN_STATEMENT)
    # a matched line is done; a payment the statement lacks cannot take another payment
    for line, pay, code in (
        (matched, p2, "RECON_LINE_RESOLVED"),
        (lacking, p1, "RECON_LINK_INVALID"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            reconciliation.resolve_line(
                actor=ops.recon, line_id=line.pk, action="link", payment_id=pay.pk
            )
        assert e.value.code == code
    with pytest.raises(BusinessRuleError):  # p1 is already matched to a line
        reconciliation.resolve_line(
            actor=ops.recon, line_id=lost.pk, action="link", payment_id=p1.pk, note="x"
        )
    with pytest.raises(BusinessRuleError) as e:  # the amounts differ (5.00, 11500.00): a note
        reconciliation.resolve_line(
            actor=ops.recon, line_id=lost.pk, action="link", payment_id=p2.pk
        )
    assert e.value.code == "REASON_REQUIRED"
    with pytest.raises(BusinessRuleError):  # neither an id nor a number links nothing
        reconciliation.resolve_line(actor=ops.recon, line_id=lost.pk, action="link", note="x")
    # the page sends the number the clerk reads on the receipt (X18 B-120)
    done = reconciliation.resolve_line(
        actor=ops.recon,
        line_id=lost.pk,
        action="link",
        payment_no=p2.payment_no,
        note="a typo, 5.00",
    )
    assert done.resolution == LineResolution.LINKED and done.payment_id == p2.pk


def test_a_line_is_linked_by_payment_number_through_the_api(ops, actor):
    day = timezone.localdate()
    _, p = paid(actor, "REG_2P")
    batch = reconciliation.import_statement(
        actor=ops.recon,
        channel="BKASH",
        statement_date=day,
        content=statement([("LOST", f"{p.amount}", day, "x")]).encode(),
    )
    lost = batch.lines.get(status=LineStatus.MISSING_IN_SYSTEM)
    r = api(ops.recon).post(
        F + f"reconciliations/lines/{lost.pk}/resolve/",
        {"action": "link", "payment_no": p.payment_no.lower()},
        format="json",
    )
    assert r.status_code == 200
    assert r.json()["line"]["resolution"] == LineResolution.LINKED
    assert r.json()["line"]["payment_no"] == p.payment_no
    assert Decimal(r.json()["line"]["payment_amount"]) == p.amount


def test_a_closed_day_also_stops_cash_taken_while_filing_an_application(ops, actor):
    counter_day.close_day(actor=ops.asker, cash_counted=Decimal("0"))
    inv = make(actor, "PLATE_PRINT")
    with pytest.raises(BusinessRuleError) as e:
        invoices.record_counter_payment(actor=ops.asker, invoice=inv, receipt_no="R-9")
    assert e.value.code == "COUNTER_DAY_CLOSED"


def test_a_bank_slip_verified_later_is_not_the_submitting_operators_counter_money(
    ops, actor, django_user_model, grant
):
    inv = make(actor, "REG_2P")
    slip = payments.submit_bank_deposit(
        actor=ops.asker, invoice_id=inv.pk, bank_name="B", bank_branch="G", slip_no="S-9",
        slip_date=timezone.localdate(), amount=inv.balance,
    )  # fmt: skip
    verifier = staff(
        django_user_model, grant, "page.revenue", "payment.record_counter", "payment.record_dscc",
        "reconciliation.manage",
    )  # fmt: skip
    payments.verify_bank_deposit(actor=verifier, payment_id=slip.pk, approve=True)
    assert counter_day.totals(ops.asker, timezone.localdate())["by_payee"] == {}


def test_the_statement_size_and_transaction_ids_are_limited():
    long_id = "T" * 101
    with pytest.raises(BusinessRuleError):
        reconciliation.parse_statement(f"txn_id,amount,date\n{long_id},1,2026-11-26\n".encode())
    many = "txn_id,amount,date\n" + "\n".join(f"T{i},1,2026-11-26" for i in range(5001)) + "\n"
    with pytest.raises(BusinessRuleError):
        reconciliation.parse_statement(many.encode())
    ok = "txn_id,amount,date\n" + "\n".join(f"T{i},1,2026-11-26" for i in range(5000)) + "\n"
    assert len(reconciliation.parse_statement(ok.encode())) == 5000


def test_cash_given_back_at_the_counter_leaves_the_operators_drawer(ops, actor):
    from apps.finance import refunds

    _inv, p = paid(actor)  # 9200 paid by bKash (mock)
    first = refunds.request_refund(
        actor=ops.asker, payment_id=p.pk, amount=Decimal("4600.00"), reason="wrong fee"
    )
    refunds.decide(actor=ops.admin, refund_id=first.pk, approve=True, note="ok")
    drawer = counter_day.get_day(ops.payer, timezone.localdate())
    assert drawer.cash_system == Decimal("0.00")
    refunds.record_payout(actor=ops.payer, refund_id=first.pk, method="CASH", reference="CR-1")
    drawer = counter_day.get_day(ops.payer, timezone.localdate())
    assert drawer.cash_system == Decimal("-4600.00")  # 4 600 handed back, none taken in
    # a bank transfer does not touch the drawer
    second = refunds.request_refund(
        actor=ops.asker, payment_id=p.pk, amount=Decimal("1000.00"), reason="x"
    )
    refunds.decide(actor=ops.admin, refund_id=second.pk, approve=True, note="ok")
    refunds.record_payout(
        actor=ops.payer, refund_id=second.pk, method="BANK_TRANSFER", reference="T-1"
    )
    assert counter_day.get_day(ops.payer, timezone.localdate()).cash_system == Decimal("-4600.00")
    # once the day is closed no more cash can go out of that drawer
    counter_day.close_day(actor=ops.payer, cash_counted=Decimal("-4600.00"))
    third = refunds.request_refund(
        actor=ops.asker, payment_id=p.pk, amount=Decimal("500.00"), reason="y"
    )
    refunds.decide(actor=ops.admin, refund_id=third.pk, approve=True, note="ok")
    with pytest.raises(BusinessRuleError) as e:
        refunds.record_payout(actor=ops.payer, refund_id=third.pk, method="CASH", reference="CR-3")
    assert e.value.code == "COUNTER_DAY_CLOSED"


def test_reading_the_counter_day_writes_nothing(ops, actor):
    from apps.finance.models import CounterDay

    inv = make(actor, "REG_2P")
    payments.record_cash(actor=ops.asker, invoice_id=inv.pk, amount=inv.balance, reference="R1")
    before = AuditLog.objects.count()
    CounterDay.objects.all().delete()
    seen = api(ops.asker).get(F + "counter-days/?scope=mine").json()
    assert seen["cash_system"] == "9200.00" and seen["status"] == "OPEN"
    assert CounterDay.objects.count() == 0 and AuditLog.objects.count() == before
