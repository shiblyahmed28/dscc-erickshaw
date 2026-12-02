"""Who a case is about and who pays its fine (X4.1, ADR-X37). Read only: the filing screen shows
the answer before the case is saved, and filing uses the same function.

* VEHICLE: the owner on the day of filing pays. With ``ENF_DRIVER_PAYS_WHEN_IDENTIFIED`` on and a
  driver identified, that driver pays and the owner is only told.
* DRIVING_LICENCE: the licence holder pays, as a driver.
* DRIVER: the driver pays. OWNER: that person pays.

The answer is stored on the case, so a later transfer never moves a fine."""

from dataclasses import dataclass
from typing import Any

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Vehicle
from apps.licensing.enums import LicenceKind
from apps.licensing.models import Licence
from apps.person.models import DriverProfile, Person

from .enums import PayerRole, SubjectType

DRIVER_PAYS = "ENF_DRIVER_PAYS_WHEN_IDENTIFIED"


@dataclass(frozen=True)
class Subject:
    """What a case is about, resolved to the records it will point at."""

    subject_type: str
    subject_id: Any
    payer: Person | None
    payer_role: str
    vehicle: Vehicle | None = None
    registration: Any = None
    application: Any = None
    licence: Licence | None = None
    driver_profile: DriverProfile | None = None  # the identified (or licensed) driver
    vehicle_owner: Person | None = None

    @property
    def zone_id(self) -> Any:
        if self.registration is not None:
            return self.registration.op_zone_id
        return self.application.op_zone_id if self.application is not None else None


def vehicle_links(vehicle: Vehicle) -> tuple[Any, Any, Person | None]:
    """(registration, application, owner) of a vehicle: the live registration, else the latest;
    with none, the vehicle's open application (else its latest) so the case still has a zone; the
    owner is the current one, else the registration's."""
    from apps.workflow.enums import TERMINAL_STATES
    from apps.workflow.models import Application

    registration = (
        vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
        or vehicle.registrations.order_by("-created_at").first()
    )
    application = None
    if registration is None:
        apps_of_vehicle = Application.objects.filter(vehicle=vehicle).order_by("-created_at")
        application = (
            apps_of_vehicle.exclude(state__in=TERMINAL_STATES).first() or apps_of_vehicle.first()
        )
    held = fleet_selectors.current_owner(vehicle)
    owner = held.person if held else (registration.owner_person if registration else None)
    return registration, application, owner


def _get(model: Any, pk: Any, code: str) -> Any:
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist as exc:
        raise BusinessRuleError.from_code(code) from exc


def resolve(*, subject_type: str, subject_id: Any, driver_profile_id: Any = None) -> Subject:
    """The subject of a case and its payer. ``driver_profile_id`` is the driver identified in a
    vehicle case; no other subject takes one."""
    if subject_type not in SubjectType.values:
        raise BusinessRuleError.from_code("SUBJECT_TYPE_INVALID")
    if driver_profile_id and subject_type != SubjectType.VEHICLE:
        raise BusinessRuleError.from_code("IDENTIFIED_DRIVER_VEHICLE_ONLY")

    if subject_type == SubjectType.VEHICLE:
        vehicle = _get(Vehicle, subject_id, "VEHICLE_NOT_FOUND")
        registration, application, owner = vehicle_links(vehicle)
        driver = (
            _get(DriverProfile, driver_profile_id, "DRIVER_NOT_FOUND")
            if driver_profile_id
            else None
        )
        driver_pays = driver is not None and bool(settings_store.get_value(DRIVER_PAYS))
        return Subject(
            subject_type=subject_type,
            subject_id=vehicle.pk,
            payer=driver.person if driver_pays and driver is not None else owner,
            payer_role=PayerRole.DRIVER if driver_pays else PayerRole.OWNER,
            vehicle=vehicle,
            registration=registration,
            application=application,
            driver_profile=driver,
            vehicle_owner=owner,
        )
    if subject_type == SubjectType.DRIVING_LICENCE:
        licence = (
            Licence.objects.select_related("holder_person")
            .filter(pk=subject_id, kind=LicenceKind.DRIVING, holder_person__isnull=False)
            .first()
        )
        if licence is None:
            raise BusinessRuleError.from_code("DRIVING_LICENCE_NOT_FOUND")
        holder = licence.holder_person
        return Subject(
            subject_type=subject_type,
            subject_id=licence.pk,
            payer=holder,
            payer_role=PayerRole.DRIVER,
            licence=licence,
            driver_profile=DriverProfile.objects.filter(person=holder).first(),
        )
    if subject_type == SubjectType.DRIVER:
        profile = _get(DriverProfile, subject_id, "DRIVER_NOT_FOUND")
        return Subject(
            subject_type=subject_type,
            subject_id=profile.pk,
            payer=profile.person,
            payer_role=PayerRole.DRIVER,
            driver_profile=profile,
        )
    person = _get(Person, subject_id, "OWNER_NOT_FOUND")
    return Subject(
        subject_type=subject_type,
        subject_id=person.pk,
        payer=person,
        payer_role=PayerRole.OWNER,
    )
