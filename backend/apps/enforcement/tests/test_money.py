# ruff: noqa: F811
"""X1.3: enforcement money — offence fine versions, the fine invoice built once, locked
transitions, the reversal and refund hooks, zone scope of fine invoices, case.view and
registration.suspend_for_case."""

import itertools
import threading
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import time_machine
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog, Setting
from apps.enforcement import offences, services
from apps.enforcement.enums import CaseStatus, SubjectType
from apps.enforcement.models import EnfCase, EnfOffenceFine, EnfOffenceType
from apps.finance import invoices, payments, refunds
from apps.finance import selectors as finance_selectors
from apps.finance.enums import FeeCode, InvoiceStatus, PayChannel, PaymentStatus, RefundMethod
from apps.finance.models import FeeType, Invoice, Payment
from apps.fleet.enums import RegistrationStatus
from apps.fleet.models import Registration, RegistrationStatusHistory, Vehicle, VehicleOwnership
from apps.fleet.tests.factories import make_person, make_row_vehicle, make_zone
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.reports import revenue
from apps.reports.filters import Filters
from apps.workflow.tests.test_engine import masters  # noqa: F401

from .test_enforcement import (  # noqa: F401
    case_officer,
    division,
    officer,
    other_division,
    seeds,
)

pytestmark = pytest.mark.django_db
BASE = "/api/v1/enforcement"
_n = itertools.count(1)
CODE = "R19-OVERSPEED"


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def zone_user(django_user_model, role_code, zone):
    """A DSCC user holding ``role_code`` in one operating zone."""
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"{role_code}-z{n}@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"{role_code} {n}",
        **user_kwargs_for_role(role_code),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code=role_code),
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )
    access.bump_user_version(user.pk)
    return user


def registered(actor, zone):
    """A live registration of a new vehicle in ``zone`` with its owner."""
    n = next(_n)
    owner = make_person(actor, name_bn="রহিম উদ্দিন", name_en=f"RAHIM UDDIN {n}")
    vehicle = make_row_vehicle(op_zone=zone)
    from psycopg.types.range import DateRange

    VehicleOwnership.objects.create(
        vehicle=vehicle, person=owner, period=DateRange(date(2026, 1, 1), None), acquired_by="NEW"
    )
    today = timezone.localdate()
    return Registration.objects.create(
        registration_no=f"DSCC-ER-X13-{n:05d}", vehicle=vehicle, owner_person=owner,
        op_zone=zone, area_code_bn=f"X{n}", area_code_en=f"X{n}", plate_serial=90000 + n,
        plate_no_bn=f"bn-x13-{n}", plate_no_en=f"en-x13-{n}", first_registered_on=today,
        valid_from=today, valid_until=date(2038, 1, 1), economic_life_end=date(2038, 1, 1),
        status=RegistrationStatus.ACTIVE,
    )  # fmt: skip


@pytest.fixture
def zone_a(db):
    return make_zone("X7", "ক", "XA")


@pytest.fixture
def zone_b(db):
    return make_zone("X6", "খ", "XB")


@pytest.fixture
def boss(django_user_model):
    return officer(django_user_model, "super_admin")


@pytest.fixture
def police_admin(django_user_model):
    return officer(django_user_model, "police_admin")


@pytest.fixture
def reg(boss, zone_a):
    return registered(boss, zone_a)


def file(actor, division, vehicle_id, code=CODE):
    return services.file_case(
        actor=actor,
        offence_code=code,
        subject_type=SubjectType.VEHICLE,
        subject_id=vehicle_id,
        police_division_id=division.pk,
    )


def offence(code=CODE):
    return EnfOffenceType.objects.get(offence_code=code)


def pay_in_full(actor, case):
    return payments.record_success_direct(
        actor=actor, invoice_id=case.fine_invoice_id, channel=PayChannel.COUNTER
    )


# ---------------------------------------------------------------------------- versions


def test_changing_a_fine_affects_only_new_cases(case_officer, police_admin, division, reg):
    first = file(case_officer, division, reg.vehicle_id)
    assert first.fine_amount == Decimal("1000.00")
    tomorrow = timezone.localdate() + timedelta(days=1)
    offences.change_fine(
        actor=police_admin,
        offence=offence(),
        fine_amount="1200",
        repeat_amount="2400",
        effective_from=tomorrow,
        reason="Police order 12/2026",
    )
    # today the old version still applies
    other = registered(police_admin, reg.op_zone)
    assert file(case_officer, division, other.vehicle_id).fine_amount == Decimal("1000.00")
    with time_machine.travel(timezone.now() + timedelta(days=1)):
        later = file(case_officer, division, registered(police_admin, reg.op_zone).vehicle_id)
    assert later.fine_amount == Decimal("1200.00")
    assert later.fine_invoice.total == Decimal("1200.00")
    assert later.offence_fine.effective_from == tomorrow
    first.refresh_from_db()
    first.fine_invoice.refresh_from_db()
    assert first.fine_amount == Decimal("1000.00")  # never rewritten
    assert first.fine_invoice.total == Decimal("1000.00")
    assert AuditLog.objects.filter(entity="enforcement.offence_fine").exists()


def test_versions_never_overlap_and_one_in_effect_is_not_replaced_the_same_day(police_admin):
    today = timezone.localdate()
    offences.change_fine(
        actor=police_admin, offence=offence(), fine_amount="900",
        effective_from=today + timedelta(days=5), reason="r",
    )  # fmt: skip
    with pytest.raises(BusinessRuleError) as e:
        offences.change_fine(
            actor=police_admin, offence=offence(), fine_amount="800",
            effective_from=today + timedelta(days=5), reason="r",
        )  # fmt: skip
    assert e.value.code == "VERSION_START_EXISTS"
    with pytest.raises(BusinessRuleError) as e:  # back-dating is the super admin's only
        offences.change_fine(
            actor=police_admin, offence=offence(), fine_amount="800",
            effective_from=today - timedelta(days=1), reason="r",
        )  # fmt: skip
    assert e.value.code == "VERSION_PAST_LOCKED"
    rows = list(EnfOffenceFine.objects.filter(code=CODE).order_by("effective_from"))
    assert rows[0].effective_to == rows[1].effective_from


def test_the_repeat_amount_applies_within_the_window_to_the_same_subject(
    case_officer, police_admin, division, reg
):
    offences.change_fine(
        actor=police_admin, offence=offence(), fine_amount="1000", repeat_amount="2500",
        effective_from=timezone.localdate() + timedelta(days=1), reason="repeat fine",
    )  # fmt: skip
    with time_machine.travel(timezone.now() + timedelta(days=1)):
        one = file(case_officer, division, reg.vehicle_id)
        two = file(case_officer, division, reg.vehicle_id)
        stranger = file(case_officer, division, registered(police_admin, reg.op_zone).vehicle_id)
        another_code = file(case_officer, division, reg.vehicle_id, code="R19-PASSENGER")
    assert (one.is_repeat, one.fine_amount) == (False, Decimal("1000.00"))
    assert (two.is_repeat, two.fine_amount) == (True, Decimal("2500.00"))
    assert two.fine_invoice.total == Decimal("2500.00")
    assert not stranger.is_repeat
    assert not another_code.is_repeat
    window = Setting.objects.get(code="ENF_REPEAT_WINDOW_DAYS").value
    with time_machine.travel(timezone.now() + timedelta(days=window + 3)):
        late = file(case_officer, division, reg.vehicle_id)
    assert not late.is_repeat


def test_a_withdrawn_case_does_not_make_the_next_one_a_repeat(
    case_officer, police_admin, division, reg
):
    offences.change_fine(
        actor=police_admin, offence=offence(), fine_amount="1000", repeat_amount="3000",
        effective_from=timezone.localdate() + timedelta(days=1), reason="repeat fine",
    )  # fmt: skip
    with time_machine.travel(timezone.now() + timedelta(days=1)):
        mistaken = file(case_officer, division, reg.vehicle_id)
        services.withdraw_case(case=mistaken, actor=case_officer, resolution_note="wrong plate")
        assert not file(case_officer, division, reg.vehicle_id).is_repeat


def test_no_fine_in_effect_refuses_the_case(case_officer, police_admin, division, reg):
    created = offences.create_offence(
        actor=police_admin, offence_code="R19-NEW", title_bn="নতুন অপরাধ",
        title_en="New offence", fine_amount="300",
        effective_from=timezone.localdate() + timedelta(days=10),
    )  # fmt: skip
    assert created.fines.count() == 1
    with pytest.raises(BusinessRuleError) as e:
        file(case_officer, division, reg.vehicle_id, code="R19-NEW")
    assert e.value.code == "OFFENCE_FINE_NOT_SET"


# ---------------------------------------------------------------------------- the invoice


def test_the_fine_invoice_is_built_once_from_the_version(case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    inv = case.fine_invoice
    line = inv.lines.get()
    assert (inv.subtotal, inv.vat_total, inv.tax_total, inv.total) == (
        Decimal("1000.00"), Decimal("0.00"), Decimal("0.00"), Decimal("1000.00"),
    )  # fmt: skip
    assert (line.code, line.unit_amount, line.line_total) == (
        FeeCode.FINE, Decimal("1000.00"), Decimal("1000.00"),
    )  # fmt: skip
    assert inv.payee.code == "GOB_TREASURY"
    assert inv.registration_id == reg.pk and inv.application_id is None
    assert inv.case_id == case.pk and inv.payer_person_id == reg.owner_person_id
    # created once: one audit row for the invoice, none rewriting it
    assert AuditLog.objects.filter(entity="finance.invoice", entity_id=str(inv.pk)).count() == 1


def test_vat_needs_both_the_fee_row_and_the_offence_version(
    case_officer, police_admin, division, reg
):
    tomorrow = timezone.localdate() + timedelta(days=1)
    offences.change_fine(
        actor=police_admin, offence=offence(), fine_amount="1000", vat_applicable=True,
        effective_from=tomorrow, reason="VAT on",
    )  # fmt: skip
    with time_machine.travel(timezone.now() + timedelta(days=1)):
        assert file(case_officer, division, reg.vehicle_id).fine_invoice.vat_total == 0
        FeeType.objects.filter(code=FeeCode.FINE).update(vat_applicable=True)
        taxed = file(case_officer, division, registered(police_admin, reg.op_zone).vehicle_id)
    assert taxed.fine_invoice.vat_total == Decimal("150.00")  # VAT 15 % from the tax setting
    assert taxed.fine_invoice.total == Decimal("1150.00")


def test_no_enforcement_code_writes_invoice_amounts():
    """Done-when 4: nothing in the enforcement app assigns an invoice or line amount."""
    root = Path(__file__).resolve().parents[1]
    forbidden = (".subtotal =", ".total =", ".vat_total =", ".tax_total =", ".unit_amount =",
                 ".line_total =", ".vat_amount =", ".tax_amount =")  # fmt: skip
    for path in root.glob("*.py"):
        text = path.read_text()
        for needle in forbidden:
            assert needle not in text, f"{path.name} writes {needle}"


# ---------------------------------------------------------------------------- transitions


def test_withdraw_is_refused_once_money_is_paid(case_officer, boss, division, reg):
    part = file(case_officer, division, reg.vehicle_id)
    invoices.apply_payment_amount(
        actor=boss, invoice_id=part.fine_invoice_id, amount=Decimal("400"), channel="COUNTER",
        ref="R-1",
    )  # fmt: skip
    for move in (services.withdraw_case, services.settle_case):
        with pytest.raises(BusinessRuleError) as e:
            move(case=part, actor=case_officer)
        assert e.value.code == "CASE_PART_PAID"
    part.refresh_from_db()
    assert part.status == CaseStatus.FILED
    services.forward_to_court(case=part, actor=case_officer)  # the court may still take it
    part.refresh_from_db()
    assert part.status == CaseStatus.FORWARDED_TO_COURT
    assert part.fine_invoice.status == InvoiceStatus.PARTIAL  # money stays for finance

    paid = file(case_officer, division, registered(boss, reg.op_zone).vehicle_id)
    pay_in_full(boss, paid)
    paid.refresh_from_db()
    assert paid.status == CaseStatus.SETTLED
    with pytest.raises(BusinessRuleError) as e:
        services.withdraw_case(case=paid, actor=case_officer)
    assert e.value.code == "CASE_ALREADY_CLOSED"


def test_manual_settle_and_forward_close_the_unpaid_invoice(case_officer, division, reg):
    settled = file(case_officer, division, reg.vehicle_id)
    services.settle_case(case=settled, actor=case_officer, resolution_note="paid at court")
    settled.refresh_from_db()
    assert settled.status == CaseStatus.SETTLED
    assert settled.fine_invoice.status == InvoiceStatus.CANCELLED
    forwarded = file(case_officer, division, reg.vehicle_id)
    services.forward_to_court(case=forwarded, actor=case_officer)
    forwarded.refresh_from_db()
    assert forwarded.fine_invoice.status == InvoiceStatus.CANCELLED


@pytest.mark.parametrize("first", ["settle", "withdraw", "forward"])
def test_every_move_from_a_closed_case_is_refused(case_officer, division, reg, first):
    moves = {
        "settle": services.settle_case,
        "withdraw": services.withdraw_case,
        "forward": services.forward_to_court,
    }
    case = file(case_officer, division, reg.vehicle_id)
    moves[first](case=case, actor=case_officer)
    for move in moves.values():
        with pytest.raises(BusinessRuleError) as e:
            move(case=case, actor=case_officer)
        assert e.value.code == "CASE_ALREADY_CLOSED"


@pytest.mark.django_db(transaction=True)
def test_settle_and_withdraw_at_the_same_time_close_the_case_once(
    case_officer, boss, division, zone_a
):
    case = file(case_officer, division, registered(boss, zone_a).vehicle_id)
    barrier = threading.Barrier(2)
    results: list[str] = []

    def go(move):
        try:
            barrier.wait(timeout=10)
            move(case=case, actor=case_officer)
            results.append("ok")
        except BusinessRuleError as e:
            results.append(e.code)
        finally:
            connection.close()

    threads = [
        threading.Thread(target=go, args=(m,))
        for m in (services.settle_case, services.withdraw_case)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert sorted(results) == ["CASE_ALREADY_CLOSED", "ok"]
    case.refresh_from_db()
    assert case.status in (CaseStatus.SETTLED, CaseStatus.WITHDRAWN)
    moved = AuditLog.objects.filter(
        entity="enforcement.case", entity_id=str(case.pk), action="UPDATE"
    )
    assert moved.count() == 1


# ---------------------------------------------------------------------------- reversal hook


def test_a_reversed_payment_reopens_the_case_and_tells_the_owner(boss, case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    payment = pay_in_full(boss, case)
    case.refresh_from_db()
    assert case.status == CaseStatus.SETTLED
    payments.reverse_payment(actor=boss, payment_id=payment.pk, reason="cheque bounced")
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED
    assert case.resolved_at is None
    assert case.fine_invoice.status == InvoiceStatus.UNPAID
    assert EventLog.objects.filter(
        code="enforcement.case_reopened", payload__case_no=case.case_no
    ).exists()
    # paying again settles it again
    pay_in_full(boss, case)
    case.refresh_from_db()
    assert case.status == CaseStatus.SETTLED


def test_a_refund_paid_out_reopens_the_case(boss, django_user_model, case_officer, division, reg,
                                            monkeypatch):  # fmt: skip
    monkeypatch.setattr(
        refunds, "_setting", lambda code: code == "REFUND_ENABLED_TREASURY"
    )  # treasury refunds on, two people not required
    case = file(case_officer, division, reg.vehicle_id)
    payment = pay_in_full(boss, case)
    asker = officer(django_user_model, "super_admin")
    refund = refunds.request_refund(
        actor=asker, payment_id=payment.pk, amount=None, reason="filed by mistake"
    )
    refunds.decide(actor=boss, refund_id=refund.pk, approve=True)
    refunds.record_payout(
        actor=boss, refund_id=refund.pk, method=RefundMethod.BANK_TRANSFER, reference="BT-1"
    )
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED
    assert Payment.objects.get(pk=payment.pk).status == PaymentStatus.SUCCESS
    assert EventLog.objects.filter(
        code="enforcement.case_reopened", payload__reason="payment_refunded"
    ).exists()
    # nothing of the fine is held any more: the officer may now withdraw it
    services.withdraw_case(case=case, actor=case_officer, resolution_note="refunded")
    case.refresh_from_db()
    assert case.status == CaseStatus.WITHDRAWN


def test_reversing_a_payment_of_another_invoice_kind_touches_no_case(boss, case_officer,
                                                                     division, reg):  # fmt: skip
    case = file(case_officer, division, reg.vehicle_id)
    other = invoices.create_invoice(actor=boss, kind="MANUAL", lines=[("FORM", 1)],
                                    registration=reg)  # fmt: skip
    payment = payments.record_success_direct(
        actor=boss, invoice_id=other.pk, channel=PayChannel.COUNTER
    )
    payments.reverse_payment(actor=boss, payment_id=payment.pk, reason="test")
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED
    assert not EventLog.objects.filter(code="enforcement.case_reopened").exists()


# ---------------------------------------------------------------------------- zone scope


def test_vehicle_fines_count_in_zone_revenue_and_arrears(
    django_user_model, boss, case_officer, division, reg, zone_b
):
    case = file(case_officer, division, reg.vehicle_id)
    assert finance_selectors.arrears(reg) == Decimal("1000.00")
    here = zone_user(django_user_model, "finance_officer", reg.op_zone)
    there = zone_user(django_user_model, "finance_officer", zone_b)
    assert finance_selectors.visible_invoices(here).filter(pk=case.fine_invoice_id).exists()
    assert not finance_selectors.visible_invoices(there).filter(pk=case.fine_invoice_id).exists()
    pay_in_full(boss, case)
    f = Filters()
    mine = revenue.payments_in(here, f, permission="page.revenue")
    theirs = revenue.payments_in(there, f, permission="page.revenue")
    assert mine.filter(invoice_id=case.fine_invoice_id).exists()
    assert not theirs.filter(invoice_id=case.fine_invoice_id).exists()
    assert finance_selectors.arrears(reg) == Decimal("0")


def test_a_case_on_an_unregistered_vehicle_takes_the_zone_of_its_application(
    django_user_model, boss, case_officer, division, zone_a, zone_b
):
    from apps.workflow.models import Application

    vehicle = make_row_vehicle(op_zone=zone_a)
    app = Application.objects.create(
        type="NEW", vehicle=vehicle, op_zone=zone_a, state="DRAFT", channel="COUNTER"
    )
    case = file(case_officer, division, vehicle.pk)
    assert case.registration_id is None and case.application_id == app.pk
    assert case.fine_invoice.application_id is None  # the application's own flows never see it
    here = zone_user(django_user_model, "officer", zone_a)
    there = zone_user(django_user_model, "officer", zone_b)
    assert client(here).get(f"{BASE}/cases/{case.pk}/").status_code == 200
    assert client(there).get(f"{BASE}/cases/{case.pk}/").status_code == 404


# ---------------------------------------------------------------------------- permissions


def test_case_view_reads_cases_of_its_zone_only_and_changes_nothing(
    django_user_model, case_officer, division, reg, zone_b
):
    case = file(case_officer, division, reg.vehicle_id)
    viewer = zone_user(django_user_model, "officer", reg.op_zone)
    outsider = zone_user(django_user_model, "officer", zone_b)
    c = client(viewer)
    listed = c.get(f"{BASE}/cases/")
    assert listed.status_code == 200
    assert [r["id"] for r in listed.json()["results"]] == [str(case.pk)]
    assert c.get(f"{BASE}/cases/{case.pk}/").status_code == 200
    assert c.get(f"{BASE}/evidence/?case={case.pk}").status_code == 200
    for verb in ("settle", "withdraw", "forward-to-court"):
        assert c.post(f"{BASE}/cases/{case.pk}/{verb}/", {}).status_code == 403
    assert client(outsider).get(f"{BASE}/cases/").json()["results"] == []
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED
    # a user with neither case permission is refused outright
    plain = zone_user(django_user_model, "data_entry_operator", reg.op_zone)
    assert client(plain).get(f"{BASE}/cases/").status_code == 403


def test_suspending_for_a_case_needs_its_own_permission_and_links_the_case(
    django_user_model, boss, case_officer, division, reg
):
    case = file(case_officer, division, reg.vehicle_id)
    url = f"/api/v1/fleet/registrations/{reg.pk}/suspend/"
    body = {"reason": "Rule 19 case", "case_id": str(case.pk)}
    # holds registration.suspend but not suspend_for_case
    plain = zone_user(django_user_model, "cro", reg.op_zone)
    cro_role = Role.objects.get(code="cro")
    cro_role.role_permissions.filter(permission__code="registration.suspend_for_case").delete()
    access.bump_global_version()
    assert client(plain).post(url, body, format="json").status_code == 403
    assert not client(plain).get(f"{BASE}/cases/{case.pk}/").json()["actions"]
    # a CRO with the permission (the default grant)
    from django.core.management import call_command

    call_command("seed_roles", "--add-missing", verbosity=0)
    access.bump_global_version()
    cro = zone_user(django_user_model, "cro", reg.op_zone)
    actions = client(cro).get(f"{BASE}/cases/{case.pk}/").json()["actions"]
    assert actions and actions[0]["case_id"] == str(case.pk)
    stranger = file(case_officer, division, registered(boss, reg.op_zone).vehicle_id)
    wrong = client(cro).post(url, {"reason": "x", "case_id": str(stranger.pk)}, format="json")
    assert wrong.status_code == 422
    assert wrong.json()["code"] == "CASE_NOT_FOR_REGISTRATION"
    ok = client(cro).post(url, body, format="json")
    assert ok.status_code == 200, ok.content
    row = RegistrationStatusHistory.objects.filter(registration=reg).latest("at")
    assert (row.to_status, row.case_id) == (RegistrationStatus.SUSPENDED, case.pk)


def test_only_the_police_administrator_changes_fines(django_user_model, police_admin, case_officer):
    off = offence()
    url = f"{BASE}/offence-types/{off.pk}/change-fine/"
    body = {
        "fine_amount": "1100",
        "effective_from": (timezone.localdate() + timedelta(days=3)).isoformat(),
        "reason": "Police order",
    }
    assert client(case_officer).post(url, body, format="json").status_code == 403
    dry = client(police_admin).post(url, {**body, "dry_run": True}, format="json")
    assert dry.status_code == 200 and dry.json()["version"] is None
    done = client(police_admin).post(url, body, format="json")
    assert done.status_code == 200, done.content
    assert done.json()["version"]["fine_amount"] == "1100.00"
    listed = client(case_officer).get(f"{BASE}/offence-types/").json()
    row = next(r for r in listed if r["offence_code"] == CODE)
    assert row["fine_amount"] == "1000.00" and row["upcoming"]["fine_amount"] == "1100.00"
    made = client(police_admin).post(
        f"{BASE}/offence-types/",
        {"offence_code": "r19-helmet", "title_bn": "হেলমেট", "title_en": "Helmet",
         "fine_amount": "200"},
        format="json",
    )  # fmt: skip
    assert made.status_code == 201 and made.json()["offence_code"] == "R19-HELMET"
    assert (
        client(case_officer)
        .post(f"{BASE}/offence-types/", {"offence_code": "X"}, format="json")
        .status_code
        == 403
    )


def test_case_officer_holds_no_master_settings_permission():
    from apps.iam.registry import DEFAULT_ROLES

    by_code = {r.code: r for r in DEFAULT_ROLES}
    assert "settings.police.enforcement" not in by_code["case_officer"].permissions
    assert "settings.police.enforcement" in by_code["police_admin"].permissions
    assert {"case.view"} <= by_code["officer"].permissions & by_code["cro"].permissions
    assert "registration.suspend_for_case" in by_code["cro"].permissions


def test_seed_offences_is_idempotent_and_keeps_changed_fines(police_admin):
    from django.core.management import call_command

    offences.change_fine(
        actor=police_admin, offence=offence(), fine_amount="1300",
        effective_from=timezone.localdate() + timedelta(days=2), reason="r",
    )  # fmt: skip
    before = EnfOffenceFine.objects.count()
    call_command("seed_offences", verbosity=0)
    assert EnfOffenceFine.objects.count() == before
    assert Invoice.objects.filter(kind="FINE").count() == 0
    assert EnfCase.objects.count() == 0


# ---------------------------------------------------------------------------- review fixes


def test_no_move_closes_a_case_while_a_payment_is_on_its_way(boss, case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    payments._new_payment(
        invoice=case.fine_invoice, channel=PayChannel.MOCK, amount=case.fine_invoice.total,
        actor=boss, status=PaymentStatus.PENDING,
    )  # fmt: skip
    for move in (services.settle_case, services.withdraw_case, services.forward_to_court):
        with pytest.raises(BusinessRuleError) as e:
            move(case=case, actor=case_officer)
        assert e.value.code == "CASE_PAYMENT_PENDING"
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED
    assert case.fine_invoice.status == InvoiceStatus.UNPAID


def test_a_partly_refunded_fine_reopens_and_still_cannot_be_withdrawn(
    boss, django_user_model, case_officer, division, reg, monkeypatch
):
    monkeypatch.setattr(refunds, "_setting", lambda code: code == "REFUND_ENABLED_TREASURY")
    case = file(case_officer, division, reg.vehicle_id)
    payment = pay_in_full(boss, case)
    asker = officer(django_user_model, "super_admin")
    refund = refunds.request_refund(
        actor=asker, payment_id=payment.pk, amount=Decimal("300"), reason="part back"
    )
    refunds.decide(actor=boss, refund_id=refund.pk, approve=True)
    refunds.record_payout(
        actor=boss, refund_id=refund.pk, method=RefundMethod.BANK_TRANSFER, reference="BT-2"
    )
    case.refresh_from_db()
    assert case.status == CaseStatus.FILED  # 700 of 1000 held: no longer fully paid
    with pytest.raises(BusinessRuleError) as e:
        services.withdraw_case(case=case, actor=case_officer)
    assert e.value.code == "CASE_PART_PAID"


def test_a_fine_invoice_cannot_be_cancelled_by_hand(boss, case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    with pytest.raises(BusinessRuleError) as e:
        invoices.cancel_invoice_by_hand(actor=boss, invoice=case.fine_invoice, reason="x")
    assert e.value.code == "INVOICE_OF_CASE"
    case.fine_invoice.refresh_from_db()
    assert case.fine_invoice.status == InvoiceStatus.UNPAID


def test_a_scheduled_fine_can_be_taken_back_but_never_the_only_one(police_admin):
    off = offence()
    later = offences.change_fine(
        actor=police_admin, offence=off, fine_amount="1500",
        effective_from=timezone.localdate() + timedelta(days=4), reason="r",
    ).version  # fmt: skip
    assert later is not None
    offences.delete_future_fine(actor=police_admin, version=later, reason="mistake")
    rows = list(EnfOffenceFine.objects.filter(code=CODE))
    assert len(rows) == 1 and rows[0].effective_to is None
    fresh = offences.create_offence(
        actor=police_admin, offence_code="R19-ONLY", title_bn="একক", title_en="Only",
        fine_amount="100", effective_from=timezone.localdate() + timedelta(days=3),
    )  # fmt: skip
    with pytest.raises(BusinessRuleError) as e:
        offences.delete_future_fine(actor=police_admin, version=fresh.fines.get(), reason="x")
    assert e.value.code == "VERSION_LAST"


def test_the_administrator_renames_and_retires_an_offence(police_admin, case_officer):
    off = offence()
    url = f"{BASE}/offence-types/{off.pk}/"
    assert client(case_officer).patch(url, {"is_active": False}, format="json").status_code == 403
    done = client(police_admin).patch(
        url, {"title_en": "Speeding", "is_active": False}, format="json"
    )
    assert done.status_code == 200, done.content
    off.refresh_from_db()
    assert (off.title_en, off.is_active) == ("Speeding", False)
    codes = [r["offence_code"] for r in client(case_officer).get(f"{BASE}/offence-types/").json()]
    assert CODE not in codes  # out of use for new cases
    versions = client(police_admin).get(f"{url}versions/").json()
    assert versions[0]["fine_amount"] == "1000.00"
    assert AuditLog.objects.filter(entity="enforcement.offence_type", entity_id=str(off.pk))


def test_suspension_refuses_a_withdrawn_case(django_user_model, case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    services.withdraw_case(case=case, actor=case_officer)
    cro = zone_user(django_user_model, "cro", reg.op_zone)
    res = client(cro).post(
        f"/api/v1/fleet/registrations/{reg.pk}/suspend/",
        {"reason": "x", "case_id": str(case.pk)},
        format="json",
    )
    assert res.status_code == 422 and res.json()["code"] == "CASE_NOT_FOR_REGISTRATION"


# ---------------------------------------------------------------------------- subjects and refusals


def test_driver_and_owner_cases_charge_that_person(boss, case_officer, division):
    from apps.fleet.tests.factories import make_driver

    driver = make_driver(boss).driver_profile
    by_driver = services.file_case(
        actor=case_officer, offence_code="R19-DANGEROUS", subject_type=SubjectType.DRIVER,
        subject_id=driver.pk, police_division_id=division.pk,
    )  # fmt: skip
    assert by_driver.driver_profile_id == driver.pk
    bill = by_driver.fine_invoice
    assert bill is not None
    assert bill.payer_person_id == driver.person_id
    assert bill.registration_id is None
    person = make_person(boss, name_bn="করিম মিয়া", name_en="KARIM MIA")
    by_owner = services.file_case(
        actor=case_officer, offence_code="R19-GOODS", subject_type=SubjectType.OWNER,
        subject_id=person.pk, police_division_id=division.pk,
    )  # fmt: skip
    bill = by_owner.fine_invoice
    assert bill is not None
    assert bill.payer_person_id == person.pk
    assert bill.total == Decimal("500.00")


@pytest.mark.parametrize(
    ("subject_type", "code"),
    [
        (SubjectType.VEHICLE, "VEHICLE_NOT_FOUND"),
        (SubjectType.DRIVER, "DRIVER_NOT_FOUND"),
        (SubjectType.OWNER, "OWNER_NOT_FOUND"),
        ("ROBOT", "SUBJECT_TYPE_INVALID"),
    ],
)
def test_an_unknown_subject_is_refused_and_nothing_is_billed(
    case_officer, division, subject_type, code
):
    import uuid

    with pytest.raises(BusinessRuleError) as e:
        services.file_case(
            actor=case_officer, offence_code=CODE, subject_type=subject_type,
            subject_id=uuid.uuid4(), police_division_id=division.pk,
        )  # fmt: skip
    assert e.value.code == code
    assert not Invoice.objects.filter(kind="FINE").exists()


def test_an_inactive_offence_or_another_division_is_refused(
    case_officer, police_admin, division, other_division, reg
):
    with pytest.raises(BusinessRuleError) as e:
        file(case_officer, other_division, reg.vehicle_id)
    assert e.value.code == "OUTSIDE_YOUR_AREA"
    offences.update_offence(actor=police_admin, offence=offence(), values={"is_active": False})
    with pytest.raises(BusinessRuleError) as e:
        file(case_officer, division, reg.vehicle_id)
    assert e.value.code == "OFFENCE_NOT_FOUND"


# ---------------------------------------------------------------------------- X1.3 review


def test_refunding_an_overpayment_leaves_the_paid_fine_settled(
    boss, django_user_model, case_officer, division, reg, monkeypatch
):
    """A second payment on a paid fine is an OVERPAYMENT (never counted on the invoice): giving it
    back must not re-open the case nor mark the fine refunded."""
    monkeypatch.setattr(refunds, "_setting", lambda code: code == "REFUND_ENABLED_TREASURY")
    case = file(case_officer, division, reg.vehicle_id)
    pay_in_full(boss, case)
    duplicate = payments._new_payment(
        invoice=case.fine_invoice, channel=PayChannel.MOCK, amount=case.fine_invoice.total,
        actor=boss, status=PaymentStatus.PENDING,
    )  # fmt: skip
    payments.apply_success(duplicate, txn_id="DUP-1", paid_at=None, actor=boss)
    duplicate.refresh_from_db()
    assert duplicate.failure_code == "OVERPAYMENT"
    asker = officer(django_user_model, "super_admin")
    refund = refunds.request_refund(
        actor=asker, payment_id=duplicate.pk, amount=None, reason="paid twice"
    )
    refunds.decide(actor=boss, refund_id=refund.pk, approve=True)
    refunds.record_payout(
        actor=boss, refund_id=refund.pk, method=RefundMethod.BANK_TRANSFER, reference="BT-3"
    )
    case.refresh_from_db()
    invoice = case.fine_invoice
    assert invoice is not None
    invoice.refresh_from_db()
    assert case.status == CaseStatus.SETTLED
    assert invoice.status == InvoiceStatus.PAID
    assert not EventLog.objects.filter(code="enforcement.case_reopened").exists()
    with pytest.raises(BusinessRuleError) as e:
        services.withdraw_case(case=case, actor=case_officer)
    assert e.value.code == "CASE_ALREADY_CLOSED"


def test_vat_stays_off_when_only_the_fee_row_allows_it(case_officer, division, reg):
    FeeType.objects.filter(code=FeeCode.FINE).update(vat_applicable=True)
    case = file(case_officer, division, reg.vehicle_id)  # the seeded version has VAT off
    invoice = case.fine_invoice
    assert invoice is not None
    assert invoice.vat_total == 0 and invoice.total == Decimal("1000.00")


def test_only_the_police_administrator_may_call_the_offence_services(case_officer, reg):
    future = timezone.localdate() + timedelta(days=2)
    calls = (
        lambda: offences.change_fine(
            actor=case_officer, offence=offence(), fine_amount="1", effective_from=future,
            reason="r",
        ),
        lambda: offences.update_offence(
            actor=case_officer, offence=offence(), values={"is_active": False}
        ),
        lambda: offences.create_offence(
            actor=case_officer, offence_code="R19-X", title_bn="ক", title_en="X", fine_amount="1"
        ),
    )  # fmt: skip
    for call in calls:
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "PERMISSION_REQUIRED"
    assert offence().is_active


def test_offence_codes_are_ascii_only(police_admin):
    with pytest.raises(BusinessRuleError) as e:
        offences.create_offence(
            actor=police_admin, offence_code="R19-১২", title_bn="ক", title_en="X",
            fine_amount="1",
        )  # fmt: skip
    assert e.value.code == "OFFENCE_CODE_INVALID"


def test_suspension_refuses_a_settled_case(django_user_model, case_officer, division, reg):
    case = file(case_officer, division, reg.vehicle_id)
    services.settle_case(case=case, actor=case_officer)
    cro = zone_user(django_user_model, "cro", reg.op_zone)
    res = client(cro).post(
        f"/api/v1/fleet/registrations/{reg.pk}/suspend/",
        {"reason": "x", "case_id": str(case.pk)},
        format="json",
    )
    assert res.status_code == 422 and res.json()["code"] == "CASE_NOT_FOR_REGISTRATION"


@pytest.mark.django_db(transaction=True)
def test_filing_does_not_deadlock_with_a_request_holding_the_registration(
    case_officer, boss, division, zone_a
):
    """X4 audit: a service request locks the registration and later the vehicle. Filing used to
    hold the vehicle while its registration key waited for commit, and one of the two was killed."""
    reg = registered(boss, zone_a)
    held, filing_started = threading.Event(), threading.Event()
    errors: list[BaseException] = []

    def request():
        try:
            with transaction.atomic():
                Registration.objects.select_for_update().get(pk=reg.pk)
                held.set()
                filing_started.wait(timeout=10)
                threading.Event().wait(1.5)  # let the filing reach its own locks
                Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)
        except BaseException as exc:
            errors.append(exc)
        finally:
            connection.close()

    def filing():
        try:
            held.wait(timeout=10)
            filing_started.set()
            file(case_officer, division, reg.vehicle_id)
        except BaseException as exc:
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=t) for t in (request, filing)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert errors == []
    assert EnfCase.objects.filter(registration=reg).count() == 1
