"""R4.1: VAT and Tax on every fee: rounding, versions by date, snapshots, flags, refunds, API."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import invoices, tax, tax_services
from apps.finance.enums import InvoiceKind
from apps.finance.models import FeeType, Invoice, InvoiceLine, TaxSetting

pytestmark = pytest.mark.django_db
D = Decimal
F = "/api/v1/finance/"
TODAY = timezone.localdate


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user("t@dscc.local", "pw-12345-test", user_type="STAFF")


def days(n: int):
    return TODAY() + timedelta(days=n)


def set_tax(actor, **over):
    """Change the setting from tomorrow unless ``effective_from`` says otherwise."""
    values = {
        "vat_rate": "15",
        "tax_mode": "PERCENT",
        "tax_value": "0",
        "vat_label_bn": "ভ্যাট",
        "vat_label_en": "VAT",
        "tax_label_bn": "উৎসে কর",
        "tax_label_en": "Tax",
        "show_tax_when_zero": False,
        "effective_from": days(1),
        "gazette_ref": "Notice 1/2026",
        "reason": "Test change",
    }
    values.update(over)
    return tax_services.change_tax_setting(actor=actor, **values)


# ------------------------------------------------------------------ calculation


def line(amount, qty=1, *, vat=15, mode="PERCENT", value=0, vat_on=True, tax_on=True):
    rates = tax.Rates(
        vat_rate=D(vat),
        vat_label_bn="ভ্যাট",
        vat_label_en="VAT",
        tax_mode=mode,
        tax_value=D(value),
        tax_label_bn="কর",
        tax_label_en="Tax",
        show_tax_when_zero=False,
        setting_id="x",
        effective_from=TODAY(),
    )
    return tax.compute_line(
        code="X",
        unit_amount=D(amount),
        quantity=qty,
        rates=rates,
        vat_applicable=vat_on,
        tax_applicable=tax_on,
    )


@pytest.mark.parametrize(
    ("amount", "qty", "vat", "total"),
    [
        ("1000", 1, "150.00", "1150.00"),  # the headline example
        ("100", 1, "15.00", "115.00"),
        ("10000", 1, "1500.00", "11500.00"),
        ("333", 1, "50.00", "383.00"),  # 49.95 rounds up
        ("335", 1, "50.00", "385.00"),  # 50.25 rounds down
        ("10", 1, "2.00", "12.00"),  # 1.5 is exactly half: up
        ("30", 1, "5.00", "35.00"),  # 4.5 is exactly half: up
        ("0", 1, "0.00", "0.00"),
        ("100", 3, "45.00", "345.00"),  # quantity multiplies the base first
        ("333", 3, "150.00", "1149.00"),  # 149.85 on 999
    ],
)
def test_vat_rounding_table(amount, qty, vat, total):
    got = line(amount, qty)
    assert (got.vat, got.total) == (D(vat), D(total))
    assert got.tax == 0 and got.base == D(amount) * qty


def test_tax_percent_and_fixed_and_both_with_vat():
    pct = line("1000", value=15)  # Tax 15 %: 150 + 150
    assert (pct.vat, pct.tax, pct.total) == (D("150.00"), D("150.00"), D("1300.00"))
    fixed = line("1000", 3, mode="FIXED", value=20)  # a flat 20 a unit
    assert (fixed.tax, fixed.total) == (D("60.00"), D("3000.00") + D("450.00") + D("60.00"))
    assert fixed.tax_mode == "FIXED" and fixed.tax_rate == D("20.00")
    odd = line("333", value="7.5")  # 24.975 rounds to 25
    assert odd.tax == D("25.00")


@pytest.mark.parametrize(
    ("vat_on", "tax_on", "vat", "tax"),
    [(True, True, "150.00", "150.00"), (True, False, "150.00", "0.00"),
     (False, True, "0.00", "150.00"), (False, False, "0.00", "0.00")],
)  # fmt: skip
def test_each_flag_combination(vat_on, tax_on, vat, tax):
    got = line("1000", value=15, vat_on=vat_on, tax_on=tax_on)
    assert (got.vat, got.tax) == (D(vat), D(tax))
    assert got.total == D("1000.00") + got.vat + got.tax
    assert (got.vat_rate == 0) == (not vat_on)


def test_nothing_float_gets_in():
    with pytest.raises(BusinessRuleError):
        tax_services.parse_rates(15.0, "PERCENT", "0")
    with pytest.raises(BusinessRuleError):
        tax_services.parse_rates("15", "PERCENT", 0.5)
    bad_inputs = [
        ("101", "PERCENT", "0"),
        ("15", "PERCENT", "101"),
        ("-1", "PERCENT", "0"),
        ("15", "WRONG", "0"),
        ("15.555", "PERCENT", "0"),
        ("x", "PERCENT", "0"),
    ]
    for bad in bad_inputs:
        with pytest.raises(BusinessRuleError) as e:
            tax_services.parse_rates(*bad)
        assert e.value.code == "TAX_VALUE_INVALID"
    assert tax_services.parse_rates("15", "FIXED", "250")[2] == D("250.00")  # FIXED may exceed 100


# ------------------------------------------------------------------ invoices keep a snapshot


def test_an_invoice_shows_vat_and_hides_tax_while_it_is_zero(actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    row = inv.lines.get()
    assert (row.unit_amount, row.vat_rate, row.vat_amount) == (
        D("1000.00"),
        D("15.00"),
        D("150.00"),
    )
    assert row.line_total == D("1150.00") and row.tax_amount == 0
    assert (inv.subtotal, inv.vat_total, inv.tax_total, inv.total) == (
        D("1000.00"), D("150.00"), D("0.00"), D("1150.00"),
    )  # fmt: skip
    assert inv.show_tax is False
    assert tax.invoice_summary(inv)["show_tax"] is False


def test_with_tax_15_the_total_is_1300_and_tax_is_shown(actor):
    set_tax(actor, tax_value="15", effective_from=days(1))
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], issue_date=days(1)
    )
    assert (inv.vat_total, inv.tax_total, inv.total) == (D("150.00"), D("150.00"), D("1300.00"))
    assert inv.show_tax is True and inv.lines.get().tax_rate == D("15.00")


def test_changing_the_rates_from_tomorrow_leaves_todays_invoices_alone(actor):
    today_invoice = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)]
    )
    set_tax(actor, vat_rate="10", effective_from=days(1))
    assert tax.quote_lines([("FITNESS", 1)]).total == D("1150.00")  # today's quote: still 15 %
    assert tax.quote_lines([("FITNESS", 1)], on=days(1)).total == D("1100.00")
    tomorrow = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], issue_date=days(1)
    )
    assert tomorrow.total == D("1100.00") and tomorrow.lines.get().vat_rate == D("10.00")
    today_invoice.refresh_from_db()
    assert today_invoice.total == D("1150.00") and today_invoice.lines.get().vat_rate == D("15.00")


def test_a_later_change_never_touches_an_issued_line(actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_2P", 2)])
    before = list(InvoiceLine.objects.filter(invoice=inv).values())
    TaxSetting.objects.filter(effective_to__isnull=True).update(
        vat_rate=D("20.00")
    )  # even directly
    tax.cache.clear()
    assert list(InvoiceLine.objects.filter(invoice=inv).values()) == before
    inv.refresh_from_db()
    assert inv.vat_total == D("2400.00") and inv.total == D("18400.00")  # 16,000 + 15 %


def test_the_database_refuses_totals_that_do_not_add_up(actor):
    from django.db import IntegrityError, transaction

    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    for model, pk, field in (
        (type(inv), inv.pk, "vat_total"),
        (InvoiceLine, inv.lines.get().pk, "vat_amount"),
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            model.objects.filter(pk=pk).update(**{field: D("1.00")})


def test_a_fee_without_vat_or_tax_is_billed_at_its_amount(actor):
    fee = FeeType.objects.get(code="REG_2P")
    fee.vat_applicable = False
    fee.save()
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_2P", 1), ("PLATE_PRINT", 1)]
    )
    by_code = {x.code: x for x in inv.lines.all()}
    assert by_code["REG_2P"].vat_amount == 0 and by_code["REG_2P"].line_total == D("8000.00")
    assert by_code["PLATE_PRINT"].vat_amount == D("15.00")
    assert inv.vat_total == D("15.00") and inv.total == D("8115.00")


# ------------------------------------------------------------------ versions and the service


def test_the_setting_in_effect_on_a_date_is_the_one_used(actor):
    set_tax(actor, vat_rate="10", effective_from=days(10))
    set_tax(actor, vat_rate="12", effective_from=days(20))
    assert tax.get_tax_setting(TODAY()).vat_rate == D("15.00")
    assert tax.get_tax_setting(days(10)).vat_rate == D("10.00")
    assert tax.get_tax_setting(days(19)).vat_rate == D("10.00")
    assert tax.get_tax_setting(days(20)).vat_rate == D("12.00")
    assert TaxSetting.objects.count() == 3
    first = TaxSetting.objects.order_by("effective_from").first()
    assert first.effective_to == days(10)  # closed, never rewritten


def test_a_change_is_audited_and_a_dry_run_changes_nothing(actor):
    out = set_tax(actor, dry_run=True)
    assert out.setting is None and TaxSetting.objects.count() == 1
    set_tax(actor, tax_value="5", reason="Finance confirmed")
    row = AuditLog.objects.filter(entity="finance.tax_setting").latest("at")
    assert row.after["reason"] == "Finance confirmed" and row.after["tax_value"] == "5.00"
    assert row.before["tax_value"] == "0.00"


def test_back_dating_needs_a_super_admin_and_a_started_version_is_not_replaced_today(actor):
    with pytest.raises(BusinessRuleError):  # a plain user may not back-date
        set_tax(actor, effective_from=days(-5))
    with pytest.raises(
        BusinessRuleError
    ):  # the seeded version started long ago: ok; today = same day
        set_tax(actor, effective_from=TaxSetting.objects.get().effective_from)


def test_only_a_future_version_can_be_deleted(actor):
    future = set_tax(actor, vat_rate="10", effective_from=days(5)).setting
    tax_services.delete_future_setting(actor=actor, setting=future, reason="Mistake")
    assert TaxSetting.objects.count() == 1 and TaxSetting.objects.get().effective_to is None
    with pytest.raises(BusinessRuleError):
        tax_services.delete_future_setting(
            actor=actor, setting=TaxSetting.objects.get(), reason="x"
        )


def test_overlapping_versions_are_refused_by_the_database(actor):
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        TaxSetting.objects.create(effective_from=days(-3))


# ------------------------------------------------------------------ refunds


def test_a_refund_includes_its_share_of_vat_and_tax_to_the_paisa(actor):
    set_tax(actor, tax_value="15", effective_from=days(1))
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_2P", 1)], issue_date=days(1)
    )
    assert inv.total == D("10400.00")  # 8,000 + 1,200 VAT + 1,200 Tax
    full = tax.refund_breakdown(inv, inv.total)
    assert full == {
        "base": D("8000.00"),
        "vat": D("1200.00"),
        "tax": D("1200.00"),
        "total": D("10400.00"),
    }
    half = tax.refund_breakdown(inv, D("5200.00"))
    assert half == {
        "base": D("4000.00"),
        "vat": D("600.00"),
        "tax": D("600.00"),
        "total": D("5200.00"),
    }
    odd = tax.refund_breakdown(inv, D("333.33"))
    assert odd["base"] + odd["vat"] + odd["tax"] == odd["total"] == D("333.33")
    assert tax.refund_breakdown(inv, D("0")) == {k: D("0") for k in ("base", "vat", "tax", "total")}
    for bad in (D("-1"), inv.total + 1):
        with pytest.raises(BusinessRuleError) as e:
            tax.refund_breakdown(inv, bad)
        assert e.value.code == "REFUND_AMOUNT_INVALID"


# ------------------------------------------------------------------ new fee types


def test_print_and_change_fees_are_configured_and_carry_vat(actor):
    amounts = {
        c: FeeType.objects.get(code=c).amount
        for c in ("PLATE_PRINT", "CARD_PRINT", "OWNER_CHANGE")  # X1.4: OWNER_INFO_CHANGE retired
    }
    assert amounts == {
        "PLATE_PRINT": D("100.00"),
        "CARD_PRINT": D("100.00"),
        "OWNER_CHANGE": D("500.00"),
    }
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL,
        lines=[("PLATE_PRINT", 1), ("CARD_PRINT", 1), ("OWNER_CHANGE", 1)],
    )  # fmt: skip
    assert inv.vat_total == D("30.00") + D("75.00") and inv.total == D("805.00")


# ------------------------------------------------------------------ API


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_tax_endpoints_need_their_permissions(django_user_model, grant):
    user = django_user_model.objects.create_user("u@dscc.local", "pw-12345-test", user_type="STAFF")
    body = {
        "vat_rate": "10", "tax_mode": "PERCENT", "tax_value": "0", "vat_label_bn": "ভ্যাট",
        "vat_label_en": "VAT", "tax_label_bn": "কর", "tax_label_en": "Tax",
        "show_tax_when_zero": False, "effective_from": days(30).isoformat(),
        "gazette_ref": "N/1", "reason": "Test",
    }  # fmt: skip
    assert api(user).get(F + "tax/").status_code == 403
    grant(user, "page.settings", "settings.fees_manage")  # the fees permission does not cover tax
    got = api(user).get(F + "tax/").json()
    assert got["current"]["vat_rate"] == "15.00" and len(got["versions"]) == 1
    assert api(user).post(F + "tax/", body, format="json").status_code == 403
    grant(user, "finance.tax_manage")
    dry = api(user).post(F + "tax/?dry_run=true", body, format="json")
    assert dry.status_code == 200 and TaxSetting.objects.count() == 1
    made = api(user).post(F + "tax/", body, format="json")
    assert made.status_code == 201 and made.json()["setting"]["vat_rate"] == "10.00"
    new_id = made.json()["setting"]["id"]
    assert (
        api(user)
        .delete(f"{F}tax/versions/{new_id}/", {"reason": "oops"}, format="json")
        .status_code
        == 200
    )
    bad = api(user).post(F + "tax/", {**body, "vat_rate": "150"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "TAX_VALUE_INVALID"


def test_the_calculator_and_the_quote_agree_with_the_invoice(django_user_model, grant, actor):
    user = django_user_model.objects.create_user("q@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "page.settings", "invoice.create")
    calc = (
        api(user)
        .post(
            F + "tax/preview/",
            {
                "amount": "1000",
                "quantity": 1,
                "vat_rate": "15",
                "tax_mode": "PERCENT",
                "tax_value": "15",
            },
            format="json",
        )
        .json()
    )
    assert calc == {"base": "1000.00", "vat": "150.00", "tax": "150.00", "total": "1300.00"}
    quote = (
        api(user)
        .post(F + "quote/", {"lines": [{"code": "FITNESS", "quantity": 1}]}, format="json")
        .json()
    )
    assert (quote["base"], quote["vat"], quote["tax"], quote["total"], quote["show_tax"]) == (
        "1000.00", "150.00", "0.00", "1150.00", False,
    )  # fmt: skip
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    assert f"{inv.total:.2f}" == quote["total"]
    single = api(user).get(F + "fees/quote/", {"code": "FITNESS"}).json()
    assert (
        single["amount"] == "1000.00" and single["vat"] == "150.00" and single["total"] == "1150.00"
    )
    inactive = api(user).post(
        F + "quote/", {"lines": [{"code": "DUP_PLATE", "quantity": 1}]}, format="json"
    )
    assert inactive.status_code == 422 and inactive.json()["code"] == "FEE_NOT_CONFIGURED"


def test_fee_flags_can_be_changed_through_the_fee_api(django_user_model, grant):
    user = django_user_model.objects.create_user("f@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "page.settings", "settings.fees_manage")
    made = api(user).post(
        F + "fee-types/FITNESS/versions/",
        {"amount": "1000", "effective_from": days(5).isoformat(), "gazette_ref": "N/2",
         "reason": "No VAT on this one", "vat_applicable": False},
        format="json",
    )  # fmt: skip
    assert made.status_code == 201, made.json()
    fee = made.json()["fee"]
    assert fee["vat_applicable"] is False and fee["tax_applicable"] is True
    patched = api(user).patch(
        f"{F}fee-types/versions/{fee['id']}/",
        {"reason": "back", "vat_applicable": True},
        format="json",
    )
    assert patched.status_code == 200 and patched.json()["fee"]["vat_applicable"] is True


# ------------------------------------------------------------------ review follow-ups


def test_without_any_setting_billing_says_so_and_an_old_date_uses_the_first_version(actor):
    first = TaxSetting.objects.get()
    old = first.effective_from - timedelta(days=30)  # before the first version: its rates apply
    assert tax.get_tax_setting(old).vat_rate == D("15.00")
    TaxSetting.objects.all().delete()
    with pytest.raises(BusinessRuleError) as e:
        invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    assert e.value.code == "TAX_NOT_CONFIGURED" and not Invoice.objects.exists()


def test_a_saved_or_deleted_setting_is_seen_at_once_by_the_cache(actor):
    assert tax.get_tax_setting().vat_rate == D("15.00")  # cached for today
    TaxSetting.objects.update(vat_rate=D("12.00"))  # a plain save of every row
    for row in TaxSetting.objects.all():
        row.save()
    assert tax.get_tax_setting().vat_rate == D("12.00")
    set_tax(actor, vat_rate="9", effective_from=days(3))
    assert tax.get_tax_setting(days(3)).vat_rate == D("9.00")  # per-date keys
    assert tax.get_tax_setting(days(2)).vat_rate == D("12.00")
    future = TaxSetting.objects.get(effective_from=days(3))
    tax_services.delete_future_setting(actor=actor, setting=future, reason="Undo")
    assert tax.get_tax_setting(days(3)).vat_rate == D("12.00")


def test_a_tiny_refund_never_pushes_the_fee_part_below_zero(actor):
    set_tax(actor, tax_value="15", effective_from=days(1))
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)], issue_date=days(1)
    )
    for cents in ("0.01", "0.02", "0.03", "1.00"):
        got = tax.refund_breakdown(inv, D(cents))
        assert min(got["base"], got["vat"], got["tax"]) >= 0
        assert got["base"] + got["vat"] + got["tax"] == got["total"] == D(cents)


def test_the_quote_endpoint_needs_a_fee_permission_and_the_citizen_shapes_match(
    django_user_model, grant, actor
):
    user = django_user_model.objects.create_user(
        "q2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    body = {"lines": [{"code": "FITNESS", "quantity": 1}]}
    assert api(user).post(F + "quote/", body, format="json").status_code == 403
    # the two shapes the citizen payment screen can receive carry the same keys it reads
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    issued = tax.invoice_summary(inv)
    quoted = tax.quote_lines([("FITNESS", 1)]).as_dict()
    shared = {"base", "vat", "tax", "total", "show_tax", "vat_rate", "vat_label_bn", "vat_label_en"}
    assert shared <= set(issued) and shared <= set(quoted)
    assert (issued["base"], issued["vat"], issued["total"]) == (
        quoted["base"],
        quoted["vat"],
        quoted["total"],
    )
