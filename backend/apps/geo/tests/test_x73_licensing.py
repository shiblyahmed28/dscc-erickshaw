"""X7.3: the garage licences in the registration and on the map.

The prompt's own claims, tested here:

* **only licensed, not-full garages can be chosen** (REVISION_X §8.6) — the picker filters on
  the **licence**, not on the mirror column;
* **no manual garage creation anywhere** (REVISION_X §2 item 6) — the garage endpoint refuses a
  hand-made row, and the garage's licence columns are not writable by hand;
* the **demo garages get demo licences** (the data migration ``geo.0010`` and the seed's twin);
* the licence number is shown **where the approval number was** — the garages list and the map.

The write path (the registration form and the vehicle's garage link) is tested in the modules
that own it: ``apps/workflow/tests/test_x73_garage_licence.py`` and
``apps/fleet/tests/test_x73_garage_licence.py``.
"""

from datetime import timedelta
from typing import Any

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.utils import timezone

from apps.geo import licensing_adoption, licensing_view, selectors
from apps.geo.models import SRID, ChargingPoint, Garage
from apps.licensing.models import Licence

pytestmark = pytest.mark.django_db


@pytest.fixture
def ward(db):
    from apps.fleet.tests.factories import make_ward, make_zone

    return make_ward(3, make_zone())


@pytest.fixture
def owner(db, admin_user):
    from apps.person.tests.factories import make_person

    return make_person(admin_user, name_bn="গ্যারেজ মালিক", name_en="GARAGE OWNER")


def _garage(ward, owner, *, licensed: bool = True, **over: Any) -> Garage:
    """An APPROVED garage — the picker only offers approved garages."""
    from apps.fleet.tests.factories import make_garage

    over.setdefault("status", "APPROVED")
    return make_garage(ward, owner, licensed=licensed, **over)


def _licence_of(place: Any) -> Licence | None:
    from django.contrib.contenttypes.models import ContentType

    return Licence.objects.filter(
        subject_type=ContentType.objects.get_for_model(type(place)),
        subject_id=place.pk,
    ).first()


# ------------------------------------------------------------------ the licence view


def test_the_licence_decides_not_the_mirror_column(ward, owner):
    """X7.3: the mirror column is only a copy — the **licence** decides whether the garage is
    licensed. A garage whose mirror says "valid" but whose licence is suspended is not
    licensed."""
    garage = _garage(ward, owner)
    licence = _licence_of(garage)
    assert licence is not None
    assert licensing_view.is_licensed(garage) is True

    licence.status = "SUSPENDED"
    licence.save(update_fields=["status", "updated_at"])

    assert licensing_view.is_licensed(garage) is False
    assert licensing_view.licence_status(garage) == "SUSPENDED"
    # the mirror still says "valid until" — the licence overrules it
    assert garage.licence_valid_to is not None


def test_an_unlicensed_place_has_no_licence_status(ward, owner):
    garage = _garage(ward, owner, licensed=False)
    assert licensing_view.licence_status(garage) == "NONE"
    assert licensing_view.is_licensed(garage) is False


def test_a_place_without_a_licence_is_not_licensed(ward, owner):
    """A place that never got a licence is not licensed, whatever its mirror says."""
    garage = _garage(ward, owner, licensed=False)
    garage.licence_no = "HAND-WRITTEN"
    garage.licence_valid_to = timezone.localdate() + timedelta(days=365)
    garage.save(update_fields=["licence_no", "licence_valid_to", "updated_at"])

    assert licensing_view.is_licensed(garage) is False
    assert licensing_view.licence_status(garage) == "NONE"


def test_an_expired_licence_is_not_licensed(ward, owner):
    garage = _garage(ward, owner)
    licence = _licence_of(garage)
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=yesterday - timedelta(days=365), valid_until=yesterday
    )

    assert licensing_view.is_licensed(garage) is False


# ------------------------------------------------------------------ the picker


def test_the_picker_shows_only_licensed_garages(ward, owner):
    """REVISION_X §8.6: "Only licensed, not-full garages can be chosen"."""
    licensed = _garage(ward, owner)
    unlicensed = _garage(ward, owner, licensed=False)

    pickable = list(selectors.pickable_garages())

    assert licensed.pk in [g.pk for g in pickable]
    assert unlicensed.pk not in [g.pk for g in pickable]


def test_the_picker_hides_a_suspended_garage(ward, owner):
    garage = _garage(ward, owner)
    licence = _licence_of(garage)
    licence.status = "SUSPENDED"
    licence.save(update_fields=["status", "updated_at"])

    assert garage.pk not in [g.pk for g in selectors.pickable_garages()]


def test_the_picker_hides_an_expired_garage(ward, owner):
    garage = _garage(ward, owner)
    licence = _licence_of(garage)
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=yesterday - timedelta(days=365), valid_until=yesterday
    )

    assert garage.pk not in [g.pk for g in selectors.pickable_garages()]


def test_the_picker_hides_a_full_garage(ward, owner):
    """The other half of the rule: a full garage cannot be chosen either."""
    garage = _garage(ward, owner, capacity=1)
    vehicle = _vehicle(garage)

    assert garage.pk not in [g.pk for g in selectors.pickable_garages()]
    assert vehicle is not None


def _vehicle(garage: Garage) -> Any:
    """A vehicle already in the garage (primary, holding today)."""
    from apps.fleet.models import VehicleGarage, open_period
    from apps.fleet.tests.factories import make_row_vehicle

    vehicle = make_row_vehicle()
    VehicleGarage.objects.create(
        vehicle=vehicle,
        garage=garage,
        is_primary=True,
        period=open_period(timezone.localdate() - timedelta(days=1)),
    )
    return vehicle


# ------------------------------------------------------------------ no manual creation


def test_a_garage_cannot_be_created_by_hand(admin_user):
    """REVISION_X §2 item 6: "no manual garage creation anywhere"."""
    from apps.core.exceptions import BusinessRuleError
    from apps.geo import place_views

    view = place_views.GarageViewSet()
    request = _admin_request(admin_user, {"name_bn": "হাতে", "name_en": "HAND MADE"})

    with pytest.raises(BusinessRuleError) as exc:
        view.create(request)
    assert exc.value.code == "GARAGE_CREATION_RETIRED"


def test_a_charging_point_can_still_be_created_by_hand():
    """The rule names the **garage**; a charging point and a parking area keep their manual
    creation."""
    from apps.geo import place_views

    assert place_views.ChargingPointViewSet.creatable is True
    assert place_views.ParkingAreaViewSet.creatable is True


def test_the_garage_licence_columns_are_not_writable_by_hand(admin_user, ward):
    """The garage's licence columns are the mirror of the licence — they are not writable."""
    from apps.geo import place_services

    garage = _garage(ward, None)

    with pytest.raises(TypeError) as exc:
        place_services.update_place(
            actor=admin_user,
            obj=garage,
            kind="garage",
            licence_no="FORGED-001",
            licence_valid_to="2030-01-01",
        )
    assert "licence_no" in str(exc.value)

    # and the row is untouched
    garage.refresh_from_db()
    assert garage.licence_no != "FORGED-001"


def _admin_request(user, data: dict[str, Any]) -> Any:
    from rest_framework.test import APIRequestFactory

    request = APIRequestFactory().post("/api/geo/garages/", data, format="json")
    request.user = user
    return request


# ------------------------------------------------------------------ the demo adoption


def test_the_demo_places_get_demo_licences(ward, owner):
    """X7.3: the demo places that the seed made by hand need a licence too — otherwise they
    cannot be picked and the demo breaks."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)

    made = licensing_adoption.adopt_places(django_apps)

    assert made == 1
    licence = _licence_of(garage)
    assert licence is not None
    assert licence.kind == "GARAGE"
    assert licence.status == "ACTIVE"
    assert licence.holder_person_id is not None  # a garage licence needs a person
    assert licence.legacy_reference.startswith("GEO_PLACE:GARAGE:")


def test_the_adoption_leaves_a_real_place_alone(ward, owner):
    """Only the **demo** places are adopted: the places that came in through the field-data
    import earn their licence through the licence application (X7.2)."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=False)

    made = licensing_adoption.adopt_places(django_apps)

    assert made == 0
    assert _licence_of(garage) is None


def test_the_adoption_runs_twice_without_doing_it_again(ward, owner):
    """The adoption is idempotent — the second run finds the licences and stops."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)

    first = licensing_adoption.adopt_places(django_apps)
    second = licensing_adoption.adopt_places(django_apps)

    assert first == 1
    assert second == 0
    assert Licence.objects.filter(subject_id=garage.pk, kind="GARAGE").count() == 1


def test_the_adoption_writes_the_mirror_columns(ward, owner):
    """The place carries the licence's number and last day, so the officers can read them."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)
    licensing_adoption.adopt_places(django_apps)

    garage.refresh_from_db()
    licence = _licence_of(garage)
    assert garage.licence_no == licence.licence_no
    assert garage.licence_valid_to == licence.valid_until


def test_the_adopted_number_follows_the_pattern(ward, owner):
    """The number comes from the settings, like every other licence."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)
    licensing_adoption.adopt_places(django_apps)

    licence = _licence_of(garage)
    assert licence.licence_no.startswith("DSCC-GRL-")
    assert "{SEQ" not in licence.licence_no  # the sequence is filled in
    assert len(licence.licence_no) == len("DSCC-GRL-2026-00001")


def test_the_adoption_does_not_take_the_first_real_number(ward, owner, admin_user):
    """The audit finding F1: the adoption builds its numbers itself, so it never advances the
    canonical series (``LIC-GARAGE-2026``). The first **real** garage licence of the year then
    asks the series for ``00001`` — a number the demo already took — and the officer gets a
    ``LICENCE_NUMBER_TAKEN`` conflict instead of a licence.

    The demo garage already holds a live GARAGE licence, so the real one is issued for another
    place: the point of the test is the **number**, not the place."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)
    licensing_adoption.adopt_places(django_apps)

    adopted = _licence_of(garage)
    assert adopted is not None
    assert adopted.licence_no.endswith("00001")

    from apps.licensing import services as licensing_services

    fresh = licensing_services.issue(
        actor=admin_user,
        kind="GARAGE",
        holder_person=owner,
    )
    assert fresh.licence_no != adopted.licence_no


def test_a_real_licence_after_the_adoption_gets_the_next_number(ward, owner, admin_user):
    """The fix: the adoption leaves the canonical series where it must be, so the first real
    licence of the year takes the number **after** the demo one."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)
    licensing_adoption.adopt_places(django_apps)

    adopted = _licence_of(garage)
    assert adopted is not None

    from apps.licensing import services as licensing_services

    fresh = licensing_services.issue(
        actor=admin_user,
        kind="GARAGE",
        holder_person=owner,
    )
    assert fresh.licence_no != adopted.licence_no
    # the demo took 00001, so the real one takes 00002
    assert fresh.licence_no.endswith("00002")
    assert fresh.licence_no.startswith("DSCC-GRL-")


def test_the_reverse_removes_only_the_adopted_licences(ward, owner):
    """The reverse finds exactly the licences the adoption wrote."""
    from django.apps import apps as django_apps

    garage = _garage(ward, owner, licensed=False, is_sample=True)
    charging = ChargingPoint.objects.create(
        name_bn="চার্জিং",
        name_en="Charging",
        ward=ward,
        location=Point(90.405, 23.705, srid=SRID),
        is_sample=True,
    )
    other = _garage(ward, owner, is_sample=False)

    licensing_adoption.adopt_places(django_apps)
    licensing_adoption.forget_adopted(django_apps)

    assert Licence.objects.filter(legacy_reference__startswith="GEO_PLACE:").count() == 0
    # the other garage keeps its own licence
    assert _licence_of(other) is not None
    # and the places' mirror columns are back as they were
    garage.refresh_from_db()
    charging.refresh_from_db()
    assert garage.licence_no == ""
    assert garage.licence_valid_to is None
    assert charging.licence_no == ""
    assert charging.licence_valid_to is None


def test_the_migration_is_reversible():
    """``geo.0010`` must be reversible (the migration reversibility test walks every one)."""
    call_command("migrate", "geo", "0009_garage_licence_columns", verbosity=0)
    call_command("migrate", "geo", "0010_demo_place_licences", verbosity=0)


# ------------------------------------------------------------------ the map and the labels


def test_the_map_properties_carry_the_licence_status(ward, owner):
    """The map shows the licence status, so the officers see at a glance who is licensed."""
    garage = _garage(ward, owner, capacity=10)

    features = selectors.garages_geojson(Garage.objects.all())
    mine = [f for f in features["features"] if f["id"] == str(garage.pk)]

    assert len(mine) == 1
    props = mine[0]["properties"]
    assert props["licence_no"] == garage.licence_no
    assert props["licence_status"] == "ACTIVE"
    assert props["free_places"] == 10


def test_the_map_properties_carry_the_free_places(ward, owner):
    garage = _garage(ward, owner, capacity=5)

    features = selectors.garages_geojson(Garage.objects.all())
    mine = [f for f in features["features"] if f["id"] == str(garage.pk)]

    assert mine[0]["properties"]["free_places"] == 5


def test_the_garage_list_carries_the_licence_status(ward, owner):
    """The officers' garages list shows the licence number and its status."""
    from apps.geo import serializers

    garage = _garage(ward, owner)
    data = serializers.GarageSerializer(garage).data

    assert data["licence_no"] == garage.licence_no
    assert data["licence_status"] == "ACTIVE"
