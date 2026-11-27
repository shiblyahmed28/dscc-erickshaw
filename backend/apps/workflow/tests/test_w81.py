# ruff: noqa: F811
"""W8.1: services after registration — owner data change, vehicle/battery change (never the
chassis) and driver change. Each is its own application (own number, linked to the original
application via root_application), pays its service fee and ends with DSCC verification only (no
police, no CRO). Ownership transfer stays on P3.5."""

from datetime import date
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.fleet import selectors as fleet_selectors
from apps.person import services as person_services
from apps.workflow import approvals, engine, issuance
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import ApplicationType
from apps.workflow.models import ApprovalPolicy
from apps.workflow.service_requests import create_service_request
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db, masters):
    from django.core.management import call_command

    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    owner = fleet_selectors.current_owner(reg.vehicle).person
    return {"reg": reg, "world": world, "owner": owner, "original": app}


def service_invoice(app, code):
    return app.invoices.filter(lines__code=code).order_by("-created_at").first()


def pay_invoice(world_actor, app, code):
    inv = service_invoice(app, code)
    assert inv is not None and inv.status == "UNPAID"
    inv.status = "PAID"
    inv.paid_at = timezone.now()
    inv.save(update_fields=["status", "paid_at", "updated_at"])
    engine.on_invoice_paid(inv)
    app.refresh_from_db()
    return app


# ------------------------------------------------------------------ policies and fees


def test_service_policies_are_seeded():
    for app_type in (
        ApplicationType.OWNER_CHANGE,
        ApplicationType.VEHICLE_CHANGE,
        ApplicationType.DRIVER_CHANGE,
    ):
        assert ApprovalPolicy.objects.filter(
            application_type=app_type, is_active=True, op_zone__isnull=True
        ).exists()


def test_service_fees_are_configured():
    from apps.finance import fees as finance_fees

    for code in ("OWNER_CHANGE", "VEHICLE_CHANGE", "DRIVER_CHANGE"):
        q = finance_fees.get_fee(code)
        assert q.amount == Decimal("500.00")


# ------------------------------------------------------------------ creating requests


def test_create_owner_change(issued):
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.OWNER_CHANGE,
        registration=issued["reg"],
        data={"name_bn": "নতুন নাম", "name_en": "New Name"},
        channel="COUNTER",
    )
    assert app.state == S.DRAFT
    assert app.type == ApplicationType.OWNER_CHANGE
    assert app.root_application_id == issued["original"].pk
    assert app.application_no.startswith("OWN-")
    inv = service_invoice(app, "OWNER_CHANGE")
    assert inv is not None and inv.status == "UNPAID"


def test_create_vehicle_change_battery(issued):
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.VEHICLE_CHANGE,
        registration=issued["reg"],
        data={
            "battery_type": "LFP",
            "capacity_ah": "50",
            "serial_no": "BATT-123",
            "brand": "BrandX",
        },
        channel="COUNTER",
    )
    assert app.state == S.DRAFT
    assert app.type == ApplicationType.VEHICLE_CHANGE
    assert app.application_no.startswith("VEH-")
    assert service_invoice(app, "VEHICLE_CHANGE") is not None


def test_create_driver_change_add(issued):
    driver = person_services.create_person(
        actor=issued["world"].actor,
        name_bn="ড্রাইভার এক",
        name_en="Driver One",
        nid="1111222233",
        date_of_birth=date(1990, 1, 1),
    )
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.DRIVER_CHANGE,
        registration=issued["reg"],
        data={"action": "ADD", "driver_person_id": str(driver.pk), "shift": "DAY"},
        channel="COUNTER",
    )
    assert app.state == S.DRAFT
    assert app.type == ApplicationType.DRIVER_CHANGE
    assert app.application_no.startswith("DRV-")
    assert service_invoice(app, "DRIVER_CHANGE") is not None


# ------------------------------------------------------------------ NID is never changeable


def test_owner_change_does_not_change_nid(issued, person):
    owner = issued["owner"]
    before_hash = owner.nid_hash
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.OWNER_CHANGE,
        registration=issued["reg"],
        data={"name_bn": "নতুন নাম", "name_en": "New Name"},
        channel="COUNTER",
    )
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    assert app.state == S.UNDER_DSCC_VERIFICATION
    officer = person("verification_officer")
    approvals.approve(actor=officer, task=open_task(app, "verification_officer"), comment="ok")
    app.refresh_from_db()
    assert app.state == S.COLLECTED
    assert app.decision == "APPROVED"
    owner.refresh_from_db()
    assert owner.nid_hash == before_hash
    assert owner.name_en == "New Name"


# ------------------------------------------------------------------ pay → DSCC verification → done


def test_owner_change_flow_ends_collected(issued, person):
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.OWNER_CHANGE,
        registration=issued["reg"],
        data={"name_bn": "নতুন নাম", "name_en": "New Name"},
        channel="COUNTER",
    )
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    assert app.state == S.UNDER_DSCC_VERIFICATION
    task = open_task(app, "verification_officer")
    assert task is not None
    officer = person("verification_officer")
    approvals.approve(actor=officer, task=task, comment="verified")
    app.refresh_from_db()
    assert app.state == S.COLLECTED
    assert app.decision == "APPROVED"
