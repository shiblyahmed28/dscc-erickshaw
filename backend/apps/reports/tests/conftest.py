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

X8.1's review found that six of the thirteen "one test per report" tests were **vacuous**: the
fixture had no garage, no charging point, no enforcement case, no driving licence, no
manufacturer and no licence fee, so those reports returned zero rows and their assertions never
ran. The fixture therefore also builds:

- **two places** — a garage in zone A (with a primary garage link from r1, so it is occupied and
  so the ward filters have something to find) and a charging point in zone B;
- **an open renewal cycle** past its renewal date with an unpaid invoice, so the dues report has
  an overdue row and cannot pass vacuously;
- **a licence fee** — an ``MFR_LIC`` invoice, paid — so the licence fee report has a row;
- **a driving licence** for o1, so the driving licences report has a row;
- **a manufacturer with an approved model, a MODEL licence and a quota**, and a chassis sold to
  o2 and registered as r4, so the manufacturer and the chassis reports have rows;
- **an enforcement case** against r1 with a fine invoice that is paid, so the fines report has a
  row and the revenue reports see the fine's money.
"""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.contrib.gis.geos import Point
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
from apps.fleet.models import (
    ApprovedModel,
    ChassisMaster,
    ChassisSale,
    Registration,
    VehicleGarage,
    VehicleOwnership,
    open_period,
)
from apps.fleet.tests.factories import make_row_vehicle, make_zone
from apps.geo.models import SRID, ChargingPoint, Garage, Ward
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
    # X8.1's review: the fines report needs an offence to file a case under, and the case needs
    # a police division — so both are seeded here rather than in the fixture's builders
    call_command("seed_offences", verbosity=0)
    call_command("seed_police", verbosity=0)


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
    """A fitness certificate for ``reg``'s vehicle.

    It is issued **today** by default: the fitness report reads the period, and a certificate
    issued a fortnight ago is outside "today" — so the report would have no row to show."""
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
        issued_on=issued_on or today,
        valid_until=valid_until or today + timedelta(days=300),
    )  # fmt: skip


def make_ward(zone, number):
    """A ward of ``zone`` — the places are laid out by ward, so the ward is what the reports
    group them by and what the ward filter narrows."""
    ward = Ward.objects.filter(op_zone=zone, number=number).first()
    if ward is not None:
        return ward
    return Ward.objects.create(
        number=number, name_bn=f"ওয়ার্ড {number}", name_en=f"Ward {number}", op_zone=zone
    )


def make_garage(actor, ward, owner, *, charging=False, capacity=10):
    """A garage in ``ward``, with a real GARAGE licence (X7.3: a garage is created only by a
    licence, so a garage without one cannot take a vehicle).

    The licence is **backdated** (the way the world's maker licence is — ADR-X31): a test that
    travels back in time would otherwise find the garage unlicensed."""
    from apps.licensing import services as licensing_services

    n = next(_serial)
    garage = Garage.objects.create(
        garage_no=f"GAR-R-{n:06d}",
        name_bn="গ্যারেজ",
        name_en=f"Garage {n}",
        owner_person=owner,
        ward=ward,
        location=Point(90.405, 23.705, srid=SRID),
        capacity=capacity,
        has_charging=charging,
        status="ACTIVE",
    )
    licence = licensing_services.issue(
        actor=actor,
        kind="GARAGE",
        holder_person=owner,
        subject=garage,
        ward=ward,
        valid_from=date.today() - timedelta(days=90),
    )
    garage.licence_no = licence.licence_no
    garage.licence_valid_to = licence.valid_until
    garage.save(update_fields=["licence_no", "licence_valid_to", "updated_at"])
    return garage


def make_charging_point(actor, ward, owner, *, capacity=5):
    """A charging point in ``ward``, with a real CHARGING licence."""
    from apps.licensing import services as licensing_services

    n = next(_serial)
    point = ChargingPoint.objects.create(
        name_bn="চার্জিং পয়েন্ট",
        name_en=f"Charging Point {n}",
        owner_person=owner,
        ward=ward,
        location=Point(90.406, 23.706, srid=SRID),
        capacity=capacity,
        status="ACTIVE",
    )
    licence = licensing_services.issue(
        actor=actor,
        kind="CHARGING",
        holder_person=owner,
        subject=point,
        ward=ward,
        valid_from=date.today() - timedelta(days=90),
    )
    point.licence_no = licence.licence_no
    point.licence_valid_to = licence.valid_until
    point.save(update_fields=["licence_no", "licence_valid_to", "updated_at"])
    return point


def make_driving_licence(actor, holder, ward):
    """A DRIVING licence for ``holder`` — so the driving licences report has a row.

    The report reads the licences by their **issued_at**, so the licence is issued today."""
    from apps.licensing import services as licensing_services

    return licensing_services.issue(
        actor=actor,
        kind="DRIVING",
        holder_person=holder,
        ward=ward,
        valid_from=date.today() - timedelta(days=30),
    )


def make_manufacturer(actor, *, quota=100):
    """A manufacturer with its organisation, an approved model and a MODEL licence with a quota.

    The MODEL licence is what the manufacturer report's quota columns come from (X5.5), and the
    model's chassis are what the quota is counted against."""
    from apps.fleet import services as fleet_services
    from apps.licensing import services as licensing_services

    n = next(_serial)
    maker = fleet_services.create_manufacturer(
        actor=actor,
        code=f"MFR-R-{n:04d}",
        name_bn=f"নির্মাতা {n}",
        name_en=f"Maker {n}",
        licence_no=f"MFR-LIC-{n:04d}",
        licence_valid_to=date.today() + timedelta(days=300),
    )
    model = ApprovedModel.objects.create(
        manufacturer=maker,
        model_name=f"Model {n}",
        passenger_capacity=4,
        approved_on=date.today() - timedelta(days=60),
    )
    maker_licence = licensing_services.selectors.manufacturer_licence(maker.organisation_id)
    # X5.3 (ADR-X43): a MODEL licence of a company whose own licence names no person may have
    # no holder person either — the company holds it.
    model_licence = licensing_services.issue(
        actor=actor,
        kind="MODEL",
        organisation=maker.organisation,
        subject=model,
        quota_total=quota,
        parent=maker_licence,
    )
    return maker, model, model_licence


def make_chassis(actor, maker, model, vehicle, *, sold_to=None, sold_on=None):
    """A chassis of ``maker``'s, used by ``vehicle`` and (optionally) sold to somebody.

    A chassis that stands in a vehicle is ``USED`` — the constraint says so: only a USED chassis
    may name its vehicle."""
    n = next(_serial)
    chassis = ChassisMaster.objects.create(
        manufacturer=maker,
        chassis_no=f"CH-R-{n:06d}",
        motor_no=f"MT-R-{n:06d}",
        model=model.model_name,
        seat_capacity=model.passenger_capacity,
        status="USED",
        approved_model=model,
        used_by_vehicle=vehicle,
    )
    # the vehicle points back at its chassis (the vehicle's ``chassis_master`` link)
    vehicle.chassis_master = chassis
    vehicle.save(update_fields=["chassis_master", "updated_at"])
    if sold_to is not None:
        from apps.core import pii

        buyer_nid = pii.plain_nid(sold_to)
        ChassisSale.objects.create(
            chassis=chassis,
            method="CASH",
            dealer_name="Dealer",
            sold_on=sold_on or date.today() - timedelta(days=40),
            invoice_no=f"SALE-{n:06d}",
            buyer_nid_encrypted=pii.encrypt(buyer_nid),
            buyer_nid_last4=buyer_nid[-4:],
        )
    return chassis


def make_police_actor(django_user_model):
    """A police officer who may record a violation and take the money.

    A case is filed by somebody holding ``violation.record`` — the world's actor is a counter
    operator, so the case gets its own officer (a ``case_officer`` of the Police
    organisation)."""
    from apps.iam.models import Role, UserRole
    from apps.iam.testing import user_kwargs_for_role

    n = next(_serial)
    user = django_user_model.objects.create_user(
        f"case_officer{n}@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Case Officer {n}",
        **user_kwargs_for_role("case_officer"),
    )
    UserRole.objects.create(user=user, role=Role.objects.get(code="case_officer"))
    from apps.iam import access

    access.bump_user_version(user.pk)
    return user


def make_case(actor, registration, owner, *, paid=False):
    """A Rule 19 case against ``registration``'s vehicle, with its fine invoice.

    The fine invoice is **paid** by default, so the fines report has a paid row and the revenue
    reports see the fine's money — otherwise the "paid" and "unpaid" columns would be empty."""
    from apps.enforcement import services as enforcement_services
    from apps.enforcement.enums import SubjectType
    from apps.finance.enums import InvoiceStatus, PaymentStatus
    from apps.police.models import PoliceDivision

    division = PoliceDivision.objects.first()
    assert division is not None, "seed_police did not make a division"
    case = enforcement_services.file_case(
        actor=actor,
        offence_code="R19-OVERSPEED",
        subject_type=SubjectType.VEHICLE,
        subject_id=registration.vehicle_id,
        police_division_id=division.pk,
        request=None,
    )
    if paid:
        invoice = case.fine_invoice
        if invoice is not None:
            from apps.finance import payments

            payment = payments.start_online_payment(
                actor=actor,
                invoice_id=invoice.pk,
                channel="BKASH",
                return_url="http://testserver/citizen/payments/return",
            )
            from apps.finance.tests.test_payments import through_checkout

            through_checkout(payment, PaymentStatus.SUCCESS)
            invoice.refresh_from_db()
            assert invoice.status == InvoiceStatus.PAID
    return case


@pytest.fixture
def fleet(world, django_user_model):
    """The table in the module docstring, with geometry for the scans — and the rows the
    thirteen reports need so that none of their tests is vacuous."""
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

    # ---- the places: a garage in zone A (with a vehicle standing in it) and a charging point
    # in zone B. The vehicle that stands in the garage is **r3** — a vehicle may have only one
    # primary garage link, and the tests that make their own link use r1 and r2.
    ward_a = make_ward(a, 11)
    ward_b = make_ward(b, 12)
    garage = make_garage(actor, ward_a, o1, charging=True)
    point = make_charging_point(actor, ward_b, o2)
    VehicleGarage.objects.create(
        vehicle=r3.vehicle, garage=garage, period=open_period(), is_primary=True
    )

    # ---- an **open** renewal cycle past its renewal date, with money owed
    # (the report reads the OPEN cycles; the OVERDUE one above is there so the report's status
    # filter has something to narrow away)
    open_invoice = invoices.create_invoice(
        actor=actor, kind="RENEWAL", lines=[("RENEW_4P", 1)], payer_person=o1, registration=r2
    )
    open_cycle = AnnualCycle.objects.create(
        registration=r2,
        cycle_no=1,
        period_start=today - timedelta(days=400),
        period_end=today - timedelta(days=35),
        renewal_due_on=today - timedelta(days=35),
        status="OPEN",
        invoice=open_invoice,
    )

    # ---- a licence fee: the manufacturer's own licence, paid
    maker, model, model_licence = make_manufacturer(actor)
    licence_invoice = invoices.create_invoice(
        actor=actor, kind="MANUAL", lines=[("MFR_LIC", 1)], payer_person=o1
    )
    invoices.mock_pay(actor=actor, invoice_id=licence_invoice.pk)

    # ---- the chassis that went to r4, sold to its owner
    make_chassis(actor, maker, model, r4.vehicle, sold_to=o2)

    # ---- a driving licence for o1
    licence = make_driving_licence(actor, o1, ward_a)

    # ---- an enforcement case against r1, its fine paid
    police = make_police_actor(django_user_model)
    case = make_case(police, r1, o1, paid=True)

    return SimpleNamespace(
        world=world, a=a, b=b, actor=actor, o1=o1, o2=o2, owed=owed,
        r1=r1, r2=r2, r3=r3, r4=r4, r5=r5, r6=r6, r7=r7,
        ward_a=ward_a, ward_b=ward_b, garage=garage, point=point,
        open_cycle=open_cycle, open_invoice=open_invoice,
        maker=maker, model=model, model_licence=model_licence,
        licence=licence, case=case, police=police,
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
