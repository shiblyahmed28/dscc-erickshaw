"""What the file-case screen reads (X4.1): the choices, a search for the subject, and a preview
that says who will pay and how much before anything is saved. Reads only; the writes are in
``services``. All of it is for ``violation.record`` and stays inside that permission's area."""

from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.core import pii, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.finance import tax
from apps.finance.enums import FeeCode
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, Vehicle
from apps.geo.models import Ward
from apps.iam import selectors as iam_selectors
from apps.iam.enums import ScopeType
from apps.licensing.enums import LicenceKind
from apps.licensing.models import Licence
from apps.person import selectors as person_selectors
from apps.person.models import DriverProfile, Person
from apps.police.models import PoliceDivision, PoliceDivisionWard

from . import offences, payers
from .enums import SubjectType
from .models import EnfOffenceType

FILE = "violation.record"
MIN_CHARS = 3
GROUP = 5


def _area(user: Any, code: str = FILE) -> tuple[bool, list[Any], list[Any]]:
    """(everything, police divisions, operating zones) of the officer's scope for ``code``."""
    if iam_selectors.is_super_admin(user):
        return True, [], []
    scopes = iam_selectors.effective_access(user).scopes_for(code)
    return (
        any(s.type == ScopeType.ALL for s in scopes),
        [i for s in scopes if s.type == ScopeType.POLICE_DIVISION for i in s.ids],
        [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids],
    )


def options(user: Any, code: str = FILE) -> dict[str, Any]:
    """Offences with today's fine, the divisions the officer may file for, and the wards."""
    everything, divisions, zones = _area(user, code)
    qs = PoliceDivision.objects.filter(is_active=True)
    if not everything and not zones:  # a zone officer may name any division for a zone vehicle
        qs = qs.filter(pk__in=divisions)
    rows = []
    for offence in EnfOffenceType.objects.filter(is_active=True).order_by("offence_code"):
        version = offences.version_on(offence)
        if version is None:
            continue
        rows.append(
            {
                "offence_code": offence.offence_code,
                "title_bn": offence.title_bn,
                "title_en": offence.title_en,
                "fine_amount": f"{version.fine_amount:.2f}",
                "repeat_amount": f"{version.repeat_amount:.2f}",
            }
        )
    links = dict(PoliceDivisionWard.objects.values_list("ward_id", "division_id"))
    return {
        "offences": rows,
        "divisions": [
            {"id": str(d.pk), "name_bn": d.name_bn, "name_en": d.name_en}
            for d in qs.order_by("sort_order", "code")
        ],
        "wards": [
            {
                "id": str(w.pk),
                "number": w.number,
                "name_bn": w.name_bn,
                "name_en": w.name_en,
                "division_id": str(links[w.pk]) if w.pk in links else None,
            }
            for w in Ward.objects.filter(is_active=True).order_by("number")
        ],
    }


# ------------------------------------------------------------------ search


def _vehicles_in_area(user: Any, code: str = FILE) -> Any:
    everything, divisions, zones = _area(user, code)
    qs = Vehicle.objects.all()
    if everything or divisions:
        return qs
    return qs.filter(op_zone_id__in=zones)


def _plate(vehicle: Vehicle) -> dict[str, str]:
    registration, _, _ = payers.vehicle_links(vehicle)
    if registration is not None:
        return {"bn": registration.plate_no_bn, "en": registration.plate_no_en}
    return {"bn": vehicle.chassis_no, "en": vehicle.chassis_no}


def _hit(subject_type: str, pk: Any, label: dict[str, str], detail: str = "") -> dict[str, Any]:
    return {"subject_type": subject_type, "subject_id": str(pk), "label": label, "detail": detail}


def _name(person: Person) -> dict[str, str]:
    return {"bn": person.name_bn, "en": person.name_en or person.name_bn}


def _licence_hit(licence: Licence) -> dict[str, Any]:
    holder = licence.holder_person
    number = {"bn": licence.licence_no, "en": licence.licence_no}
    return _hit(SubjectType.DRIVING_LICENCE, licence.pk, number, holder.name_bn if holder else "")


def _driving_licences() -> Any:
    return Licence.objects.select_related("holder_person").filter(
        kind=LicenceKind.DRIVING, holder_person__isnull=False
    )


def search(user: Any, term: str, *, by_nid: bool = False, code: str = FILE) -> list[dict[str, Any]]:
    """Vehicles (plate, registration or chassis number), driving licences and drivers (number);
    with ``by_nid`` the one person with that NID and what can be filed against them. The term
    comes in a POST body: a NID never travels in a URL."""
    term = term.strip()
    in_area = _vehicles_in_area(user, code)
    # a zone officer can only file about a vehicle of their zones: people and licences from
    # anywhere are not offered to them
    everything, divisions, _ = _area(user, code)
    people = everything or bool(divisions)
    if by_nid:
        person = person_selectors.lookup_by_nid(term)
        if person is None:
            return []
        hits = []
        if people:
            hits = [
                _licence_hit(x) for x in _driving_licences().filter(holder_person=person)[:GROUP]
            ]
            profile = DriverProfile.objects.filter(person=person).first()
            if profile is not None:
                hits.append(_hit(SubjectType.DRIVER, profile.pk, _name(person), profile.driver_no))
            hits.append(_hit(SubjectType.OWNER, person.pk, _name(person)))
        owned = in_area.filter(
            ownerships__person=person, ownerships__period__upper_inf=True
        ).distinct()[:GROUP]
        hits += [_hit(SubjectType.VEHICLE, v.pk, _plate(v), v.chassis_no) for v in owned]
        return hits
    if len(term) < MIN_CHARS:
        raise BusinessRuleError.from_code("SEARCH_TOO_SHORT", min=MIN_CHARS)
    by_plate = fleet_selectors.registration_search(
        Registration.objects.filter(vehicle__in=in_area), term
    ).values("vehicle_id")
    by_chassis = fleet_selectors.vehicle_search(in_area, q=term).values("pk")
    vehicles = in_area.filter(pk__in=by_plate) | in_area.filter(pk__in=by_chassis)
    hits = [
        _hit(SubjectType.VEHICLE, v.pk, _plate(v), v.chassis_no)
        for v in vehicles.distinct().order_by("chassis_no")[:GROUP]
    ]
    if not people:
        return hits
    hits += [
        _licence_hit(x)
        for x in _driving_licences()
        .filter(licence_no__icontains=term)
        .order_by("licence_no")[:GROUP]
    ]
    hits += [
        _hit(SubjectType.DRIVER, d.pk, _name(d.person), d.driver_no)
        for d in DriverProfile.objects.select_related("person")
        .filter(driver_no__icontains=term)
        .order_by("driver_no")[:GROUP]
    ]
    return hits


# ------------------------------------------------------------------ preview


def _person(person: Person | None) -> dict[str, Any] | None:
    """Staff see the person in full (Revision X: no masking)."""
    if person is None:
        return None
    return {
        "id": str(person.pk),
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid": pii.plain_nid(person),
        "mobile": person.mobile,
    }


def _require_visible(user: Any, subject: payers.Subject, code: str = FILE) -> None:
    """The preview shows personal data, so it is refused where filing would be: a zone officer
    only sees vehicles of their zones."""
    everything, divisions, zones = _area(user, code)
    if everything or divisions:
        return
    if subject.zone_id is not None and str(subject.zone_id) in {str(z) for z in zones}:
        return
    bn, en = message_pair("OUTSIDE_YOUR_AREA")
    raise BusinessRuleError("OUTSIDE_YOUR_AREA", bn, en, status=403)


def require_assigned_driver(user: Any, subject: payers.Subject) -> None:
    """A zone officer may identify only a driver assigned to the vehicle: naming any driver
    would show that person's data, or bill them, from outside the officer's area."""
    everything, divisions, _ = _area(user)
    if everything or divisions or subject.vehicle is None or subject.driver_profile is None:
        return
    assigned = {a.driver_person_id for a in fleet_selectors.current_drivers(subject.vehicle)}
    if subject.driver_profile.person_id not in assigned:
        bn, en = message_pair("OUTSIDE_YOUR_AREA")
        raise BusinessRuleError("OUTSIDE_YOUR_AREA", bn, en, status=403)


def _label(subject: payers.Subject) -> dict[str, str]:
    if subject.vehicle is not None:
        return _plate(subject.vehicle)
    if subject.licence is not None:
        return {"bn": subject.licence.licence_no, "en": subject.licence.licence_no}
    return _name(subject.payer) if subject.payer else {"bn": "", "en": ""}


def _driver_row(profile: DriverProfile) -> dict[str, Any]:
    return {
        "driver_profile_id": str(profile.pk),
        "name_bn": profile.person.name_bn,
        "name_en": profile.person.name_en,
        "driver_no": profile.driver_no,
    }


def preview(
    user: Any,
    *,
    subject_type: str,
    subject_id: Any,
    driver_profile_id: Any = None,
    offence_codes: list[str] | None = None,
) -> dict[str, Any]:
    subject = payers.resolve(
        subject_type=subject_type, subject_id=subject_id, driver_profile_id=driver_profile_id
    )
    _require_visible(user, subject)
    require_assigned_driver(user, subject)
    drivers = []
    if subject.vehicle is not None:
        for assignment in fleet_selectors.current_drivers(subject.vehicle):
            profile = getattr(assignment.driver_person, "driver_profile", None)
            if profile is not None:
                drivers.append(_driver_row(profile))
    fines = []
    total = Decimal("0")
    today = timezone.localdate()
    for code in dict.fromkeys(offence_codes or []):
        offence = EnfOffenceType.objects.filter(offence_code=code, is_active=True).first()
        if offence is None:
            raise BusinessRuleError.from_code("OFFENCE_NOT_FOUND", code=code)
        quote = offences.fine_for(
            offence=offence,
            subject_type=subject.subject_type,
            subject_id=subject.subject_id,
            person_id=subject.payer.pk if subject.payer else None,
            payer_role=subject.payer_role,
        )
        bill = tax.quote_lines(
            [(FeeCode.FINE, 1)],
            on=today,
            unit_amounts={FeeCode.FINE: quote.amount},
            vat_off=() if quote.version.vat_applicable else (FeeCode.FINE,),
        )
        payable = bill.base + bill.vat + bill.tax
        total += payable
        fines.append(
            {
                "offence_code": offence.offence_code,
                "title_bn": offence.title_bn,
                "title_en": offence.title_en,
                "amount": f"{quote.amount:.2f}",
                "payable": f"{payable:.2f}",
                "is_repeat": quote.is_repeat,
            }
        )
    owner = subject.vehicle_owner
    informed = owner if owner and subject.payer and owner.pk != subject.payer.pk else None
    return {
        "subject": {
            "subject_type": subject.subject_type,
            "subject_id": str(subject.subject_id),
            "label": _label(subject),
        },
        "payer": _person(subject.payer),
        "payer_role": subject.payer_role,
        "informed_owner": _person(informed),
        "identified_driver": _driver_row(subject.driver_profile)
        if subject.driver_profile is not None
        else None,
        "drivers": drivers,
        "driver_pays_when_identified": bool(settings_store.get_value(payers.DRIVER_PAYS)),
        "fines": fines,
        "total": f"{total:.2f}",
    }


def vehicle_info(user: Any, vehicle_id: Any, *, code: str, on: Any = None) -> dict[str, Any]:
    """A vehicle's plate, owner and assigned drivers, for adding it to an accident (X4.2)."""
    subject = payers.resolve(subject_type=SubjectType.VEHICLE, subject_id=vehicle_id)
    _require_visible(user, subject, code)
    drivers = []
    assigned = fleet_selectors.current_drivers(subject.vehicle, on) if subject.vehicle else []
    for assignment in assigned:
        profile = getattr(assignment.driver_person, "driver_profile", None)
        if profile is not None:
            drivers.append(_driver_row(profile))
    return {
        "vehicle_id": str(subject.subject_id),
        "label": _label(subject),
        "owner": _person(subject.vehicle_owner),
        "drivers": drivers,
    }
