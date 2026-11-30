# ruff: noqa: F811
"""Phase W8 audit (docs/reports/audit-phase-W8.md): one regression test per bug found."""

import pytest
from rest_framework.test import APIClient

from apps.core import events, rules
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices, payments
from apps.fleet import registration_services
from apps.fleet.enums import ChassisSource
from apps.person.models import OwnerProfile, Person
from apps.workflow import approvals, effects, open_requests, requests, service_requests
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import ApplicationType
from apps.workflow.tests.test_engine import masters, open_task, person, verify_docs, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import owner_of, set_mode
from apps.workflow.tests.test_w81 import (  # noqa: F401  (fixtures and helpers)
    fees,
    issued,
    pay_invoice,
    request_for,
    service_invoice,
    upload_for,
)

pytestmark = pytest.mark.django_db
BATTERY = {"battery_type": "LIFEPO4"}
ADDRESS = {"present_address": "নতুন ঠিকানা"}


def transfer(issued, buyer):
    actor = issued["world"].actor
    return requests.create_request(
        actor=actor,
        type="TRANSFER",
        registration=issued["reg"],
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(upload_for(actor).pk)},
    )


def apply_transfer(issued, person, buyer):
    app = transfer(issued, buyer)
    pay_invoice(issued["world"].actor, app, "TRANSFER")
    approve(person, app)
    effects.apply_effect(application_id=app.pk)  # in a server: the application.approved task
    app.refresh_from_db()
    issued["reg"].refresh_from_db()
    return app


def subscribed(code, handler, payload):
    """The handler is registered for the event; run it as the worker would."""
    assert any(key.endswith(handler.__name__) for key in events.subscribers_of(code))
    handler(code=code, payload=payload, log_id=0)


def approve(person, app):
    verify_docs(app)
    return approvals.approve(
        actor=person("verification_officer"), task=open_task(app, "verification_officer")
    )


def failed_gates(person, app) -> list[str]:
    with pytest.raises(BusinessRuleError) as err:
        approve(person, app)
    assert err.value.code == "GATE_FAILED"
    return err.value.data["gates"]


# ------------------------------------------------------------------ W8.1 B1: the wrong owner


def test_a_paid_request_of_the_old_owner_is_never_applied_to_the_new_one(issued, person):
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Seller Renamed"})
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    buyer = owner_of(issued["world"], "b1")
    apply_transfer(issued, person, buyer)
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION  # it holds money: an officer rejects it
    assert "REQUEST_OWNER_UNCHANGED" in failed_gates(person, app)
    with pytest.raises(BusinessRuleError) as err:  # the same rule where the change is applied
        service_requests.apply_service_effect(application_id=app.pk)
    assert err.value.code == "REQUEST_OWNER_CHANGED"
    buyer.refresh_from_db()
    assert buyer.name_en == "OWNER"


def test_a_transfer_withdraws_the_old_owners_unpaid_requests(issued, person):
    seller = issued["owner"]
    unpaid = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    invoice = service_invoice(unpaid, "VEHICLE_CHANGE")
    apply_transfer(issued, person, owner_of(issued["world"], "b2"))
    subscribed(
        "registration.transferred",
        open_requests.on_registration_transferred,
        {"registration_id": str(issued["reg"].pk), "from_person_id": str(seller.pk)},
    )
    unpaid.refresh_from_db()
    invoice.refresh_from_db()
    assert unpaid.state == S.WITHDRAWN and invoice.status == "CANCELLED"


# ------------------------------------------------------------------ W8.1 B2: a reversed payment


def test_a_reversed_service_fee_stops_the_approval(issued, person):
    actor = issued["world"].actor
    app = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    invoice = service_invoice(app, "VEHICLE_CHANGE")
    invoices.record_counter_payment(actor=actor, invoice=invoice, receipt_no="R-W8-1")
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION
    payment = invoice.payments.get(status="SUCCESS")
    finance = person("super_admin")  # a reversal needs an operator of the payee
    payments.reverse_payment(actor=finance, payment_id=payment.pk, reason="bounced")
    app.refresh_from_db()
    assert "FEE_PAID" in failed_gates(person, app)


# ------------------------------------------------------------------ W8.1 B4, B5, B8: transfers


def test_the_new_owner_gets_an_owner_profile(issued, person):
    buyer = owner_of(issued["world"], "b8")
    OwnerProfile.objects.filter(person=buyer).delete()  # a portal buyer typically has none
    app = apply_transfer(issued, person, Person.objects.get(pk=buyer.pk))
    assert app.state == S.COLLECTED
    assert OwnerProfile.objects.filter(person_id=buyer.pk).exists()


def test_a_transfer_that_could_not_be_applied_is_refused_before_the_approval(issued, person):
    buyer = owner_of(issued["world"], "b5")
    app = transfer(issued, buyer)
    pay_invoice(issued["world"].actor, app, "TRANSFER")
    limit = rules.nid_limit().limit
    profile = buyer.owner_profile
    profile.declared_regs_other_cc = limit  # the buyer reached the limit in the meantime
    profile.save()
    set_mode("BLOCK", limit=limit)
    assert "TRANSFER_ALLOWED" in failed_gates(person, app)
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION  # it can still be rejected


@pytest.mark.parametrize("kind", ["VEHICLE_CHANGE", "TRANSFER"])
def test_no_request_is_approved_on_a_cancelled_registration(issued, person, kind):
    if kind == "TRANSFER":
        app = transfer(issued, owner_of(issued["world"], "b5c"))
    else:
        app = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    pay_invoice(issued["world"].actor, app, kind)
    registration_services.cancel_registration(
        actor=issued["world"].actor, registration=issued["reg"], reason="scrapped"
    )
    assert "REGISTRATION_LIVE" in failed_gates(person, app)


# ------------------------------------------------------------------ W8.1 B6 / W8.2 B3: cancelling


def test_cancelling_a_registration_withdraws_its_unpaid_requests_only(issued):
    actor = issued["world"].actor
    unpaid = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    paid = request_for(issued, ApplicationType.OWNER_CHANGE, ADDRESS)
    pay_invoice(actor, paid, "OWNER_CHANGE")
    registration_services.cancel_registration(
        actor=actor, registration=issued["reg"], reason="scrapped"
    )
    subscribed(
        "registration.cancelled",
        open_requests.on_registration_cancelled,
        {"registration_id": str(issued["reg"].pk)},
    )
    unpaid.refresh_from_db()
    paid.refresh_from_db()
    assert unpaid.state == S.WITHDRAWN
    assert service_invoice(unpaid, "VEHICLE_CHANGE").status == "CANCELLED"
    assert paid.state == S.UNDER_DSCC_VERIFICATION  # money is never dropped by a job


def test_a_cancellation_ends_done(issued, person):
    app = requests.create_request(
        actor=issued["world"].actor, type="CANCEL", registration=issued["reg"],
        data={"reason": "vehicle scrapped"},
    )  # fmt: skip
    for role in ("officer", "cro"):
        approvals.approve(actor=person(role), task=open_task(app, role))
    effects.apply_effect(application_id=app.pk)
    app.refresh_from_db()
    assert app.state == S.COLLECTED


# ------------------------------------------------------------------ D4: the proof of a new name


def test_a_new_name_needs_proof_before_any_fee(issued):
    with pytest.raises(BusinessRuleError) as err:
        request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "No Proof"}, files={})
    assert err.value.code == "OWNER_CHANGE_NAME_PROOF_REQUIRED"
    assert request_for(issued, ApplicationType.OWNER_CHANGE, ADDRESS)  # an address needs none


def test_the_proof_must_be_marked_verified(issued, person):
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Proved"})
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    with pytest.raises(BusinessRuleError) as err:
        approvals.approve(
            actor=person("verification_officer"), task=open_task(app, "verification_officer")
        )
    assert err.value.data["gates"] == ["NAME_PROOF_VERIFIED"]
    approve(person, app)
    app.refresh_from_db()
    assert app.state == S.COLLECTED


# ------------------------------------------------------------------ W8.1 B14: no chassis question


def test_a_service_request_never_asks_the_chassis_question(issued, person):
    vehicle = issued["reg"].vehicle
    type(vehicle).objects.filter(pk=vehicle.pk).update(
        chassis_source=ChassisSource.MANUAL, chassis_master=None
    )
    app = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    pay_invoice(issued["world"].actor, app, "VEHICLE_CHANGE")
    approve(person, app)
    app.refresh_from_db()
    assert app.state == S.COLLECTED


# ------------------------------------------------------------------ B7: scoped by its own right


def test_a_transfer_or_cancellation_is_scoped_by_its_own_permission(issued, django_user_model):
    """Sees every zone's vehicles through one role, may start requests only in another zone."""
    from apps.fleet.tests.factories import make_zone
    from apps.iam import access
    from apps.iam.enums import ScopeType
    from apps.iam.models import Permission, Role, UserRole
    from apps.iam.testing import user_kwargs_for_role

    reg = issued["reg"]
    elsewhere = make_zone("Z8", "ঘ", "GHA")
    user = django_user_model.objects.create_user(
        "split2@dscc.local", "pw-12345-test", user_type="STAFF", **user_kwargs_for_role("officer")
    )
    for code, scope, ids in (
        ("report_viewer", ScopeType.ALL, []),
        ("officer", ScopeType.OP_ZONE, [elsewhere.pk]),
    ):
        UserRole.objects.create(
            user=user, role=Role.objects.get(code=code), scope_type=scope, scope_ids=ids
        )
    Role.objects.get(code="report_viewer").permissions.add(
        Permission.objects.get(code="page.vehicles")
    )
    access.bump_user_version(user.pk)
    client = APIClient()
    client.force_authenticate(user)
    base = f"/api/v1/fleet/registrations/{reg.pk}/"
    assert client.get(base).status_code == 200  # seen through the all-zones role
    for body in (
        {"type": "CANCEL", "reason": "not my zone"},
        {"type": "TRANSFER", "new_owner_id": str(owner_of(issued["world"], "b7").pk)},
    ):
        assert client.post(f"{base}requests/", body, format="json").status_code == 404
    assert not reg.status_history.filter(to_status="CANCELLED").exists()


# ------------------------------------------------------------------ B10: nothing about the buyer


@pytest.mark.parametrize("reason", ["unknown", "over_limit"])
def test_the_portal_gives_one_neutral_refusal_for_a_buyer(issued, reason):
    from apps.citizen import services as citizen_services

    if reason == "over_limit":
        buyer = owner_of(issued["world"], "b10")
        limit = rules.nid_limit().limit
        buyer.owner_profile.declared_regs_other_cc = limit
        buyer.owner_profile.save()
        set_mode("BLOCK", limit=limit)
        code, data = "NID_LIMIT_EXCEEDED", {"new_owner_id": str(buyer.pk)}
    else:
        code, data = "TRANSFER_NEW_OWNER_NOT_FOUND", {"new_owner_nid": "9990001112223"}
    actor = issued["world"].actor
    data["consent_file_id"] = str(upload_for(actor).pk)
    with pytest.raises(BusinessRuleError) as officer:  # an officer is told why
        requests.create_request(
            actor=actor, type="TRANSFER", registration=issued["reg"], data=dict(data)
        )
    assert officer.value.code == code
    with pytest.raises(BusinessRuleError) as citizen:
        citizen_services.registration_request(
            user=actor, registration=issued["reg"], type="TRANSFER", data=dict(data)
        )
    assert citizen.value.code == "TRANSFER_NEW_OWNER_REFUSED" and not citizen.value.data


# ------------------------------------------------------------------ D2, B17, B18


def test_both_counter_roles_reach_the_services():
    from apps.iam.registry import DEFAULT_ROLES

    need = {"page.vehicles", "application.create_counter"}
    granted = {r.code: set(r.permissions) for r in DEFAULT_ROLES}
    assert need <= granted["officer"] and need <= granted["data_entry_operator"]


def test_a_service_request_has_no_form_1(issued):
    from apps.workflow import form1

    app = request_for(issued, ApplicationType.VEHICLE_CHANGE, BATTERY)
    with pytest.raises(BusinessRuleError) as err:
        form1.ensure(app, actor=issued["world"].actor)
    assert err.value.code == "FORM1_NOT_FOR_THIS_REQUEST"
