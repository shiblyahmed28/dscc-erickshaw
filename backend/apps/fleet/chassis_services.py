"""Chassis master write paths (R3.1): records, batteries, photos, status changes and the battery
history of a vehicle. Everything runs in a transaction, locks what it checks and is audited.

Numbers are normalised before any comparison (``services.normalise_serial``: upper case, Bangla
digits to ASCII, spaces and dashes removed) and are never reused (R-D27): a USED record stays for
ever and a chassis already recorded as a vehicle cannot be added to the master.
"""

import hmac
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.core import audit, pii, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.person.models import Person

from . import chassis_policy, manufacturers, protection, quota
from .enums import (
    BatteryType,
    ChassisApproval,
    ChassisPhotoView,
    ChassisSource,
    ChassisStatus,
    ManufacturerStatus,
)
from .models import (
    ApprovedModel,
    Battery,
    ChassisMaster,
    ChassisPhoto,
    ChassisSale,
    Manufacturer,
    Vehicle,
    VehicleBattery,
)
from .services import FIELD_LABELS, _serial, lock_serials, normalise_serial

CHASSIS_FIELDS = (
    "model",
    "manufacture_year",
    "colour",
    "seat_capacity",
    "body_type",
    "length_mm",
    "width_mm",
    "height_mm",
    "controller_no",
    "speed_limiter_kmh",
    "horn_db",
    "speedometer_fitted",
    "speedometer_no",
    "approved_model",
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
    "approval_status",
    "batch_id",
    *(f if f != "approved_model" else "approved_model_id" for f in CHASSIS_FIELDS),
)
LOCKED = (ChassisStatus.RESERVED, ChassisStatus.USED)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _seats(value: Any) -> int:
    try:
        n = int(value)
    except TypeError, ValueError:
        raise _err("CHASSIS_SEATS_INVALID") from None
    if n not in (2, 4):  # W4.1: a chassis has 2 or 4 seats
        raise _err("CHASSIS_SEATS_INVALID")
    return n


def _duplicate(field: str) -> ConflictError:
    bn, en = message_pair(
        "CHASSIS_DUPLICATE", field_bn=FIELD_LABELS[field][0], field_en=FIELD_LABELS[field][1]
    )
    return ConflictError("CHASSIS_DUPLICATE", bn, en, data={"field": field})


def check_numbers_free(
    *, chassis_no: str, motor_no: str, exclude: Any = None, vehicle: Vehicle | None = None
) -> None:
    """Raise if a normalised number is already in the master or already a vehicle (other than
    ``vehicle``, the one a manual entry is being added for)."""
    for field, norm in (("chassis", chassis_no), ("motor", motor_no)):
        taken = ChassisMaster.objects.filter(**{f"{field}_no": norm})
        if exclude is not None:
            taken = taken.exclude(pk=exclude)
        if taken.exists():
            raise _duplicate(field)
        others = Vehicle.objects.filter(**{f"{field}_no": norm})
        if vehicle is not None:
            others = others.exclude(pk=vehicle.pk)
        if others.exists():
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
    for_vehicle: Vehicle | None = None,
    approval_status: str = ChassisApproval.APPROVED,
    batch: Any = None,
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
    # W0.2: no default seat count any more (rule SEAT_CAPACITY_DEFAULT retired): it must be given
    fields["seat_capacity"] = _seats(fields.get("seat_capacity"))
    from apps.tags import chips  # X13.2: lazy, the tags app sits above fleet

    with transaction.atomic():
        lock_serials(chassis_norm, motor_norm)
        check_numbers_free(chassis_no=chassis_norm, motor_no=motor_norm, vehicle=for_vehicle)
        if for_vehicle is None:  # every way a chassis enters the master (form, files, DSCC entry)
            chips.assert_number_not_reserved(maker=maker, chassis_no=chassis_norm)
            model = fields.get("approved_model")
            if model is not None:
                chips.require_for_new_chassis(maker=maker, model=model, chassis_no=chassis_norm)
        obj = ChassisMaster(
            manufacturer=maker,
            status=ChassisStatus.USED if for_vehicle else ChassisStatus.AVAILABLE,
            used_by_vehicle=for_vehicle,
            chassis_no=chassis_norm,
            motor_no=motor_norm,
            chassis_no_raw=chassis_raw,
            motor_no_raw=motor_raw,
            import_batch=import_batch,
            approval_status=approval_status,
            batch=batch,
            **fields,
        )
        obj.stamp(actor)
        try:
            with transaction.atomic():
                obj.save()
        except IntegrityError:  # lost a race with another writer on the unique numbers
            raise _duplicate("chassis") from None
        if for_vehicle is None:
            chips.attach(actor=actor, maker=maker, chassis=obj)  # an installed chip is tied now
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
        # X5.4: a record that took a place of a model's quota stays with that model and maker
        if locked.quota_licence_id is not None and (
            ("model" in fields and fields["model"].lower() != locked.model.lower())
            or (
                "manufacturer_id" in fields
                and str(fields["manufacturer_id"]) != str(locked.manufacturer_id)
            )
        ):
            raise _err("CHASSIS_QUOTA_MODEL_FIXED")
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
        lock_serials(locked.chassis_no, locked.motor_no)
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
        if (
            locked.status != ChassisStatus.AVAILABLE
            or locked.frozen_at is not None
            or locked.sales.exists()
        ):
            raise _err("CHASSIS_DELETE_BLOCKED")
        before = audit.snapshot(locked, _SNAPSHOT)
        quota.give_back(actor=actor, chassis=locked)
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
    """An application takes this chassis. The row is locked, so of two applications that pick the
    same one only the first succeeds; the same application asking again is a no-op."""
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status == ChassisStatus.RESERVED and str(
            locked.reserved_by_application_id
        ) == str(application_id):
            return locked
        if locked.status != ChassisStatus.AVAILABLE or _not_pickable(locked):
            raise _err("CHASSIS_NOT_AVAILABLE")
        return _change_status(
            actor=actor,
            chassis=locked,
            allowed_from=(ChassisStatus.AVAILABLE,),
            request=request,
            status=ChassisStatus.RESERVED,
            reserved_by_application_id=application_id,
        )


def release_chassis(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> ChassisMaster:
    """The application dropped it, was rejected or withdrawn."""
    return _change_status(
        actor=actor,
        chassis=chassis,
        allowed_from=(ChassisStatus.RESERVED,),
        request=request,
        status=ChassisStatus.AVAILABLE,
        reserved_by_application_id=None,
    )


def release_for_application(*, actor: Any, application_id: Any, request: Any = None) -> None:
    """Free whatever chassis an application holds (rejected, withdrawn); nothing to do if none."""
    with transaction.atomic():
        for held in ChassisMaster.objects.select_for_update().filter(
            status=ChassisStatus.RESERVED, reserved_by_application_id=application_id
        ):
            release_chassis(actor=actor, chassis=held, request=request)


def mark_chassis_used(
    *,
    actor: Any,
    chassis: ChassisMaster,
    vehicle: Vehicle,
    application_id: Any = None,
    request: Any = None,
) -> ChassisMaster:
    """A vehicle was registered from it: the record is final from now on, and its initial battery
    becomes the vehicle's first entry in the battery history. With ``application_id`` the chassis
    must be the one that application reserved. Marking it again for the same vehicle is a no-op."""
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status == ChassisStatus.USED and locked.used_by_vehicle_id == vehicle.pk:
            return locked
        if locked.frozen_at is not None:
            raise _err("CHASSIS_FROZEN")
        if (
            application_id is not None
            and locked.status == ChassisStatus.RESERVED
            and str(locked.reserved_by_application_id) != str(application_id)
        ) or (application_id is not None and locked.status == ChassisStatus.AVAILABLE):
            raise _err("CHASSIS_NOT_RESERVED")
        done = _change_status(
            actor=actor,
            chassis=locked,
            allowed_from=(ChassisStatus.AVAILABLE, ChassisStatus.RESERVED),
            request=request,
            status=ChassisStatus.USED,
            used_by_vehicle=vehicle,
        )
        initial = Battery.objects.filter(chassis=done).first()
        if initial is not None and not VehicleBattery.objects.filter(vehicle=vehicle).exists():
            _install(actor, vehicle, initial, installed_on=timezone.localdate(), reason="")
    return done


# ---------------------------------------------------------------- selection in applications (R3.2)

SETTING_GROUP = "fleet"
SETTING_EDITABLE = "CHASSIS_FIELDS_EDITABLE"
# vehicle fields a chassis record fills; locked after selection unless the setting allows edits
MASTER_FIELDS = (
    "body_colour",
    "manufacture_year",
    "passenger_capacity",
    "battery_type",
    "battery_count",
    "model",
    "manufacturer_name_text",
)
# numbers are never editable, even when the setting is on


def fields_editable() -> bool:
    row = settings_store.row(SETTING_EDITABLE)
    return bool(row and row.value.get("enabled"))


def set_fields_editable(*, actor: Any, enabled: bool, request: Any = None) -> bool:
    with transaction.atomic():
        before = fields_editable()
        row = settings_store.save_current(
            SETTING_EDITABLE,
            {"enabled": bool(enabled)},
            group=SETTING_GROUP,
            actor=actor,
            reason="Settings → Chassis information",
        )
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="core.setting",
            entity_id=row.pk,
            before={"code": SETTING_EDITABLE, "enabled": before},
            after={"code": SETTING_EDITABLE, "enabled": bool(enabled)},
            request=request,
        )
    return bool(enabled)


def passenger_capacity_of(chassis: ChassisMaster) -> int:
    """W4.1 (ADR-W-020): the seats of a chassis are its passengers, 2 or 4; the driver is not
    counted. This replaces the earlier "seats include the driver" rule of ADR-R-016."""
    return chassis.seat_capacity


def _not_pickable(chassis: ChassisMaster) -> str:
    """The W4.1/W4.2 rule for any pick, however the chassis was found (not only by the search): DSCC
    must have approved it, and a new pick needs its manufacturer active with a valid licence.
    A frozen chassis is never picked (X5.4)."""
    if chassis.frozen_at is not None:
        return "CHASSIS_FROZEN"
    if chassis.approval_status != ChassisApproval.APPROVED:
        return "CHASSIS_NOT_APPROVED"
    if (
        chassis.status == ChassisStatus.AVAILABLE
        and chassis_policy.active().manufacturer_licence
        and not manufacturers.licence_valid(chassis.manufacturer)
    ):
        return "CHASSIS_LICENCE_INVALID"
    return ""


def unselectable_reason(chassis: ChassisMaster, application_id: Any = None) -> str:
    """Why an application cannot pick this chassis ("" when it can)."""
    held_by_me = (
        chassis.status == ChassisStatus.RESERVED
        and application_id is not None
        and str(chassis.reserved_by_application_id) == str(application_id)
    )
    if chassis.status != ChassisStatus.AVAILABLE and not held_by_me:
        return f"CHASSIS_{chassis.status}"
    return _not_pickable(chassis)


def lookup_for_application(q: str, *, application_id: Any = None, limit: int = 10) -> list[dict]:
    """One policy reading for the whole search (X16): see ``_lookup_for_application``."""
    with chassis_policy.pinned():
        return _lookup_for_application(q, application_id=application_id, limit=limit)


def _lookup_for_application(q: str, *, application_id: Any = None, limit: int = 10) -> list[dict]:
    """The officer's search for the vehicle step: needs four characters of a chassis or motor
    number; every match is returned with whether it can be picked and the full status (approval,
    sale, buyer, registered, frozen), so the form can say why not. A citizen never uses this: they
    find a chassis with its number and sale code (``claim``, X2.2). A chassis DSCC has not approved,
    or of a maker without a valid licence, is listed for its exact number only, with the reason."""
    norm = normalise_serial(q)
    if len(norm) < 4:
        return []
    found = ChassisMaster.objects.filter(
        Q(chassis_no__icontains=norm) | Q(motor_no__icontains=norm)
    )
    listed = Q(approval_status=ChassisApproval.APPROVED)  # W4.1/W4.2: only what DSCC approved
    if chassis_policy.active().manufacturer_licence:
        # an available one also needs a maker with a valid licence (reserved and used ones stay
        # listed so the form can say why they cannot be picked); X16: a switch
        listed &= ~Q(status=ChassisStatus.AVAILABLE) | (
            Q(
                manufacturer__is_active=True,
                manufacturer__status=ManufacturerStatus.ACTIVE,
                manufacturer__licence_valid_to__gte=timezone.localdate(),
            )
            & ~Q(manufacturer__licence_no="")
        )
    found = found.filter(listed | Q(chassis_no=norm) | Q(motor_no=norm))
    rows = found.select_related("manufacturer", "used_by_vehicle").order_by("chassis_no")[:limit]
    out = []
    for c in rows:
        reason = unselectable_reason(c, application_id)
        out.append(
            {
                "id": str(c.pk),
                "chassis_no": c.chassis_no,
                "motor_no": c.motor_no,
                "manufacturer_name_bn": c.manufacturer.name_bn,
                "manufacturer_name_en": c.manufacturer.name_en,
                "model": c.model,
                "manufacture_year": c.manufacture_year,
                "colour": c.colour,
                "passenger_capacity": passenger_capacity_of(c),
                "status": c.status,
                "selectable": not reason,
                "reason": reason,
                **officer_status(c),
            }
        )
    return out


# ------------------------------------------------------------------ sale record (X2.2)

CLAIM_SALT = "x22-chassis-claim"
_NO_HASH = "0" * 64  # compared when a record has no hash, so the comparison always runs


def set_sale(
    *,
    actor: Any,
    chassis: ChassisMaster,
    sale_code: str | None = None,
    buyer_nid: str | None = None,
    request: Any = None,
    from_sale: bool = False,
) -> ChassisMaster:
    """Record who may register a chassis: a sale code (shown once on the sale invoice, kept only
    as a keyed hash) and/or the buyer's NID (kept as its hash). An empty string clears a value;
    ``None`` leaves it. The manufacturer's sale screen passes ``from_sale``; any other change
    closes the current sale record, whose code or buyer no longer holds."""
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.status in LOCKED:
            raise _err("CHASSIS_LOCKED")
        if locked.frozen_at is not None:
            raise _err("CHASSIS_FROZEN")
        before = {"sold": bool(locked.claim_code_hash or locked.sold_to_nid_hash)}
        if sale_code is not None:
            code = str(sale_code).strip()
            shortest = int(settings_store.get_value("CHASSIS_SALE_CODE_MIN_LENGTH"))
            if code and len(pii.normalise_nid(code)) < shortest:
                raise _err("SALE_CODE_INVALID", min=shortest)
            locked.claim_code_hash = pii.code_hash(code) if code else None
        if buyer_nid is not None:
            nid = str(buyer_nid).strip()
            locked.sold_to_nid_hash = pii.nid_hash(pii.validate_nid(nid)) if nid else None
        locked.stamp(actor)
        locked.save()
        if not from_sale and (sale_code is not None or buyer_nid is not None):
            close_sales(actor=actor, chassis=locked, request=request)
        # the code and the NID are never written to the audit log, only that a sale was recorded
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.chassis",
            entity_id=locked.pk,
            before=before,
            after={
                "sold": bool(locked.claim_code_hash or locked.sold_to_nid_hash),
                "sale_code_set": bool(locked.claim_code_hash),
                "buyer_set": bool(locked.sold_to_nid_hash),
            },
            request=request,
        )
    return locked


def close_sales(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> None:
    """Mark the current sale record as replaced (it stays as history)."""
    for sale in ChassisSale.objects.filter(chassis=chassis, is_current=True):
        sale.is_current = False
        sale.stamp(actor)
        sale.save(update_fields=["is_current", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.chassis_sale",
            entity_id=sale.pk,
            before={"is_current": True},
            after={"is_current": False},
            request=request,
        )


def _same(stored: str | None, given: str) -> bool:
    return hmac.compare_digest((stored or _NO_HASH).encode(), given.encode()) and bool(stored)


def claim(
    *,
    chassis_no: str,
    sale_code: str,
    citizen_nid_hash: str | None = None,
    buyer_link_verified: bool = True,
    user: Any = None,
) -> ChassisMaster | None:
    """The citizen's silent check (X2.2). Accepts only an approved, available chassis whose sale
    record names this citizen: the sale code matches, or the citizen's NID is the recorded buyer.
    Every other case (unknown number, wrong code, not sold yet, already registered, blocked, not
    approved, frozen) returns ``None`` alike. The same hashing, comparisons and writes run in
    every case, so the answer and its time do not tell which one it was. A wrong code on a free,
    approved chassis counts towards its freeze (X5.4).

    X10.3 audit: the NID stands for "I am the buyer" only when the citizen's account link was
    verified by an officer (``buyer_link_verified``). The recorded buyer whose link is not
    verified yet gets the same neutral refusal, but it is **not** counted as a wrong guess: their
    own tries must never freeze their own chassis (ADR-X44 point 6)."""
    norm = normalise_serial(chassis_no)
    row = (
        ChassisMaster.objects.select_related("manufacturer").filter(chassis_no=norm).first()
        if norm
        else None
    )
    policy = chassis_policy.active()
    code_ok = _same(row.claim_code_hash if row else None, pii.code_hash(sale_code or ""))
    if not policy.sale_code:
        # X16: no sale code is asked, the number alone finds the chassis; the same hashing above
        # still runs, so the answer and its time do not tell a stranger which case it was
        code_ok = row is not None
    buyer_match = _same(row.sold_to_nid_hash if row else None, citizen_nid_hash or "")
    buyer_ok = buyer_match and buyer_link_verified
    if row is None or not (code_ok or buyer_ok) or unselectable_reason(row):
        # only a free, approved chassis can be attacked. Officers never see a draft to unfreeze
        # it, and freezing a reserved one would let a stranger stall someone's application.
        guessed = (
            policy.sale_code
            and not (code_ok or buyer_match)
            and (
                row is not None
                and row.approval_status == ChassisApproval.APPROVED
                and row.status == ChassisStatus.AVAILABLE
            )
        )
        protection.record_failed_check(chassis=row, user=user, counted=guessed)
        return None
    return row


def claim_token(*, user_id: Any, chassis: ChassisMaster) -> str:
    """Proof that this citizen passed the check for this chassis; the vehicle step needs it. It
    holds for the sale it was given for: a new sale code, or another buyer, ends it."""
    return signing.dumps(
        {
            "u": str(user_id),
            "c": str(chassis.pk),
            "s": _sale_mark(chassis),
            # the number alone was enough: worth nothing once the sale code is asked again (X16)
            "n": not chassis_policy.active().sale_code,
        },
        salt=CLAIM_SALT,
    )


def _sale_mark(chassis: ChassisMaster) -> str:
    """The sale as recorded now, keyed: the token can be read by its holder, so it carries
    nothing of the stored code or NID hashes."""
    sale = f"{chassis.claim_code_hash or ''}|{chassis.sold_to_nid_hash or ''}"
    return salted_hmac(CLAIM_SALT, sale, algorithm="sha256").hexdigest()[:32]


def claim_valid(token: Any, *, user_id: Any, chassis: ChassisMaster) -> bool:
    try:
        data = signing.loads(str(token or ""), salt=CLAIM_SALT)
    except signing.BadSignature:
        return False
    if chassis_policy.active().sale_code and data.get("n", True):
        return False
    return (
        data.get("u") == str(user_id)
        and data.get("c") == str(chassis.pk)
        and hmac.compare_digest(str(data.get("s", "")), _sale_mark(chassis))
    )


def officer_status(chassis: ChassisMaster) -> dict[str, Any]:
    """What an officer sees of a chassis in a search: approval, sale, buyer, registered, frozen."""
    buyer = None
    if chassis.sold_to_nid_hash:
        person = Person.objects.filter(nid_hash=chassis.sold_to_nid_hash).first()
        buyer = (
            {"person_id": str(person.pk), "name_bn": person.name_bn, "name_en": person.name_en}
            if person
            else {"person_id": None, "name_bn": "", "name_en": ""}
        )
    vehicle = chassis.used_by_vehicle
    return {
        "approval_status": chassis.approval_status,
        "sold": bool(chassis.claim_code_hash or chassis.sold_to_nid_hash),
        "buyer": buyer,
        "registered": chassis.status == ChassisStatus.USED,
        "vehicle_id": str(vehicle.pk) if vehicle is not None else None,
        "frozen": chassis.frozen_at is not None or chassis.status == ChassisStatus.BLOCKED,
    }


def vehicle_data_from_master(chassis: ChassisMaster) -> dict[str, Any]:
    """The vehicle fields a chassis record fills (the numbers come with it)."""
    maker = chassis.manufacturer
    model = ApprovedModel.objects.filter(
        manufacturer=maker, model_name__iexact=chassis.model, status="APPROVED"
    ).first()
    battery = Battery.objects.filter(chassis=chassis).first()
    data: dict[str, Any] = {
        "chassis_no": chassis.chassis_no_raw or chassis.chassis_no,
        "motor_no": chassis.motor_no_raw or chassis.motor_no,
        "passenger_capacity": passenger_capacity_of(chassis),
        "body_colour": chassis.colour,
        "manufacturer_name_text": maker.name_en,
    }
    if chassis.manufacture_year:
        data["manufacture_year"] = chassis.manufacture_year
    if model is not None and model.passenger_capacity == data["passenger_capacity"]:
        data["model"] = str(model.pk)  # only a model that agrees with the seats (they win)
    if battery is not None:
        data["battery_type"] = battery.type
        data["battery_count"] = battery.count
    return data


def chassis_info(chassis: ChassisMaster) -> dict[str, Any]:
    """Everything the chassis record says, for the vehicle tab of an application (read only)."""
    maker = chassis.manufacturer
    battery = Battery.objects.filter(chassis=chassis).first()
    return {
        "manufacturer_name_bn": maker.name_bn,
        "manufacturer_name_en": maker.name_en,
        "model": chassis.model,
        "chassis_no": chassis.chassis_no_raw or chassis.chassis_no,
        "motor_no": chassis.motor_no_raw or chassis.motor_no,
        "manufacture_year": chassis.manufacture_year,
        "colour": chassis.colour,
        "seat_capacity": chassis.seat_capacity,
        "passenger_capacity": passenger_capacity_of(chassis),
        "body_type": chassis.body_type,
        "length_mm": chassis.length_mm,
        "width_mm": chassis.width_mm,
        "height_mm": chassis.height_mm,
        "battery": None
        if battery is None
        else {
            "type": battery.type,
            "count": battery.count,
            "capacity_ah": str(battery.capacity_ah) if battery.capacity_ah is not None else None,
            "voltage_v": str(battery.voltage_v) if battery.voltage_v is not None else None,
            "brand": battery.brand,
        },
    }


def edits_against_master(chassis: ChassisMaster, values: dict[str, Any]) -> list[dict[str, Any]]:
    """Master-filled fields whose value differs from what the chassis record says."""
    master = vehicle_data_from_master(chassis)
    edits = []
    for name in MASTER_FIELDS:
        if name in values and str(values[name] or "") != str(master.get(name) or ""):
            edits.append({"field": name, "master": master.get(name), "value": values[name]})
    return edits


def link_vehicle(
    *,
    actor: Any,
    vehicle: Vehicle,
    source: str,
    chassis: ChassisMaster | None = None,
    edits: list[dict[str, Any]] | None = None,
    request: Any = None,
) -> Vehicle:
    """Record where a vehicle's chassis data came from. Edits of master-filled fields are written
    to the audit log with before and after."""
    with transaction.atomic():
        locked = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        locked.chassis_source = ChassisSource(source).value
        locked.chassis_master = chassis
        locked.fields_edited_from_master = edits or []
        locked.stamp(actor)
        locked.save(
            update_fields=[
                "chassis_source",
                "chassis_master",
                "fields_edited_from_master",
                "updated_at",
                "updated_by",
            ]
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle",
            entity_id=locked.pk,
            before=None,
            after={
                "chassis_source": locked.chassis_source,
                "chassis_master_id": str(chassis.pk) if chassis else None,
                "edited_after_selection": edits or [],
            },
            request=request,
        )
    # callers hold their own instance of the vehicle: bring it up to date too
    vehicle.chassis_source = locked.chassis_source
    vehicle.chassis_master = locked.chassis_master
    vehicle.fields_edited_from_master = locked.fields_edited_from_master
    return locked


def create_vehicle_from_master(
    *,
    actor: Any,
    owner_person_id: Any,
    chassis: ChassisMaster,
    op_zone_id: Any = None,
    request: Any = None,
    **fields: Any,
) -> Vehicle:
    """A staff-recorded new vehicle (X2 audit, decision "option a"): the numbers and every master
    field come from the approved chassis record, nothing is typed. The chassis must be free to
    pick (AVAILABLE and approved); the vehicle is linked to it and the record becomes USED. Only
    the fields a chassis does not know (controller, insurance) may be given."""
    from . import services  # services imports this module's neighbours; keep the import local

    allowed = {"controller_no", "insurance_policy_no"}
    unknown = set(fields) - allowed
    if unknown:
        raise TypeError(f"not taken from a request: {sorted(unknown)}")
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if unselectable_reason(locked):
            raise _err("CHASSIS_NOT_AVAILABLE")
        data = vehicle_data_from_master(locked)
        model_id = data.pop("model", None)
        vehicle = services.create_vehicle(
            actor=actor,
            owner_person_id=owner_person_id,
            chassis_no=data.pop("chassis_no"),
            motor_no=data.pop("motor_no"),
            model_id=model_id,
            passenger_capacity=data.pop("passenger_capacity"),
            op_zone_id=op_zone_id,
            request=request,
            **data,
            **{k: v for k, v in fields.items() if v},
        )
        link_vehicle(
            actor=actor,
            vehicle=vehicle,
            source=ChassisSource.MASTER,
            chassis=locked,
            request=request,
        )
        mark_chassis_used(actor=actor, chassis=locked, vehicle=vehicle, request=request)
    return vehicle


def add_manual_to_master(
    *, actor: Any, vehicle: Vehicle, manufacturer_id: Any, request: Any = None
) -> ChassisMaster:
    """The approver chose to add a manually entered chassis: a USED record for this vehicle."""
    battery: dict[str, Any] | None = None
    if vehicle.battery_type in BatteryType.values:
        battery = {"type": vehicle.battery_type, "count": vehicle.battery_count or 1}
    with transaction.atomic():
        chassis = create_chassis(
            actor=actor,
            manufacturer_id=manufacturer_id,
            chassis_no=vehicle.chassis_no_raw or vehicle.chassis_no,
            motor_no=vehicle.motor_no_raw or vehicle.motor_no,
            seat_capacity=vehicle.passenger_capacity,
            colour=vehicle.body_colour,
            manufacture_year=vehicle.manufacture_year,
            model=vehicle.model.model_name if vehicle.model else vehicle.model_name_text,
            remarks="Added from an application (manual entry)",
            battery=battery,
            for_vehicle=vehicle,
            request=request,
        )
        link_vehicle(
            actor=actor,
            vehicle=vehicle,
            source=ChassisSource.MANUAL,
            chassis=chassis,
            edits=vehicle.fields_edited_from_master,
            request=request,
        )
    return chassis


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
