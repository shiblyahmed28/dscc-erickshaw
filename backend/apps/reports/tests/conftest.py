# ruff: noqa: F811
"""A hand-built fleet with known answers for the reporting tests.

Zone A (the workflow test world's zone) and zone B (second zone, east of A, both with square
boundaries); two owners; six live registrations plus one cancelled:

| reg | zone | owner | state                                          | eligible |
| --- | ---- | ----- | ---------------------------------------------- | -------- |
| r1  | A    | o1    | active, valid fitness                          | yes      |
| r2  | A    | o1    | active, NO fitness                             | no       |
| r3  | A    | o1    | SUSPENDED, valid fitness                       | no       |
| r4  | B    | o2    | active, valid fitness, cycle 2 OVERDUE, owes 5000 | no    |
| r5  | B    | o2    | active, valid fitness, registration expired yesterday | no |
| r6  | B    | o2    | active, valid fitness, 2 seats                 | yes      |
| r7  | B    | o2    | CANCELLED (never counted)                      | -        |
"""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.compliance.models import (
    AnnualCycle,
    Checklist,
    FitnessCertificate,
    Inspection,
    InspectionCentre,
)
from apps.core import rules
from apps.core.models import RegulatoryRule
from apps.finance import invoices
from apps.fleet.enums import RegistrationStatus
from apps.fleet.models import Registration, VehicleOwnership, open_period
from apps.fleet.tests.factories import make_row_vehicle, make_zone
from apps.ops import services as scans
from apps.ops.tests.conftest import IN_ZONE, square
from apps.reports import cache
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_limits import owner_of

_serial = iter(range(1, 100_000))


@pytest.fixture(autouse=True)
def _seeds(masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)


def make_registration(owner, zone, *, status=RegistrationStatus.ACTIVE, capacity=4, **over):
    n = next(_serial)
    vehicle = make_row_vehicle(op_zone=zone, passenger_capacity=capacity)
    VehicleOwnership.objects.create(
        vehicle=vehicle, person=owner, period=open_period(), acquired_by="NEW"
    )
    values = dict(
        registration_no=f"DSCC-ER-R-{n:06d}", vehicle=vehicle, owner_person=owner, op_zone=zone,
        # the area code is the **zone's** code copied at issue (four characters) — the serial
        # lives in ``plate_serial``, so the pair stays unique without a growing code
        area_code_bn=zone.area_code_bn, area_code_en=zone.area_code_en,
        plate_serial=n, plate_no_bn=f"bn-{n}",
        plate_no_en=f"en-{n}", first_registered_on=date.today(), valid_from=date.today(),
        valid_until=date(2038, 1, 1), economic_life_end=date(2038, 1, 1), status=status,
    )  # fmt: skip
    values.update(over)
    if values["valid_until"] <= values["valid_from"]:  # an expired registration started earlier
        values["valid_from"] = values["valid_until"] - timedelta(days=30)
    return Registration.objects.create(**values)


def make_certificate(reg, actor, *, issued_on=None, valid_until=None, status="VALID"):
    n = next(_serial)
    today = date.today()
    centre, checklist = InspectionCentre.objects.first(), Checklist.objects.first()
    assert centre is not None and checklist is not None
    insp = Inspection.objects.create(
        inspection_no=f"INS-R-{n:06d}", vehicle=reg.vehicle, centre=centre, inspector=actor,
        checklist=checklist, kind="INITIAL", completed_at=timezone.now(), result="PASS",
    )  # fmt: skip
    return FitnessCertificate.objects.create(
        cert_no=f"FIT-R-{n:06d}", vehicle=reg.vehicle, inspection=insp, status=status,
        issued_on=issued_on or today - timedelta(days=10),
        valid_until=valid_until or today + timedelta(days=300),
    )  # fmt: skip


@pytest.fixture
def fleet(world):
    """The table in the module docstring, with geometry for the scans."""
    a = world.zone
    a.boundary = square(90.40, 23.70, 90.41, 23.71)
    a.save()
    b = make_zone("Z8", "খ", "KHA")
    b.boundary = square(90.41, 23.70, 90.42, 23.71)
    b.save()
    actor = world.actor
    o1, o2 = owner_of(world, "1"), owner_of(world, "2")
    r1 = make_registration(o1, a)
    r2 = make_registration(o1, a)
    r3 = make_registration(o1, a, status=RegistrationStatus.SUSPENDED)
    r4 = make_registration(o2, b)
    r5 = make_registration(o2, b, valid_until=date.today() - timedelta(days=1))
    r6 = make_registration(o2, b, capacity=2)
    r7 = make_registration(o2, b, status=RegistrationStatus.CANCELLED)
    for reg in (r1, r3, r4, r5, r6):
        make_certificate(reg, actor)
    today = date.today()
    AnnualCycle.objects.create(
        registration=r4, cycle_no=2, period_start=today - timedelta(days=30),
        period_end=today + timedelta(days=335), renewal_due_on=today - timedelta(days=30),
        status="OVERDUE",
    )  # fmt: skip
    owed = invoices.create_invoice(
        actor=actor, kind="RENEWAL", lines=[("RENEW_4P", 1)], payer_person=o2, registration=r4
    )
    paid1 = invoices.create_invoice(
        actor=actor, kind="FITNESS", lines=[("FITNESS", 1)], payer_person=o1, registration=r1
    )
    invoices.mock_pay(actor=actor, invoice_id=paid1.pk)
    paid2 = invoices.create_invoice(
        actor=actor, kind="RENEWAL", lines=[("RENEW_2P", 1)], payer_person=o2, registration=r6
    )
    invoices.record_counter_payment(actor=actor, invoice=paid2, receipt_no="R-9")
    return SimpleNamespace(
        world=world, a=a, b=b, actor=actor, o1=o1, o2=o2, owed=owed,
        r1=r1, r2=r2, r3=r3, r4=r4, r5=r5, r6=r6, r7=r7,
    )  # fmt: skip


@pytest.fixture
def full(fleet):
    """The fleet plus scans, applications and a lowered NID limit."""
    now = timezone.now()
    RegulatoryRule.objects.filter(code="MAX_REG_PER_NID", effective_to__isnull=True).update(
        value={"limit": 2, "mode": "WARN"}
    )
    rules.bump_version()
    actor = fleet.actor
    scans.record_scan(actor=actor, registration=fleet.r1, lon=IN_ZONE[0], lat=IN_ZONE[1])
    scans.record_scan(actor=actor, registration=fleet.r2, lon=IN_ZONE[0], lat=IN_ZONE[1])
    scans.record_scan(actor=actor, registration=fleet.r6, lon=IN_ZONE[0], lat=IN_ZONE[1])  # B in A

    def app(n, zone, state, *, sla_days, decided=False):
        return Application.objects.create(
            application_no=f"APP-R-{n}", type="NEW", state=state, op_zone=zone,
            submitted_at=now, sla_due_on=date.today() + timedelta(days=sla_days),
            decided_at=now if decided else None, applicant_person=fleet.o1,
        )  # fmt: skip

    # W5.1 statuses: two just submitted (waiting for the fitness fee), one with the DSCC
    # verification officer, one approved
    app(1, fleet.a, "FITNESS_FEE_DUE", sla_days=-3)
    app(2, fleet.a, "FITNESS_FEE_DUE", sla_days=5)
    app(3, fleet.b, "UNDER_DSCC_VERIFICATION", sla_days=-1)
    app(4, fleet.a, "REGISTERED", sla_days=5, decided=True)
    app(5, fleet.b, "REJECTED", sla_days=5, decided=True)
    cache.invalidate()
    return fleet
