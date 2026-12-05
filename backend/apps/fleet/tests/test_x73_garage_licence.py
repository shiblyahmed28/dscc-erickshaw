"""X7.3: a vehicle may only be linked to a garage that holds a **live licence**.

REVISION_X §8.6: "Only licensed, not-full garages can be chosen". The licence decides — a
suspended, cancelled or missing licence refuses the link even when the garage row still looks
approved. The licence is read on **today**, not on ``start``: a backdated link still needs a
garage that is licensed now.
"""

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.fleet import services as fleet_services
from apps.fleet.models import VehicleGarage
from apps.fleet.tests.factories import make_garage, make_row_vehicle, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.geo.models import Garage
from apps.licensing.models import Licence

pytestmark = pytest.mark.django_db


@pytest.fixture
def ward(db):
    return make_ward(3, make_zone())


def _licence_of(garage: Garage) -> Licence | None:
    from django.contrib.contenttypes.models import ContentType

    return Licence.objects.filter(
        subject_type=ContentType.objects.get_for_model(Garage),
        subject_id=garage.pk,
    ).first()


def test_a_vehicle_cannot_be_linked_to_an_unlicensed_garage(ward):
    garage = make_garage(ward, status=GarageStatus.APPROVED, licensed=False)
    vehicle = make_row_vehicle()

    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.assign_garage(actor=None, vehicle=vehicle, garage_id=garage.pk)

    assert exc.value.code == "GARAGE_LICENCE_INACTIVE"
    assert not VehicleGarage.objects.filter(vehicle=vehicle).exists()


def test_a_vehicle_can_be_linked_to_a_licensed_garage(ward):
    garage = make_garage(ward, status=GarageStatus.APPROVED)
    vehicle = make_row_vehicle()

    link = fleet_services.assign_garage(actor=None, vehicle=vehicle, garage_id=garage.pk)

    assert link.garage_id == garage.pk


def test_a_suspended_licence_refuses_the_link(ward):
    garage = make_garage(ward, status=GarageStatus.APPROVED)
    vehicle = make_row_vehicle()
    licence = _licence_of(garage)
    assert licence is not None
    licence.status = "SUSPENDED"
    licence.save(update_fields=["status", "updated_at"])

    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.assign_garage(actor=None, vehicle=vehicle, garage_id=garage.pk)

    assert exc.value.code == "GARAGE_LICENCE_INACTIVE"


def test_a_cancelled_licence_refuses_the_link(ward):
    garage = make_garage(ward, status=GarageStatus.APPROVED)
    vehicle = make_row_vehicle()
    licence = _licence_of(garage)
    assert licence is not None
    licence.status = "CANCELLED"
    licence.save(update_fields=["status", "updated_at"])

    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.assign_garage(actor=None, vehicle=vehicle, garage_id=garage.pk)

    assert exc.value.code == "GARAGE_LICENCE_INACTIVE"


def test_an_expired_licence_refuses_the_link(ward):
    from datetime import timedelta

    garage = make_garage(ward, status=GarageStatus.APPROVED)
    vehicle = make_row_vehicle()
    licence = _licence_of(garage)
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=yesterday - timedelta(days=365), valid_until=yesterday
    )

    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.assign_garage(actor=None, vehicle=vehicle, garage_id=garage.pk)

    assert exc.value.code == "GARAGE_LICENCE_INACTIVE"


def test_a_backdated_link_still_needs_a_licence_now(ward):
    """The licence is read on today — a link that starts in the past does not slip past a
    garage whose licence starts today."""
    from datetime import timedelta

    garage = make_garage(ward, status=GarageStatus.APPROVED)
    vehicle = make_row_vehicle()
    licence = _licence_of(garage)
    assert licence is not None
    today = timezone.localdate()
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=today, valid_until=today + timedelta(days=365)
    )

    fleet_services.assign_garage(
        actor=None,
        vehicle=vehicle,
        garage_id=garage.pk,
        start=today - timedelta(days=10),
    )

    assert VehicleGarage.objects.filter(vehicle=vehicle).exists()
