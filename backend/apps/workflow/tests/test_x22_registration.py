# ruff: noqa: F811  (fixtures are imported and used by name)
"""X2.2: a driver is optional; a chassis and a garage are only picked; officers see the status."""

import pytest
from django.template.loader import render_to_string
from rest_framework.test import APIClient

from apps.fleet import chassis_services as cs
from apps.fleet import documents
from apps.fleet.models import DriverAssignment
from apps.fleet.tests.factories import make_garage
from apps.geo.enums import GarageStatus
from apps.workflow import issuance, services
from apps.workflow.models import Application

from .test_chassis_selection import a_chassis, pick, walk
from .test_engine import masters, person, world  # noqa: F401  (fixtures)
from .test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def test_a_counter_application_without_a_driver_goes_through_issuance(
    world, person, django_capture_on_commit_callbacks, object_store, monkeypatch
):
    shown: list[str] = []
    real = documents.pdf.render

    def spy(template, ctx, **kwargs):
        if template == "pdf/blue_book.html":
            shown.append(render_to_string(template, ctx))
        return real(template, ctx, **kwargs)

    monkeypatch.setattr(documents.pdf, "render", spy)
    app, _ = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        pick(a_chassis(world, "NODRV-1", "NODRV-M1")),
        drivers={"drivers": []},
    )
    assert app.state == "REGISTERED" and not DriverAssignment.objects.filter(vehicle=app.vehicle)
    with django_capture_on_commit_callbacks(execute=True):
        issuance.issue_registration(application_id=app.pk)
    snapshot = app.vehicle.registrations.get().blue_books.get().snapshot
    assert snapshot["drivers"] == []
    # X2.4: the Blue Book is Bangla only, so the old "চালক নেই · No driver" is now just the Bangla
    assert shown and "চালক নেই" in shown[0] and "No driver" not in shown[0]


def test_an_application_with_one_driver_still_works(world):
    app = world.fill(world.draft(), drivers={"drivers": [{"shift": "DAY", "who": "owner"}]})
    done = services.submit_application(actor=world.actor, application=app)
    assert DriverAssignment.objects.filter(vehicle=done.vehicle).count() == 1


def test_a_typed_chassis_is_refused_at_the_counter(world):
    typed = {"mode": "new", "vehicle": {"chassis_no": "TYPED-1", "motor_no": "TYPED-M1"}}
    app = world.draft()
    _, result = services.save_step(actor=world.actor, application=app, step="vehicle", data=typed)
    assert [e["code"] for e in result.errors] == ["CHASSIS_MASTER_REQUIRED"]
    assert Application.objects.get(pk=app.pk).form_data["vehicle"].get("vehicle") is None


def test_the_officer_search_shows_the_full_status(world, person):
    sold = cs.set_sale(
        actor=world.actor, chassis=a_chassis(world, "ST-1001", "STM-1001"), sale_code="CODE-9999"
    )
    unsold = a_chassis(world, "ST-1002", "STM-1002")
    cs.block_chassis(actor=world.actor, chassis=unsold, reason="seized")
    client = APIClient()
    client.force_authenticate(person("data_entry_operator"))
    rows = {
        r["chassis_no"]: r
        for r in client.get("/api/v1/workflow/wizard/chassis/", {"q": "ST100"}).json()["results"]
    }
    first, second = rows["ST1001"], rows["ST1002"]
    assert first["approval_status"] == "APPROVED" and first["sold"] is True
    assert first["registered"] is False and first["frozen"] is False and first["buyer"] is None
    assert second["frozen"] is True and second["sold"] is False and not second["selectable"]
    assert sold.claim_code_hash and "CODE-9999" not in str(rows)


def test_the_buyer_nid_shows_the_buyer_person_to_an_officer(world, person):
    from apps.person.tests.factories import fake_nid, make_person

    buyer = make_person(world.actor, nid=fake_nid(), name_en="BUYER ONE")
    chassis = a_chassis(world, "BY-1001", "BYM-1001")
    chassis.sold_to_nid_hash = buyer.nid_hash
    chassis.save()
    row = cs.lookup_for_application("BY1001")[0]
    assert row["sold"] is True and row["buyer"]["person_id"] == str(buyer.pk)


def test_the_counter_garage_picker_lists_free_places_and_the_status(world, person):
    full = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    from apps.fleet import services as fleet_services
    from apps.fleet.tests.factories import make_row_vehicle

    fleet_services.assign_garage(actor=world.actor, vehicle=make_row_vehicle(), garage_id=full.pk)
    roomy = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=3)
    pending = make_garage(world.ward, status=GarageStatus.PENDING, capacity=3)
    client = APIClient()
    client.force_authenticate(person("data_entry_operator"))
    rows = {r["id"]: r for r in client.get("/api/v1/workflow/wizard/garages/").json()}
    assert str(full.pk) not in rows and str(pending.pk) not in rows
    assert rows[str(roomy.pk)]["free_places"] == 3 and rows[str(roomy.pk)]["status"] == "APPROVED"


def test_the_staff_can_record_a_sale_and_the_response_never_returns_the_code(world, person):
    client = APIClient()
    client.force_authenticate(person("dscc_admin"))
    chassis = a_chassis(world, "SALE-1001", "SALEM-1001")
    r = client.patch(
        f"/api/v1/fleet/chassis/{chassis.pk}/",
        {"sale_code": "ABCD-1234", "buyer_nid": ""},
        format="json",
    )
    assert r.status_code == 200, r.json()
    assert r.json()["sold"] is True and "ABCD" not in str(r.json())
    short = client.patch(f"/api/v1/fleet/chassis/{chassis.pk}/", {"sale_code": "AB"}, format="json")
    assert short.status_code == 422 and short.json()["code"] == "SALE_CODE_INVALID"
    cleared = client.patch(f"/api/v1/fleet/chassis/{chassis.pk}/", {"sale_code": ""}, format="json")
    assert cleared.json()["sold"] is False


def test_the_shortest_sale_code_is_a_setting(world, person, admin_user):
    """X11 I-10: CHASSIS_SALE_CODE_MIN_LENGTH decides, not a number in the code."""
    from apps.core.settings_services import change_setting

    client = APIClient()
    client.force_authenticate(person("dscc_admin"))
    url = f"/api/v1/fleet/chassis/{a_chassis(world, 'SALE-1002', 'SALEM-1002').pk}/"
    assert client.patch(url, {"sale_code": "ABCD-1234"}, format="json").status_code == 200
    change_setting(actor=admin_user, key="CHASSIS_SALE_CODE_MIN_LENGTH", value=9)
    short = client.patch(url, {"sale_code": "ABCD-1234"}, format="json")  # 8 without the dash
    assert short.status_code == 422 and short.json()["code"] == "SALE_CODE_INVALID"
    assert "9" in short.json()["message_en"]
    assert client.patch(url, {"sale_code": "ABCD-12345"}, format="json").status_code == 200


def test_a_refused_sale_code_leaves_no_chassis_behind(world, person):
    """X2 audit: the chassis and its sale code are one write; a code that is refused (422) must
    not leave the chassis created."""
    from apps.fleet.models import ChassisMaster

    client = APIClient()
    client.force_authenticate(person("dscc_admin"))
    r = client.post(
        "/api/v1/fleet/chassis/",
        {
            "manufacturer": str(world.maker.pk),
            "chassis_no": "ATOM-1001",
            "motor_no": "ATOMM-1001",
            "seat_capacity": 4,
            "sale_code": "AB",
        },
        format="json",
    )
    assert r.status_code == 422 and r.json()["code"] == "SALE_CODE_INVALID", r.json()
    assert not ChassisMaster.objects.filter(chassis_no_raw__icontains="ATOM").exists()
    assert not ChassisMaster.objects.filter(chassis_no__icontains="ATOM").exists()
