# ruff: noqa: F811  (fixtures are imported and used by name)
"""X1.2 garage integrity: G4-1 … G4-5 and the APPROVED gate."""

import threading
import time
import uuid
from datetime import date, timedelta
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.db import connection, transaction
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core import files, settings_registry, settings_store
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.fleet import services as fleet_services
from apps.fleet.models import VehicleGarage
from apps.fleet.tests.factories import make_garage, make_row_vehicle, make_ward, make_zone
from apps.geo import licensing_view as geo_licensing
from apps.geo import place_services
from apps.geo.enums import GarageStatus
from apps.geo.models import Garage
from apps.workflow import appeals, approvals, issuance, services, transitions
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application
from apps.workflow.tests import factories as f
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures)
    custom_policy,
    masters,
    open_task,
    person,
    submitted,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db

REASON_BN = "কাগজপত্র সঠিক নয় তাই আবেদনটি বাতিল করা হলো।"
REASON_EN = "The papers are not correct, so the application is refused."


def open_links(app):
    return VehicleGarage.objects.filter(vehicle_id=app.vehicle_id, period__upper_inf=True)


def garage_of(app) -> Garage:
    return open_links(app).get(is_primary=True).garage


def approve_garage(garage):
    Garage.objects.filter(pk=garage.pk).update(status=GarageStatus.APPROVED)


def waiting_garage(app):
    """``submitted`` approves the garage as DSCC would; the gate tests start before that."""
    Garage.objects.filter(pk=garage_of(app).pk).update(status=GarageStatus.PENDING)
    return app


def cro_only():
    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, [], False)])


# ---------------------------------------------------------------- G4-1 capacity under a lock


@pytest.mark.django_db(transaction=True)
def test_g41_two_parallel_assignments_never_pass_the_capacity(django_user_model, monkeypatch):
    actor = django_user_model.objects.create_user("x12@dscc.local", "pw-12345-test")
    garage = make_garage(make_ward(1, make_zone()), status=GarageStatus.APPROVED, capacity=1)
    vehicles = [make_row_vehicle(), make_row_vehicle()]
    real = Garage.occupied_count

    def slow(self):  # widen the gap between "is there room?" and the insert
        counted = real(self)
        time.sleep(0.4)
        return counted

    monkeypatch.setattr(Garage, "occupied_count", slow)
    codes: list[str] = []

    def take(vehicle):
        try:
            fleet_services.assign_garage(actor=actor, vehicle=vehicle, garage_id=garage.pk)
            codes.append("OK")
        except BusinessRuleError as exc:
            codes.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=take, args=(v,)) for v in vehicles]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == ["GARAGE_AT_CAPACITY", "OK"]
    assert VehicleGarage.objects.filter(garage=garage, period__upper_inf=True).count() == 1


def test_g41_the_same_link_again_is_not_refused_by_a_full_garage(world):
    garage = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    vehicle = make_row_vehicle()
    link = fleet_services.assign_garage(actor=world.actor, vehicle=vehicle, garage_id=garage.pk)
    again = fleet_services.assign_garage(actor=world.actor, vehicle=vehicle, garage_id=garage.pk)
    assert again.pk == link.pk


def test_g41_only_primary_links_take_a_place(world):
    garage = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    fleet_services.assign_garage(
        actor=world.actor, vehicle=make_row_vehicle(), garage_id=garage.pk, primary=False
    )
    fleet_services.assign_garage(actor=world.actor, vehicle=make_row_vehicle(), garage_id=garage.pk)
    assert garage.occupied_count() == 1


# ---------------------------------------------------------------- G4-2 the place is freed


def test_x22_the_form_garage_is_the_approved_one_that_was_picked(world):
    app = services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    assert garage_of(app) == world.garage and garage_of(app).status == GarageStatus.APPROVED


def test_g42_withdrawing_closes_the_link_and_frees_the_place(world):
    app = submitted(world)
    garage = garage_of(app)
    assert garage.occupied_count() == 1
    services.withdraw_draft(
        actor=world.actor, application=app, reason="not wanted", allowed=(app.state,)
    )
    link = VehicleGarage.objects.get(vehicle_id=app.vehicle_id)
    assert link.ended_at is not None and link.ended_reason == "APPLICATION_WITHDRAWN"
    assert garage.occupied_count() == 0 and not open_links(app).exists()


def test_g42_rejecting_closes_the_link(world, person):
    cro_only()
    app = submitted(world)
    approvals.reject(
        actor=person("cro"), task=open_task(app, "cro"), reason_bn=REASON_BN, reason_en=REASON_EN
    )
    link = VehicleGarage.objects.get(vehicle_id=app.vehicle_id)
    assert link.ended_reason == "APPLICATION_REJECTED" and not open_links(app).exists()


def test_g42_cancelling_closes_the_link(world):
    app = submitted(world)
    with transaction.atomic():
        transitions.set_state(
            Application.objects.select_for_update().get(pk=app.pk), S.CANCELLED, note="expired"
        )
    assert VehicleGarage.objects.get(vehicle_id=app.vehicle_id).ended_reason == (
        "APPLICATION_CANCELLED"
    )


def test_g42_a_refused_service_request_leaves_the_vehicle_in_its_garage(world):
    app = submitted(world)
    Application.objects.filter(pk=app.pk).update(type="DRIVER_CHANGE")
    with transaction.atomic():
        transitions.set_state(
            Application.objects.select_for_update().get(pk=app.pk), S.CANCELLED, note="x"
        )
    assert open_links(app).count() == 1


def test_g42_an_overturned_rejection_takes_the_place_back(world, person, django_user_model):
    cro_only()
    app = submitted(world)
    garage = garage_of(app)
    approvals.reject(
        actor=person("cro"), task=open_task(app, "cro"), reason_bn=REASON_BN, reason_en=REASON_EN
    )
    app.refresh_from_db()
    user = django_user_model.objects.create_user(
        "c-x12@example.com", None, user_type="CITIZEN", person=app.applicant_person
    )
    appeal = appeals.file_appeal(actor=user, application=app, grounds="The papers were complete.")
    appeals.decide_appeal(
        actor=person("dscc_admin"), appeal=appeal, decision="OVERTURNED", note="Heard."
    )
    assert garage_of(app).pk == garage.pk


# ---------------------------------------------------------------- the APPROVED gate


def test_gate_the_final_approval_refuses_a_garage_that_is_not_approved(world, person):
    cro_only()
    app = waiting_garage(submitted(world))
    cro = person("cro")
    with pytest.raises(BusinessRuleError) as err:
        approvals.approve(actor=cro, task=open_task(app, "cro"))
    assert err.value.code == "GATE_FAILED" and "GARAGE_APPROVED" in err.value.data["gates"]
    approve_garage(garage_of(app))
    approvals.approve(actor=cro, task=open_task(app, "cro"))
    app.refresh_from_db()
    assert app.state == S.REGISTERED


def test_gate_issuance_refuses_a_garage_suspended_after_the_approval(world, person):
    cro_only()
    app = submitted(world)
    approve_garage(garage_of(app))
    approvals.approve(actor=person("cro"), task=open_task(app, "cro"))
    Garage.objects.filter(pk=garage_of(app).pk).update(status=GarageStatus.SUSPENDED)
    with pytest.raises(BusinessRuleError) as err:
        issuance.issue_registration(application_id=app.pk, actor=world.actor)
    assert err.value.code == "ISSUANCE_GARAGE_NOT_APPROVED"


@pytest.mark.parametrize("ended", ["SUSPENDED", "CANCELLED", "OUT_OF_DATE", "INACTIVE"])
def test_gate_issuance_refuses_a_garage_whose_licence_ended_after_the_approval(
    world, person, ended
):
    """X10.3 audit: the garage row stays APPROVED when its licence is suspended, cancelled or runs
    out, so the licence itself is asked again at the issue."""
    cro_only()
    app = submitted(world)
    approve_garage(garage_of(app))
    approvals.approve(actor=person("cro"), task=open_task(app, "cro"))
    garage = garage_of(app)
    licence = geo_licensing.live_licence(garage)
    if ended == "INACTIVE":
        Garage.objects.filter(pk=garage.pk).update(is_active=False)
    elif ended == "OUT_OF_DATE":
        yesterday = date.today() - timedelta(days=1)
        type(licence).objects.filter(pk=licence.pk).update(
            valid_from=yesterday - timedelta(days=30), valid_until=yesterday
        )
    else:
        type(licence).objects.filter(pk=licence.pk).update(status=ended)
    with pytest.raises(BusinessRuleError) as err:
        issuance.issue_registration(application_id=app.pk, actor=world.actor)
    assert err.value.code == "ISSUANCE_GARAGE_NOT_APPROVED"


def test_gate_pickers_list_only_approved_garages_with_room(world, person):
    ok = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=2)
    unlimited = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=0)
    full = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    fleet_services.assign_garage(actor=world.actor, vehicle=make_row_vehicle(), garage_id=full.pk)
    pending = make_garage(world.ward, status=GarageStatus.PENDING, capacity=5)
    from django.contrib.auth import get_user_model

    citizen = get_user_model().objects.create_user("p-x12@example.com", None, user_type="CITIZEN")
    for url, user in (
        ("/api/v1/workflow/wizard/garages/", person("data_entry_operator")),
        ("/api/v1/citizen/garages/approved/", citizen),
    ):
        client = APIClient()
        client.force_authenticate(user)
        out = client.get(url)
        assert out.status_code == 200, (url, out.json())
        ids = {row["id"] for row in out.json()}
        assert {str(ok.pk), str(unlimited.pk)} <= ids, url
        rows = {row["id"]: row for row in out.json()}  # X2.2: free places are shown
        assert rows[str(ok.pk)]["free_places"] == 2 and rows[str(ok.pk)]["capacity"] == 2
        assert rows[str(unlimited.pk)]["free_places"] is None, url
        assert ("status" in rows[str(ok.pk)]) == ("workflow" in url), url  # officers only
        assert not ids & {str(full.pk), str(pending.pk)}, url


def test_gate_the_form_refuses_a_pending_or_full_garage(world):
    pending = make_garage(world.ward, status=GarageStatus.PENDING)
    full = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    fleet_services.assign_garage(actor=world.actor, vehicle=make_row_vehicle(), garage_id=full.pk)
    app = world.draft()
    for garage, code in ((pending, "GARAGE_NOT_USABLE"), (full, "GARAGE_AT_CAPACITY")):
        data = f.zone_garage(world.zone, garage={"mode": "existing", "garage_id": str(garage.pk)})
        app, result = services.save_step(
            actor=world.actor, application=app, step="zone_garage", data=data
        )
        assert code in [e["code"] for e in result.errors]


def test_gate_officers_see_the_garage_status_on_the_application(world, person):
    app = waiting_garage(submitted(world))
    client = APIClient()
    client.force_authenticate(person("officer"))
    out = client.get(f"/api/v1/workflow/applications/{app.pk}/")
    assert out.status_code == 200
    assert out.json()["garage"]["status"] == "PENDING"


# ---------------------------------------------------------------- G4-3 the photo and the purge


def a_file(actor, purpose=FilePurpose.GARAGE_PHOTO, mime="image/jpeg"):
    return File.objects.create(
        bucket="t",
        object_key=f"geo/{uuid.uuid4()}.jpg",
        original_name="g.jpg",
        mime_type=mime,
        size_bytes=3,
        sha256="0" * 64,
        purpose=purpose,
        uploaded_by=actor,
    )


def a_place(actor, ward, **over):
    point = ward.boundary.point_on_surface
    values = {"name_bn": "গ্যারেজ", "name_en": "Photo Garage", "capacity": 3}
    values.update(over)
    garage = place_services.create_place(
        actor=actor,
        kind="garage",
        lon=point.x,
        lat=point.y,
        # X7.3: a garage is created only by a licence (REVISION_X §2 item 6), so the helper says
        # so — it issues the licence right below
        by_licence=True,
        **values,
    )
    # X7.3: a garage is created only by a licence, so this one gets one — a vehicle may only
    # be linked to a garage that holds a live licence. A garage licence needs a person as its
    # holder, so the place gets an owner here.
    from apps.licensing import services as licensing_services
    from apps.person.tests.factories import make_person

    holder = garage.owner_person or make_person(actor)
    licence = licensing_services.issue(
        actor=actor,
        kind="GARAGE",
        holder_person=holder,
        subject=garage,
        ward=ward,
        valid_from=date.today() - timedelta(days=90),
    )
    garage.licence_no = licence.licence_no
    garage.licence_valid_to = licence.valid_until
    garage.save(update_fields=["licence_no", "licence_valid_to", "updated_at"])
    return garage


def test_g43_the_photo_must_be_a_real_garage_photo(world):
    for bad in (
        uuid.uuid4(),
        a_file(world.actor, purpose=FilePurpose.OTHER).pk,
        a_file(world.actor, mime="application/pdf").pk,
    ):
        with pytest.raises(BusinessRuleError) as err:
            a_place(world.actor, world.ward, photo_file_id=bad)
        assert err.value.code == "GARAGE_PHOTO_INVALID"
    good = a_file(world.actor)
    assert a_place(world.actor, world.ward, photo_file_id=good.pk).photo_file_id == good.pk


def test_g43_somebody_elses_upload_cannot_be_attached(world, person):
    theirs = a_file(person("data_entry_operator"))
    with pytest.raises(BusinessRuleError):
        a_place(world.actor, world.ward, photo_file_id=theirs.pk)


def test_g43_staff_with_the_place_permission_in_the_zone_may_open_the_photo(
    world, person, django_user_model
):
    photo = a_file(world.actor)
    a_place(world.actor, world.ward, photo_file_id=photo.pk)
    assert files.can_access(person("officer"), photo)
    elsewhere = person("officer", zone=make_zone("Z7", "ঙ", "UN"))
    assert not files.can_access(elsewhere, photo)
    assert not files.can_access(person("police_inspector"), photo)
    citizen = django_user_model.objects.create_user("f-x12@example.com", None, user_type="CITIZEN")
    assert not files.can_access(citizen, photo)


def test_g43_the_purge_removes_garages_with_photos_and_links(world):
    garage = a_place(world.actor, world.ward, photo_file_id=a_file(world.actor).pk)
    fleet_services.assign_garage(actor=world.actor, vehicle=make_row_vehicle(), garage_id=garage.pk)
    with (
        override_settings(DEBUG=True, ALLOW_PURGE=True),
        mock.patch("apps.core.storage.delete_object"),
    ):
        call_command("purge_demo_data", "--yes", stdout=StringIO())
    assert not Garage.objects.exists() and not VehicleGarage.objects.exists()
    assert not File.objects.exists()


# ---------------------------------------------------------------- G4-4 nothing is dropped


def typed_garage(world, **extra):
    """What the form used to send for a garage typed in (X2.2 refuses it)."""
    garage = {
        "name_bn": "গ্যারেজ",
        "name_en": "Typed",
        "lon": f.IN_WARD[0],
        "lat": f.IN_WARD[1],
        "capacity": 10,
        **extra,
    }
    return f.zone_garage(world.zone, garage={"mode": "new", "garage": garage})


def test_x22_a_typed_garage_is_refused_whatever_it_carries(world):
    """G4-4 (the address fields reach a typed garage) and the unknown-key check belonged to the
    typed garage; since X2.2 none is accepted, so every such body is refused alike."""
    app = world.draft()
    for extra in ({}, {"area_other_text": "নতুন পাড়া", "address_line": "বাড়ি ১২"}, {"roof": "red"}):
        app, result = services.save_step(
            actor=world.actor,
            application=app,
            step="zone_garage",
            data=typed_garage(world, **extra),
        )
        assert [e["code"] for e in result.errors] == ["GARAGE_REQUIRED"], extra
    before = Garage.objects.count()
    done = services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    assert Garage.objects.count() == before and garage_of(done) == world.garage


# ---------------------------------------------------------------- G4-5 setting and ward


def test_g45_blocking_at_capacity_is_a_garage_setting_and_on_by_default():
    definition = settings_registry.get_def("GARAGE_BLOCK_AT_CAPACITY")
    assert definition.group == "garage" and definition.default is True
    assert definition.permission == "settings.dscc.garage"
    assert settings_store.get_value("GARAGE_BLOCK_AT_CAPACITY") is True


def test_g45_editing_a_garage_keeps_a_manual_ward(world):
    other = make_ward(7, world.zone, x=90.50, y=23.80)
    garage = a_place(
        world.actor, world.ward, ward_id=other.pk, ward_override_reason="the gate faces ward 7"
    )
    assert garage.ward_id == other.pk and garage.ward_overridden
    point = garage.location
    # the edit form sends the unchanged pin back
    garage = place_services.update_place(
        actor=world.actor, obj=garage, kind="garage", lon=point.x, lat=point.y, capacity=9
    )
    assert garage.ward_id == other.pk and garage.ward_overridden and garage.capacity == 9
    # a really moved pin is a new decision
    inside = world.ward.boundary.point_on_surface
    garage = place_services.update_place(
        actor=world.actor, obj=garage, kind="garage", lon=inside.x + 0.0005, lat=inside.y
    )
    assert garage.ward_id == world.ward.pk and not garage.ward_overridden
