"""Fleet write paths (AGENTS.md hard rules 4-6): masters, vehicles, photos, ownership, garage links
and driver assignments. Everything runs in a transaction, locks what it checks, and is audited.

Chassis and motor numbers are normalised before any comparison (``normalise_serial``). Periods are
half-open ``[start, end)``; "ended today" means the end bound is today.
"""

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from psycopg.types.range import Range

from apps.core import audit, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.geo import licensing_view as geo_licensing
from apps.geo import selectors as geo_selectors
from apps.geo.enums import GarageStatus
from apps.licensing import services as licensing
from apps.person import selectors as person_selectors
from apps.person import services as person_services

from . import selectors
from .enums import (
    AcquiredBy,
    ChassisSource,
    ManufacturerStatus,
    ModelStatus,
    PhotoView,
    Shift,
    VehicleStatus,
)
from .models import (
    ApprovedModel,
    DriverAssignment,
    Manufacturer,
    Vehicle,
    VehicleGarage,
    VehicleOwnership,
    VehiclePhoto,
    open_period,
)

FIELD_LABELS = {"chassis": ("চেসিস", "chassis"), "motor": ("মোটর", "motor")}
_BANGLA = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_STRIP = re.compile(r"[\s\-" + chr(0x200C) + chr(0x200D) + chr(0xA0) + "]+")
CLOSED_STATUSES = (VehicleStatus.CANCELLED, VehicleStatus.END_OF_LIFE)

MANUFACTURER_FIELDS = (
    "code",
    "name_bn",
    "name_en",
    "licence_no",
    "licence_valid_to",
    "address",
    "phone",
    "email",
    "contact_person",
    "is_sample",
)
MODEL_FIELDS = ("model_name", "buet_ref", "approved_on", "is_sample")
VEHICLE_FIELDS = (
    "controller_no",
    "manufacturer_name_text",
    "model_name_text",
    "body_colour",
    "manufacture_year",
    "insurance_policy_no",
    "battery_type",
    "battery_count",
)
_VEHICLE_SNAPSHOT = (
    "chassis_no",
    "motor_no",
    "chassis_no_raw",
    "motor_no_raw",
    "op_zone_id",
    "model_id",
    "passenger_capacity",
    "status",
    *VEHICLE_FIELDS,
)


def _today() -> date:
    return timezone.localdate()


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


# ------------------------------------------------------------------ serial numbers


def normalise_serial(raw: str) -> str:
    """Upper-case, Bangla digits → ASCII, spaces and dashes removed (chassis, motor, controller)."""
    return _STRIP.sub("", str(raw).translate(_BANGLA)).upper()


def _serial(raw: str, field: str) -> tuple[str, str]:
    """(normalised, raw-if-different). Refuses an empty value."""
    norm = normalise_serial(raw)
    if not norm:
        raise _err(
            "SERIAL_REQUIRED", field_bn=FIELD_LABELS[field][0], field_en=FIELD_LABELS[field][1]
        )
    if len(norm) > 50:
        raise BusinessRuleError("VALIDATION", "নম্বরটি খুব বড়।", "The number is too long.")
    return norm, ("" if raw.strip() == norm else raw.strip()[:60])


def lock_serials(*numbers: str) -> None:
    """Hold these normalised chassis and motor numbers to the end of the transaction. A typed
    vehicle and a manufacturer's entry live in two tables, so no unique index stands between them:
    whoever comes second waits here and then sees the other's row (X16)."""
    from django.db import connection

    with connection.cursor() as cursor:
        for number in sorted({n for n in numbers if n}):
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"serial:{number}"])


def find_duplicates(
    *, chassis_no: str = "", motor_no: str = "", exclude: Any = None
) -> list[tuple[str, Vehicle]]:
    """Existing vehicles (any status) that already use this chassis or motor number."""
    found: list[tuple[str, Vehicle]] = []
    for field, raw in (("chassis", chassis_no), ("motor", motor_no)):
        norm = normalise_serial(raw)
        if not norm:
            continue
        qs = Vehicle.objects.filter(**{f"{field}_no": norm})
        if exclude is not None:
            qs = qs.exclude(pk=exclude)
        found.extend((field, v) for v in qs)
    return found


def void_typed_vehicle(*, actor: Any, vehicle_id: Any, application_no: str) -> bool:
    """A vehicle made for a typed chassis whose application came to nothing is voided and its
    numbers are free again (decided 2026-12-24). Nothing is deleted (rule 6): the row is
    CANCELLED, keeps the numbers as typed in ``*_raw`` and the audit row holds the old ones.
    Only a never-registered DRAFT vehicle with no chassis record is touched."""
    with transaction.atomic():
        vehicle = Vehicle.objects.select_for_update().filter(pk=vehicle_id).first()
        if (
            vehicle is None
            or vehicle.chassis_source != ChassisSource.MANUAL
            or vehicle.chassis_master_id is not None
            or vehicle.status != VehicleStatus.DRAFT
            or vehicle.registrations.exists()
        ):
            return False
        before = {
            "chassis_no": vehicle.chassis_no,
            "motor_no": vehicle.motor_no,
            "status": vehicle.status,
        }
        mark = f"~{vehicle.pk.hex[-8:]}"  # no typed number holds "~": normalising drops it
        vehicle.chassis_no_raw = vehicle.chassis_no_raw or vehicle.chassis_no
        vehicle.motor_no_raw = vehicle.motor_no_raw or vehicle.motor_no
        vehicle.chassis_no = f"{vehicle.chassis_no[: 50 - len(mark)]}{mark}"
        vehicle.motor_no = f"{vehicle.motor_no[: 50 - len(mark)]}{mark}"
        vehicle.status = VehicleStatus.CANCELLED
        vehicle.stamp(actor)
        vehicle.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle",
            entity_id=vehicle.pk,
            before=before,
            after={
                "status": vehicle.status,
                "voided": True,
                "application_no": application_no,
            },
        )
    return True


def _duplicate_error(field: str, vehicle: Vehicle) -> ConflictError:
    bn, en = message_pair(
        "VEHICLE_DUPLICATE", field_bn=FIELD_LABELS[field][0], field_en=FIELD_LABELS[field][1]
    )
    return ConflictError(
        "VEHICLE_DUPLICATE",
        bn,
        en,
        data={"field": field, "vehicle_id": str(vehicle.pk), "status": vehicle.status},
    )


# ------------------------------------------------------------------ manufacturers and models


def _check_code_free(code: str, *, exclude: Any = None) -> None:
    code = (code or "").strip()
    if not code:
        return
    taken = Manufacturer.objects.filter(code__iexact=code)
    if exclude is not None:
        taken = taken.exclude(pk=exclude)
    if taken.exists():
        raise _err("MANUFACTURER_CODE_TAKEN")


def create_manufacturer(
    *,
    actor: Any,
    request: Any = None,
    seats: Any = (2, 4),
    require_licence: bool = True,
    create_admin: bool = False,
    **fields: Any,
) -> Manufacturer:
    """W4.1: a manufacturer has a licence number and an expiry date, the seat counts it may
    build (2 and/or 4), and its own organisation (for its portal users). ``create_admin`` (X18,
    decided 2026-12-22) also creates the company's first administrator: a Keycloak account with no
    password, whose set-password and authenticator link goes to the company e-mail."""
    from apps.iam.services import organisations

    from . import manufacturers

    unknown = set(fields) - set(MANUFACTURER_FIELDS)
    if unknown:
        raise TypeError(f"unknown manufacturer fields: {sorted(unknown)}")
    if require_licence and (
        not str(fields.get("licence_no", "")).strip() or not fields.get("licence_valid_to")
    ):
        raise _err("MANUFACTURER_LICENCE_REQUIRED")
    wanted = manufacturers.clean_seats(seats) if require_licence else []
    _check_code_free(fields.get("code", ""))
    with transaction.atomic():
        obj = Manufacturer(**fields)
        if require_licence:
            org = organisations.create_manufacturer_organisation(
                actor=actor,
                code=obj.code or obj.name_en,
                name_bn=obj.name_bn,
                name_en=obj.name_en,
            )
            obj.organisation = org
        obj.stamp(actor)
        obj.save()
        if wanted:
            manufacturers.set_capacities(
                actor=actor, manufacturer=obj, seats=wanted, request=request
            )
        # X3.1 (ADR-X31): the licence is a record of the shared licensing engine
        licensing.sync_manufacturer_licence(actor=actor, manufacturer=obj, request=request)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.manufacturer",
            entity_id=obj.pk,
            after=audit.snapshot(obj, (*MANUFACTURER_FIELDS, "status", "is_active")),
            request=request,
        )
        if create_admin:
            if not obj.organisation_id or not str(obj.email).strip():
                raise _err("MANUFACTURER_ADMIN_EMAIL_REQUIRED")
            from apps.iam.services import users as user_services

            # last in the transaction: nothing after it may fail (see ``create_company_admin``)
            user_services.create_company_admin(
                actor=actor,
                organisation=obj.organisation,
                email=obj.email,
                full_name=obj.contact_person.strip() or obj.name_en,
                phone=obj.phone,
            )
    return obj


def update_manufacturer(
    *, actor: Any, manufacturer: Manufacturer, request: Any = None, **fields: Any
) -> Manufacturer:
    from . import manufacturers

    allowed = {*MANUFACTURER_FIELDS, "status", "is_active"}
    unknown = set(fields) - allowed
    if unknown:
        raise TypeError(f"unknown manufacturer fields: {sorted(unknown)}")
    if "status" in fields:
        fields["status"] = ManufacturerStatus(fields["status"])
    _check_code_free(fields.get("code", ""), exclude=manufacturer.pk)
    with transaction.atomic():
        locked = Manufacturer.objects.select_for_update().get(pk=manufacturer.pk)
        # a licence is never blanked, and an expired one cannot be re-activated without a new date
        end = fields.get("licence_valid_to", locked.licence_valid_to)
        number = fields.get("licence_no", locked.licence_no)
        if locked.organisation_id and (not str(number).strip() or end is None):
            raise _err("MANUFACTURER_LICENCE_REQUIRED")
        if fields.get("status") == ManufacturerStatus.ACTIVE and (
            end is None or end < timezone.localdate()
        ):
            raise _err("MANUFACTURER_LICENCE_INVALID")
        if locked.organisation_id is None and str(number).strip() and end is not None:
            from apps.iam.services import organisations

            locked.organisation = organisations.create_manufacturer_organisation(
                actor=actor,
                code=fields.get("code") or locked.code or locked.name_en,
                name_bn=fields.get("name_bn", locked.name_bn),
                name_en=fields.get("name_en", locked.name_en),
            )
            locked.save(update_fields=["organisation", "updated_at"])
            if not locked.capacities.exists():
                manufacturers.set_capacities(
                    actor=actor, manufacturer=locked, seats=(2, 4), request=request
                )
        wanted = list(allowed)
        before = audit.snapshot(locked, wanted)
        for name, value in fields.items():
            setattr(locked, name, value)
        if "status" in fields:  # an administrator's word: a renewal does not undo it (X5.3)
            locked.suspended_for_expiry = False
        locked.stamp(actor)
        locked.save()
        licensing.sync_manufacturer_licence(actor=actor, manufacturer=locked, request=request)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.manufacturer",
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, wanted),
            request=request,
        )
    return locked


def create_model(
    *,
    actor: Any,
    manufacturer_id: Any,
    passenger_capacity: int,
    status: str = ModelStatus.APPROVED,
    request: Any = None,
    **fields: Any,
) -> ApprovedModel:
    """DSCC adds an approved model. A manufacturer's own model comes through the X5.2 committee
    and is created approved with it (X5.3); there is no pending state to wait in."""
    unknown = set(fields) - set(MODEL_FIELDS)
    if unknown:
        raise TypeError(f"unknown model fields: {sorted(unknown)}")
    if passenger_capacity not in (2, 4):
        raise _err("CAPACITY_INVALID")
    maker = Manufacturer.objects.filter(pk=manufacturer_id, is_active=True).first()
    if maker is None:
        raise _err("MANUFACTURER_NOT_FOUND")
    with transaction.atomic():
        obj = ApprovedModel(
            manufacturer=maker, passenger_capacity=passenger_capacity, status=status, **fields
        )
        obj.stamp(actor)
        try:
            with transaction.atomic():
                obj.save()
        except IntegrityError:
            raise BusinessRuleError(
                "MODEL_EXISTS",
                "এই প্রস্তুতকারকের এই নামে মডেল আগেই আছে।",
                "This manufacturer already has a model with this name.",
            ) from None
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.approved_model",
            entity_id=obj.pk,
            after=audit.snapshot(
                obj, (*MODEL_FIELDS, "manufacturer_id", "passenger_capacity", "status")
            ),
            request=request,
        )
    return obj


def withdraw_model(
    *, actor: Any, model: ApprovedModel, reason: str, request: Any = None
) -> ApprovedModel:
    """Withdraw an approval. Vehicles already using the model keep it (history)."""
    if not reason.strip():
        raise _err("REASON_REQUIRED")
    with transaction.atomic():
        locked = ApprovedModel.objects.select_for_update().get(pk=model.pk)
        before = {"status": locked.status}
        locked.status = ModelStatus.WITHDRAWN
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.approved_model",
            entity_id=locked.pk,
            before=before,
            after={"status": locked.status, "reason": reason.strip()},
            request=request,
        )
    return locked


# ------------------------------------------------------------------ vehicles


def _resolve_model(model_id: Any) -> ApprovedModel:
    model = ApprovedModel.objects.select_related("manufacturer").filter(pk=model_id).first()
    if model is None:
        raise _err("MODEL_NOT_FOUND")
    if model.status != ModelStatus.APPROVED:  # a withdrawn or rejected model is not offered (X5.2)
        raise _err(
            "MODEL_WITHDRAWN" if model.status == ModelStatus.WITHDRAWN else "MODEL_NOT_FOUND"
        )
    return model


def _resolve_zone(zone_id: Any) -> Any:
    zone = geo_selectors.get_op_zone(zone_id)
    if zone is None:
        raise BusinessRuleError.from_code("ZONE_NOT_FOUND")
    return zone


def create_vehicle(
    *,
    actor: Any,
    owner_person_id: Any,
    chassis_no: str,
    motor_no: str,
    model_id: Any = None,
    passenger_capacity: int | None = None,
    op_zone_id: Any = None,
    acquired_by: str = AcquiredBy.NEW,
    request: Any = None,
    **fields: Any,
) -> Vehicle:
    """A DRAFT vehicle plus its open ownership period. The owner gets an owner profile (age check
    included). 409 ``VEHICLE_DUPLICATE`` when the chassis or motor number is already recorded."""
    unknown = set(fields) - set(VEHICLE_FIELDS)
    if unknown:
        raise TypeError(f"unknown vehicle fields: {sorted(unknown)}")
    if acquired_by not in (AcquiredBy.NEW, AcquiredBy.MIGRATION):
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয়।", "Not allowed here.")
    chassis, chassis_raw = _serial(chassis_no, "chassis")
    motor, motor_raw = _serial(motor_no, "motor")
    owner = person_selectors.get_person(owner_person_id)
    if owner is None:
        raise _err("PERSON_NOT_FOUND")
    model = _resolve_model(model_id) if model_id is not None else None
    capacity = model.passenger_capacity if model else passenger_capacity
    if capacity not in (2, 4):  # W4.1: seats are passengers, 2 or 4 (ADR-W-020)
        raise _err("CAPACITY_INVALID")
    zone = _resolve_zone(op_zone_id) if op_zone_id is not None else None
    if model and not fields.get("manufacturer_name_text"):
        fields["manufacturer_name_text"] = model.manufacturer.name_en

    with transaction.atomic():
        lock_serials(chassis, motor)
        for field, vehicle in find_duplicates(chassis_no=chassis, motor_no=motor):
            raise _duplicate_error(field, vehicle)
        person_services.ensure_owner_profile(actor=actor, person=owner, request=request)
        vehicle = Vehicle(
            chassis_no=chassis,
            motor_no=motor,
            chassis_no_raw=chassis_raw,
            motor_no_raw=motor_raw,
            model=model,
            passenger_capacity=capacity,
            op_zone=zone,
            **fields,
        )
        vehicle.stamp(actor)
        try:
            with transaction.atomic():  # a lost race becomes the same 409, not a 500
                vehicle.save()
        except IntegrityError:
            for field, other in find_duplicates(chassis_no=chassis, motor_no=motor):
                raise _duplicate_error(field, other) from None
            raise
        ownership = VehicleOwnership(
            vehicle=vehicle, person=owner, period=open_period(), acquired_by=acquired_by
        )
        ownership.stamp(actor)
        ownership.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.vehicle",
            entity_id=vehicle.pk,
            after=audit.snapshot(vehicle, _VEHICLE_SNAPSHOT),
            request=request,
        )
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.vehicle_ownership",
            entity_id=ownership.pk,
            after={
                "vehicle_id": str(vehicle.pk),
                "person_id": str(owner.pk),
                "acquired_by": acquired_by,
                "from": str(_today()),
            },
            request=request,
        )
    return vehicle


def _check_master_edit(
    vehicle: Vehicle,
    chassis_no: str | None,
    motor_no: str | None,
    model_id: Any,
    passenger_capacity: int | None,
    fields: dict[str, Any],
) -> None:
    """A vehicle filled from the chassis master keeps its numbers for ever, and its other master
    fields only change while the master setting CHASSIS_FIELDS_EDITABLE is on (R3.2). Sending the
    same value again is not an edit."""
    from . import chassis_services

    for given, field in ((chassis_no, "chassis"), (motor_no, "motor")):
        if given is not None and normalise_serial(given) != getattr(vehicle, f"{field}_no"):
            raise _err("CHASSIS_FIELDS_LOCKED")
    changes = {
        name: value
        for name, value in fields.items()
        if name in chassis_services.MASTER_FIELDS and value != getattr(vehicle, name)
    }
    if model_id is not ... and str(model_id or "") != str(vehicle.model_id or ""):
        changes["model"] = model_id
    if passenger_capacity is not None and passenger_capacity != vehicle.passenger_capacity:
        changes["passenger_capacity"] = passenger_capacity
    if changes and not chassis_services.fields_editable():
        raise _err("CHASSIS_FIELDS_LOCKED")


def update_vehicle(
    *,
    actor: Any,
    vehicle: Vehicle,
    reason: str = "",
    chassis_no: str | None = None,
    motor_no: str | None = None,
    model_id: Any = ...,
    passenger_capacity: int | None = None,
    op_zone_id: Any = ...,
    request: Any = None,
    **fields: Any,
) -> Vehicle:
    """Change a vehicle's details. Chassis/motor only while DRAFT and with a reason."""
    unknown = set(fields) - set(VEHICLE_FIELDS)
    if unknown:
        raise TypeError(f"unknown vehicle fields: {sorted(unknown)}")
    with transaction.atomic():
        locked = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        master_filled = locked.chassis_source == "MASTER" and locked.chassis_master_id is not None
        if master_filled:
            _check_master_edit(locked, chassis_no, motor_no, model_id, passenger_capacity, fields)
        before = audit.snapshot(locked, _VEHICLE_SNAPSHOT)
        extra: dict[str, Any] = {}
        changed_serial = False
        for field, raw in (("chassis", chassis_no), ("motor", motor_no)):
            if raw is None:
                continue
            norm, kept = _serial(raw, field)
            if norm == getattr(locked, f"{field}_no"):
                continue
            if locked.status != VehicleStatus.DRAFT:
                raise _err("VEHICLE_EDIT_LOCKED")
            if (
                not master_filled
                and not VehicleOwnership.objects.filter(
                    vehicle=locked, acquired_by=AcquiredBy.MIGRATION
                ).exists()
            ):  # X2 audit: only a migrated vehicle has typed numbers to correct
                raise _err("CHASSIS_MASTER_REQUIRED")
            if not reason.strip():
                raise _err("REASON_REQUIRED")
            for dup_field, other in find_duplicates(**{f"{field}_no": norm}, exclude=locked.pk):
                raise _duplicate_error(dup_field, other)
            setattr(locked, f"{field}_no", norm)
            setattr(locked, f"{field}_no_raw", kept)
            changed_serial = True
        if changed_serial:
            extra["reason"] = reason.strip()
        if model_id is not ...:
            if model_id is None:
                locked.model = None
                if passenger_capacity is not None:
                    locked.passenger_capacity = passenger_capacity
            else:
                model = _resolve_model(model_id)
                locked.model = model
                locked.passenger_capacity = model.passenger_capacity
        elif passenger_capacity is not None and locked.model_id is None:
            locked.passenger_capacity = passenger_capacity
        if not locked.passenger_capacity or locked.passenger_capacity < 1:
            raise _err("CAPACITY_INVALID")
        if op_zone_id is not ...:
            locked.op_zone = _resolve_zone(op_zone_id) if op_zone_id is not None else None
        for name, value in fields.items():
            setattr(locked, name, value)
        if master_filled and locked.chassis_master is not None:
            from . import chassis_services

            now = {
                "body_colour": locked.body_colour,
                "manufacture_year": locked.manufacture_year,
                "passenger_capacity": locked.passenger_capacity,
                "battery_type": locked.battery_type,
                "battery_count": locked.battery_count,
                "model": str(locked.model_id) if locked.model_id else "",
                "manufacturer_name_text": locked.manufacturer_name_text,
            }
            edits = chassis_services.edits_against_master(locked.chassis_master, now)
            locked.fields_edited_from_master = edits
            extra["edited_after_selection"] = edits
        locked.stamp(actor)
        try:
            with transaction.atomic():
                locked.save()
        except IntegrityError:
            for dup_field, other in find_duplicates(
                chassis_no=locked.chassis_no, motor_no=locked.motor_no, exclude=locked.pk
            ):
                raise _duplicate_error(dup_field, other) from None
            raise
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle",
            entity_id=locked.pk,
            before=before,
            after={**audit.snapshot(locked, _VEHICLE_SNAPSHOT), **extra},
            request=request,
        )
    return locked


def set_vehicle_photo(
    *, actor: Any, vehicle: Vehicle, view: str, file_id: Any, request: Any = None
) -> VehiclePhoto:
    """Make ``file_id`` the current photo of a view; the previous one stays as history."""
    file = File.objects.filter(pk=file_id, purpose=FilePurpose.VEHICLE_PHOTO).first()
    if file is None:
        raise _err("PHOTO_FILE_INVALID")
    view = PhotoView(view)
    with transaction.atomic():
        Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        previous = list(VehiclePhoto.objects.filter(vehicle=vehicle, view=view, is_current=True))
        for old in previous:
            old.is_current = False
            old.stamp(actor)
            old.save()
        photo = VehiclePhoto(vehicle=vehicle, view=view, file=file, is_current=True)
        photo.stamp(actor)
        photo.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle_photo",
            entity_id=photo.pk,
            before={"replaced": [str(p.file_id) for p in previous]} if previous else None,
            after={"vehicle_id": str(vehicle.pk), "view": view.value, "file_id": str(file.pk)},
            request=request,
        )
    return photo


def transfer_ownership(
    *,
    actor: Any,
    vehicle: Vehicle,
    new_owner_id: Any,
    application_id: Any = None,
    on: date | None = None,
    request: Any = None,
) -> VehicleOwnership:
    """Close the current ownership period and open the new owner's (``acquired_by`` TRANSFER). The
    old row stays as history. Callers hold the vehicle lock and have checked the new owner's
    limit."""
    on = on or _today()
    with transaction.atomic():
        current = (
            VehicleOwnership.objects.select_for_update()
            .filter(vehicle=vehicle, period__contains=on)
            .first()
        )
        if current is None:
            raise _err("OWNERSHIP_NOT_FOUND")
        if str(current.person_id) == str(new_owner_id):
            raise _err("OWNERSHIP_SAME_OWNER")
        current.period = _close(current.period, on)
        current.stamp(actor)
        current.save()
        fresh = VehicleOwnership(
            vehicle=vehicle,
            person_id=new_owner_id,
            period=open_period(on),
            acquired_by=AcquiredBy.TRANSFER,
            application_id=application_id,
        )
        fresh.stamp(actor)
        fresh.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle_ownership",
            entity_id=fresh.pk,
            before={"owner": str(current.person_id)},
            after={"owner": str(new_owner_id), "on": str(on), "vehicle": str(vehicle.pk)},
            request=request,
        )
    return fresh


def end_assignments(
    *,
    actor: Any,
    vehicle: Vehicle,
    reason: str,
    only_driver_id: Any = None,
    on: date | None = None,
) -> int:
    """End the vehicle's open driver assignments (only one driver's when ``only_driver_id``)."""
    on = on or _today()
    ended = 0
    for assignment in selectors.current_drivers(vehicle, on):
        if only_driver_id is not None and str(assignment.driver_person_id) != str(only_driver_id):
            continue
        end_assignment(actor=actor, assignment=assignment, reason=reason, on=on)
        ended += 1
    return ended


# ------------------------------------------------------------------ garage links


def _close(period: Any, on: date) -> Range[date]:
    """The same period ended on ``on`` (never before it started)."""
    return Range(period.lower, max(on, period.lower), "[)")


def assign_garage(
    *,
    actor: Any,
    vehicle: Vehicle,
    garage_id: Any,
    primary: bool = True,
    start: date | None = None,
    require_approved: bool = False,
    request: Any = None,
) -> VehicleGarage:
    """Link a vehicle to a garage. A new primary closes the old primary (one at a time).
    ``require_approved``: only an approved, active garage (a direct move; a form's typed garage
    is linked while PENDING and gated at the final approval). ``start`` is not offered by the
    API: a future start would escape the capacity count.

    The capacity is checked with the garage row locked, so two assignments can never both take
    the last place. Lock order: vehicle, then garage (after person and zone)."""
    start = start or _today()
    garage = geo_selectors.get_garage(garage_id)
    if garage is None:
        raise _err("GARAGE_NOT_FOUND")
    with transaction.atomic():
        locked = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        if locked.status in CLOSED_STATUSES:
            raise _err("VEHICLE_CLOSED")
        open_links = VehicleGarage.objects.filter(vehicle=locked, period__upper_inf=True)
        same = open_links.filter(garage=garage, is_primary=primary).first()
        if same is not None:
            return same  # nothing changes, so a full or closed garage does not matter
        other = open_links.filter(garage=garage).first()
        if other is not None and not primary:
            return other  # already the primary garage: never a second link to the same place
        garage = geo_selectors.lock_garage(garage.pk)
        if garage.status in (GarageStatus.CLOSED, GarageStatus.SUSPENDED) or (
            require_approved and (garage.status != GarageStatus.APPROVED or not garage.is_active)
        ):
            raise _err("GARAGE_NOT_USABLE")
        # X7.3: a vehicle may only be linked to a garage that holds a **live licence**
        # (REVISION_X §8.6). The licence decides, so a suspended, cancelled or missing licence
        # refuses the link even when the garage row still looks approved. The licence is read
        # on **today**, not on ``start``: a backdated link still needs a garage that is
        # licensed now.
        if not geo_licensing.is_licensed(garage):
            raise _err("GARAGE_LICENCE_INACTIVE")
        if primary and garage_blocks(garage):
            raise _err("GARAGE_AT_CAPACITY")
        closed: list[str] = []
        if primary:
            # the old primary garage, and this one where it was an extra garage until now
            for old in open_links.filter(Q(is_primary=True) | Q(garage=garage)):
                _end_link(actor, old, "GARAGE_CHANGED", start)
                closed.append(str(old.garage_id))
        link = VehicleGarage(
            vehicle=locked, garage=garage, period=open_period(start), is_primary=primary
        )
        link.stamp(actor)
        link.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle_garage",
            entity_id=link.pk,
            before={"closed_primary_garage_ids": closed} if closed else None,
            after={
                "vehicle_id": str(locked.pk),
                "garage_id": str(garage.pk),
                "is_primary": primary,
                "from": str(start),
            },
            request=request,
        )
    return link


def garage_blocks(garage: Any) -> bool:
    """True when the garage takes no new primary vehicle: full, and the setting says block."""
    return bool(settings_store.get_value("GARAGE_BLOCK_AT_CAPACITY")) and garage.over_capacity


def _end_link(actor: Any, link: VehicleGarage, reason: str, on: date) -> None:
    link.period = _close(link.period, on)
    link.ended_at = timezone.now()
    link.ended_reason = reason
    link.stamp(actor)
    link.save()


def close_garage_links(*, actor: Any, vehicle_id: Any, reason: str, request: Any = None) -> int:
    """Close every open garage link of a vehicle (history is kept); the places are free at once."""
    with transaction.atomic():
        Vehicle.objects.select_for_update().filter(pk=vehicle_id).first()
        links = list(VehicleGarage.objects.filter(vehicle_id=vehicle_id, period__upper_inf=True))
        for link in links:
            _end_link(actor, link, reason, _today())
            audit.record(
                actor=actor if getattr(actor, "pk", None) else None,
                action=AuditAction.UPDATE,
                entity="fleet.vehicle_garage",
                entity_id=link.pk,
                before={"open": True},
                after={
                    "vehicle_id": str(vehicle_id),
                    "garage_id": str(link.garage_id),
                    "ended_reason": reason,
                },
                request=request,
            )
    return len(links)


def restore_garage_link(*, actor: Any, vehicle: Vehicle, reason: str) -> bool:
    """Take back the place a vehicle lost for ``reason`` (an overturned rejection). False when
    the garage can no longer take it; True when there is nothing to restore."""
    lost = (
        VehicleGarage.objects.filter(vehicle=vehicle, ended_reason=reason, is_primary=True)
        .order_by("-ended_at")
        .first()
    )
    if lost is None or selectors.current_garage(vehicle) is not None:
        return True
    try:
        assign_garage(actor=actor, vehicle=vehicle, garage_id=lost.garage_id)
    except BusinessRuleError:
        return False
    return True


# ------------------------------------------------------------------ driver assignments

_OVERLAPPING_SHIFTS: Mapping[str, tuple[str, ...]] = {
    Shift.DAY: (Shift.DAY, Shift.FULL),
    Shift.NIGHT: (Shift.NIGHT, Shift.FULL),
    Shift.FULL: (Shift.DAY, Shift.NIGHT, Shift.FULL),
}


def _shift_label(shift: str, lang: str) -> str:
    names = {
        Shift.DAY: ("দিন", "day"),
        Shift.NIGHT: ("রাত", "night"),
        Shift.FULL: ("পূর্ণ দিন", "full-day"),
    }
    return names[Shift(shift)][0 if lang == "bn" else 1]


def _shift_error(code: str, shift: str) -> BusinessRuleError:
    bn, en = message_pair(code)
    return BusinessRuleError(
        code,
        bn.format(shift=_shift_label(shift, "bn")),
        en.format(shift=_shift_label(shift, "en")),
        data={"shift": shift},
    )


def assert_vehicle_shift_free(*, vehicle: Vehicle, shift: str, start: date) -> None:
    """The vehicle has no driver in ``shift`` from ``start``; says nothing about any person."""
    shift = Shift(shift)
    for existing in DriverAssignment.objects.filter(
        vehicle=vehicle,
        shift__in=_OVERLAPPING_SHIFTS[shift],
        period__overlap=Range(start, None, "[)"),
    ):
        if existing.shift == shift:
            raise _shift_error("ASSIGNMENT_VEHICLE_SHIFT_TAKEN", shift)
        raise _err("ASSIGNMENT_FULL_CONFLICT_VEHICLE")


def assert_shift_free(*, vehicle: Vehicle, driver: Any, shift: str, start: date) -> None:
    """Neither the vehicle nor the driver has an assignment that overlaps ``shift`` from
    ``start``. Call it under the vehicle and driver locks when the answer must hold."""
    shift = Shift(shift)
    assert_vehicle_shift_free(vehicle=vehicle, shift=shift, start=start)
    future = Range(start, None, "[)")
    clashing = _OVERLAPPING_SHIFTS[shift]
    for existing in DriverAssignment.objects.filter(
        driver_person=driver, shift__in=clashing, period__overlap=future
    ).exclude(vehicle=vehicle):
        if existing.shift == shift:
            raise _shift_error("ASSIGNMENT_DRIVER_SHIFT_TAKEN", shift)
        raise _err("ASSIGNMENT_FULL_CONFLICT_DRIVER")


def assert_driver_licence_valid(
    driver: Any, on: date, *, actor: Any = None, request: Any = None
) -> None:
    """X6.3: the ``DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`` setting (off by default). When it is
    on, a driver may be assigned to a vehicle only with a **valid** DRIVING licence.

    The refusal is neutral: it says what is missing, never what the person has. It is audited:
    a driver turned away for a missing licence is a decision the DSCC may be asked about.
    """
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing.enums import LicenceKind
    from apps.licensing.models import Licence

    if not settings_store.get_value("DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT"):
        return
    licences = Licence.objects.filter(holder_person=driver, kind=LicenceKind.DRIVING)
    if any(licensing_selectors.is_valid(licence, on) for licence in licences):
        return
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="person.driver_profile",
        entity_id=getattr(driver, "pk", None),
        after={
            "refused": "DRIVER_LICENCE_REQUIRED",
            "driver_person_id": str(getattr(driver, "pk", "")),
            "on": on.isoformat(),
        },
        request=request,
    )
    raise _err("DRIVER_LICENCE_REQUIRED")


def assign_driver(
    *,
    actor: Any,
    vehicle: Vehicle,
    driver_person_id: Any,
    shift: str,
    start: date | None = None,
    request: Any = None,
) -> DriverAssignment:
    """Assign a driver to a vehicle for a shift from ``start`` (default today).

    A vehicle has at most one driver per shift (DAY + NIGHT, or one FULL); a driver works at most
    one vehicle per shift. FULL overlaps DAY and NIGHT. The driver and the vehicle are locked while
    checking (person before vehicle, AGENTS.md rule 16), and the database exclusion constraints are
    the backstop.

    The driver needs no driver profile: that comes with their own driving licence application
    (ADR-X89).

    X6.3: when ``DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`` is on, the driver needs a valid driving
    licence."""
    start = start or _today()
    shift = Shift(shift)
    driver = person_selectors.get_person(driver_person_id)
    if driver is None:
        raise _err("PERSON_NOT_FOUND")
    # a back-dated start must not look up a rule from before the rules existed
    person_services.assert_driver_eligible(driver, max(start, _today()))
    assert_driver_licence_valid(driver, max(start, _today()), actor=actor, request=request)
    with transaction.atomic():
        type(driver).objects.select_for_update().get(pk=driver.pk)
        locked = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        if locked.status in CLOSED_STATUSES:
            raise _err("VEHICLE_CLOSED")
        assert_shift_free(vehicle=locked, driver=driver, shift=shift, start=start)
        assignment = DriverAssignment(
            vehicle=locked,
            driver_person=driver,
            shift=shift,
            period=open_period(start),
            assigned_by=actor,
        )
        assignment.stamp(actor)
        try:
            with transaction.atomic():
                assignment.save()
        except IntegrityError:  # a concurrent insert won the exclusion constraint
            raise _shift_error("ASSIGNMENT_VEHICLE_SHIFT_TAKEN", shift) from None
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.driver_assignment",
            entity_id=assignment.pk,
            after={
                "vehicle_id": str(locked.pk),
                "driver_person_id": str(driver.pk),
                "shift": shift.value,
                "from": str(start),
            },
            request=request,
        )
    return assignment


def end_assignment(
    *,
    actor: Any,
    assignment: DriverAssignment,
    reason: str,
    on: date | None = None,
    request: Any = None,
) -> DriverAssignment:
    """End an assignment today (or ``on``): the end bound is set, the row stays as history."""
    if not reason.strip():
        raise _err("REASON_REQUIRED")
    on = on or _today()
    with transaction.atomic():
        locked = DriverAssignment.objects.select_for_update().get(pk=assignment.pk)
        period: Any = locked.period
        if period.upper is not None and period.upper <= on:
            raise _err("ASSIGNMENT_NOT_ACTIVE")
        locked.period = _close(period, on)
        locked.ended_reason = reason.strip()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.driver_assignment",
            entity_id=locked.pk,
            before={"ended": False},
            after={"ended": True, "on": str(on), "reason": reason.strip()},
            request=request,
        )
    return locked
