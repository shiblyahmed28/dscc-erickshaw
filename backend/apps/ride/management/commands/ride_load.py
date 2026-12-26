"""Load check of the realtime service (RD1.3): many drivers send their position every few seconds
over their own web sockets. Measured at the telephone, from sending to the server's receipt, so
it holds the network and this program's own delay too. The accounts are made for the run and
deleted after it."""

import asyncio
import random
import resource
import time
import uuid
from collections import Counter
from typing import Any

import websockets
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.licensing.models import Licence
from apps.ride import live, selectors, simulator
from apps.ride.account_models import RideAccount, RideDevice, RideDriver, RideRefreshToken
from apps.ride.enums import DriverStatus

EVERY_S = 5


class Command(BaseCommand):
    help = "Dev only: positions of many drivers at once."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--drivers", type=int, default=2000)
        parser.add_argument("--seconds", type=int, default=120)

    def handle(self, *args: Any, **options: Any) -> None:
        simulator.need_dev()
        hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]  # each line is an open file
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
        area, licence = selectors.service_areas().first(), Licence.objects.first()
        if area is None or licence is None:
            raise CommandError("A service area and a licence of the demo data are needed.")
        self.start = area.boundary.point_on_surface
        run = uuid.uuid4().hex[:8]
        accounts = RideAccount.objects.bulk_create(
            RideAccount(mobile=f"load-{run}-{n}"[:20], name="Load test")
            for n in range(options["drivers"])
        )
        try:
            drivers = RideDriver.objects.bulk_create(
                # closed, so that they are never offered a trip
                RideDriver(account=a, licence=licence, status=DriverStatus.CLOSED)
                for a in accounts
            )
            signs = [simulator.sign_in(a, f"load-{run}") for a in accounts]
            for driver in drivers:
                live.set_duty(driver.pk, uuid.uuid4())
            self.stdout.write(f"{len(signs)} drivers signed in")
            asyncio.run(self.play(signs, options["seconds"]))
        finally:
            ids = [a.pk for a in accounts]
            for driver in RideDriver.objects.filter(account__in=ids):
                live.end_duty(driver.pk)
            RideRefreshToken.objects.filter(device__account__in=ids).delete()
            RideDevice.objects.filter(account__in=ids).delete()
            RideDriver.objects.filter(account__in=ids).delete()
            RideAccount.objects.filter(pk__in=ids).delete()

    async def play(self, signs: list[str], seconds: int) -> None:
        took: list[float] = []
        lost: list[str] = []
        gate = asyncio.Semaphore(50)
        ready = asyncio.Event()
        open_now = 0

        async def one(token: str) -> None:
            nonlocal open_now
            phone = simulator.Phone(token)
            try:
                async with gate:
                    await phone.open()
                open_now += 1
                await ready.wait()
                until = time.monotonic() + seconds
                lng = self.start.x + random.uniform(-0.01, 0.01)  # noqa: S311 (no secret)
                lat = self.start.y + random.uniform(-0.01, 0.01)  # noqa: S311
                await asyncio.sleep(random.uniform(0, EVERY_S))  # noqa: S311
                n = 0
                while time.monotonic() < until:
                    n += 1
                    lat += 0.0001 if n % 2 else -0.0001
                    sent = time.monotonic()
                    await phone.say("location", id=n, lng=lng, lat=lat, accuracy=8)
                    while (await phone.hear("location.ok", "error")).get("id") != n:
                        pass
                    took.append(time.monotonic() - sent)
                    await asyncio.sleep(max(0.0, EVERY_S - (time.monotonic() - sent)))
                await phone.close()
            except (OSError, websockets.WebSocketException, TimeoutError) as exc:
                lost.append(str(exc) or type(exc).__name__)
                open_now += not ready.is_set()

        began = time.monotonic()
        jobs = [asyncio.create_task(one(t)) for t in signs]
        while open_now < len(signs) and time.monotonic() - began < 120:
            await asyncio.sleep(0.2)
        self.stdout.write(f"{open_now} sockets open after {time.monotonic() - began:.0f} s")
        ready.set()
        await asyncio.gather(*jobs)
        took.sort()

        def at(part: float) -> str:
            return f"{took[min(len(took) - 1, int(len(took) * part))] * 1000:.0f} ms"

        self.stdout.write(
            f"{timezone.localdate()}: {len(signs)} drivers, one position every {EVERY_S} s for "
            f"{seconds} s: {len(took)} positions ({len(took) / seconds:.0f} a second), "
            f"p50 {at(0.5)}, p95 {at(0.95)}, p99 {at(0.99)}, most {at(1)}, {len(lost)} lines lost"
        )
        for why, count in Counter(lost).most_common(5):
            self.stdout.write(f"  {count} x {why}")
        if lost or took[int(len(took) * 0.95)] > 0.05:
            raise CommandError("Slower than 50 ms at the 95th percentile, or lines were lost.")
