"""People, e-rickshaws and trips for the tests of RD1.3."""

from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from apps.fleet.enums import VehicleStatus
from apps.fleet.models import VehicleOwnership
from apps.fleet.tests.factories import make_person
from apps.licensing.models import Licence
from apps.reports.tests.conftest import make_registration
from apps.ride import live, trips
from apps.ride.account_models import DriverVehicleLink, RideAccount, RideDriver
from apps.ride.models import Quote

from .conftest import GULISTAN, SADARGHAT, point

_n = {"i": 100}


def number() -> int:
    _n["i"] += 1
    return _n["i"]


def make_rider(**kw):
    return RideAccount.objects.create(mobile=f"+8801799{number():06d}", name="Rider", **kw)


def make_ride_driver(clerk, zone, *, seats=4, vehicle=None):
    """An approved driver with the owner's consent; ``driver.car`` is the e-rickshaw."""
    n = number()
    person = make_person(clerk, mobile=f"01711{n:06d}", date_of_birth=date(1990, 1, 1))
    today = timezone.localdate()
    licence = Licence.objects.create(
        holder_person=person, kind="DRIVING", licence_no=f"DL-T-{n}",
        valid_from=today - timedelta(days=9), valid_until=today + timedelta(days=300),
    )  # fmt: skip
    if vehicle is None:
        vehicle = make_registration(make_person(clerk, mobile=f"01811{n:06d}"), zone).vehicle
        type(vehicle).objects.filter(pk=vehicle.pk).update(
            status=VehicleStatus.REGISTERED, passenger_capacity=seats
        )
        vehicle.refresh_from_db()
    account = RideAccount.objects.create(mobile=f"+8801811{n:06d}", person=person, name="Driver")
    driver = RideDriver.objects.create(account=account, licence=licence, status="APPROVED")
    DriverVehicleLink.objects.create(
        driver=driver, vehicle=vehicle, method="OWNER_OTP",
        owner_person=VehicleOwnership.objects.get(vehicle=vehicle).person,
    )  # fmt: skip
    driver.car = vehicle
    return driver


def place(driver, lng, lat, area="DSCC"):
    """The driver is on duty at this point."""
    live.set_duty(driver.pk, driver.car.pk)
    live.put(driver=driver.pk, vehicle=driver.car.pk, area=area, lng=lng, lat=lat)


def beside(metres, of=SADARGHAT):
    """A point so many metres north of another."""
    return of[0], of[1] + metres / 111_195


def make_quote(account, tariff, *, when=None, prebook=False, party=1, fare="55.00"):
    now = timezone.now()
    return Quote.objects.create(
        tariff=tariff, pickup=point(SADARGHAT), drop=point(GULISTAN), pickup_at=when or now,
        party_size=party, prebook=prebook, distance_m=2000, duration_s=600, breakdown={},
        fare=Decimal(fare), expires_at=now + timedelta(minutes=5), created_for=account.pk,
    )  # fmt: skip


def ask(tariff, rider=None, **kw):
    rider = rider or make_rider()
    return trips.request_trip(account=rider, quote_id=make_quote(rider, tariff, **kw).pk)
