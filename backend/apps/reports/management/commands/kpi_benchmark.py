"""Time the report selectors on a large synthetic fleet, in a **separate scratch database**.

``manage.py kpi_benchmark --vehicles 50000 --scans 1000000`` creates the database
``dscc_bench``, migrates and seeds it, fills it with synthetic data, times the KPIs, the 13
questions and a drill-down page, prints the timings against the targets and drops the database
(``--keep`` keeps it). It never touches the development data: the connection is pointed at the
scratch database for the duration of the run and restored afterwards.
"""

import statistics
import time
import uuid
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

BENCH_DB = "dscc_bench"
TARGET_KPI_MS = 500
TARGET_DRILL_MS = 300


class Command(BaseCommand):
    help = "Benchmark the KPI selectors on synthetic data in a scratch database."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--vehicles", type=int, default=50_000)
        parser.add_argument("--scans", type=int, default=1_000_000)
        parser.add_argument("--keep", action="store_true", help="do not drop the scratch database")
        parser.add_argument("--runs", type=int, default=20)

    def handle(self, *args: Any, **options: Any) -> None:
        original = connection.settings_dict["NAME"]
        if original == BENCH_DB:
            raise CommandError("already pointed at the scratch database")
        with connection.cursor() as cur:
            cur.execute(f'DROP DATABASE IF EXISTS "{BENCH_DB}"')
            cur.execute(f'CREATE DATABASE "{BENCH_DB}"')
        connection.close()
        connection.settings_dict["NAME"] = BENCH_DB
        try:
            self._run(int(options["vehicles"]), int(options["scans"]), int(options["runs"]))
        finally:
            connection.close()
            connection.settings_dict["NAME"] = original
            if not options["keep"]:
                with connection.cursor() as cur:
                    cur.execute(f'DROP DATABASE IF EXISTS "{BENCH_DB}"')
                self.stdout.write(f"dropped {BENCH_DB}")

    # ------------------------------------------------------------------ steps

    def _run(self, vehicles: int, scans: int, runs: int) -> None:
        from apps.reports import filters, selectors, services

        self.stdout.write("migrating and seeding the scratch database ...")
        call_command("migrate", verbosity=0)
        for seed in ("seed_rules", "seed_geo", "seed_permissions", "seed_roles"):
            call_command(seed, verbosity=0)
        user = self._admin()
        t0 = time.time()
        self._fill(vehicles, scans)
        self.stdout.write(f"data: {vehicles} vehicles, {scans} scans in {time.time() - t0:.0f}s")
        with connection.cursor() as cur:
            cur.execute("ANALYZE")
        t0 = time.time()
        services.refresh_kpi_daily()
        self.stdout.write(f"refresh of rpt_kpi_daily: {(time.time() - t0) * 1000:.0f} ms")

        f = filters.parse({"period": "30d"})
        kinds: list[tuple[str, Callable[[], Any], int]] = [
            ("kpis", lambda: selectors.kpis(user, f), TARGET_KPI_MS),
            ("questions (Q1-Q13)", lambda: selectors.answer_questions(user, f), TARGET_KPI_MS * 4),
            ("map summary", lambda: selectors.map_summary(user, f), TARGET_KPI_MS),
            (
                "drill-down page (registered)",
                lambda: selectors.rows(
                    "registered", list(selectors.drilldown(user, "registered", f)[:25])
                ),
                TARGET_DRILL_MS,
            ),
            (
                "drill-down page (not_eligible)",
                lambda: selectors.rows(
                    "not_eligible", list(selectors.drilldown(user, "not_eligible", f)[:25])
                ),
                TARGET_DRILL_MS,
            ),
        ]
        sample = selectors.kpis(user, f)
        if not sample["registered"]:
            raise CommandError("the benchmark user sees no vehicles: the numbers would be empty")
        self.stdout.write(
            "sample answer: registered={registered} eligible={eligible} observed={observed} "
            "out_of_zone={out_of_zone}".format(**sample)
        )
        self.stdout.write(f"\n{'what':36} {'median':>8} {'p95':>8} {'target':>8}")
        for name, fn, target in kinds:
            samples = []
            for _ in range(runs):
                t = time.perf_counter()
                fn()
                samples.append((time.perf_counter() - t) * 1000)
            samples.sort()
            p95 = samples[min(len(samples) - 1, int(len(samples) * 0.95))]
            verdict = "ok" if p95 <= target else "SLOW"
            median = statistics.median(samples)
            self.stdout.write(f"{name:36} {median:7.0f}ms {p95:7.0f}ms {target:7d}ms  {verdict}")

    def _admin(self) -> Any:
        from apps.iam import access
        from apps.iam.models import Role, User, UserRole

        user = User.objects.create_user("bench@dscc.local", None, user_type="STAFF")
        UserRole.objects.create(
            user=user, role=Role.objects.get(code="super_admin"), scope_type="ALL", scope_ids=[]
        )
        access.bump_user_version(user.pk)
        return user

    def _fill(self, vehicles: int, scans: int) -> None:
        """Synthetic fleet: zones from the geo seed, persons, vehicles, registrations (some
        suspended or without fitness), certificates and scans. Bulk inserts only."""
        from apps.compliance.models import (
            Checklist,
            FitnessCertificate,
            Inspection,
            InspectionCentre,
        )
        from apps.core import pii
        from apps.fleet.models import Registration, Vehicle, VehicleOwnership, open_period
        from apps.geo.models import OpZone
        from apps.iam.models import User
        from apps.ops.models import FieldScan
        from apps.person.models import OwnerProfile, Person

        call_command("seed_checklist", verbosity=0)
        call_command("seed_inspection_centres", verbosity=0)
        zones = list(OpZone.objects.order_by("code"))
        centre, checklist = InspectionCentre.objects.first(), Checklist.objects.first()
        inspector = User.objects.first()
        today = date.today()
        batch = 5000
        regs: list[Registration] = []
        for start in range(0, vehicles, batch):
            n = min(batch, vehicles - start)
            idx = range(start, start + n)
            owners_n = max(1, n // 2)
            persons = [
                Person(
                    name_bn="মালিক",
                    name_en=f"Owner {i}",
                    date_of_birth=date(1985, 1, 1),
                    gender="MALE",
                    nid_hash=f"bench-{i:08d}",
                    nid_last4=f"{i:013d}"[-4:],
                    # a real blob: reports decrypt the NID to show it in full (ADR-X01)
                    nid_encrypted=pii.encrypt(f"{i:013d}"),
                )
                for i in range(start, start + owners_n)
            ]
            Person.objects.bulk_create(persons)
            OwnerProfile.objects.bulk_create(
                [OwnerProfile(person=p, owner_no=f"B-{start + k}") for k, p in enumerate(persons)]
            )
            vs = [
                Vehicle(
                    chassis_no=f"BCH{i:09d}",
                    motor_no=f"BMT{i:09d}",
                    passenger_capacity=4 if i % 5 else 2,
                    op_zone=zones[i % len(zones)],
                )
                for i in idx
            ]
            Vehicle.objects.bulk_create(vs)
            VehicleOwnership.objects.bulk_create(
                [
                    VehicleOwnership(
                        vehicle=v,
                        person=persons[k % owners_n],
                        period=open_period(),
                        acquired_by="NEW",
                    )
                    for k, v in enumerate(vs)
                ]
            )
            rs = [
                Registration(
                    registration_no=f"B-{i:09d}",
                    vehicle=v,
                    owner_person=persons[k % owners_n],
                    op_zone=v.op_zone,
                    area_code_bn=f"{i // 10000:04d}",
                    area_code_en=f"{i // 10000:04d}",
                    plate_serial=i % 10000,
                    plate_no_bn=f"bb-{i}",
                    plate_no_en=f"be-{i}",
                    first_registered_on=today,
                    valid_from=today,
                    valid_until=date(2038, 1, 1),
                    economic_life_end=date(2038, 1, 1),
                    status="SUSPENDED" if i % 50 == 0 else "ACTIVE",
                )
                for k, (i, v) in enumerate(zip(idx, vs, strict=True))
            ]
            Registration.objects.bulk_create(rs)
            regs.extend(rs)
            with_fitness = [(i, v) for i, v in zip(idx, vs, strict=True) if i % 13 != 0]
            insps = [
                Inspection(
                    inspection_no=f"BI-{i:09d}",
                    vehicle=v,
                    centre=centre,
                    inspector=inspector,
                    checklist=checklist,
                    kind="INITIAL",
                    completed_at=timezone.now(),
                    result="PASS",
                )
                for i, v in with_fitness
            ]
            Inspection.objects.bulk_create(insps)
            FitnessCertificate.objects.bulk_create(
                [
                    FitnessCertificate(
                        cert_no=f"BF-{i:09d}",
                        vehicle=v,
                        inspection=ins,
                        status="VALID",
                        issued_on=today - timedelta(days=10),
                        valid_until=today + timedelta(days=300),
                    )
                    for (i, v), ins in zip(with_fitness, insps, strict=True)
                ]
            )
            self.stdout.write(f"  vehicles {start + n}/{vehicles}")
        now = timezone.now()
        results = ["OK", "OK", "OK", "NOT_ELIGIBLE", "OUT_OF_ZONE"]
        made = 0
        while made < scans:
            n = min(10_000, scans - made)
            FieldScan.objects.bulk_create(
                [
                    FieldScan(
                        registration=regs[(made + k) * 7919 % len(regs)],
                        source="FIELD_APP",
                        scanned_at=now - timedelta(minutes=(made + k) % (60 * 24 * 30)),
                        result=results[(made + k) % 5],
                        client_uuid=uuid.uuid4(),
                    )
                    for k in range(n)
                ]
            )
            made += n
            if made % 200_000 == 0:
                self.stdout.write(f"  scans {made}/{scans}")
        with connection.cursor() as cur:  # what record_scan keeps up to date one scan at a time
            cur.execute(
                "INSERT INTO ops_registration_last_seen (registration_id, scanned_at, result) "
                "SELECT DISTINCT ON (registration_id) registration_id, scanned_at, result "
                "FROM ops_field_scan WHERE registration_id IS NOT NULL "
                "ORDER BY registration_id, scanned_at DESC"
            )
