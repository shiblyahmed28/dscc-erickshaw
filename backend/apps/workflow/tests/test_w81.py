# ruff: noqa: F811
"""W8.1: services after registration — owner data change, vehicle/battery change (never the
chassis) and driver change. Each is its own application (own number, linked to the original
application via root_application), pays its service fee and ends with DSCC verification only (no
police, no CRO). A transfer (created by the P3.5 code) uses the same chain: see test_requests."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.models import VehicleBattery
from apps.person import services as person_services
from apps.person.models import DriverProfile
from apps.person.tests.factories import fake_nid
from apps.workflow import approvals, engine, forms, issuance
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import ApplicationType
from apps.workflow.models import Application, ApprovalPolicy
from apps.workflow.service_requests import create_service_request
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tracker import _state_text as tracker_text

pytestmark = pytest.mark.django_db
R_URL = "/api/v1/fleet/registrations/"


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


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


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
    app = request_for(
        issued,
        ApplicationType.OWNER_CHANGE,
        {"name_bn": "নতুন নাম", "name_en": "New Name"},
    )
    assert app.state == S.DRAFT
    assert app.type == ApplicationType.OWNER_CHANGE
    assert app.root_application_id == issued["original"].pk
    assert app.application_no.startswith("OWC-")
    inv = service_invoice(app, "OWNER_CHANGE")
    assert inv is not None and inv.status == "UNPAID"


def test_create_vehicle_change_battery(issued):
    app = create_service_request(
        actor=issued["world"].actor,
        type=ApplicationType.VEHICLE_CHANGE,
        registration=issued["reg"],
        data={
            "battery_type": "LIFEPO4",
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


def free_the_vehicle(issued):
    """The fixture's vehicle already has its day driver."""
    fleet_services.end_assignments(
        actor=issued["world"].actor, vehicle=issued["reg"].vehicle, reason="test"
    )


def test_a_taken_shift_is_refused_before_the_fee(issued):
    with pytest.raises(BusinessRuleError) as err:
        request_for(
            issued,
            ApplicationType.DRIVER_CHANGE,
            {"action": "ADD", "driver_person_id": str(a_driver(issued).pk), "shift": "DAY"},
        )
    assert err.value.code == "ASSIGNMENT_VEHICLE_SHIFT_TAKEN"


def test_create_driver_change_add(issued):
    free_the_vehicle(issued)
    driver = person_services.create_person(
        actor=issued["world"].actor,
        name_bn="ড্রাইভার এক",
        name_en="Driver One",
        nid="9991222233",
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
    assert app.application_no.startswith("DRC-")
    assert service_invoice(app, "DRIVER_CHANGE") is not None


# ------------------------------------------------------------------ NID is never changeable


def test_owner_change_does_not_change_nid(issued, person):
    owner = issued["owner"]
    before_hash = owner.nid_hash
    app = request_for(
        issued,
        ApplicationType.OWNER_CHANGE,
        # an NID sent with the change is ignored: it is never changeable
        {"name_bn": "নতুন নাম", "name_en": "New Name", "nid": "9990000424242"},
    )
    assert "9990000424242" not in str(app.form_data)
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    assert app.state == S.UNDER_DSCC_VERIFICATION
    officer = person("officer")
    verify_docs(app)
    approvals.approve(actor=officer, task=open_task(app, "officer"), comment="ok")
    app.refresh_from_db()
    assert app.state == S.COLLECTED
    assert app.decision == "APPROVED"
    owner.refresh_from_db()
    assert owner.nid_hash == before_hash
    assert owner.name_en == "New Name"


# ------------------------------------------------------------------ pay → DSCC verification → done


def test_owner_change_flow_ends_collected(issued, person):
    app = request_for(
        issued,
        ApplicationType.OWNER_CHANGE,
        {"name_bn": "নতুন নাম", "name_en": "New Name"},
    )
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    assert app.state == S.UNDER_DSCC_VERIFICATION
    task = open_task(app, "officer")
    assert task is not None
    officer = person("officer")
    verify_docs(app)
    approvals.approve(actor=officer, task=task, comment="verified")
    app.refresh_from_db()
    assert app.state == S.COLLECTED
    assert app.decision == "APPROVED"


# ------------------------------------------------------------------ regressions (check of W8.1)


def request_for(issued, type, data, **kwargs):
    if {"name_bn", "name_en"} & data.keys() and "files" not in kwargs:
        # a change of name carries its proof (W8 audit, D4)
        kwargs["files"] = {"name_proof": upload_for(issued["world"].actor).pk}
    return create_service_request(
        actor=issued["world"].actor,
        type=type,
        registration=issued["reg"],
        data=data,
        channel="COUNTER",
        **kwargs,
    )


def upload_for(user, purpose=FilePurpose.APPLICATION_DOC):
    row = File(
        purpose=purpose,
        bucket="t",
        object_key=f"t/{uuid4()}",
        original_name="nid.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="a" * 64,
        uploaded_by=user,
    )
    row.stamp(user)
    row.save()
    return row


def finish(issued, person, app, code):
    pay_invoice(issued["world"].actor, app, code)
    verify_docs(app)  # the officer marks the uploaded documents verified
    approvals.approve(
        actor=person("officer"),
        task=open_task(app, "officer"),
        comment="ok",
    )
    app.refresh_from_db()
    assert app.state == S.COLLECTED


_FRESH = object()


def a_driver(issued, nid=_FRESH, born=date(1990, 1, 1)):
    """A person to add as a driver. A fresh NID by default: a fixed one can equal a value that
    ``fake_nid`` hands out elsewhere in the same test (seen in a full parallel run, X1.1)."""
    return person_services.create_person(
        actor=issued["world"].actor,
        name_bn="নতুন চালক",
        name_en="New Driver",
        nid=fake_nid() if nid is _FRESH else nid,
        date_of_birth=born,
    )


def test_a_request_with_files_through_the_api(issued, person):
    free_the_vehicle(issued)
    officer = person("data_entry_operator")
    file = upload_for(officer)
    client = APIClient()
    client.force_authenticate(officer)
    url = f"/api/v1/fleet/registrations/{issued['reg'].pk}/service-requests/"
    made = client.post(
        url,
        {
            "type": "DRIVER_CHANGE",
            "payload": {
                "action": "ADD",
                "driver_person_id": str(a_driver(issued).pk),
                "shift": "FULL",
            },
            "files": {"nid_copy": str(file.pk)},
        },
        format="json",
    )
    assert made.status_code == 201, made.content
    app = Application.objects.get(pk=made.json()["id"])
    assert list(app.documents.values_list("file_id", flat=True)) == [file.pk]
    bad = client.post(url, {"type": "OWNER_CHANGE", "payload": ["x"]}, format="json")
    assert bad.status_code == 400


def test_an_unknown_document_or_another_users_file_is_refused(issued, person):
    free_the_vehicle(issued)
    other = upload_for(person("officer"))
    for files, code in (
        ({"nid_copy": other.pk}, "FILE_NOT_FOUND"),
        ({"nonsense": other.pk}, "REQUEST_DOCUMENT_UNKNOWN"),
    ):
        data = {
            "action": "ADD",
            "driver_person_id": str(a_driver(issued, nid=None).pk),
            "shift": "FULL",
        }
        with pytest.raises(BusinessRuleError) as err:
            request_for(issued, ApplicationType.DRIVER_CHANGE, data, files=files)
        assert err.value.code == code


def test_adding_a_new_driver_assigns_without_making_a_profile(issued, person):
    free_the_vehicle(issued)
    driver = a_driver(issued)
    assert not DriverProfile.objects.filter(person=driver).exists()
    app = request_for(
        issued,
        ApplicationType.DRIVER_CHANGE,
        {"action": "ADD", "driver_person_id": str(driver.pk), "shift": "FULL"},
    )
    finish(issued, person, app, "DRIVER_CHANGE")
    assert not DriverProfile.objects.filter(person=driver).exists()  # ADR-X89
    current = fleet_selectors.current_drivers(issued["reg"].vehicle, timezone.localdate())
    assert [a.driver_person_id for a in current] == [driver.pk]


@pytest.mark.parametrize(
    ("data", "code"),
    [
        ({"action": "ADD", "driver_person_id": "not-an-id", "shift": "FULL"}, "PERSON_NOT_FOUND"),
        ({"action": "REMOVE", "driver_person_id": None}, "DRIVER_CHANGE_NOT_ASSIGNED"),
    ],
)
def test_a_driver_change_that_cannot_work_is_refused_before_the_fee(issued, data, code):
    if data["driver_person_id"] is None:
        data = {**data, "driver_person_id": str(a_driver(issued).pk)}
    with pytest.raises(BusinessRuleError) as err:
        request_for(issued, ApplicationType.DRIVER_CHANGE, data)
    assert err.value.code == code
    assert not Application.objects.filter(type=ApplicationType.DRIVER_CHANGE).exists()


def test_an_under_age_driver_is_refused_before_the_fee(issued):
    child = a_driver(
        issued, born=timezone.localdate().replace(year=timezone.localdate().year - 10, day=1)
    )
    with pytest.raises(BusinessRuleError) as err:
        request_for(
            issued,
            ApplicationType.DRIVER_CHANGE,
            {"action": "ADD", "driver_person_id": str(child.pk), "shift": "FULL"},
        )
    assert err.value.code == "PERSON_TOO_YOUNG_DRIVER"


def test_battery_change_keeps_every_value_and_the_history_without_a_serial(issued, person):
    vehicle = issued["reg"].vehicle
    before = VehicleBattery.objects.filter(vehicle=vehicle).count()
    app = request_for(
        issued,
        ApplicationType.VEHICLE_CHANGE,
        {
            "battery_type": "LIFEPO4",
            "battery_count": "4",
            "capacity_ah": "100",
            "voltage_v": "48",
            "brand": "BrandX",
        },
    )
    finish(issued, person, app, "VEHICLE_CHANGE")
    assert VehicleBattery.objects.filter(vehicle=vehicle).count() == before + 1
    new = VehicleBattery.objects.get(vehicle=vehicle, removed_on__isnull=True).battery
    assert (new.type, new.count, new.brand, new.serial_no) == ("LIFEPO4", 4, "BrandX", "")
    assert (new.capacity_ah, new.voltage_v) == (Decimal("100.00"), Decimal("48.00"))


@pytest.mark.parametrize(
    "data",
    [
        {"battery_type": "LFP"},
        {"capacity_ah": "NaN"},
        {"capacity_ah": "-1"},
        {"voltage_v": "999999"},
        {"battery_count": "0"},
    ],
)
def test_bad_battery_values_are_refused(issued, data):
    with pytest.raises(BusinessRuleError) as err:
        request_for(issued, ApplicationType.VEHICLE_CHANGE, data)
    assert err.value.code == "VEHICLE_CHANGE_INVALID_BATTERY"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        ({"name_bn": "Latin Name"}, "OWNER_CHANGE_BANGLA_ONLY"),
        ({"name_en": "x" * 151}, "OWNER_CHANGE_INVALID_VALUE"),
        ({"name_en": ["a", "b"]}, "OWNER_CHANGE_INVALID_VALUE"),
    ],
)
def test_bad_owner_values_are_refused(issued, data, code):
    with pytest.raises(BusinessRuleError) as err:
        request_for(issued, ApplicationType.OWNER_CHANGE, data)
    assert err.value.code == code


def test_an_unpaid_request_blocks_a_second_one_and_is_not_listed_as_a_draft(issued, person):
    operator = person("data_entry_operator")
    app = create_service_request(
        actor=operator,
        type=ApplicationType.OWNER_CHANGE,
        registration=issued["reg"],
        data={"name_en": "First"},
        files={"name_proof": upload_for(operator).pk},  # D4: a new name needs proof
    )
    with pytest.raises(BusinessRuleError) as err:
        request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Second"})
    assert err.value.code == "REQUEST_OPEN_EXISTS"
    client = APIClient()
    client.force_authenticate(operator)
    drafts = client.get("/api/v1/workflow/drafts/").json()
    assert str(app.pk) not in [d["id"] for d in drafts]
    listed = client.get("/api/v1/workflow/applications/").json()["results"]
    assert str(app.pk) in [a["id"] for a in listed]
    assert tracker_text(app)["label"]["en"] == "Fee due"
    # its creator withdraws it by its id, which the drafts list does not show
    out = client.post(
        f"/api/v1/workflow/drafts/{app.pk}/withdraw/", {"reason": "wrong"}, format="json"
    )
    assert out.status_code == 200, out.content
    app.refresh_from_db()
    assert app.state == S.WITHDRAWN
    assert app.invoices.get().status == "CANCELLED"
    assert request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Second"})


def test_the_basic_details_of_an_unpaid_request_cannot_be_edited(issued):
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "First"})
    with pytest.raises(BusinessRuleError) as err:
        forms.update_basic(
            actor=issued["world"].actor,
            application=app,
            basic={"name_bn": "অন্য", "name_en": "Other", "mobile": "01700000000"},
        )
    assert err.value.code == "APPLICATION_NOT_DRAFT"


def test_a_driver_change_locks_the_person_before_the_vehicle(issued):
    """X11 I-02 (AGENTS.md rule 16): issuance locks person, then vehicle; the other order here
    could deadlock with it."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.workflow import service_requests

    free_the_vehicle(issued)
    driver = a_driver(issued)

    def order(work):
        with CaptureQueriesContext(connection) as seen:
            work()
        locks = [q["sql"] for q in seen.captured_queries if "FOR UPDATE" in q["sql"]]
        tables = [
            "person" if 'FROM "person_person"' in sql else "vehicle"
            for sql in locks
            if 'FROM "person_person"' in sql or 'FROM "fleet_vehicle"' in sql
        ]
        assert "vehicle" in tables
        return tables[0]

    actor, reg = issued["world"].actor, issued["reg"]
    change = {"action": "ADD", "driver_person_id": str(driver.pk), "shift": "DAY"}
    assert (
        order(lambda: service_requests._apply_driver_change(issued["original"], reg, actor, change))
        == "person"
    )
    free_the_vehicle(issued)
    assert (
        order(
            lambda: fleet_services.assign_driver(
                actor=actor, vehicle=reg.vehicle, driver_person_id=driver.pk, shift="NIGHT"
            )
        )
        == "person"
    )
