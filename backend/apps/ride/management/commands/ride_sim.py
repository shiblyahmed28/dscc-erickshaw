"""One rider and three drivers of the ride app, over the real web socket (RD1.3). With
``--lose-first`` the nearest driver drops the line while the offer is open, and the trip must go
to another one. It uses drivers and e-rickshaws of the demo data; the trip it makes stays."""

import asyncio
import random
from datetime import timedelta
from typing import Any

from asgiref.sync import sync_to_async
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.fleet.models import Vehicle, VehicleOwnership
from apps.licensing.models import Licence
from apps.ride import onboarding, positions, selectors, services, simulator, trips
from apps.ride.account_models import DriverVehicleLink, RideAccount, RideDriver
from apps.ride.enums import ConsentMethod, DriverStatus
from apps.ride.trip_models import BUSY, Trip


class Command(BaseCommand):
    help = "Dev only: a trip of the ride app from the request to the payment."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--lose-first", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        simulator.need_dev()
        selectors.need_ride_on()
        area = selectors.service_areas().first()
        if area is None or selectors.tariff_at(timezone.now()) is None:
            raise CommandError("A service area and a tariff in force are needed.")
        self.start = area.boundary.point_on_surface
        drivers = _drivers(3)
        rider, _ = RideAccount.objects.get_or_create(
            mobile="+8801799000900", defaults={"name": "Simulated rider"}
        )
        for trip in Trip.objects.filter(rider=rider, state__in=BUSY).exclude(state="ON_TRIP"):
            trips.rider_cancels(account=rider, trip_id=trip.pk, reason="simulator")
        for driver, link in drivers:
            positions.go_online(driver=driver, vehicle_id=link.vehicle_id)
        asyncio.run(self.play(rider, [d for d, _ in drivers], options["lose_first"]))

    def note(self, who: str, what: str) -> None:
        self.stdout.write(f"{timezone.localtime():%H:%M:%S}  {who:<9} {what}")

    def request(self, rider: RideAccount) -> Trip:
        goal = Point(self.start.x + 0.004, self.start.y + 0.01, srid=4326)
        quote = services.make_quote(
            pickup=self.start, drop=goal, when=None, party_size=1, prebook=False,
            account_id=rider.pk,
        )  # fmt: skip
        return trips.request_trip(account=rider, quote_id=quote.pk, pickup_label="Start")

    async def play(self, rider: RideAccount, drivers: list[RideDriver], lose: bool) -> None:
        run = sync_to_async
        phone = simulator.Phone(await run(simulator.sign_in)(rider, "simulator"))
        await phone.open()
        jobs = []
        for n, driver in enumerate(drivers):
            token = await run(simulator.sign_in)(driver.account, "simulator")
            other = simulator.Phone(token)
            await other.open()
            await other.say(
                "location", lng=self.start.x, lat=self.start.y + 0.0004 * (n + 1), accuracy=8
            )
            jobs.append(asyncio.create_task(self.drive(n, driver, other, lose and n == 0)))
        await asyncio.sleep(1)
        trip = await run(self.request)(rider)
        self.note("rider", f"asked for a trip, fare {trip.fare_quoted}")
        try:
            async with asyncio.timeout(120):
                while True:
                    news = await phone.hear("trip.update", "driver.location")
                    if news["type"] == "driver.location":
                        self.note("rider", f"sees the e-rickshaw, {news['eta_s']} s away")
                        continue
                    state = news["trip"]["state"]
                    if news["trip"]["pin"]:
                        self.pin = news["trip"]["pin"]
                    self.note("rider", state + (" (ended)" if news["trip"]["ended_at"] else ""))
                    if state not in BUSY:
                        break
        finally:
            for job in jobs:
                job.cancel()

    async def drive(self, n: int, driver: RideDriver, phone: simulator.Phone, lose: bool) -> None:
        who, run = f"driver {n + 1}", sync_to_async
        while True:
            news = await phone.hear("offer", "offer.taken", "trip.update", "error")
            if news["type"] == "error":
                self.note(who, news["code"])
            elif news["type"] == "offer.taken":
                self.note(who, "another driver was first")
            elif news["type"] == "offer":
                self.note(who, f"is asked, {news['offer']['away_m']} m away")
                if lose:
                    await phone.close()
                    self.note(who, "LOST THE LINE")
                    return
                # the farther drivers think longer
                await asyncio.sleep(1 + n + random.random())  # noqa: S311 (no secret)
                await phone.say("offer.accept", offer_id=news["offer"]["id"])
            elif news["trip"]["state"] == "ARRIVING":
                trip_id = news["trip"]["id"]
                self.note(who, "comes")
                await asyncio.sleep(2)
                await phone.say("location", lng=self.start.x, lat=self.start.y, accuracy=8)
                await asyncio.sleep(1)
                await run(trips.arrived)(driver=driver, trip_id=trip_id)
                await asyncio.sleep(1)
                await run(trips.start)(driver=driver, trip_id=trip_id, pin=self.pin)
                await asyncio.sleep(2)
                done = await run(trips.end)(driver=driver, trip_id=trip_id)
                self.note(who, f"collects {done.fare_final}")
                await run(trips.collected)(driver=driver, trip_id=trip_id)


def _drivers(most: int) -> list[tuple[RideDriver, DriverVehicleLink]]:
    """Drivers who may drive now: those of an earlier run, else new ones from the demo licences
    and e-rickshaws."""
    ready = [
        (link.driver, link)
        for link in DriverVehicleLink.objects.select_related("driver__account", "vehicle")
        .filter(revoked_at__isnull=True, driver__account__name="Simulated driver")
        .order_by("created_at")
        if not onboarding.problems(link.driver, link)
    ]
    used = {str(link.vehicle_id) for _, link in ready}
    today = timezone.localdate()
    licences = Licence.objects.filter(
        kind="DRIVING", holder_person__isnull=False, valid_until__gt=today + timedelta(days=1)
    ).exclude(ride_drivers__status__in=[s for s in DriverStatus.values if s != "CLOSED"])
    cars = iter(Vehicle.objects.filter(status="REGISTERED").exclude(pk__in=used).order_by("pk"))
    for n, licence in enumerate(licences):
        if len(ready) >= most:
            break
        account, _ = RideAccount.objects.get_or_create(
            mobile=f"+88017990009{n + 1:02d}",
            defaults={"name": "Simulated driver", "person": licence.holder_person},
        )
        if hasattr(account, "driver"):
            continue
        driver = RideDriver.objects.create(
            account=account, licence=licence, status=DriverStatus.APPROVED
        )
        for car in cars:
            owner = onboarding.current_owner(car)
            if not isinstance(owner, VehicleOwnership):
                continue
            link = DriverVehicleLink.objects.create(
                driver=driver, vehicle=car, owner_person=owner.person,
                method=ConsentMethod.OWNER_OTP,
            )  # fmt: skip
            if not onboarding.problems(driver, link):
                ready.append((driver, link))
                break
            link.delete()
    if len(ready) < most:
        raise CommandError(f"Only {len(ready)} of {most} drivers could be made from the data.")
    return ready[:most]
