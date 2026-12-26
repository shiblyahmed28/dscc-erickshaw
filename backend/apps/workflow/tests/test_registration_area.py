"""R1.3: the owner's present-address area is snapshotted on the application and drives its zone."""

import pytest

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet.tests.factories import make_ward
from apps.geo import area_services
from apps.workflow import services
from apps.workflow.tests.factories import World, owner_new, zone_garage

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(actor):
    return World(actor)


@pytest.fixture
def other(actor, world):
    """A ward and area in another colour zone than the application's chosen zone."""
    from apps.fleet.tests.factories import make_zone

    zone = make_zone("Z8", "খ", "KHA")
    ward = make_ward(2, zone, x=90.50, y=23.80)
    area = area_services.save_area(
        actor=actor,
        instance=None,
        data={"ward_id": ward.pk, "name_en": "Far Para", "name_bn": "দূর পাড়া"},
    )
    return zone, ward, area


def test_owner_area_is_snapshotted_and_decides_the_zone(actor, world, other):
    zone, ward, area = other
    app = world.fill(world.draft(), owner=owner_new(present_area=str(area.pk)))
    assert app.registration_area == area and app.registration_ward == ward
    assert app.op_zone == zone  # not the zone the form chose (Z9)
    done = services.submit_application(actor=actor, application=app)
    assert done.registration_area == area and done.op_zone == zone


def test_a_changed_ward_is_flagged_on_the_application(actor, world, other):
    zone, _ward, area = other
    app = world.fill(
        world.draft(), owner=owner_new(present_area=str(area.pk), present_ward=str(world.ward.pk))
    )
    assert app.registration_ward == world.ward and app.registration_ward_overridden
    assert app.op_zone == zone  # decision R-D3: the area's zone


def test_present_address_outside_dscc_is_refused(actor, world):
    app = world.draft()
    _, result = services.save_step(
        actor=actor,
        application=app,
        step="owner",
        data=owner_new(present_is_outside_dscc=True, present_area_other_text="x"),
    )
    assert result.errors  # the present address must be inside DSCC


def test_officer_corrects_the_area_with_a_reason_and_an_audit_row(actor, world, other):
    zone, _ward, area = other
    app = services.submit_application(actor=actor, application=world.fill(world.draft()))
    assert app.registration_area is None
    with pytest.raises(BusinessRuleError):
        services.correct_registration_area(
            actor=actor, application=app, area_id=area.pk, reason=" "
        )
    fixed = services.correct_registration_area(
        actor=actor, application=app, area_id=area.pk, reason="wrong mahalla"
    )
    assert fixed.registration_area == area and fixed.op_zone == zone
    row = AuditLog.objects.filter(entity="workflow.application", entity_id=str(app.pk)).latest("at")
    assert row.after["reason"] == "wrong mahalla"


def test_a_form_not_yet_submitted_cannot_be_corrected(actor, world, other):
    app = world.fill(world.draft())
    with pytest.raises(BusinessRuleError):
        services.correct_registration_area(
            actor=actor, application=app, area_id=other[2].pk, reason="x"
        )


def test_zone_is_unchanged_without_a_structured_address(actor, world):
    app = world.fill(world.draft())
    assert app.registration_area is None and app.op_zone == world.zone
    assert zone_garage(world.zone)["op_zone_id"] == str(app.op_zone_id)


def test_without_an_address_zone_the_garage_decides_from_the_start(actor, world, other):
    """The plate is issued in the garage's zone (ZONE_SOURCE): a free choice of another zone is
    not kept, so the officers and the quota are the right ones (X11, I-54)."""
    from apps.fleet.tests.factories import make_garage
    from apps.geo.enums import GarageStatus

    zone, ward, _area = other
    garage = make_garage(ward, status=GarageStatus.APPROVED)
    data = zone_garage(world.zone, garage={"mode": "existing", "garage_id": str(garage.pk)})
    app = world.draft()
    app, result = services.save_step(actor=actor, application=app, step="zone_garage", data=data)
    assert result.valid, result.errors
    assert app.op_zone == zone and result.data["op_zone_id"] == str(zone.pk)
    assert result.data["zone_from_garage"] is True


def test_the_chosen_zone_is_kept_when_the_address_setting_decides(actor, world, other):
    from apps.fleet.tests.factories import make_garage
    from apps.geo.enums import GarageStatus
    from apps.workflow.tests.test_w72 import set_setting

    set_setting("ZONE_SOURCE", "OWNER_ADDRESS")
    _zone, ward, _area = other
    garage = make_garage(ward, status=GarageStatus.APPROVED)
    data = zone_garage(world.zone, garage={"mode": "existing", "garage_id": str(garage.pk)})
    app, result = services.save_step(
        actor=actor, application=world.draft(), step="zone_garage", data=data
    )
    assert app.op_zone == world.zone and "zone_from_garage" not in result.data


def test_a_garage_in_another_zone_is_said_and_its_quota_counts(actor, world, other):
    """B-126: the address keeps the review (R-D3), the plate goes to the garage's zone. The form
    says so, and the quota warning is about the zone whose place is really used."""
    from apps.fleet.tests.factories import make_garage
    from apps.geo.enums import GarageStatus

    zone, _ward, area = other
    zone.quota = 0  # the address's zone is full, the garage's is not: no warning
    zone.save(update_fields=["quota"])
    app = world.draft()
    services.save_step(
        actor=actor, application=app, step="owner", data=owner_new(present_area=str(area.pk))
    )
    app.refresh_from_db()
    garage = make_garage(world.ward, status=GarageStatus.APPROVED)
    data = zone_garage(zone, garage={"mode": "existing", "garage_id": str(garage.pk)})
    app, result = services.save_step(actor=actor, application=app, step="zone_garage", data=data)
    assert app.op_zone == zone
    assert result.data["plate_zone"]["code"] == world.zone.code
    assert "QUOTA_FULL" not in [w["flag"] for w in result.warnings]

    world.zone.quota = 0
    world.zone.save(update_fields=["quota"])
    app.refresh_from_db()
    _app, result = services.save_step(actor=actor, application=app, step="zone_garage", data=data)
    assert "QUOTA_FULL" in [w["flag"] for w in result.warnings]
