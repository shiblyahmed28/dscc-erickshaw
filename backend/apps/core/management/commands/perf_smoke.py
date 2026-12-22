"""X18-T8: the performance smoke. QA stack only (``QA_STACK=1``).

``perf_smoke endpoints``: each endpoint is called ``--runs`` times (after one warm-up) through the
real URL router and middleware, as the super admin or as a citizen; it prints the p50 and p95 in
milliseconds and the number of SQL queries of one call. ``perf_smoke load``: ``--users`` threads
call the citizen home, the application detail and the officer queue for ``--seconds`` and print the
error count and the p95. Nothing is sent; no NID, token or password is printed.
"""

import os
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, connections
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.iam.enums import UserType
from apps.iam.models import User
from apps.person.models import Person
from apps.workflow.models import Application

OFFICER_PATHS = [
    "/api/v1/workflow/applications/?page_size=25",
    "/api/v1/workflow/applications/?state=UNDER_DSCC_VERIFICATION&page_size=25",
    "/api/v1/workflow/applications/?search=LOAD-A-00001",
    "/api/v1/fleet/vehicles/?page_size=25",
    "/api/v1/fleet/vehicles/?search=LOADCH0000",
    "/api/v1/fleet/registrations/?page_size=25",
    "/api/v1/person/persons/?page_size=25",
    "/api/v1/person/persons/?search=LOAD",
    "/api/v1/finance/invoices/?page_size=25",
    "/api/v1/finance/invoices/?status=UNPAID&page_size=25",
    "/api/v1/finance/payments/",
    "/api/v1/enforcement/cases/",
    "/api/v1/audit-logs-placeholder",  # replaced below
    "/api/v1/iam/users/",
    "/api/v1/geo/op-zones/",
    "/api/v1/core/settings/",
    "/api/v1/notify/messages/",
    "/api/v1/reports/kpis/",
    "/api/v1/reports/pipeline/",
    "/api/v1/reports/map-summary/",
    "/api/v1/reports/activity/",
    "/api/v1/reports/fixed/reports/",
]
OFFICER_PATHS[12] = "/api/v1/core/audit-logs/"
CITIZEN_PATHS = [
    "/api/v1/citizen/applications/",
    "/api/v1/citizen/actions/",
    "/api/v1/citizen/vehicles/",
    "/api/v1/citizen/invoices/",
    "/api/v1/citizen/dues/",
    "/api/v1/citizen/notifications/",
]
HOST = "localhost"


def _pct(values: list[float], p: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, round(p * (len(values) - 1)))]


def _client(user) -> APIClient:
    c = APIClient(HTTP_HOST=HOST)
    c.force_authenticate(user)
    return c


class Command(BaseCommand):
    help = "QA only: endpoint p95 table and a concurrent load run."

    def add_arguments(self, parser):
        parser.add_argument("mode", choices=["endpoints", "load"])
        parser.add_argument("--runs", type=int, default=20)
        parser.add_argument("--users", type=int, default=50)
        parser.add_argument("--seconds", type=int, default=300)

    def handle(self, *args, **opts):
        if os.environ.get("QA_STACK") != "1" or not settings.DEBUG:
            raise CommandError("perf_smoke runs only on the QA stack.")
        settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, HOST]
        self.officer = User.objects.filter(is_superuser=True).first()
        self.citizen = self._citizen()
        if opts["mode"] == "endpoints":
            self._endpoints(opts["runs"])
        else:
            self._load(opts["users"], opts["seconds"])

    def _citizen(self):
        person = Person.objects.filter(name_en__startswith="LOAD Owner").first()
        if person is None:
            raise CommandError("Run seed_qa_load first.")
        user, _ = User.objects.get_or_create(
            email="load.citizen@qa.example",
            defaults={"user_type": UserType.CITIZEN, "person": person},
        )
        return user

    def _endpoints(self, runs: int) -> None:
        self.stdout.write("| endpoint | as | p50 ms | p95 ms | queries | status |")
        self.stdout.write("| --- | --- | ---: | ---: | ---: | --- |")
        for who, user, paths in (
            ("officer", self.officer, OFFICER_PATHS),
            ("citizen", self.citizen, CITIZEN_PATHS),
        ):
            client = _client(user)
            for path in paths:
                client.get(path)  # warm-up (caches, plans)
                times, code = [], 0
                for _ in range(runs):
                    t = time.perf_counter()
                    code = client.get(path).status_code
                    times.append((time.perf_counter() - t) * 1000)
                with CaptureQueriesContext(connection) as ctx:
                    client.get(path)
                self.stdout.write(
                    f"| `{path}` | {who} | {statistics.median(times):.0f} | "
                    f"{_pct(times, 0.95):.0f} | {len(ctx)} | {code} |"
                )

    def _load(self, users: int, seconds: int) -> None:
        app = Application.objects.filter(applicant_person=self.citizen.person).first()
        mix = [
            ("citizen home", self.citizen, "/api/v1/citizen/applications/"),
            ("citizen actions", self.citizen, "/api/v1/citizen/actions/"),
            (
                "application detail",
                self.officer,
                f"/api/v1/workflow/applications/{app.pk}/" if app else CITIZEN_PATHS[0],
            ),
            ("officer queue", self.officer, "/api/v1/workflow/applications/?page_size=25"),
        ]
        results: dict[str, list[float]] = {name: [] for name, *_ in mix}
        errors: dict[str, int] = {name: 0 for name, *_ in mix}
        lock = threading.Lock()
        stop = time.monotonic() + seconds

        def worker(n: int) -> None:
            clients = {name: _client(user) for name, user, _ in mix}
            i = n
            while time.monotonic() < stop:
                name, _user, path = mix[i % len(mix)]
                i += 1
                t = time.perf_counter()
                try:
                    code = clients[name].get(path).status_code
                except Exception:
                    code = 599
                ms = (time.perf_counter() - t) * 1000
                with lock:
                    results[name].append(ms)
                    if code >= 400:
                        errors[name] += 1
            connections.close_all()

        with ThreadPoolExecutor(max_workers=users) as pool:
            list(pool.map(worker, range(users)))
        self.stdout.write(f"{users} users for {seconds} s")
        self.stdout.write("| call | requests | errors | p50 ms | p95 ms |")
        self.stdout.write("| --- | ---: | ---: | ---: | ---: |")
        for name, times in results.items():
            if times:
                self.stdout.write(
                    f"| {name} | {len(times)} | {errors[name]} | "
                    f"{statistics.median(times):.0f} | {_pct(times, 0.95):.0f} |"
                )
