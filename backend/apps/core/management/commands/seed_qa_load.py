"""X18-T8: a large data set for the performance smoke. QA stack only (``QA_STACK=1``, DEBUG on).

Adds 40,000 owners, 50,000 vehicles, 40,000 registrations, 80,000 applications and 200,000 invoices
in batches. Every row is marked (``LOAD`` in a name, number or note) so ``--remove`` takes exactly
those rows out again. All data is invented (hard rule 20). It sends nothing and logs no NID.
"""

import hashlib
import os
import random
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice, Payee
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.fleet.models import Registration, Vehicle
from apps.geo.models import OpZone
from apps.person.models import Person
from apps.workflow.enums import ApplicationState, ApplicationType
from apps.workflow.models import Application

BATCH = 5000
MARK = "LOAD"
STATES = [
    ApplicationState.SUBMITTED, ApplicationState.UNDER_DSCC_VERIFICATION,
    ApplicationState.AWAITING_FINAL_APPROVAL, ApplicationState.REGISTERED,
    ApplicationState.COLLECTED, ApplicationState.RETURNED, ApplicationState.FITNESS_FEE_DUE,
    ApplicationState.REGISTRATION_FEE_DUE, ApplicationState.REJECTED,
]  # fmt: skip


def _batches(total: int):
    for start in range(0, total, BATCH):
        yield range(start, min(start + BATCH, total))


class Command(BaseCommand):
    help = "QA only: add (or --remove) the large performance data set."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true")
        parser.add_argument("--scale", type=float, default=1.0, help="1 = the full set")

    def handle(self, *args, **opts):
        if os.environ.get("QA_STACK") != "1" or not settings.DEBUG:
            raise CommandError("seed_qa_load runs only on the QA stack.")
        if opts["remove"]:
            return self._remove()
        scale = opts["scale"]
        if Vehicle.objects.filter(chassis_no__startswith=MARK).exists():
            raise CommandError("The load set is already there; run with --remove first.")
        rng = random.Random(18)  # noqa: S311  (test data, not a secret)
        zones = list(OpZone.objects.all())
        payee = Payee.objects.first()
        if not zones or payee is None:
            raise CommandError("Run seed_demo first: no zones or payee.")
        n_person, n_vehicle = int(40_000 * scale), int(50_000 * scale)
        n_reg, n_app, n_inv = int(40_000 * scale), int(80_000 * scale), int(200_000 * scale)
        persons = self._persons(n_person)
        vehicles = self._vehicles(n_vehicle, zones)
        self._registrations(n_reg, vehicles, persons, zones, rng)
        apps = self._applications(n_app, vehicles, persons, zones, rng)
        self._invoices(n_inv, apps, persons, payee, rng)
        self.stdout.write(
            f"load set: {n_person} owners, {n_vehicle} vehicles, {n_reg} registrations, "
            f"{n_app} applications, {n_inv} invoices"
        )

    # ------------------------------------------------------------------ builders

    def _persons(self, total):
        ids = []
        for chunk in _batches(total):
            rows = []
            for i in chunk:
                nid_hash = hashlib.sha256(f"{MARK}-nid-{i}".encode()).hexdigest()
                p = Person(
                    nid_hash=nid_hash,
                    nid_last4=f"{i % 10000:04d}",
                    name_bn=f"লোড মালিক {i}",
                    name_en=f"{MARK} Owner {i}",
                    date_of_birth=date(1970, 1, 1) + timedelta(days=i % 9000),
                    gender="MALE",
                    mobile=f"01{700000000 + i}",
                )
                rows.append(p)
                ids.append(p.pk)
            Person.objects.bulk_create(rows)
        return ids

    def _vehicles(self, total, zones):
        ids = []
        for chunk in _batches(total):
            rows = []
            for i in chunk:
                v = Vehicle(
                    chassis_no=f"{MARK}CH{i:08d}",
                    motor_no=f"{MARK}MO{i:08d}",
                    op_zone=zones[i % len(zones)],
                    passenger_capacity=4 if i % 3 else 2,
                    status=VehicleStatus.DRAFT,
                    manufacture_year=2020 + i % 6,
                )
                rows.append(v)
                ids.append((v.pk, zones[i % len(zones)]))
            Vehicle.objects.bulk_create(rows)
        return ids

    def _registrations(self, total, vehicles, persons, zones, rng):
        today = timezone.localdate()
        for chunk in _batches(total):
            rows = []
            for i in chunk:
                vid, zone = vehicles[i]
                rows.append(
                    Registration(
                        registration_no=f"{MARK}-R-{i:07d}",
                        vehicle_id=vid,
                        owner_person_id=persons[i % len(persons)],
                        op_zone=zone,
                        area_code_bn="লোড",
                        area_code_en=MARK,
                        plate_serial=i + 1,
                        plate_no_bn=f"লোড-{i + 1}",
                        plate_no_en=f"{MARK}-{i + 1}",
                        first_registered_on=today - timedelta(days=rng.randint(30, 1500)),
                        valid_from=today - timedelta(days=30),
                        valid_until=today + timedelta(days=rng.randint(60, 4000)),
                        economic_life_end=today + timedelta(days=4000),
                        status=RegistrationStatus.ACTIVE,
                    )
                )
            Registration.objects.bulk_create(rows)

    def _applications(self, total, vehicles, persons, zones, rng):
        ids = []
        now = timezone.now()
        for chunk in _batches(total):
            rows = []
            for i in chunk:
                vid, zone = vehicles[i % len(vehicles)]
                state = STATES[i % len(STATES)]
                a = Application(
                    application_no=f"{MARK}-A-{i:07d}",
                    type=ApplicationType.NEW,
                    applicant_person_id=persons[i % len(persons)],
                    vehicle_id=vid,
                    op_zone=zone,
                    state=state,
                    submitted_at=now - timedelta(days=rng.randint(0, 400)),
                    sla_due_on=date.today() + timedelta(days=rng.randint(-20, 30)),
                )
                rows.append(a)
                ids.append(a.pk)
            Application.objects.bulk_create(rows)
        return ids

    def _invoices(self, total, apps, persons, payee, rng):
        today = timezone.localdate()
        for chunk in _batches(total):
            rows = []
            for i in chunk:
                paid = i % 3 != 0
                amount = Decimal(rng.choice((500, 1000, 2000, 5000)))
                rows.append(
                    Invoice(
                        invoice_no=f"{MARK}-I-{i:08d}",
                        kind=InvoiceKind.APPLICATION,
                        payee=payee,
                        payer_person_id=persons[i % len(persons)],
                        application_id=apps[i % len(apps)],
                        issue_date=today - timedelta(days=rng.randint(0, 400)),
                        due_date=today + timedelta(days=rng.randint(-30, 30)),
                        subtotal=amount,
                        total=amount,
                        paid_total=amount if paid else Decimal(0),
                        status=InvoiceStatus.PAID if paid else InvoiceStatus.UNPAID,
                        note=MARK,
                    )
                )
            Invoice.objects.bulk_create(rows)

    # ------------------------------------------------------------------ removal

    def _remove(self):
        from apps.iam.models import User

        User.objects.filter(email="load.citizen@qa.example").delete()  # the perf_smoke citizen
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute("DELETE FROM finance_invoice WHERE note = %s", [MARK])
            cur.execute(
                "DELETE FROM workflow_application WHERE application_no LIKE %s", [f"{MARK}-A-%"]
            )
            cur.execute(
                "DELETE FROM fleet_registration WHERE registration_no LIKE %s", [f"{MARK}-R-%"]
            )
            cur.execute("DELETE FROM fleet_vehicle WHERE chassis_no LIKE %s", [f"{MARK}CH%"])
            cur.execute("DELETE FROM person_person WHERE name_en LIKE %s", [f"{MARK} Owner %"])
        self.stdout.write("load set removed")
