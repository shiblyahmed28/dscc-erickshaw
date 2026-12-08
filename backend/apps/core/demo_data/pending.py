"""Stage 6: applications left in progress at different steps (so the next step of each can be
shown), and a few renewals that fall due soon."""

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.compliance.models import FitnessCertificate
from apps.core.demo_data import drivers, garages, kit, makers, vehicles
from apps.geo.models import Garage
from apps.licensing.models import Licence
from apps.workflow import licence_apps
from apps.workflow.models import Application
from apps.workflow.service_requests import create_service_request

# where each new registration waits: its fee, the inspection (two of them) and the office
NEW_STOPS = (vehicles.UNPAID, "INSPECTION", "INSPECTION", "VERIFICATION")
_VEHICLE, _DRIVING, _GARAGE, _MAKER = kit.PENDING, kit.PENDING + 20, kit.PENDING + 30, 90
DUE_SOON_DAYS = 14


def _new_registrations(actor: Any, counts: kit.Counts) -> int:
    garage_rows = vehicles.licensed_garages()
    firms = makers.makers(counts.makers)
    made = 0
    for i, stop in enumerate(NEW_STOPS):
        if vehicles.has_application(_VEHICLE + i):
            continue
        with transaction.atomic():
            chassis, _ = makers.chassis(actor, firms[i % len(firms)], f"DEMOPND{i + 1:04d}")
            vehicles.application(
                actor, _VEHICLE + i, chassis, garage_rows[i % len(garage_rows)], stop_at=stop
            )
        made += 1
    return made


def _service_request(actor: Any, registrations: list[Any]) -> int:
    registration = registrations[0]
    if Application.objects.filter(registration_id=registration.pk, type="VEHICLE_CHANGE").exists():
        return 0
    create_service_request(
        actor=actor,
        type="VEHICLE_CHANGE",  # a new battery: waits for its fee
        registration=registration,
        data={
            "battery_type": "LIFEPO4",
            "capacity_ah": "100",
            "serial_no": "DEMO-BATT-0001",
            "brand": "Rahimafrooz",
        },
    )
    return 1


def _licences(actor: Any) -> int:
    made = 0
    wards = garages.wards_by_zone()
    with transaction.atomic():
        if not drivers.has_application(_DRIVING):
            drivers.submit_application(actor, _DRIVING)  # waits for the verification
            made += 1
        for i, stage in enumerate(("VERIFICATION", "SITE_VISIT")):
            if garages.has_application(_GARAGE + i):
                continue
            app = garages.submit_application(
                actor, _GARAGE + i, 50 + i, wards[i % len(wards)], False
            )
            if stage == "SITE_VISIT":
                kit.approve(actor, app, "VERIFICATION")
            made += 1
        applicant = kit.find_person(kit.MAKER_APPLICANTS + _MAKER)
        if applicant is None:
            app = makers.submit_application(actor, _MAKER)
            kit.approve(actor, app, "VERIFICATION")  # the committee's documents round
            made += 1
    return made


def _renewal(actor: Any) -> int:
    """A garage licence renewal waiting for the office."""
    owner = kit.find_person(kit.OWNERS)
    licence = Licence.objects.filter(kind="GARAGE", holder_person=owner).first()
    if (
        licence is None
        or Application.objects.filter(type="LICENCE_RENEWAL", applicant_person=owner).exists()
    ):
        return 0
    with transaction.atomic():
        app = licence_apps.create(
            actor=actor, type="LICENCE_RENEWAL", applicant=owner, renews=licence.pk
        )
        kit.pay_unpaid(actor, app)
        licence_apps.save_form(actor=actor, application=app, sections={})
        app.refresh_from_db()
        kit.attach_required(actor, app)
        licence_apps.submit(actor=actor, application=app)
    return 1


def renewals_due(registrations: list[Any]) -> int:
    """Bring a few end dates close. No service shortens a validity, so the two columns are written
    directly (X10.4: the one place); only a date still far away is moved, so a rerun is quiet."""
    today = timezone.localdate()
    soon, far = today + timedelta(days=DUE_SOON_DAYS), today + timedelta(days=60)
    chosen = [r.vehicle.pk for r in registrations[1:3]]
    moved = FitnessCertificate.objects.filter(vehicle_id__in=chosen, valid_until__gt=far).update(
        valid_until=soon
    )
    second = kit.find_person(kit.OWNERS + 1)
    licences = Licence.objects.filter(kind="GARAGE", holder_person=second, valid_until__gt=far)
    for licence in licences:
        Garage.objects.filter(licence_no=licence.licence_no).update(licence_valid_to=soon)
    return moved + licences.update(valid_until=soon)


def stock(actor: Any, counts: kit.Counts, registrations: list[Any]) -> int:
    return (
        _new_registrations(actor, counts)
        + _service_request(actor, registrations)
        + _licences(actor)
        + _renewal(actor)
    )
