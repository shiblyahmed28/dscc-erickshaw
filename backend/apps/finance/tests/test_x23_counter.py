# ruff: noqa: F811  (fixtures are imported and used by name)
"""X2.3: every invoice of an application at the counter, the search by each key (PARTIAL included,
a NID only by POST), the police-division scope, the officer's grants and the staff receipt rule."""

from decimal import Decimal

import pytest
from django.core.management import call_command

from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.tests.test_payments import actor, api, staff  # noqa: F401  (fixtures, helpers)
from apps.iam.models import ScopeType
from apps.person.tests.factories import fake_nid, make_person
from apps.police.models import PoliceDivision
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db
F = "/api/v1/finance/"
COUNTER = ("page.revenue", "payment.record_counter", "payment.record_dscc")


@pytest.fixture(autouse=True)
def _masters(db):
    call_command("seed_fees", verbosity=0)
    call_command("seed_police", verbosity=0)


@pytest.fixture
def counter(django_user_model, grant):
    return staff(django_user_model, grant, *COUNTER)


def application_with_invoices(actor, owner, *codes, division=None):
    """An application of ``owner`` with one invoice per fee code (the stages of a counter file)."""
    app = Application.objects.create(
        application_no=f"APP-X23-{Application.objects.count() + 1:04d}",
        type="NEW",
        state="FORM_BOUGHT",
        applicant_person=owner,
        police_division=division,
    )
    made = [
        invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.APPLICATION,
            lines=[(code, 1)],
            payer_person=owner,
            application=app,
        )
        for code in codes
    ]
    return app, made


def numbers(response):
    return {row["invoice_no"] for row in response.json()["results"]}


# the panel: every stage -------------------------------------------------------------------


def test_the_list_gives_every_stage_of_one_application_and_nothing_of_another(actor, counter):
    owner = make_person(actor, nid=fake_nid(), name_en="STAGE OWNER")
    other = make_person(actor, nid=fake_nid(), name_en="OTHER OWNER")
    app, mine = application_with_invoices(actor, owner, "FORM", "FITNESS", "REG_2P")
    _, theirs = application_with_invoices(actor, other, "FORM")
    got = api(counter).get(F + "invoices/", {"application": str(app.pk)})
    assert numbers(got) == {i.invoice_no for i in mine}
    assert theirs[0].invoice_no not in numbers(got)
    assert {r["status"] for r in got.json()["results"]} == {"UNPAID"}


def test_a_user_without_the_revenue_page_sees_no_invoices(actor, django_user_model, grant):
    owner = make_person(actor, nid=fake_nid())
    app, _ = application_with_invoices(actor, owner, "FORM")
    nobody = staff(django_user_model, grant, "application.view")
    assert api(nobody).get(F + "invoices/", {"application": str(app.pk)}).status_code == 403
    assert (
        api(nobody).post(F + "invoices/search/", {"nid": fake_nid()}, format="json").status_code
        == 403
    )


# the search ------------------------------------------------------------------------------


def test_search_finds_an_invoice_by_each_key_and_includes_part_paid_ones(actor, counter):
    owner = make_person(
        actor, nid=fake_nid(), name_bn="সুমি আক্তার", name_en="SUMI AKTER", mobile="01811223344"
    )
    app, (form, fitness) = application_with_invoices(actor, owner, "FORM", "FITNESS")
    invoices.apply_payment_amount(
        actor=actor, invoice_id=form.pk, amount=Decimal("40"), channel="COUNTER", ref="R-1"
    )
    form.refresh_from_db()
    assert form.status == InvoiceStatus.PARTIAL
    paid = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)], payer_person=owner
    )
    invoices.mock_pay(actor=actor, invoice_id=paid.pk)
    both = {form.invoice_no, fitness.invoice_no}
    for term, expected in (
        (form.invoice_no, {form.invoice_no}),  # the invoice number
        (app.application_no, both),  # the application number
        ("SUMI", both),  # the name in English
        ("সুমি", both),  # and in Bangla
        ("01811223344", both),  # the mobile number
        ("811223344", both),  # part of it
    ):
        got = numbers(api(counter).get(F + "invoices/", {"search": term, "status": "OPEN"}))
        assert got >= expected, term
        assert paid.invoice_no not in got, term  # a paid invoice is not open
    assert form.status == InvoiceStatus.PARTIAL  # and the part-paid one was found
    assert numbers(api(counter).get(F + "invoices/", {"search": "ZZZ-nothing"})) == set()


def test_a_nid_is_refused_in_a_url_and_found_through_a_post(actor, counter):
    nid = fake_nid()
    owner = make_person(actor, nid=nid, name_en="NID OWNER")
    _, (inv,) = application_with_invoices(actor, owner, "FORM")
    refused = api(counter).get(F + "invoices/", {"search": nid})
    assert refused.status_code == 422 and refused.json()["code"] == "SEARCH_NID_USE_POST"
    found = api(counter).post(F + "invoices/search/", {"nid": nid, "status": "OPEN"}, format="json")
    assert found.status_code == 200 and [r["invoice_no"] for r in found.json()] == [inv.invoice_no]
    other = api(counter).post(F + "invoices/search/", {"nid": fake_nid()}, format="json")
    assert other.json() == []
    bad = api(counter).post(F + "invoices/search/", {"nid": "123"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "NID_INVALID_FORMAT"


def test_a_mobile_with_the_country_code_is_found_and_never_confused_with_a_nid(actor, counter):
    """``+8801…`` is a mobile (a GET finds it); a bare ``8801…`` has the length of a NID, so a GET
    refuses it (a NID never goes in a URL) while the POST matches the mobile as well."""
    owner = make_person(actor, nid=fake_nid(), name_en="CODE OWNER", mobile="01811223344")
    _, (inv,) = application_with_invoices(actor, owner, "FORM")
    plus = api(counter).get(F + "invoices/", {"search": "+8801811223344", "status": "OPEN"})
    assert plus.status_code == 200 and numbers(plus) == {inv.invoice_no}
    bare = api(counter).get(F + "invoices/", {"search": "8801811223344"})
    assert bare.status_code == 422 and bare.json()["code"] == "SEARCH_NID_USE_POST"
    for term in ("8801811223344", "+8801811223344", "01811223344"):
        posted = api(counter).post(F + "invoices/search/", {"nid": term}, format="json")
        assert posted.status_code == 200, term
        assert [r["invoice_no"] for r in posted.json()] == [inv.invoice_no], term
    other = api(counter).post(F + "invoices/search/", {"nid": "8801999999999"}, format="json")
    assert other.status_code == 200 and other.json() == []
    junk = api(counter).post(F + "invoices/search/", {"nid": "88018112"}, format="json")
    assert junk.status_code == 422 and junk.json()["code"] == "NID_INVALID_FORMAT"


# scope -----------------------------------------------------------------------------------


def test_a_police_user_sees_only_the_treasurys_invoices_of_their_division(actor, django_user_model):
    from apps.iam import access
    from apps.iam.models import Role, UserRole, organisation_of_kind

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    wari = PoliceDivision.objects.get(code="WARI")
    lalbagh = PoliceDivision.objects.get(code="LALBAGH")
    owner = make_person(actor, nid=fake_nid())
    _, (mine_fit, mine_reg) = application_with_invoices(
        actor, owner, "FITNESS", "REG_2P", division=wari
    )
    _, (their_fit,) = application_with_invoices(actor, owner, "FITNESS", division=lalbagh)
    officer = django_user_model.objects.create_user(
        "div@police.test",
        "pw-12345-test",
        user_type="STAFF",
        organisation=organisation_of_kind("POLICE"),
    )
    UserRole.objects.create(
        user=officer,
        role=Role.objects.get(code="police_operator"),
        scope_type=ScopeType.POLICE_DIVISION,
        scope_ids=[str(wari.pk)],
    )
    access.bump_user_version(officer.pk)
    seen = numbers(api(officer).get(F + "invoices/"))
    assert mine_fit.invoice_no in seen  # the treasury's fee of their division
    assert their_fit.invoice_no not in seen  # another division's
    assert mine_reg.invoice_no not in seen  # a DSCC fee is not the police's


# grants ----------------------------------------------------------------------------------


def test_the_dscc_officer_and_the_counter_operator_can_take_a_counter_payment():
    from apps.iam.registry import DEFAULT_ROLES

    by_code = {r.code: r.permissions for r in DEFAULT_ROLES}
    for role in ("data_entry_operator", "officer"):
        assert {"page.revenue", "payment.record_counter", "payment.record_dscc"} <= by_code[role]
    assert "payment.record_dscc" not in by_code["police_operator"]
    assert "payment.record_police" in by_code["police_operator"]


# the staff receipt rule (ADR-X26) --------------------------------------------------------


def test_a_receipt_number_marks_an_invoice_paid_only_for_someone_who_may_take_that_money(
    actor, django_user_model, grant
):
    owner = make_person(actor, nid=fake_nid())

    def fresh():
        return invoices.create_invoice(
            actor=actor, kind=InvoiceKind.MANUAL, lines=[("TRANSFER", 1)], payer_person=owner
        )

    nothing = staff(django_user_model, grant, "application.create_counter")
    only_counter = staff(django_user_model, grant, "payment.record_counter")
    only_payee = staff(django_user_model, grant, "payment.record_dscc")
    both = staff(django_user_model, grant, "payment.record_counter", "payment.record_dscc")
    wrong_payee = staff(django_user_model, grant, "payment.record_counter", "payment.record_police")
    for user in (nothing, only_counter, only_payee, wrong_payee):
        inv = fresh()
        with pytest.raises(BusinessRuleError) as e:
            invoices.record_counter_payment(actor=user, invoice=inv, receipt_no="R-9")
        assert e.value.code == "PAYEE_OPERATOR_REQUIRED" and e.value.status_code == 403
        inv.refresh_from_db()
        assert inv.status == InvoiceStatus.UNPAID
    done = invoices.record_counter_payment(actor=both, invoice=fresh(), receipt_no="R-9")
    assert done.status == InvoiceStatus.PAID
    # the system (no user) still files an invoice paid, as billing does at submit
    assert invoices.record_counter_payment(
        actor=None, invoice=fresh(), receipt_no="S-1"
    ).status == (InvoiceStatus.PAID)


def test_a_malformed_id_filter_is_a_client_error_not_a_server_error(counter):
    """X2 audit: ``?application=not-an-id`` (also registration and payer) was a 500."""
    client = api(counter)
    for key in ("application", "registration", "payer"):
        r = client.get(f"{F}invoices/?{key}=not-an-id")
        assert r.status_code == 400, (key, r.status_code)


# X10.3 audit: an application without a vehicle ------------------------------------------


def test_a_zone_scoped_operator_sees_and_pays_the_fees_of_an_application_without_a_vehicle(
    actor, django_user_model, grant
):
    """A bought form, a draft and every licence application have no vehicle. Before the fix only a
    vehicle put an invoice in a zone, so a zone-scoped operator saw nothing and the counter could
    not take the fee (404). Its zone puts it in scope; an unzoned one is its creator's."""
    from apps.fleet.tests.factories import make_zone

    z1, z2 = make_zone("Z81", "ক১", "K1"), make_zone("Z82", "ক২", "K2")
    operator = staff(django_user_model, grant)
    grant(operator, *COUNTER, scope_type=ScopeType.OP_ZONE, scope_ids=[str(z1.pk)])
    owner = make_person(actor, nid=fake_nid())
    mine, (mine_inv,) = application_with_invoices(actor, owner, "FORM")
    theirs, (their_inv,) = application_with_invoices(actor, owner, "FORM")
    _, (unzoned_inv,) = application_with_invoices(actor, owner, "FORM")
    own_draft, (own_inv,) = application_with_invoices(actor, owner, "FORM")
    Application.objects.filter(pk=mine.pk).update(op_zone=z1)
    Application.objects.filter(pk=theirs.pk).update(op_zone=z2)
    Application.objects.filter(pk=own_draft.pk).update(created_by=operator)

    seen = numbers(api(operator).get(F + "invoices/"))
    assert mine_inv.invoice_no in seen and own_inv.invoice_no in seen
    assert their_inv.invoice_no not in seen  # another zone
    assert unzoned_inv.invoice_no not in seen  # another user's unzoned draft
    listed = numbers(api(operator).get(F + "invoices/", {"application": str(mine.pk)}))
    assert listed == {mine_inv.invoice_no}

    paid = api(operator).post(
        F + "payments/counter/",
        {"invoice_id": str(mine_inv.pk), "amount": str(mine_inv.total), "reference": "Z-1"},
        format="json",
    )
    assert paid.status_code == 201, paid.json()
    refused = api(operator).post(
        F + "payments/counter/",
        {"invoice_id": str(their_inv.pk), "amount": str(their_inv.total), "reference": "Z-2"},
        format="json",
    )
    assert refused.status_code == 404


def test_money_is_taken_only_in_the_zone_of_the_counter_right_not_of_the_revenue_page(
    actor, django_user_model, grant
):
    """A user who reads revenue everywhere but takes cash only in zone 1 cannot record a payment
    for zone 2: the scope of the right in use decides (rule 3)."""
    from apps.fleet.tests.factories import make_zone

    z1, z2 = make_zone("Z83", "ক৩", "K3"), make_zone("Z84", "ক৪", "K4")
    operator = staff(django_user_model, grant, "page.revenue")  # all zones
    grant(
        operator,
        "payment.record_counter",
        "payment.record_dscc",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[str(z1.pk)],
    )
    owner = make_person(actor, nid=fake_nid())
    near, (near_inv,) = application_with_invoices(actor, owner, "FORM")
    far, (far_inv,) = application_with_invoices(actor, owner, "FORM")
    Application.objects.filter(pk=near.pk).update(op_zone=z1)
    Application.objects.filter(pk=far.pk).update(op_zone=z2)
    assert far_inv.invoice_no in numbers(api(operator).get(F + "invoices/"))  # may read it

    def pay(inv, ref):
        body = {"invoice_id": str(inv.pk), "amount": str(inv.total), "reference": ref}
        return api(operator).post(F + "payments/counter/", body, format="json")

    assert pay(far_inv, "Z-3").status_code == 404
    far_inv.refresh_from_db()
    assert far_inv.status == InvoiceStatus.UNPAID
    assert pay(near_inv, "Z-4").status_code == 201


def test_one_paper_receipt_number_pays_one_invoice_only(actor, counter):
    """X10.3 audit: the same slip number could mark several invoices paid at the counter. Only the
    form fee was checked; now every counter payment of the same payee is."""
    owner = make_person(actor, nid=fake_nid())
    _, (first, second) = application_with_invoices(actor, owner, "REG_2P", "REG_2P")

    def pay(inv, ref):
        body = {"invoice_id": str(inv.pk), "amount": str(inv.total), "reference": ref}
        return api(counter).post(F + "payments/counter/", body, format="json")

    assert pay(first, "SLIP-77").status_code == 201
    again = pay(second, " SLIP-77 ")
    assert again.status_code == 422 and again.json()["code"] == "RECEIPT_NO_USED"
    second.refresh_from_db()
    assert second.status == InvoiceStatus.UNPAID
    assert pay(second, "SLIP-78").status_code == 201
