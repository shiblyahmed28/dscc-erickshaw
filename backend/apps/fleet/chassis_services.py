"""Chassis master write paths (R3.1): records, batteries, photos, status changes and the battery
history of a vehicle. Everything runs in a transaction, locks what it checks and is audited.

Numbers are normalised before any comparison (``services.normalise_serial``: upper case, Bangla
digits to ASCII, spaces and dashes removed) and are never reused (R-D27): a USED record stays for
ever and a chassis already recorded as a vehicle cannot be added to the master.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, rules
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File

from .enums import BatteryType, ChassisPhotoView, ChassisStatus
from .models import (
    Battery,
    ChassisMaster,
    ChassisPhoto,
    Manufacturer,
    Vehicle,
    VehicleBattery,
)
from .services import FIELD_LABELS, _serial

CHASSIS_FIELDS = (
    "model",
    "manufacture_year",
    "colour",
    "seat_capacity",
    "body_type",
    "length_mm",
    "width_mm",
    "height_mm",
    "remarks",
)
BATTERY_FIELDS = (
    "type",
    "capacity_ah",
    "voltage_v",
    "brand",
    "serial_no",
    "purchase_date",
    "weight_kg",
    "count",
    "remarks",
)
_SNAPSHOT = (
    "manufacturer_id",
    "chassis_no",
    "motor_no",
    "status",
    "blocked_reason",
    "used_by_vehicle_id",
    "reserved_by_application_id",
    *CHASSIS_FIELDS,
)
LOCKED = (ChassisStatus.RESERVED, ChassisStatus.USED)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def default_seats() -> int:
    return rules.int_("SEAT_CAPACITY_DEFAULT")


def _seats(value: Any) -> int:
    try:
        n = int(value)
    except TypeError, ValueError:
        raise _err("CHASSIS_SEATS_INVALID") from None
    if not 1 <= n <= 12:
        raise _err("CHASSIS_SEATS_INVALID")
    return n


def _duplicate(field: str) -> ConflictError:
    bn, en = message_pair(
        "CHASSIS_DUPLICATE", field_bn=FIELD_LABELS[field][0], field_en=FIELD_LABELS[field][1]
    )
    return ConflictError("CHASSIS_DUPLICATE", bn, en, data={"field": field})


def check_numbers_free(*, chassis_no: str, motor_no: str, exclude: Any = None) -> None:
    """Raise if a normalised number is already in the master or already a vehicle."""
    for field, norm in (("chassis", chassis_no), ("motor", motor_no)):
        taken = ChassisMaster.objects.filter(**{f"{field}_no": norm})
        if exclude is not None:
            taken = taken.exclude(pk=exclude)
        if taken.exists():
            raise _duplicate(field)
        if Vehicle.objects.filter(**{f"{field}_no": norm}).exists():
            raise _err(
                "CHASSIS_VEHICLE_EXISTS",
                field_bn=FIELD_LABELS[field][0],
                field_en=FIELD_LABELS[field][1],
            )


# ------------------------------------------------------------------ batteries


def _decimal(value: Any, places: str = "0.01") -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value)).quantize(Decimal(places))
    except InvalidOperation, ValueError:
        raise BusinessRuleError(
            "VALIDATION", "সংখ্যাটি সঠিক নয়।", "The number is not valid."
        ) from None


def _battery_values(fields: dict[str, Any]) -> dict[str, Any]:
    unknown = set(fields) - set(BATTERY_FIELDS)
    if unknown:
        raise TypeError(f"unknown battery fields: {sorted(unknown)}")
    out = dict(fields)
    if "type" in out:
        out["type"] = BatteryType(out["type"] or BatteryType.OTHER).value
    for name in ("capacity_ah", "voltage_v", "weight_kg"):
        if name in out:
            out[name] = _decimal(out[name])
    if "count" in out:
        out["count"] = max(1, int(out["count"] or 1))
    return out


def _has_battery_data(fields: dict[str, Any]) -> bool:
    return any(v not in (None, "") for k, v in fields.items() if k != "count") or (
        fields.get("count") not in (None, "", 1)
    )


# ------------------------------------------------------------------ records


def create_chassis(
    *,
    actor: Any,
    manufacturer_id: Any,
    chassis_no: str,
    motor_no: str,
    battery: dict[str, Any] | None = None,
    import_batch: Any = None,
    request: Any = None,
    **fields: Any,
) -> ChassisMaster:
    unknown = set(fields) - set(CHASSIS_FIELDS)
    if unknown:
        raise TypeError(f"unknown chassis fields: {sorted(unknown)}")
    maker = Manufacturer.objects.filter(pk=manufacturer_id, is_active=True).first()
    if maker is None:
        raise _err("MANUFACTURER_NOT_FOUND")
    chassis_norm, chassis_raw = _serial(chassis_no, "chassis")
    motor_norm, motor_raw = _serial(motor_no, "motor")
    seats = fields.get("seat_capacity")
    fields["seat_capacity"] = _seats(default_seats() if seats in (None, "") else seats)
    with transaction.atomic():
        check_numbers_free(chassis_no=chassis_norm, motor_no=motor_norm)
        obj = ChassisMaster(
            manufacturer=maker,
            chassis_no=chassis_norm,
            motor_no=motor_norm,
            chassis_no_raw=chassis_raw,
            motor_no_raw=motor_raw,
            import_batch=import_batch,
            **fields,
        )
        obj.stamp(actor)
        try:
            with transaction.atomic():
                obj.save()
        except IntegrityError:  # lost a race with another writer on the unique numbers
            raise _duplicate("chassis") from None
        extra: dict[str, Any] = {}
        if battery and _has_battery_data(battery):
            extra["battery"] = _save_battery(actor, obj, None, battery).pk
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="fleet.chassis",
            entity_id=obj.pk,
            after={**audit.snapshot(obj, _SNAPSHOT), **{k: str(v) for k, v in extra.items()}},
            request=request,
        )
    return obj


def _save_battery(
    actor: Any, chassis: ChassisMaster | None, current: Battery | None, fields: dict[str, Any]
) -> Battery:
    values = _battery_values(fields)
    obj = current or Battery(chassis=chassis)
    for name, value in values.items():
        setattr(obj, name, value)
    obj.stamp(actor)
    obj.save()
    return obj


def update_chassis(
    *,
    actor: Any,
    chassis: ChassisMaster,
    battery: dict[str, Any] | None = None,
    request: Any = None,
    **fields: Any,
) -> ChassisMaster:
    """Edit a record. RESERVED and USED records accept the remarks only (R3.1 rules)."""
    allowed = {*CHASSIS_FIELDS, "chassis_no", "motor_no", "manufacturer_id"}
    unknown = set(fields) - allowed
    if unknown:
        raise TypeError(f"unknown chassis fields: {sorted(unknown)}")
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status in LOCKED and (set(fields) - {"remarks"} or battery):
            raise _err("CHASSIS_LOCKED")
        before = audit.snapshot(locked, _SNAPSHOT)
        if (
            "manufacturer_id" in fields
            and not Manufacturer.objects.filter(
                pk=fields["manufacturer_id"], is_active=True
            ).exists()
        ):
            raise _err("MANUFACTURER_NOT_FOUND")
        for field, key in (("chassis", "chassis_no"), ("motor", "motor_no")):
            if key in fields:
                norm, raw = _serial(fields.pop(key), field)
                setattr(locked, key, norm)
                setattr(locked, f"{key}_raw", raw)
        if "seat_capacity" in fields:
            fields["seat_capacity"] = _seats(fields["seat_capacity"])
        for name, value in fields.items():
            setattr(locked, name, value)
        check_numbers_free(
            chassis_no=locked.chassis_no, motor_no=locked.motor_no, exclude=locked.pk
        )
        locked.stamp(actor)
        try:
            with transaction.atomic():
                locked.save()
        except IntegrityError:
            raise _duplicate("chassis") from None
        if battery is not None:
            current = Battery.objects.filter(chassis=locked).first()
            _save_battery(actor, locked, current, battery)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.chassis",
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, _SNAPSHOT),
            request=request,
        )
    return locked


def delete_chassis(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> None:
    """Remove a record nobody has used. Anything else is blocked instead (history is kept)."""
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status != ChassisStatus.AVAILABLE:
            raise _err("CHASSIS_DELETE_BLOCKED")
        before = audit.snapshot(locked, _SNAPSHOT)
        locked.photos.all().delete()
        Battery.objects.filter(chassis=locked).delete()
        pk = locked.pk
        locked.delete()
        audit.record(
            actor=actor,
            action=AuditAction.DELETE,
            entity="fleet.chassis",
            entity_id=pk,
            before=before,
            request=request,
        )


# ------------------------------------------------------------------ status changes


def _change_status(
    *,
    actor: Any,
    chassis: ChassisMaster,
    allowed_from: tuple[str, ...],
    request: Any = None,
    **changes: Any,
) -> ChassisMaster:
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status not in allowed_from:
            raise _err("CHASSIS_BAD_TRANSITION")
        before = audit.snapshot(locked, _SNAPSHOT)
        for name, value in changes.items():
            setattr(locked, name, value)
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.chassis",
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, _SNAPSHOT),
            request=request,
        )
    return locked


def block_chassis(
    *, actor: Any, chassis: ChassisMaster, reason: str, request: Any = None
) -> ChassisMaster:
    reason = (reason or "").strip()
    if not reason:
        raise _err("CHASSIS_BLOCK_REASON_REQUIRED")
    return _change_status(
        actor=actor,
        chassis=chassis,
        allowed_from=(ChassisStatus.AVAILABLE,),
        request=request,
        status=ChassisStatus.BLOCKED,
        blocked_reason=reason,
    )


def unblock_chassis(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> ChassisMaster:
    return _change_status(
        actor=actor,
        chassis=chassis,
        allowed_from=(ChassisStatus.BLOCKED,),
        request=request,
        status=ChassisStatus.AVAILABLE,
        blocked_reason="",
    )


def reserve_chassis(
    *, actor: Any, chassis: ChassisMaster, application_id: Any, request: Any = None
) -> ChassisMaster:
    """An application picks this chassis (R3.2 calls this)."""
    return _change_status(
        actor=actor,
        chassis=chassis,
        allowed_from=(ChassisStatus.AVAILABLE,),
        request=request,
        status=ChassisStatus.RESERVED,
        reserved_by_application_id=application_id,
    )


def release_chassis(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> ChassisMaster:
    """The application dropped it, was rejected or withdrawn (R3.2 calls this)."""
    return _change_status(
        actor=actor,
        chassis=chassis,
        allowed_from=(ChassisStatus.RESERVED,),
        request=request,
        status=ChassisStatus.AVAILABLE,
        reserved_by_application_id=None,
    )


def mark_chassis_used(
    *, actor: Any, chassis: ChassisMaster, vehicle: Vehicle, request: Any = None
) -> ChassisMaster:
    """A vehicle was created from it: the record is final from now on, and its initial battery
    becomes the vehicle's first entry in the battery history."""
    with transaction.atomic():
        done = _change_status(
            actor=actor,
            chassis=chassis,
            allowed_from=(ChassisStatus.AVAILABLE, ChassisStatus.RESERVED),
            request=request,
            status=ChassisStatus.USED,
            used_by_vehicle=vehicle,
        )
        initial = Battery.objects.filter(chassis=done).first()
        if initial is not None and not VehicleBattery.objects.filter(vehicle=vehicle).exists():
            _install(actor, vehicle, initial, installed_on=timezone.localdate(), reason="")
    return done


# ------------------------------------------------------------------ photos


def set_chassis_photo(
    *, actor: Any, chassis: ChassisMaster, view: str, file_id: Any, request: Any = None
) -> ChassisPhoto:
    """Make ``file_id`` the current photo of a view; the previous one stays as history."""
    file = File.objects.filter(pk=file_id, purpose=FilePurpose.VEHICLE_PHOTO).first()
    if file is None:
        raise _err("PHOTO_FILE_INVALID")
    view = ChassisPhotoView(view)
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status in LOCKED:
            raise _err("CHASSIS_LOCKED")
        previous = list(ChassisPhoto.objects.filter(chassis=locked, view=view, is_current=True))
        for old in previous:
            old.is_current = False
            old.stamp(actor)
            old.save()
        photo = ChassisPhoto(chassis=locked, view=view, file=file, is_current=True)
        photo.stamp(actor)
        photo.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.chassis_photo",
            entity_id=photo.pk,
            before={"replaced": [str(p.file_id) for p in previous]} if previous else None,
            after={"chassis_id": str(locked.pk), "view": view.value, "file_id": str(file.pk)},
            request=request,
        )
    return photo


# ------------------------------------------------------------------ battery history of a vehicle


def _install(
    actor: Any, vehicle: Vehicle, battery: Battery, *, installed_on: date, reason: str
) -> VehicleBattery:
    row = VehicleBattery(
        vehicle=vehicle, battery=battery, installed_on=installed_on, reason=reason[:200]
    )
    row.stamp(actor)
    row.save()
    vehicle.battery_type = battery.type
    vehicle.battery_count = battery.count
    vehicle.stamp(actor)
    vehicle.save(update_fields=["battery_type", "battery_count", "updated_at", "updated_by"])
    return row


def replace_battery(
    *,
    actor: Any,
    vehicle: Vehicle,
    battery: dict[str, Any],
    reason: str,
    on: date | None = None,
    request: Any = None,
) -> VehicleBattery:
    """Close the vehicle's current battery set and fit a new one; the old row stays as history."""
    reason = (reason or "").strip()
    if not reason:
        raise _err("BATTERY_REASON_REQUIRED")
    on = on or timezone.localdate()
    with transaction.atomic():
        locked = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        current = (
            VehicleBattery.objects.select_for_update()
            .filter(vehicle=locked, removed_on__isnull=True)
            .first()
        )
        if on > timezone.localdate() or (current is not None and on < current.installed_on):
            raise _err("BATTERY_DATE_INVALID")
        if current is not None:
            current.removed_on = on
            current.stamp(actor)
            current.save()
        new = _save_battery(actor, None, None, battery)
        row = _install(actor, locked, new, installed_on=on, reason=reason)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle_battery",
            entity_id=row.pk,
            before={"battery": str(current.battery_id), "installed_on": str(current.installed_on)}
            if current
            else None,
            after={
                "vehicle_id": str(locked.pk),
                "battery": str(new.pk),
                "type": new.type,
                "count": new.count,
                "installed_on": str(on),
                "reason": reason,
            },
            request=request,
        )
    return row
