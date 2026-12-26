"""Fleet reads. Vehicle visibility (docs/RBAC.md): OP_ZONE scope → ``op_zone_id``; WARD scope → the
ward of the vehicle's current primary garage; vehicles with no zone are visible only to ALL-scope
users and to the user who created them."""

from datetime import date
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Exists, OuterRef, Prefetch, Q, QuerySet, Subquery
from django.utils import timezone

from apps.core import city
from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access

from . import numbering_format
from .enums import LIVE_REGISTRATION_STATUSES, DocumentPrintType
from .models import (
    DocumentPrint,
    DriverAssignment,
    Manufacturer,
    Registration,
    Vehicle,
    VehicleGarage,
    VehicleOwnership,
)

PAGE_PERMISSION = "page.vehicles"


def _today() -> date:
    return timezone.localdate()


def vehicle_queryset() -> QuerySet[Vehicle]:
    """Every vehicle, with the last day of the licence of the garage it is linked to today
    (X7.2: an officer list flags the vehicles of a garage whose licence has ended)."""
    from apps.geo.models import Garage
    from apps.licensing.enums import LicenceKind
    from apps.licensing.models import Licence

    today = _today()
    garage_valid_to = Subquery(
        VehicleGarage.objects.filter(
            vehicle=OuterRef("pk"),
            is_primary=True,
            period__contains=today,
        ).values("garage__licence_valid_to")[:1]
    )
    linked_garage = Subquery(
        VehicleGarage.objects.filter(
            vehicle=OuterRef("pk"),
            is_primary=True,
            period__contains=today,
        ).values("garage_id")[:1]
    )
    # the licence decides (ADR-X59 point 3), not the mirror column: a suspended or cancelled
    # licence, or one whose dates ended, flags the vehicle too
    live = Licence.objects.filter(
        subject_type=ContentType.objects.get_for_model(Garage),
        subject_id=OuterRef("linked_garage_id"),
        kind=LicenceKind.GARAGE,
        status="ACTIVE",
        valid_from__lte=today,
    ).filter(Q(valid_until__isnull=True) | Q(valid_until__gte=today))
    return (
        Vehicle.objects.select_related("model__manufacturer", "op_zone")
        .annotate(garage_licence_valid_to=garage_valid_to, linked_garage_id=linked_garage)
        .annotate(garage_licence_live=Exists(live))
        .prefetch_related(  # the owner of a list row, in one query for the page (X18 T8)
            Prefetch(
                "ownerships",
                queryset=VehicleOwnership.objects.filter(period__upper_inf=True).select_related(
                    "person"
                ),
                to_attr="current_ownerships",
            )
        )
        .order_by("-created_at")
    )


# the pages that open a vehicle's profile, each with its own scope
PROFILE_PAGES = ("page.vehicles", "page.fitness", "page.enforcement")


def profile_vehicles(user: Any) -> QuerySet[Vehicle]:
    """Vehicles whose profile ``user`` can open: through any page that shows one, with that
    page's scope (none of those pages: no vehicle)."""
    access = effective_access(user)
    qs = vehicle_queryset().none()
    for code in PROFILE_PAGES:
        if access.has(code):
            qs = qs | scope_vehicles(user, permission=code)
    return qs


def may_open_profile(user: Any, vehicle_id: Any) -> bool:
    """Whether the user can open this vehicle's profile: through any page that shows it, with
    that page's scope."""
    return profile_vehicles(user).filter(pk=vehicle_id).exists()


def scope_vehicles(
    user: Any, qs: QuerySet[Vehicle] | None = None, permission: str = PAGE_PERMISSION
) -> QuerySet[Vehicle]:
    """Vehicles ``user`` may see through ``permission`` (see the module docstring)."""
    qs = vehicle_queryset() if qs is None else qs
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return qs.none()
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs
    zone_ids = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
    ward_ids = [i for s in scopes if s.type == ScopeType.WARD for i in s.ids]
    today = _today()
    cond: Any = Q(created_by=user, op_zone__isnull=True)
    if zone_ids:
        cond |= Q(op_zone_id__in=zone_ids)
    if ward_ids:
        primary_in_ward = VehicleGarage.objects.filter(
            vehicle=OuterRef("pk"),
            is_primary=True,
            period__contains=today,
            garage__ward_id__in=ward_ids,
        )
        cond |= Exists(primary_in_ward)
    return qs.filter(cond)


def current_owner(vehicle: Vehicle, on: date | None = None) -> VehicleOwnership | None:
    return (
        VehicleOwnership.objects.select_related("person")
        .filter(vehicle=vehicle, period__contains=on or _today())
        .first()
    )


def owners_card(registration: Registration) -> DocumentPrint | None:
    """The newest card printed for the vehicle's **present** owner. A transfer keeps the
    registration, so its older cards show the previous owner's photo, NID and address: those are
    never given to the new owner."""
    owner = current_owner(registration.vehicle)
    if owner is None:
        return None
    return (
        registration.document_prints.filter(
            doc_type=DocumentPrintType.CARD, printed_at__gte=owner.created_at
        )
        .select_related("file")
        .first()
    )


def current_drivers(vehicle: Vehicle, on: date | None = None) -> list[DriverAssignment]:
    return list(
        DriverAssignment.objects.select_related("driver_person__driver_profile")
        .filter(vehicle=vehicle, period__contains=on or _today())
        .order_by("shift")
    )


def current_garage(vehicle: Vehicle, on: date | None = None) -> VehicleGarage | None:
    return (
        VehicleGarage.objects.select_related("garage__ward__op_zone")
        .filter(vehicle=vehicle, is_primary=True, period__contains=on or _today())
        .first()
    )


def vehicle_search(
    qs: QuerySet[Vehicle],
    *,
    q: str = "",
    status: str = "",
    capacity: str = "",
    zone: str = "",
) -> QuerySet[Vehicle]:
    """Filter a (scoped) queryset: ``q`` matches chassis/motor (normalised) or the current owner's
    name; the NID is never matched."""
    from .services import normalise_serial

    term = q.strip()
    if term:
        norm = normalise_serial(term)
        owner_name = Exists(
            VehicleOwnership.objects.filter(vehicle=OuterRef("pk"), period__upper_inf=True).filter(
                Q(person__name_bn__icontains=term) | Q(person__name_en__icontains=term)
            )
        )
        qs = qs.filter(Q(chassis_no__contains=norm) | Q(motor_no__contains=norm) | owner_name)
    if status:
        qs = qs.filter(status=status)
    if capacity:
        qs = qs.filter(passenger_capacity=capacity)
    if zone:
        qs = qs.filter(op_zone__pk=zone)
    return qs


def owner_vehicles(person: Any, user: Any) -> QuerySet[Vehicle]:
    """Vehicles currently owned by ``person`` that ``user`` may see."""
    owned = VehicleOwnership.objects.filter(person=person, period__upper_inf=True).values("vehicle")
    return scope_vehicles(user).filter(pk__in=owned)


def driver_vehicles(person: Any, user: Any) -> QuerySet[Vehicle]:
    """Vehicles ``person`` currently drives that ``user`` may see."""
    driven = DriverAssignment.objects.filter(
        driver_person=person, period__contains=_today()
    ).values("vehicle")
    return scope_vehicles(user).filter(pk__in=driven)


def get_vehicle(vehicle_id: Any) -> Vehicle | None:
    """One vehicle by id (other apps call this instead of touching the model)."""
    return Vehicle.objects.filter(pk=vehicle_id).first()


def get_approved_model(model_id: Any) -> Any:
    from .models import ApprovedModel

    return ApprovedModel.objects.select_related("manufacturer").filter(pk=model_id).first()


PLATE_SERIAL_DIGITS = 9  # the column is a 32-bit integer


def registration_search(qs: QuerySet[Registration], term: str) -> QuerySet[Registration]:
    """Registrations by plate (``গ-০০০১``, ``GA-0001``, ``ga 1``, or its last number alone, in
    either script), by registration number, or by (normalised) chassis number."""
    text = term.strip()
    if not text:
        return qs
    if text.upper().startswith(city.registration_prefix()):
        return qs.filter(registration_no__icontains=text)
    if numbering_format.looks_like_number(text):
        en, bn = numbering_format.search_tokens(text)
        by_en, by_bn = Q(), Q()
        for token in en:
            by_en &= Q(plate_no_en__icontains=token)
        for token in bn:
            by_bn &= Q(plate_no_bn__icontains=token)
        from .services import normalise_serial

        # a registration number, or (a number with dashes may also be a chassis) a chassis number
        return qs.filter(by_en | by_bn | Q(vehicle__chassis_no__contains=normalise_serial(text)))
    from .services import normalise_serial

    norm = normalise_serial(text)
    found = Q(vehicle__chassis_no__contains=norm)
    if norm.isascii() and norm.isdigit() and len(norm) <= PLATE_SERIAL_DIGITS:
        found |= Q(plate_serial=int(norm))  # what an officer at the roadside reads and types
    return qs.filter(found)


def registrations_of_owner(person: Any, on: date | None = None) -> int:
    """Live (ACTIVE or SUSPENDED) registrations of vehicles this person owns on ``on``; counted
    against the per-NID limit (docs/BUSINESS_RULES.md §6)."""
    owned = VehicleOwnership.objects.filter(person=person, period__contains=on or _today()).values(
        "vehicle"
    )
    return Registration.objects.filter(
        vehicle__in=owned, status__in=LIVE_REGISTRATION_STATUSES
    ).count()


def live_registrations_in_zone(zone: Any) -> int:
    return Registration.objects.filter(op_zone=zone, status__in=LIVE_REGISTRATION_STATUSES).count()


def maker_names() -> list[dict[str, str]]:
    """The names of the manufacturers DSCC knows, offered while a chassis is typed (X16)."""
    return [
        {"bn": bn, "en": en or bn}
        for bn, en in Manufacturer.objects.filter(is_active=True)
        .order_by("name_en")
        .values_list("name_bn", "name_en")
    ]
