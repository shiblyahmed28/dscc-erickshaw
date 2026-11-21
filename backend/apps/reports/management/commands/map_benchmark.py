"""Times the map endpoints on a scratch database: ``DATABASES['default']`` must be a throw-away DB
(run with ``DB_NAME=dscc_bench``). Refuses to run against a database that holds real registrations
unless ``--force`` is given. Builds ~2,000 vehicles' worth of scans around the sample garages."""

import random
import time
import uuid
from typing import Any

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from rest_framework.test import APIClient

from apps.fleet.models import Registration
from apps.iam.models import User
from apps.ops.enums import ScanResult, ScanSource
from apps.ops.models import FieldScan


class Command(BaseCommand):
    help = "Time /reports/map/* and the layer endpoints with bbox/zoom (scratch database only)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--scans", type=int, default=20000)
        parser.add_argument("--user", default="")
        parser.add_argument("--force", action="store_true")

    def handle(self, *args: Any, **opts: Any) -> None:
        regs = list(Registration.objects.values_list("pk", flat=True)[:2000])
        if not regs:
            raise CommandError("No registrations: seed the scratch database first (make seed).")
        if Registration.objects.count() < 50 and not opts["force"]:
            raise CommandError("Too few registrations to be a benchmark database; use --force.")
        user = User.objects.filter(email=opts["user"]).first() if opts["user"] else None
        user = user or User.objects.filter(is_superuser=True).first()
        if user is None:
            raise CommandError("No superuser to call the API as.")
        rng = random.Random(7)  # noqa: S311
        existing = FieldScan.objects.count()
        if existing < opts["scans"]:
            from django.utils import timezone

            now = timezone.now()
            batch = [
                FieldScan(
                    registration_id=rng.choice(regs),
                    location=Point(rng.uniform(90.36, 90.46), rng.uniform(23.68, 23.76), srid=4326),
                    scanned_at=now,
                    source=ScanSource.DEMO,
                    result=ScanResult.OK,
                    client_uuid=uuid.uuid4(),
                )
                for _ in range(opts["scans"] - existing)
            ]
            FieldScan.objects.bulk_create(batch, batch_size=2000, ignore_conflicts=True)
        client = APIClient()
        client.force_authenticate(user)
        bbox = "90.33,23.66,90.50,23.78"
        calls = [
            "/api/v1/reports/map-summary/?period=today",
            f"/api/v1/reports/map/heat/?window=24h&zoom=12&bbox={bbox}",
            f"/api/v1/reports/map/heat/?window=active&zoom=15&bbox={bbox}",
            f"/api/v1/reports/map/scans/?window=24h&bbox={bbox}",
            f"/api/v1/geo/op-zones/geojson/?zoom=12&bbox={bbox}",
            f"/api/v1/geo/wards/geojson/?zoom=12&bbox={bbox}",
            f"/api/v1/geo/garages/geojson/?bbox={bbox}",
        ]
        self.stdout.write(f"{'endpoint':<70} cold ms  warm ms  bytes")
        for url in calls:
            t0 = time.perf_counter()
            r = client.get(url)
            cold = (time.perf_counter() - t0) * 1000
            t0 = time.perf_counter()
            client.get(url)
            warm = (time.perf_counter() - t0) * 1000
            self.stdout.write(
                f"{url[8:78]:<70} {cold:7.0f} {warm:8.0f}  {len(r.content)} ({r.status_code})"
            )
