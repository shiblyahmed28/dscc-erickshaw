"""360° profile payloads: vehicle, owner, driver (frozen contract for P3-P6, docs/API.md).

Builders return plain dicts shaped exactly like the serializers in ``profile_serializers``. Parts
that belong to later phases (registration, fitness, dues) are ``None`` until their phase fills them.
Everything is read through the caller's scope: what is outside it is only *counted*
(``hidden_vehicle_count``), never listed.
"""

from collections.abc import Callable
from datetime import date
from typing import Any

from django.db.models import QuerySet

from apps.core import pii, rules
from apps.enforcement import selectors as enforcement
from apps.geo.models import Garage
from apps.iam.scoping import scope_queryset
from apps.person import selectors as person_selectors
from apps.person.enums import CardStatus
from apps.person.models import DriverCard, Person

from . import selectors
from .enums import LIVE_REGISTRATION_STATUSES
from .models import (
    DriverAssignment,
    Registration,
    Vehicle,
    VehicleGarage,
    VehicleOwnership,
)

# registered by the workflow app: (user, vehicle=… | person=…) -> list of application dicts
ApplicationsProvider = Callable[..., list[dict[str, Any]]]
_applications_providers: list[ApplicationsProvider] = []


def register_applications_provider(provider: ApplicationsProvider) -> None:
    if provider not in _applications_providers:
        _applications_providers.append(provider)


# R2.3: documents/photos and the header photo come from the workflow app (applications) and the
# person app; fleet sits below them and only calls the registered providers
DocumentsProvider = Callable[..., list[dict[str, Any]]]
_documents_providers: list[DocumentsProvider] = []
PhotoProvider = Callable[[Person], tuple[str, str] | None]
_photo_providers: list[PhotoProvider] = []


def register_documents_provider(provider: DocumentsProvider) -> None:
    if provider not in _documents_providers:
        _documents_providers.append(provider)


def register_photo_provider(provider: PhotoProvider) -> None:
    if provider not in _photo_providers:
        _photo_providers.append(provider)


def documents_for(**subject: Any) -> list[dict[str, Any]]:
    """Uploaded documents/photos of a vehicle or person (any zone for staff, R-D40)."""
    out: list[dict[str, Any]] = []
    for provider in _documents_providers:
        out.extend(provider(**subject))
    return out


def photo_of(person: Person) -> tuple[str, str] | None:
    """(file id, source) of the person's photo: the application photo of the latest issued
    registration (the one printed on the card), else the person's own photo."""
    for provider in _photo_providers:
        found = provider(person)
        if found:
            return found
    return (str(person.photo_file_id), "PERSON") if person.photo_file_id else None


# registered by the compliance app: vehicle -> {registration, fitness, eligibility} (fleet sits
# below compliance and cannot import it)
VehicleBlocks = Callable[[Vehicle, Any], dict[str, Any]]
_vehicle_blocks_providers: list[VehicleBlocks] = []


def register_vehicle_blocks_provider(provider: VehicleBlocks) -> None:
    if provider not in _vehicle_blocks_providers:
        _vehicle_blocks_providers.append(provider)


# yearly renewal requests come from compliance: (person, user) -> list of rows
PersonRenewals = Callable[[Person, Any], list[dict[str, Any]]]
_person_renewals_providers: list[PersonRenewals] = []


def register_person_renewals_provider(provider: PersonRenewals) -> None:
    if provider not in _person_renewals_providers:
        _person_renewals_providers.append(provider)


def _person_renewals(person: Person, user: Any) -> list[dict[str, Any]]:
    return [row for provider in _person_renewals_providers for row in provider(person, user)]


# person totals (dues, revenue) come from finance, which sits above fleet
PersonTotals = Callable[[Person, Any], dict[str, Any]]
_person_totals_providers: list[PersonTotals] = []


def register_person_totals_provider(provider: PersonTotals) -> None:
    if provider not in _person_totals_providers:
        _person_totals_providers.append(provider)


def _person_totals(person: Person, user: Any) -> dict[str, Any] | None:
    totals: dict[str, Any] = {}
    for provider in _person_totals_providers:
        totals.update(provider(person, user))
    return totals or None


def _vehicle_blocks(vehicle: Vehicle, user: Any) -> dict[str, Any]:
    blocks: dict[str, Any] = {
        "registration": None,
        "fitness": None,
        "dues": None,
        "eligibility": {"status": "NOT_REGISTERED", "reasons": []},
    }
    for provider in _vehicle_blocks_providers:
        blocks.update(provider(vehicle, user))
    return blocks


def applications_for(user: Any, **subject: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for provider in _applications_providers:
        out.extend(provider(user, **subject))
    return out


def _today() -> date:
    return selectors._today()


def person_block(user: Any, person: Person, today: date) -> dict[str, Any]:
    owner = getattr(person, "owner_profile", None)
    driver = getattr(person, "driver_profile", None)
    photo = photo_of(person)
    return {
        "person_id": str(person.pk),
        "photo_file": photo[0] if photo else None,
        "photo_source": photo[1] if photo else "",
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid": pii.plain_nid(person),  # shown in full to staff (ADR-X01)
        "mobile": person.mobile,
        "age": person.age_on(today),
        "occupation": person.occupation,
        "education": person.education,
        "marital_status": person.marital_status,
        "dependants_count": person.dependants_count,
        "present_address": person.present_address,
        "permanent_address": person.permanent_address,
        "present_ward_overridden": person.present_ward_overridden,
        "permanent_is_outside_dscc": person.permanent_is_outside_dscc,
        "owner_no": owner.owner_no if owner else None,
        "driver_no": driver.driver_no if driver else None,
    }


def _zone(vehicle: Vehicle) -> dict[str, Any] | None:
    z = vehicle.op_zone
    if z is None:
        return None
    return {
        "id": str(z.pk),
        "code": z.code,
        "name_bn": z.name_bn,
        "name_en": z.name_en,
        "colour_hex": z.colour_hex,
    }


def _vehicle_row(v: Vehicle) -> dict[str, Any]:
    return {
        "id": str(v.pk),
        "chassis_no": v.chassis_no,
        "motor_no": v.motor_no,
        "model_name": v.model.model_name if v.model else "",
        "manufacturer_name_text": v.manufacturer_name_text,
        "passenger_capacity": v.passenger_capacity,
        "status": v.status,
        "op_zone": _zone(v),
    }


def _garage_block(link: Any, owner_person_id: Any) -> dict[str, Any]:
    g = link.garage
    return {
        "id": str(g.pk),
        "link_id": str(link.pk),
        "garage_no": g.garage_no,
        "name_bn": g.name_bn,
        "name_en": g.name_en,
        "ward_number": g.ward.number,
        "op_zone_code": g.ward.op_zone.code,
        "owner_person_id": str(g.owner_person_id) if g.owner_person_id else None,
        "owner_is_vehicle_owner": owner_person_id is not None
        and g.owner_person_id == owner_person_id,
        "location": {"lon": g.location.x, "lat": g.location.y},
        "capacity": g.capacity,
        "has_charging": g.has_charging,
        "charging_licence_no": g.charging_licence_no,
        "charging_licence_valid_to": g.charging_licence_valid_to,
        "since": link.period.lower,
    }


def vehicle_profile(vehicle: Vehicle, user: Any) -> dict[str, Any]:
    """The 360° view of one vehicle (the caller has already scoped ``vehicle``)."""
    today = _today()
    ownership = selectors.current_owner(vehicle, today)
    owner_person = ownership.person if ownership else None
    link = selectors.current_garage(vehicle, today)
    drivers = []
    for a in selectors.current_drivers(vehicle, today):
        p = a.driver_person
        block = person_block(user, p, today)
        drivers.append(
            {
                **block,
                "assignment_id": str(a.pk),
                "shift": a.shift,
                "since": a.period.lower,
                "driver_is_owner": owner_person is not None and p.pk == owner_person.pk,
            }
        )
    owner = None
    if ownership and owner_person:
        owned = VehicleOwnership.objects.filter(person=owner_person, period__upper_inf=True)
        owner = {
            **person_block(user, owner_person, today),
            "since": ownership.period.lower,
            "vehicle_count": owned.count(),
        }
    detail = {
        **_vehicle_row(vehicle),
        "controller_no": vehicle.controller_no,
        "body_colour": vehicle.body_colour,
        "manufacture_year": vehicle.manufacture_year,
        "insurance_policy_no": vehicle.insurance_policy_no,
        "battery_type": vehicle.battery_type,
        "battery_count": vehicle.battery_count,
        "created_at": vehicle.created_at,
    }
    photos = [
        {
            "id": str(p.pk),
            "view": p.view,
            "file": str(p.file_id),
            "taken_at": p.taken_at,
            "is_current": p.is_current,
        }
        for p in vehicle.photos.filter(is_current=True)
    ]
    blocks = _vehicle_blocks(vehicle, user)
    return {
        "vehicle": detail,
        "chassis": _chassis_block(vehicle),
        **{k: v for k, v in blocks.items() if k != "eligibility"},
        "owner": owner,
        "garage": _garage_block(link, owner_person.pk if owner_person else None) if link else None,
        "drivers": drivers,
        "photos": photos,
        "documents": documents_for(vehicle=vehicle),
        "applications": applications_for(user, vehicle=vehicle),
        "eligibility": blocks["eligibility"],
        "violation_count": enforcement.vehicle_violation_count(vehicle),
        "accident_count": enforcement.vehicle_accident_count(vehicle),
    }


def _chassis_block(vehicle: Vehicle) -> dict[str, Any] | None:
    """Where the chassis data came from and the manufacturer's photos (R3.2), for comparing with
    the photos the owner supplied."""
    if not vehicle.chassis_source:
        return None
    master = vehicle.chassis_master
    return {
        "origin": vehicle.chassis_source,
        "chassis_master_id": str(master.pk) if master else None,
        "manufacturer_name_bn": master.manufacturer.name_bn if master else "",
        "manufacturer_name_en": master.manufacturer.name_en if master else "",
        "model": master.model if master else "",
        "edits": vehicle.fields_edited_from_master or [],
        "photos": [
            {"id": str(p.pk), "view": p.view, "file": str(p.file_id)}
            for p in (master.photos.filter(is_current=True) if master else [])
        ],
    }


def nid_meter(person: Person, today: date) -> dict[str, Any] | None:
    """Registrations counted against the NID, with the limit and a level for the colour:
    below the limit OK (neutral), at it AT_LIMIT (amber), above it OVER (red)."""
    if not person.has_nid:
        return None  # the per-NID limit cannot be checked for a person without a NID
    limit = rules.nid_limit(today)
    count = person_selectors.nid_registration_count(person)
    level = "OVER" if count > limit.limit else "AT_LIMIT" if count == limit.limit else "OK"
    return {"count": count, "limit": limit.limit, "mode": limit.mode, "level": level}


def _scoped_list(qs: QuerySet[Vehicle], total: int) -> tuple[list[dict[str, Any]], int]:
    rows = [_vehicle_row(v) for v in qs.select_related("model", "op_zone")]
    return rows, max(total - len(rows), 0)


def owner_summary(person: Person, user: Any) -> dict[str, Any]:
    today = _today()
    owned_ids = VehicleOwnership.objects.filter(person=person, period__upper_inf=True).values(
        "vehicle"
    )
    visible = selectors.owner_vehicles(person, user)
    rows, hidden = _scoped_list(visible, Vehicle.objects.filter(pk__in=owned_ids).count())
    garages = scope_queryset(
        Garage.objects.filter(owner_person=person),
        user,
        "page.garages",
        scope_paths={"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"},
    ).select_related("ward__op_zone")
    employed = (
        DriverAssignment.objects.filter(vehicle__in=visible, period__contains=today)
        .select_related("driver_person")
        .order_by("shift")
    )
    return {
        "person": person_block(user, person, today),
        "over_limit_flag": bool(getattr(person.owner_profile, "over_limit_flag", False)),
        "nid_meter": nid_meter(person, today),
        "vehicles": rows,
        "hidden_vehicle_count": hidden,
        "garages": [
            {
                "id": str(g.pk),
                "garage_no": g.garage_no,
                "name_bn": g.name_bn,
                "name_en": g.name_en,
                "ward_number": g.ward.number,
                "op_zone_code": g.ward.op_zone.code,
            }
            for g in garages
        ],
        "drivers": [
            {
                "person_id": str(a.driver_person_id),
                "name_bn": a.driver_person.name_bn,
                "name_en": a.driver_person.name_en,
                "shift": a.shift,
                "vehicle_id": str(a.vehicle_id),
                "has_driver_profile": hasattr(a.driver_person, "driver_profile"),
            }
            for a in employed
        ],
        "is_driver": getattr(person, "driver_profile", None) is not None,
        "documents": documents_for(person=person),
        "applications": applications_for(user, person=person),
        "renewals": _person_renewals(person, user),
        "totals": _person_totals(person, user),
    }


def _driving_licence_block(person: Person, today: date) -> dict[str, Any] | None:
    """The DSCC driving licence of the person (X6.3): its number, its validity and its status.
    ``None`` when the person holds none."""
    from apps.licensing.enums import LicenceKind, LicenceStatus
    from apps.licensing.models import Licence

    licence = (
        Licence.objects.filter(holder_person=person, kind=LicenceKind.DRIVING)
        .order_by("-issued_at")
        .first()
    )
    if licence is None:
        return None
    return {
        "id": str(licence.pk),
        "licence_no": licence.licence_no,
        "status": licence.status,
        "valid_from": licence.valid_from.isoformat(),
        "valid_until": licence.valid_until.isoformat() if licence.valid_until else "",
        "expired": bool(licence.valid_until and licence.valid_until < today),
        "active": licence.status == LicenceStatus.ACTIVE,
    }


def _licence_applications(person: Person) -> list[dict[str, Any]]:
    """The person's submitted driving licence applications, newest first (ADR-X89)."""
    from apps.workflow.models import Application

    rows = Application.objects.filter(
        applicant_person=person, type="DRIVING_LICENCE", submitted_at__isnull=False
    ).order_by("-submitted_at")
    return [
        {
            "id": str(a.pk),
            "application_no": a.application_no,
            "state": a.state,
            "submitted_at": a.submitted_at,
        }
        for a in rows
    ]


def driver_summary(person: Person, user: Any) -> dict[str, Any]:
    today = _today()
    profile = person.driver_profile
    cards = DriverCard.objects.filter(driver_profile=profile).order_by("-version")
    assignments = (
        DriverAssignment.objects.filter(driver_person=person, period__contains=today)
        .select_related("vehicle__op_zone", "vehicle__model")
        .order_by("shift")
    )
    visible_ids = set(selectors.driver_vehicles(person, user).values_list("pk", flat=True))
    shown = [a for a in assignments if a.vehicle_id in visible_ids]
    owned = VehicleOwnership.objects.filter(
        person=person, vehicle__in=[a.vehicle_id for a in assignments], period__upper_inf=True
    ).values_list("vehicle_id", flat=True)
    owned_set = set(owned)
    return {
        "person": person_block(user, person, today),
        "driver_no": profile.driver_no,
        "driver_profile_id": str(profile.pk),  # X4.1: "File case" on the driver's page
        "blood_group": profile.blood_group,
        # X6.3: the DSCC driving licence of the driver (the one X6.1 — X6.3 issues)
        "driving_licence": _driving_licence_block(person, today),
        "licence_applications": _licence_applications(person),
        "training_status": profile.training_status,
        "trainings": [
            {
                "id": str(t.pk),
                "course": t.course,
                "provider": t.provider,
                "completed_on": t.completed_on,
                "certificate_no": t.certificate_no,
            }
            for t in person.training_records.order_by("-completed_on")
        ],
        "card": {
            "card_no": profile.card_no,
            "status": profile.card_status,
            "issued_on": profile.card_issued_on,
            "history": [
                {
                    "version": c.version,
                    "card_no": c.card_no,
                    "issued_on": c.issued_on,
                    "status": c.status,
                    "status_reason": c.status_reason,
                }
                for c in cards
            ],
            "can_reissue": profile.card_status == CardStatus.ACTIVE,
        },
        "vehicles": [
            {
                **_vehicle_row(a.vehicle),
                "shift": a.shift,
                "since": a.period.lower,
                "driver_is_owner": a.vehicle_id in owned_set,
            }
            for a in shown
        ],
        "hidden_vehicle_count": len(assignments) - len(shown),
        "is_owner": getattr(person, "owner_profile", None) is not None,
        "documents": documents_for(person=person),
        "applications": applications_for(user, person=person),
    }


def garage_vehicles(user: Any, garage: Any, permission: str) -> list[dict[str, Any]]:
    """Vehicles whose current primary garage is ``garage`` and that ``user`` may see through
    ``permission``: plate, registration and vehicle status, current owner's name."""
    today = _today()
    visible = selectors.scope_vehicles(user, permission=permission).values("pk")
    links = list(
        VehicleGarage.objects.filter(
            garage=garage, is_primary=True, period__contains=today, vehicle__in=visible
        ).select_related("vehicle")
    )
    vehicle_ids = [link.vehicle_id for link in links]
    regs = {
        r.vehicle_id: r
        for r in Registration.objects.filter(
            vehicle_id__in=vehicle_ids, status__in=LIVE_REGISTRATION_STATUSES
        )
    }
    owners = {
        o.vehicle_id: o.person
        for o in VehicleOwnership.objects.filter(
            vehicle_id__in=vehicle_ids, period__contains=today
        ).select_related("person")
    }
    rows = []
    for link in links:
        v, reg, owner = link.vehicle, regs.get(link.vehicle_id), owners.get(link.vehicle_id)
        rows.append(
            {
                "vehicle_id": str(v.pk),
                "registration_no": reg.registration_no if reg else "",
                "plate_no_bn": reg.plate_no_bn if reg else "",
                "plate_no_en": reg.plate_no_en if reg else "",
                "registration_status": reg.status if reg else "",
                "vehicle_status": v.status,
                "capacity": v.passenger_capacity,
                "owner_name_bn": owner.name_bn if owner else "",
                "owner_name_en": owner.name_en if owner else "",
            }
        )
    return sorted(rows, key=lambda r: r["registration_no"] or r["vehicle_id"])
