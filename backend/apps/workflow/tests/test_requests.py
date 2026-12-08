# ruff: noqa: F811
"""P3.5: transfer, duplicate plate, duplicate Blue Book and cancel: creation and effects. Since
W8.1 a transfer is a service: its fee, then DSCC verification only."""

from datetime import date, timedelta

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.compliance.models import AnnualCycle
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog, File
from apps.finance import invoices
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import QrToken, Registration, VehicleOwnership
from apps.workflow import approvals, effects, issuance, requests
from apps.workflow.models import Application, ApprovalPolicy
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_limits import owner_of, register, set_mode

pytestmark = pytest.mark.django_db


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    issuance.regenerate_documents(registration=reg)
    return {"reg": reg, "world": world, "owner": fleet_selectors.current_owner(reg.vehicle).person}


def upload(actor) -> File:
    n = File.objects.count() + 1
    return File.objects.create(
        bucket="b", object_key=f"r/{n}.pdf", original_name="c.pdf", mime_type="application/pdf",
        size_bytes=1, sha256="0" * 64, purpose="APPLICATION_DOC", uploaded_by=actor,
    )  # fmt: skip


@pytest.fixture
def priced(issued):
    """The fee table, seeded once the vehicle is registered (the transfer fee is charged)."""
    call_command("seed_fees", verbosity=0)


def pay_fee(app):
    """Pay the request's service fee: the finance paid hook opens the next step."""
    invoice = app.invoices.get(status="UNPAID")
    invoices.mock_pay(actor=app.created_by, invoice_id=invoice.pk)
    app.refresh_from_db()


def walk(app, person, callbacks, *, roles):
    """Approve every step of a short chain with one user per role."""
    verify_docs(app)
    with callbacks(execute=True):
        for role in roles:
            approvals.approve(actor=person(role), task=open_task(app, role))
    app.refresh_from_db()


# ------------------------------------------------------------------ creation


def test_a_request_needs_a_live_registration_and_blocks_a_second_open_one(issued, person):
    reg, actor = issued["reg"], issued["world"].actor
    first = requests.create_request(
        actor=actor, type="CANCEL", registration=reg, data={"reason": "Sold abroad"}
    )
    assert first.state == "UNDER_DSCC_VERIFICATION" and first.registration_id == reg.pk
    assert first.applicant_person == issued["owner"] and first.op_zone == reg.op_zone
    assert first.approval_tasks.filter(status="PENDING").exists()  # the seeded chain started
    with pytest.raises(BusinessRuleError) as e:
        requests.create_request(actor=actor, type="CANCEL", registration=reg, data={"reason": "x"})
    assert e.value.code == "REQUEST_OPEN_EXISTS"
    with pytest.raises(BusinessRuleError) as bad:
        requests.create_request(actor=actor, type="NEW", registration=reg, data={})
    assert bad.value.code == "REQUEST_TYPE_INVALID"
    Registration.objects.filter(pk=reg.pk).update(status="CANCELLED")
    with pytest.raises(BusinessRuleError) as dead:
        requests.create_request(
            actor=actor,
            type="DUPLICATE_PLATE",
            registration=reg,
            data={"reason": "LOST", "gd_number": "GD-1"},
        )
    assert dead.value.code == "REGISTRATION_NOT_LIVE"


def test_duplicate_and_cancel_validate_their_reasons_and_flag_a_fee_dsccs_has_not_set(issued):
    reg, actor = issued["reg"], issued["world"].actor
    with pytest.raises(BusinessRuleError) as e:
        requests.create_request(
            actor=actor, type="DUPLICATE_PLATE", registration=reg, data={"reason": "stolen"}
        )
    assert e.value.code == "REQUEST_REASON_INVALID"
    with pytest.raises(BusinessRuleError) as empty:
        requests.create_request(actor=actor, type="CANCEL", registration=reg, data={"reason": " "})
    assert empty.value.code == "REQUEST_REASON_REQUIRED"
    for kind in ("DUPLICATE_PLATE", "DUPLICATE_BLUE_BOOK"):
        with pytest.raises(BusinessRuleError) as no_gd:
            requests.create_request(
                actor=actor, type=kind, registration=reg, data={"reason": "LOST", "gd_number": " "}
            )
        assert no_gd.value.code == "REQUEST_GD_REQUIRED"
    dup = requests.create_request(
        actor=actor,
        type="DUPLICATE_BLUE_BOOK",
        registration=reg,
        data={"reason": "lost", "gd_number": "GD-123"},
    )
    assert dup.form_data["request"] == {"reason": "LOST", "gd_number": "GD-123"}
    assert "FEE_PENDING_DSCC" in dup.flags  # no active fee is configured: continue, but say so


def test_transfer_validates_the_new_owner_the_consent_and_the_limit(issued, person):
    reg, actor = issued["reg"], issued["world"].actor
    buyer = owner_of(issued["world"], "buyer")
    consent = upload(actor)
    with pytest.raises(BusinessRuleError) as none:
        requests.create_request(actor=actor, type="TRANSFER", registration=reg, data={})
    assert none.value.code == "TRANSFER_NEW_OWNER_REQUIRED"
    with pytest.raises(BusinessRuleError) as same:
        requests.create_request(
            actor=actor, type="TRANSFER", registration=reg,
            data={"new_owner_id": str(issued["owner"].pk), "consent_file_id": str(consent.pk)},
        )  # fmt: skip
    assert same.value.code == "OWNERSHIP_SAME_OWNER"
    with pytest.raises(BusinessRuleError) as no_consent:
        requests.create_request(
            actor=actor, type="TRANSFER", registration=reg, data={"new_owner_id": str(buyer.pk)}
        )
    assert no_consent.value.code == "TRANSFER_CONSENT_REQUIRED"
    for _ in range(5):
        register(buyer, issued["world"].zone)
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as blocked:  # the buyer is at the limit
        requests.create_request(
            actor=actor, type="TRANSFER", registration=reg,
            data={"new_owner_id": str(buyer.pk), "consent_file_id": str(consent.pk)},
        )  # fmt: skip
    assert (
        blocked.value.code == "NID_LIMIT_EXCEEDED"
        and blocked.value.data["breakdown"]["registered"] == 5
    )
    set_mode("WARN")
    app = requests.create_request(
        actor=actor, type="TRANSFER", registration=reg,
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(consent.pk)},
    )  # fmt: skip
    assert app.applicant_person == buyer and "OVER_NID_LIMIT" in app.flags
    assert app.documents.get().doc_type == "OWNERSHIP_PROOF"
    assert "nid_limit.flagged" in EventLog.objects.values_list("code", flat=True)


# ------------------------------------------------------------------ effects


@pytest.mark.usefixtures("priced")
def test_transfer_moves_the_ownership_keeps_the_plate_and_reissues_the_blue_book(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor = issued["reg"], issued["world"].actor
    old_owner, buyer = issued["owner"], owner_of(issued["world"], "buyer2")
    token_before = QrToken.objects.get(registration=reg)
    book_before = reg.blue_books.get()
    app = requests.create_request(
        actor=actor, type="TRANSFER", registration=reg,
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(upload(actor).pk)},
    )  # fmt: skip
    pay_fee(app)
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer"])
    assert app.state == "REGISTERED"
    result = effects.apply_effect(application_id=app.pk)
    assert result.pk == reg.pk
    app.refresh_from_db()
    reg.refresh_from_db()
    # applied is done: there is no handover that could end a transfer (W8 audit B4)
    assert app.state == "COLLECTED" and reg.owner_person == buyer
    assert reg.registration_no and QrToken.objects.get(registration=reg).pk == token_before.pk
    rows = list(VehicleOwnership.objects.filter(vehicle=reg.vehicle).order_by("created_at"))
    assert [r.person_id for r in rows] == [old_owner.pk, buyer.pk]
    assert rows[1].acquired_by == "TRANSFER" and rows[1].application_id == app.pk
    assert fleet_selectors.current_owner(reg.vehicle).person == buyer
    # the old owner's period is over (empty when it began the same day) and ends where the new
    # one starts; only the new one is open
    old_period, new_period = rows[0].period, rows[1].period
    assert old_period.isempty or old_period.upper == new_period.lower
    assert new_period.upper_inf and not old_period.upper_inf
    book_before.refresh_from_db()
    new_book = reg.blue_books.get(superseded_by__isnull=True)
    assert (
        book_before.superseded_by == new_book and new_book.blue_book_no != book_before.blue_book_no
    )
    assert new_book.snapshot["owner"]["name_en"] == buyer.name_en
    assert "registration.transferred" in EventLog.objects.values_list("code", flat=True)
    again = effects.apply_effect(application_id=app.pk)  # idempotent
    assert again.pk == reg.pk and reg.blue_books.count() == 2


@pytest.mark.usefixtures("priced")
def test_a_driver_who_was_the_old_owner_stops_driving_for_the_new_owner(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor = issued["reg"], issued["world"].actor
    old_owner = issued["owner"]
    from apps.fleet import services as fleet_services
    from apps.person import services as person_services

    # make the owner drive the night shift (free one shift first), next to the day driver
    night = [d for d in fleet_selectors.current_drivers(reg.vehicle) if d.shift != "DAY"]
    for assignment in night:
        fleet_services.end_assignment(actor=actor, assignment=assignment, reason="test")
    person_services.ensure_driver_profile(actor=actor, person=old_owner)
    fleet_services.assign_driver(
        actor=actor, vehicle=reg.vehicle, driver_person_id=old_owner.pk, shift="NIGHT"
    )
    drivers = fleet_selectors.current_drivers(reg.vehicle)
    owner_drives = any(d.driver_person_id == old_owner.pk for d in drivers)
    others = [d.driver_person_id for d in drivers if d.driver_person_id != old_owner.pk]
    buyer = owner_of(issued["world"], "buyer3")
    app = requests.create_request(
        actor=actor, type="TRANSFER", registration=reg,
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(upload(actor).pk)},
    )  # fmt: skip
    pay_fee(app)
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer"])
    effects.apply_effect(application_id=app.pk)
    after = {d.driver_person_id for d in fleet_selectors.current_drivers(reg.vehicle)}
    assert old_owner.pk not in after and set(others) <= after
    assert owner_drives and others  # the fixture has the owner and one more driver


@pytest.mark.usefixtures("priced")
def test_a_transfer_whose_buyer_reached_the_limit_meanwhile_fails_safely(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor = issued["reg"], issued["world"].actor
    buyer = owner_of(issued["world"], "buyer4")
    app = requests.create_request(
        actor=actor, type="TRANSFER", registration=reg,
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(upload(actor).pk)},
    )  # fmt: skip
    pay_fee(app)
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer"])
    for _ in range(5):
        register(buyer, issued["world"].zone)  # five registrations appeared after the approval
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as e:
        effects.apply_effect(application_id=app.pk)
    assert e.value.code == "NID_LIMIT_EXCEEDED"
    assert effects.effect_for_application(app.pk) is None
    app.refresh_from_db()
    reg.refresh_from_db()
    assert app.state == "REGISTERED" and reg.owner_person == issued["owner"]
    assert VehicleOwnership.objects.filter(vehicle=reg.vehicle).count() == 1
    assert "issuance.failed" in EventLog.objects.values_list("code", flat=True)


def test_duplicate_plate_keeps_the_number_and_replaces_the_qr(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor = issued["reg"], issued["world"].actor
    old = QrToken.objects.get(registration=reg)
    app = requests.create_request(
        actor=actor,
        type="DUPLICATE_PLATE",
        registration=reg,
        data={"reason": "LOST", "gd_number": "GD-1"},
    )
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer"])
    effects.apply_effect(application_id=app.pk)
    old.refresh_from_db()
    reg.refresh_from_db()
    assert (
        old.revoked_at
        and QrToken.objects.filter(registration=reg, revoked_at__isnull=True).count() == 1
    )
    assert reg.plate_no_en.endswith("-00001")
    assert Application.objects.get(pk=app.pk).state == "READY_FOR_COLLECTION"
    assert "registration.documents_needed" in EventLog.objects.values_list("code", flat=True)


def test_duplicate_blue_book_issues_a_new_number_and_supersedes_the_old(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor = issued["reg"], issued["world"].actor
    old = reg.blue_books.get()
    app = requests.create_request(
        actor=actor, type="DUPLICATE_BLUE_BOOK", registration=reg, data={"reason": "DAMAGED"}
    )
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer"])
    effects.apply_effect(application_id=app.pk)
    old.refresh_from_db()
    new = reg.blue_books.get(superseded_by__isnull=True)
    assert old.superseded_by == new and new.blue_book_no != old.blue_book_no
    assert (
        QrToken.objects.filter(registration=reg, revoked_at__isnull=True).count() == 1
    )  # unchanged


def test_cancel_closes_everything_and_the_serial_is_never_reused(
    issued, person, django_capture_on_commit_callbacks
):
    reg, actor, world = issued["reg"], issued["world"].actor, issued["world"]
    AnnualCycle.objects.create(
        registration=reg, cycle_no=2, period_start=date.today() + timedelta(days=365),
        period_end=date.today() + timedelta(days=729), status="UPCOMING",
    )  # fmt: skip
    app = requests.create_request(
        actor=actor, type="CANCEL", registration=reg, data={"reason": "Vehicle scrapped"}
    )
    walk(app, person, django_capture_on_commit_callbacks, roles=["officer", "cro"])
    effects.apply_effect(application_id=app.pk)
    reg.refresh_from_db()
    assert reg.status == "CANCELLED" and reg.status_reason == "Vehicle scrapped"
    assert [h.to_status for h in reg.status_history.order_by("at")] == ["ACTIVE", "CANCELLED"]
    assert not QrToken.objects.filter(registration=reg, revoked_at__isnull=True).exists()
    reg.vehicle.refresh_from_db()
    assert reg.vehicle.status == "CANCELLED" and fleet_selectors.current_drivers(reg.vehicle) == []
    assert AnnualCycle.objects.get(registration=reg, cycle_no=2).status == "WAIVED"
    assert AnnualCycle.objects.get(registration=reg, cycle_no=1).status != "WAIVED"
    token = QrToken.objects.get(registration=reg)
    assert token.revoked_at is not None  # the cancelled registration's QR no longer resolves
    # the next vehicle in the zone gets serial 2, not the cancelled 1
    nxt, _ = approved(world, person, django_capture_on_commit_callbacks)
    assert issuance.issue_registration(application_id=nxt.pk).plate_serial == 2
    assert "registration.cancelled" in EventLog.objects.values_list("code", flat=True)


# ------------------------------------------------------------------ API


def test_the_officer_starts_a_request_with_the_permission_of_its_type(issued, person):
    reg = issued["reg"]
    url = f"/api/v1/fleet/registrations/{reg.pk}/requests/"
    officer = api(person("officer"))
    out = officer.post(
        url, {"type": "DUPLICATE_PLATE", "reason": "LOST", "gd_number": "GD-1"}, format="json"
    )
    # W5.1: a request has its own number series, linked to the original application
    assert out.status_code == 201 and out.json()["application_no"].startswith("DPL-")
    assert (
        officer.post(
            url, {"type": "DUPLICATE_PLATE", "reason": "LOST", "gd_number": "GD-1"}, format="json"
        ).status_code
        == 422
    )
    assert officer.post(url, {"type": "CANCEL", "reason": "gone"}, format="json").status_code == 201
    approver = api(person("cro"))  # reads registrations but may not request a duplicate
    assert (
        approver.post(
            url,
            {"type": "DUPLICATE_BLUE_BOOK", "reason": "LOST", "gd_number": "GD-1"},
            format="json",
        ).status_code
        == 403
    )
    assert officer.post(url, {"type": "NEW"}, format="json").status_code == 400


def test_the_citizen_starts_requests_only_for_their_own_vehicle(issued, django_user_model, person):
    reg = issued["reg"]
    mine = django_user_model.objects.create_user(
        "own@example.com", None, user_type="CITIZEN", person=issued["owner"]
    )
    stranger = django_user_model.objects.create_user("x@example.com", None, user_type="CITIZEN")
    url = f"/api/v1/citizen/vehicles/{reg.vehicle_id}/requests/"
    out = api(mine).post(url, {"type": "CANCEL", "reason": "Scrapped"}, format="json")
    assert out.status_code == 201
    app = Application.objects.get(pk=out.json()["id"])
    assert app.channel == "ONLINE" and app.registration_id == reg.pk
    assert (
        api(stranger).post(url, {"type": "CANCEL", "reason": "x"}, format="json").status_code == 404
    )
    assert api().post(url, {"type": "CANCEL", "reason": "x"}, format="json").status_code in (
        401,
        403,
    )


# ------------------------------------------------------------------ W8.1: transfer is a service


def transfer_to(issued, buyer):
    actor = issued["world"].actor
    return requests.create_request(
        actor=actor, type="TRANSFER", registration=issued["reg"],
        data={"new_owner_id": str(buyer.pk), "consent_file_id": str(upload(actor).pk)},
    )  # fmt: skip


@pytest.mark.usefixtures("priced")
def test_a_transfer_charges_its_fee_before_dscc_sees_it_and_has_no_cro_step(issued):
    app = transfer_to(issued, owner_of(issued["world"], "buyer5"))
    invoice = app.invoices.get()
    assert [str(line.code) for line in invoice.lines.all()] == ["TRANSFER"]
    assert str(invoice.total) == "575.00" and invoice.status == "UNPAID"  # 500 + 15 % VAT
    assert "FEE_PENDING_DSCC" not in app.flags
    assert app.state == "DRAFT" and not app.approval_tasks.exists()
    pay_fee(app)
    assert app.state == "UNDER_DSCC_VERIFICATION"
    steps = [
        (s.code, s.role.code if s.role else None) for s in app.workflow_steps.order_by("step_no")
    ]
    assert steps == [("SERVICE_FEE", None), ("VERIFICATION", "officer")]


@pytest.mark.usefixtures("priced")
def test_the_consent_must_be_verified_before_a_transfer_is_approved(issued, person):
    app = transfer_to(issued, owner_of(issued["world"], "buyer6"))
    pay_fee(app)
    officer = person("officer")
    with pytest.raises(BusinessRuleError):
        approvals.approve(actor=officer, task=open_task(app, "officer"))
    verify_docs(app)
    approvals.approve(actor=officer, task=open_task(app, "officer"))
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_seeding_replaces_the_old_two_officer_transfer_chain():
    current = ApprovalPolicy.objects.get(
        application_type="TRANSFER", is_active=True, op_zone__isnull=True
    )
    current.steps.all().delete()
    current.is_active = True
    current.save()
    old_version = current.version
    call_command("seed_policies", verbosity=0)
    new = ApprovalPolicy.objects.get(
        application_type="TRANSFER", is_active=True, op_zone__isnull=True
    )
    assert new.version == old_version + 1
    assert [s.code for s in new.steps.order_by("step_no")] == ["SERVICE_FEE", "VERIFICATION"]
    current.refresh_from_db()
    assert current.is_active is False
    call_command("seed_policies", verbosity=0)  # safe to run again
    assert ApprovalPolicy.objects.filter(application_type="TRANSFER", is_active=True).count() == 1


@pytest.mark.parametrize("touched", [False, True])
def test_seed_fees_prices_the_pending_transfer_fee_only_if_nobody_edited_it(
    touched, django_user_model
):
    from apps.finance.management.commands.seed_fees import PENDING_BN
    from apps.finance.models import FeeType

    call_command("seed_fees", verbosity=0)
    row = FeeType.objects.get(code="TRANSFER")
    editor = None
    if touched:
        editor = django_user_model.objects.create_user("e@dscc.local", "pw-12345-test")
    FeeType.objects.filter(pk=row.pk).update(
        amount=0, is_active=False, note_bn=PENDING_BN, updated_by=editor
    )
    call_command("seed_fees", verbosity=0)
    row.refresh_from_db()
    assert (str(row.amount), row.is_active) == (("0.00", False) if touched else ("500.00", True))
