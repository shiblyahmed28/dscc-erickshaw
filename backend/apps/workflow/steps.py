"""The six steps of the counter wizard: validation and normalisation (no database writes).

Every validator takes the raw input of one step (or the already normalised data saved earlier) and
returns a ``StepResult``: the normalised data to store, ``errors`` (the step is not valid yet) and
``warnings`` (flags that never block). Saving a step stores its data even when it has errors, so a
half-filled draft can be resumed; ``submit`` needs every step valid.

A new person's NID arrives as plain text once, is validated, and is stored only as ``nid_encrypted``
(base64 AES-256-GCM), ``nid_hash`` and ``nid_last4`` (AGENTS.md hard rule 2).
"""

import base64
import binascii
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.db.models import Q
from django.utils import timezone

from apps.core import audit, photos, pii, rules
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.fleet import chassis_policy, chassis_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.enums import ChassisSource, PhotoView
from apps.fleet.models import ChassisMaster
from apps.fleet.serializers import VehicleUpdateSerializer
from apps.geo import address as geo_address
from apps.geo import licensing_view as geo_licensing
from apps.geo import selectors as geo_selectors
from apps.person import selectors as person_selectors
from apps.person.serializers import PersonWriteSerializer

from . import limits, upload_quality, zones
from .enums import LIMIT_COUNTED_TYPES, SUBMITTED_OPEN_STATES, ApplicationType, Channel, Flag
from .models import Application, ApplicationDocument
from .required_documents import NAMES as DOCUMENT_NAMES
from .required_documents import documents_of

# counter paper items an online applicant does not provide: the receipt (fee paid online) and the
# signed paper form (the declaration is a checkbox)
ONLINE_NOT_NEEDED = ("fee_receipt", "signed_form")
STEPS = ("owner", "vehicle", "zone_garage", "drivers", "documents", "declaration")
PERSON_KEYS = tuple(PersonWriteSerializer().fields)


@dataclass
class StepResult:
    data: dict[str, Any]
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors


# the wizard lists these faults under the step, away from the field: the field's name comes first
FIELD_NAMES: dict[str, tuple[str, str]] = {
    "manual.chassis_no": ("চেসিস নম্বর", "Chassis number"),
    "manual.motor_no": ("মোটর নম্বর", "Motor number"),
    "manual.manufacturer_name_text": ("প্রস্তুতকারকের নাম", "Manufacturer's name"),
    "manual.model_name_text": ("মডেলের নাম", "Model name"),
    "manual.body_colour": ("রং", "Colour"),
    "manual.manufacture_year": ("তৈরির বছর", "Year of manufacture"),
    "applicant_battery.serial_no": ("ব্যাটারির সিরিয়াল নম্বর", "Battery serial number"),
    "applicant_battery.capacity_ah": ("ব্যাটারির ধারণক্ষমতা", "Battery capacity"),
}


def issue(code: str, fld: str = "", **fmt: Any) -> dict[str, Any]:
    bn, en = message_pair(code, **fmt)
    if code in ("FIELD_REQUIRED", "FIELD_INVALID") and fld in FIELD_NAMES:
        name_bn, name_en = FIELD_NAMES[fld]
        bn, en = f"{name_bn}: {bn}", f"{name_en}: {en}"
    return {"code": code, "field": fld, "message_bn": bn, "message_en": en}


def _picture_issue(code: str, key: str, fld: str, **fmt: Any) -> dict[str, Any]:
    """A fault of one picture, with the paper's name first: the list shows several papers."""
    found = issue(code, fld, **fmt)
    name_bn, name_en = DOCUMENT_NAMES.get(key, (key, key))
    found["message_bn"] = f"{name_bn}: {found['message_bn']}"
    found["message_en"] = f"{name_en}: {found['message_en']}"
    return found


def _missing_document(key: str) -> dict[str, Any]:
    """The paper's name in each language, never its internal key."""
    name_bn, name_en = DOCUMENT_NAMES.get(key, (key, key))
    bn = message_pair("DOCUMENT_MISSING", doc=name_bn)[0]
    en = message_pair("DOCUMENT_MISSING", doc=name_en)[1]
    return {
        "code": "DOCUMENT_MISSING",
        "field": f"items.{key}",
        "message_bn": bn,
        "message_en": en,
    }


NEUTRAL_REFUSAL = "CITIZEN_NEUTRAL_REFUSAL"


def neutral_issue(fld: str = "") -> dict[str, Any]:
    """The one refusal a citizen sees whenever the true reason could tell them something about
    another person, vehicle or record (X1.1 S1/S2). Text from the DSCC settings, never data."""
    from apps.core import settings_store

    bn, en = message_pair(NEUTRAL_REFUSAL)
    return {
        "code": NEUTRAL_REFUSAL,
        "field": fld,
        "message_bn": str(settings_store.get_value("CITIZEN_NEUTRAL_REFUSAL_TEXT_BN") or bn),
        "message_en": str(settings_store.get_value("CITIZEN_NEUTRAL_REFUSAL_TEXT_EN") or en),
    }


def warning(flag: str, **fmt: Any) -> dict[str, Any]:
    bn, en = message_pair(f"WARN_{flag}", **fmt)
    return {"flag": flag, "message_bn": bn, "message_en": en}


def _from_exc(exc: BusinessRuleError, fld: str = "") -> dict[str, Any]:
    return {
        "code": exc.code,
        "field": fld,
        "message_bn": exc.message_bn,
        "message_en": exc.message_en,
    }


def _lookup(getter: Any, value: Any) -> Any:
    """``getter(value)`` for a well-formed UUID, else ``None`` (a bad id is simply unknown)."""
    try:
        return getter(UUID(str(value)))
    except ValueError, TypeError:
        return None


def _file_ok(app: Application, file_id: Any, purpose: str) -> bool:
    """The file exists with this purpose; for an ONLINE application it must also be one the
    citizen uploaded themselves (never another citizen's file)."""
    try:
        qs = File.objects.filter(pk=UUID(str(file_id)), purpose=purpose)
    except ValueError, TypeError:
        return False
    if app.channel == Channel.ONLINE:
        qs = qs.filter(uploaded_by_id=app.created_by_id)
    return qs.exists()


def age_on(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def _today() -> date:
    return timezone.localdate()


def _flatten(errors: Any, prefix: str = "") -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for key, value in dict(errors).items():
        name = f"{prefix}{key}"
        first = value[0] if isinstance(value, list) and value else value
        raw_code = getattr(first, "code", "")
        code = (
            "FIELD_REQUIRED"
            if raw_code in ("required", "blank", "null")
            else "BANGLA_ONLY"
            if raw_code == "bangla_only"
            else "FIELD_INVALID"
        )
        out.append(issue(code, name))
    return out


# ------------------------------------------------------------------ people


def _new_person(
    raw: dict[str, Any], prefix: str
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Validate and normalise the data of a person who does not exist yet."""
    errors: list[dict[str, Any]] = []
    fields = {k: v for k, v in raw.items() if k in PERSON_KEYS}
    ser = PersonWriteSerializer(data=fields)
    if not ser.is_valid():
        errors += _flatten(ser.errors, prefix)
        data: dict[str, Any] = {
            k: v for k, v in fields.items() if isinstance(v, str | int | bool | type(None))
        }
    else:
        data = {}
        for key, value in ser.validated_data.items():
            if hasattr(value, "pk") or isinstance(value, UUID):
                value = str(getattr(value, "pk", value))
            elif isinstance(value, date):
                value = value.isoformat()
            data[key] = value
    errors += _address_errors(data, prefix)
    # the NID: plain once (new input), encrypted afterwards (saved data)
    if raw.get("nid"):
        try:
            nid = pii.validate_nid(str(raw["nid"]))
        except BusinessRuleError as exc:
            errors.append(_from_exc(exc, f"{prefix}nid"))
        else:
            data["nid_encrypted"] = base64.b64encode(pii.encrypt(nid)).decode()
            data["nid_hash"] = pii.nid_hash(nid)
            data["nid_last4"] = nid[-4:]
    elif raw.get("nid_encrypted") and raw.get("nid_hash"):
        try:
            pii.decrypt(base64.b64decode(raw["nid_encrypted"], validate=True))
        except ValueError, binascii.Error:
            errors.append(issue("FIELD_INVALID", f"{prefix}nid"))
        else:
            data["nid_encrypted"] = raw["nid_encrypted"]
            data["nid_hash"] = raw["nid_hash"]
            data["nid_last4"] = raw.get("nid_last4", "")
    # no NID at all is allowed (it can be added later); the application is flagged NID_MISSING
    digest = data.get("nid_hash")
    if digest:
        known = person_selectors.get_by_nid_hash(str(digest))
        if known is not None:
            exists = issue("PERSON_EXISTS", f"{prefix}nid")
            exists["data"] = {"person_id": str(known.pk), "name_bn": known.name_bn}
            errors.append(exists)
    return (data if data else None), errors


def _address_errors(data: dict[str, Any], prefix: str) -> list[dict[str, Any]]:
    """Validate the structured addresses of a new person (R1.3): area/ward/outside rules, and the
    present address must be inside DSCC."""
    out: list[dict[str, Any]] = []
    for kind, outside_ok in (("present", False), ("permanent", True)):
        if not any(k.startswith(f"{kind}_area") or k == f"{kind}_address_line" for k in data) and (
            kind == "present" or "permanent_is_outside_dscc" not in data
        ):
            continue
        try:
            geo_address.resolve_address(
                area_id=data.get(f"{kind}_area"),
                area_other_text=data.get(f"{kind}_area_other_text", ""),
                ward_id=data.get(f"{kind}_ward"),
                address_line=data.get(f"{kind}_address_line", ""),
                is_outside_dscc=bool(data.get(f"{kind}_is_outside_dscc")),
                outside_text=data.get(f"{kind}_outside_text", ""),
                allow_outside=outside_ok,
                require_inside=kind == "present",
            )
        except BusinessRuleError as exc:
            out.append(_from_exc(exc, f"{prefix}{kind}_area"))
    return out


def owner_registration(owner_block: dict[str, Any]) -> geo_address.ResolvedAddress | None:
    """The owner's present address as the registration area (R-D9), or ``None`` when the owner has
    no structured present address yet (legacy data)."""
    area_id = None
    if owner_block.get("mode") == "existing":
        person = _lookup(person_selectors.get_person, owner_block.get("person_id"))
        area_id = getattr(person, "present_area_id", None)
        ward_id = getattr(person, "present_ward_id", None)
    elif owner_block.get("mode") == "new":
        data = owner_block.get("person") or {}
        area_id, ward_id = data.get("present_area"), data.get("present_ward")
    else:
        return None
    if not area_id:
        return None
    try:
        return geo_address.resolve_address(area_id=area_id, ward_id=ward_id)
    except BusinessRuleError:
        return None


def decrypt_nid(person_data: dict[str, Any]) -> str | None:
    """The plain NID of a saved new-person block (only ``submit`` calls this); None when the
    person was entered without a NID."""
    if not person_data.get("nid_encrypted"):
        return None
    return pii.decrypt(base64.b64decode(person_data["nid_encrypted"]))


def _person_summary(person: Any) -> dict[str, Any]:
    return {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        # stored in form_data, so the NID is kept sealed; ``clean_form_data`` opens it for display
        "nid_sealed": pii.seal(bytes(person.nid_encrypted)) if person.nid_encrypted else "",
        "age": age_on(person.date_of_birth, _today()),
    }


def _new_person_summary(data: dict[str, Any]) -> dict[str, Any]:
    dob = date.fromisoformat(data["date_of_birth"]) if data.get("date_of_birth") else None
    return {
        "name_bn": data.get("name_bn", ""),
        "name_en": data.get("name_en", ""),
        "nid_sealed": data.get("nid_encrypted", ""),  # already a sealed (base64) blob
        "age": age_on(dob, _today()) if dob else None,
    }


def _citizen_person_id(app: Application) -> str | None:
    """For an ONLINE application (a citizen's), the citizen's own person id ("" when unlinked);
    None for a staff (counter) application."""
    if app.channel != Channel.ONLINE:
        return None
    return str(getattr(app.created_by, "person_id", None) or "")


def _person_block(
    raw: dict[str, Any], prefix: str, *, citizen_person: str | None = None
) -> tuple[dict[str, Any], Any, list[dict[str, Any]]]:
    """(stored block, existing person or None, errors) for ``{"mode": "existing"|"new", ...}``.
    For a citizen (``citizen_person`` not None) only their own person may be named, and a new
    person whose NID is already known gets the neutral refusal: nothing about anyone else."""
    mode = raw.get("mode")
    citizen = citizen_person is not None
    if mode == "existing":
        if citizen and (not citizen_person or str(raw.get("person_id")) != citizen_person):
            return {"mode": "existing"}, None, [neutral_issue(f"{prefix}person_id")]
        person = _lookup(person_selectors.get_person, raw.get("person_id"))
        if person is None:
            return {"mode": "existing"}, None, [issue("PERSON_NOT_FOUND", f"{prefix}person_id")]
        return (
            {"mode": "existing", "person_id": str(person.pk), "summary": _person_summary(person)},
            person,
            [],
        )
    if mode == "new":
        data, errors = _new_person(raw.get("person") or {}, f"{prefix}person.")
        if citizen:
            errors = [
                neutral_issue(e["field"]) if e["code"] == "PERSON_EXISTS" else e for e in errors
            ]
        block: dict[str, Any] = {"mode": "new", "person": data or {}}
        if data:
            block["summary"] = _new_person_summary(data)
        return block, None, errors
    return (
        {},
        None,
        [issue("OWNER_REQUIRED" if prefix == "" else "FIELD_REQUIRED", prefix.rstrip("."))],
    )


# ------------------------------------------------------------------ steps


def _online_owner(app: Application) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    """The owner of an ONLINE application is always the signed-in citizen's own person: whatever
    the client sent is ignored. Returns (raw block, errors, link verified)."""
    user = app.created_by
    person_id = getattr(user, "person_id", None)
    if user is None or person_id is None:
        return {}, [issue("PROFILE_INCOMPLETE", "")], False
    return (
        {"mode": "existing", "person_id": str(person_id)},
        [],
        bool(user and user.person_link_verified),
    )


def validate_owner(app: Application, raw: dict[str, Any]) -> StepResult:
    online = app.channel == Channel.ONLINE
    link_verified = True
    pre_errors: list[dict[str, Any]] = []
    if online:
        raw, pre_errors, link_verified = _online_owner(app)
    block, person, errors = (
        ({}, None, [])
        if online and not raw
        else _person_block(raw, "", citizen_person=_citizen_person_id(app))
    )
    errors = [*pre_errors, *errors]
    result = StepResult(block, errors)
    today = _today()
    min_age = rules.int_("MIN_AGE", today)
    summary = block.get("summary") or {}
    if summary.get("age") is not None and summary["age"] < min_age:
        result.errors.append(
            issue("PERSON_TOO_YOUNG_OWNER", "person.date_of_birth", min_age=min_age)
        )
    if person is not None:
        if not person.has_nid:
            result.warnings.append(warning(Flag.NID_MISSING))  # the per-NID limit cannot be checked
        else:
            check = limits.check_nid(person, exclude_application=app)
            if online:
                # X2.6, rule 19: a citizen sees no counts and no other city, only a neutral text;
                # the flags still reach the officer
                if check.blocks:
                    result.errors.append(neutral_issue("person"))
                else:
                    bn, en = message_pair("WARN_ONLINE_NEEDS_REVIEW")
                    for flag, raised in (
                        (Flag.OVER_NID_LIMIT, check.warns),
                        (Flag.HUB_UNAVAILABLE, check.hub_warning),
                    ):
                        if raised:
                            result.warnings.append(
                                {"flag": flag, "message_bn": bn, "message_en": en}
                            )
            elif check.exceeds or check.hub_blocks:
                block["nid_count"] = check.count
                block["nid_breakdown"] = check.breakdown
                block["nid_cities"] = check.cities
                if check.blocks:  # the rule says refuse: the step is invalid (red)
                    result.errors.append(_from_exc(check.refusal(), "person"))
                else:
                    warn = warning(Flag.OVER_NID_LIMIT, count=check.count, limit=check.limit)
                    if check.result is not None:  # the counts per other city (X2.6)
                        extra_bn, extra_en = check.result.cities_text()
                        warn["message_bn"] += extra_bn
                        warn["message_en"] += extra_en
                    result.warnings.append(warn)
            if not online and check.hub_warning:
                result.warnings.append(warning(Flag.HUB_UNAVAILABLE))
            if person.nid_verify_status == "UNVERIFIED":
                result.warnings.append(warning(Flag.NID_UNVERIFIED))
    elif block.get("mode") == "new":
        result.warnings.append(
            warning(
                Flag.NID_UNVERIFIED
                if (block.get("person") or {}).get("nid_hash")
                else Flag.NID_MISSING
            )
        )
    if online and person is not None and not link_verified:
        result.warnings.append(warning(Flag.CITIZEN_LINK_UNVERIFIED))
    return result


def vehicle_belongs_to_owner(app: Application, vehicle: Any, owner_id: Any = None) -> bool:
    """S2 (X1.1): an existing vehicle may be used only by its current owner's application. The
    owner is the one given, else the existing owner saved on the owner step."""
    if owner_id is None:
        owner = (app.form_data or {}).get("owner") or {}
        owner_id = owner.get("person_id") if owner.get("mode") == "existing" else None
    held = fleet_selectors.current_owner(vehicle)
    return bool(owner_id) and held is not None and str(held.person_id) == str(owner_id)


def validate_vehicle(app: Application, raw: dict[str, Any]) -> StepResult:
    mode = raw.get("mode")
    notes = (
        str(raw.get("condition_notes", ""))[:500] if app.type == ApplicationType.REGULARISE else ""
    )
    if mode == "existing" and app.channel == Channel.ONLINE:
        # a citizen registers a vehicle that is new to the system (S2); an id is never accepted
        return StepResult({}, [neutral_issue("vehicle_id")])
    if mode == "existing":
        vehicle = _lookup(fleet_selectors.get_vehicle, raw.get("vehicle_id"))
        if vehicle is None:
            return StepResult({"mode": "existing"}, [issue("VEHICLE_NOT_FOUND", "vehicle_id")])
        # once an owner is chosen, say at once when the vehicle is not theirs (submit always checks)
        if (app.form_data or {}).get("owner") and not vehicle_belongs_to_owner(app, vehicle):
            return StepResult({"mode": "existing"}, [issue("VEHICLE_NOT_OWNERS", "vehicle_id")])
        existing: dict[str, Any] = {
            "mode": "existing",
            "vehicle_id": str(vehicle.pk),
            "condition_notes": notes,
            "summary": {
                "chassis_no": vehicle.chassis_no,
                "motor_no": vehicle.motor_no,
                "capacity": vehicle.passenger_capacity,
            },
        }
        typed = (
            vehicle.chassis_source == ChassisSource.MANUAL and vehicle.chassis_master_id is None
        )  # X16: a typed chassis keeps its flag when the vehicle is used again
        return StepResult(existing, [], [warning(Flag.CHASSIS_NOT_IN_MASTER)] if typed else [])
    if mode != "new":
        return StepResult({}, [issue("VEHICLE_REQUIRED", "mode")])
    if raw.get("chassis_master_id"):
        return _validate_vehicle_from_master(app, raw, notes)
    if raw.get("manual") and chassis_policy.active().allow_unknown:
        return _validate_vehicle_manual(app, raw, notes)  # X16: a chassis the master lacks
    # X2.2: the chassis always comes from the approved chassis master; a typed-in number is never
    # accepted (a citizen finds it by number and sale code, an officer by search); X16: unless
    # DSCC allows numbers that are not in the system (CHASSIS_ALLOW_UNKNOWN)
    refused = (
        neutral_issue("chassis_master_id")
        if app.channel == Channel.ONLINE
        else issue("CHASSIS_MASTER_REQUIRED", "chassis_master_id")
    )
    return StepResult({"mode": "new"}, [refused])


def _applicant_battery(raw: dict[str, Any], errors: list[dict[str, Any]]) -> dict[str, Any]:
    """The battery the applicant declares (W5.3): serial number and capacity in Ah. Optional; the
    inspection compares it with the manufacturer's record (W6.2)."""
    given = raw.get("applicant_battery") or {}
    out: dict[str, Any] = {}
    serial = str(given.get("serial_no", "")).strip()
    if serial:
        if len(serial) > 80:
            errors.append(issue("FIELD_INVALID", "applicant_battery.serial_no"))
        else:
            out["serial_no"] = serial
    capacity = given.get("capacity_ah")
    if capacity not in (None, ""):
        try:
            value = Decimal(str(capacity))
            if not Decimal("0") < value <= Decimal("9999.99"):
                raise ValueError
            out["capacity_ah"] = str(value.quantize(Decimal("0.01")))
        except InvalidOperation, ValueError:
            errors.append(issue("FIELD_INVALID", "applicant_battery.capacity_ah"))
    return out


def _vehicle_photos(app: Application, raw: dict[str, Any], errors: list[dict[str, Any]]) -> dict:
    photos: dict[str, str] = {}
    for view, file_id in (raw.get("photos") or {}).items():
        if view not in PhotoView.values or not _file_ok(app, file_id, FilePurpose.VEHICLE_PHOTO):
            errors.append(issue("PHOTO_FILE_INVALID", f"photos.{view}"))
        else:
            photos[view] = str(file_id)
    return photos


def _validate_vehicle_from_master(app: Application, raw: dict[str, Any], notes: str) -> StepResult:
    """R3.2: the vehicle comes from a chassis record. The numbers and (unless the master setting
    allows edits) every master-filled field are copied server-side and cannot be overridden."""
    errors: list[dict[str, Any]] = []
    chassis = _lookup(
        lambda pk: ChassisMaster.objects.select_related("manufacturer").filter(pk=pk).first(),
        raw.get("chassis_master_id"),
    )
    online = app.channel == Channel.ONLINE
    if chassis is None:
        refused = neutral_issue if online else None
        error = (
            refused("chassis_master_id")
            if refused
            else issue("CHASSIS_NOT_FOUND", "chassis_master_id")
        )
        return StepResult({"mode": "new"}, [error])
    reason = chassis_services.unselectable_reason(chassis, app.pk)
    claimed = chassis_services.claim_valid(
        raw.get("claim_token"), user_id=app.created_by_id, chassis=chassis
    )
    if online and (reason or not claimed):
        # the same answer as for an unknown id, with no detail of the record (rule 19); a citizen
        # reaches a chassis only through the number-and-sale-code check (X2.2)
        return StepResult({"mode": "new"}, [neutral_issue("chassis_master_id")])
    if reason:
        errors.append(issue("CHASSIS_NOT_AVAILABLE", "chassis_master_id"))
    data = chassis_services.vehicle_data_from_master(chassis)
    given = {k: v for k, v in (raw.get("vehicle") or {}).items() if isinstance(v, str | int)}
    extras = VehicleUpdateSerializer(
        data={k: given[k] for k in ("controller_no", "insurance_policy_no") if given.get(k)},
        partial=True,
    )
    if extras.is_valid():
        data.update(extras.validated_data)
    else:
        errors += _flatten(extras.errors, "vehicle.")
    edits: list[dict[str, Any]] = []
    if chassis_services.fields_editable():
        overlay = VehicleUpdateSerializer(
            data={k: given[k] for k in chassis_services.MASTER_FIELDS if k in given},
            partial=True,
        )
        if overlay.is_valid():
            changes = {
                k: (str(v) if k == "model" and v else v) for k, v in overlay.validated_data.items()
            }
            if "passenger_capacity" in changes and int(changes["passenger_capacity"]) < 1:
                errors.append(issue("CAPACITY_INVALID", "vehicle.passenger_capacity"))
                changes.pop("passenger_capacity")
            if changes.get("model"):
                picked = _lookup(fleet_selectors.get_approved_model, changes["model"])
                if picked is None or picked.status != "APPROVED":
                    errors.append(issue("MODEL_NOT_FOUND", "vehicle.model"))
                    changes.pop("model")
            data.update(changes)
            picked_model = _lookup(fleet_selectors.get_approved_model, data.get("model"))
            if picked_model is not None and picked_model.passenger_capacity != int(
                data["passenger_capacity"]
            ):
                data.pop("model")  # the vehicle takes a model's capacity: the chassis seats win
            edits = chassis_services.edits_against_master(chassis, data)
        else:
            errors += _flatten(overlay.errors, "vehicle.")
    warnings: list[dict[str, Any]] = []
    duplicates: list[str] = []
    for found, other in fleet_services.find_duplicates(
        chassis_no=chassis.chassis_no, motor_no=chassis.motor_no
    ):  # e.g. a vehicle left by an earlier, rejected application: flagged, none is created
        warnings.append(
            warning(Flag.DUPLICATE_CHASSIS if found == "chassis" else Flag.DUPLICATE_MOTOR)
        )
        duplicates.append(str(other.pk))
    photos = _vehicle_photos(app, raw, errors)
    block = {
        "mode": "new",
        "applicant_battery": _applicant_battery(raw, errors),
        "chassis_master_id": str(chassis.pk),
        "chassis_source": "MASTER",
        **({"claim_token": str(raw["claim_token"])} if online else {}),
        "vehicle": data,
        "photos": photos,
        "condition_notes": notes,
        "duplicate_vehicle_ids": sorted(set(duplicates)),
        "edits": edits,
        "fields_editable": chassis_services.fields_editable(),
        "chassis_info": chassis_services.chassis_info(chassis),
        "summary": {
            "chassis_no": chassis.chassis_no,
            "motor_no": chassis.motor_no,
            "capacity": data.get("passenger_capacity"),
            "from_master": True,
        },
    }
    return StepResult(block, errors, warnings)


MANUAL_TEXT = (
    ("manufacturer_name_text", 150),
    ("model_name_text", 100),
    ("body_colour", 50),
)


def _manual_refusal(
    app: Application, code: str = "CHASSIS_VEHICLE_EXISTS", *, field: str = "chassis"
) -> Any:
    """A citizen is told nothing about the record that stops a typed number (rule 19); staff see
    why, at the number that is taken."""
    fmt: dict[str, Any] = {}
    if app.channel == Channel.ONLINE:
        return neutral_issue("manual.chassis_no")
    if code == "CHASSIS_VEHICLE_EXISTS":
        bn, en = fleet_services.FIELD_LABELS[field]
        fmt = {"field_bn": bn, "field_en": en}
    return issue(code, f"manual.{field}_no", **fmt)


def _validate_vehicle_manual(app: Application, raw: dict[str, Any], notes: str) -> StepResult:
    """X16 (CHASSIS_ALLOW_UNKNOWN): the applicant types a chassis the master does not know. Numbers
    that belong to a vehicle, or to a master chassis that is not free, are refused as ever (§3.3);
    a free master chassis is not "manual": the applicant is told to pick it. The application goes on
    with the flag ``CHASSIS_NOT_IN_MASTER`` and the approver decides at the end."""
    given = raw.get("manual") or {}
    errors: list[dict[str, Any]] = []
    chassis_no = chassis_services.normalise_serial(str(given.get("chassis_no", "")))
    motor_no = chassis_services.normalise_serial(str(given.get("motor_no", "")))
    for name, value in (("chassis_no", chassis_no), ("motor_no", motor_no)):
        if not value:
            errors.append(issue("FIELD_REQUIRED", f"manual.{name}"))
        elif len(value) > 50:
            errors.append(issue("FIELD_INVALID", f"manual.{name}"))
    text: dict[str, str] = {}
    for name, size in MANUAL_TEXT:
        value = str(given.get(name, "")).strip()
        if not value or len(value) > size:
            errors.append(
                issue("FIELD_REQUIRED" if not value else "FIELD_INVALID", f"manual.{name}")
            )
        text[name] = value
    year = _int_or_none(given.get("manufacture_year"))
    if year is None or not 1990 <= year <= timezone.localdate().year + 1:
        errors.append(issue("FIELD_INVALID", "manual.manufacture_year"))
    seats = _int_or_none(given.get("passenger_capacity"))
    if seats not in (2, 4):
        errors.append(issue("CAPACITY_INVALID", "manual.passenger_capacity"))
    if chassis_no and motor_no:
        held = (
            ChassisMaster.objects.filter(Q(chassis_no=chassis_no) | Q(motor_no=motor_no))
            .order_by("created_at")
            .first()
        )
        taken = fleet_services.find_duplicates(chassis_no=chassis_no, motor_no=motor_no)
        if held is not None:
            field = "chassis" if held.chassis_no == chassis_no else "motor"
            reason = chassis_services.unselectable_reason(held)
            free = not reason
            sale_code_on = chassis_policy.active().sale_code
            if free and field == "motor":  # the typed chassis number itself is not in the master
                errors.append(_manual_refusal(app, "MOTOR_EXISTS_IN_MASTER", field="motor"))
            elif free and (app.channel != Channel.ONLINE or not sale_code_on):
                errors.append(issue("CHASSIS_EXISTS_PICK", "manual.chassis_no"))
            else:
                # staff read the exact reason; ``_manual_refusal`` keeps it from a citizen
                said = reason in (
                    "CHASSIS_NOT_APPROVED",
                    "CHASSIS_LICENCE_INVALID",
                    "CHASSIS_FROZEN",
                )
                code = reason if said else "CHASSIS_NOT_AVAILABLE"
                errors.append(_manual_refusal(app, code, field=field))
            exists = True
        elif taken:
            errors.append(_manual_refusal(app, field=taken[0][0]))
            exists = True
        else:
            exists = False
        saved = ((app.form_data or {}).get("vehicle") or {}).get("summary") or {}
        looked_up = (saved.get("chassis_no"), saved.get("motor_no")) != (chassis_no, motor_no)
        if app.channel == Channel.ONLINE and looked_up:
            # a citizen's typed number is a lookup too (the review of X16): written down once per
            # number (not again when the saved draft is only read or checked), with whether
            # anything was found and never the number itself
            audit.record(
                actor=app.created_by,
                action=AuditAction.VIEW_SENSITIVE,
                entity="fleet.chassis_lookup",
                entity_id=app.pk,
                after={"found": exists, "manual": True},
            )
    data: dict[str, Any] = {
        # as typed (dashes and all): the register keeps the normalised form and the raw one
        "chassis_no": str(given.get("chassis_no", "")).strip(),
        "motor_no": str(given.get("motor_no", "")).strip(),
        **text,
        "manufacture_year": year,
        "passenger_capacity": seats,
    }
    extras = VehicleUpdateSerializer(
        data={
            k: v
            for k, v in ((raw.get("vehicle") or {}).items())
            if k in ("controller_no", "insurance_policy_no") and isinstance(v, str) and v
        },
        partial=True,
    )
    if extras.is_valid():
        data.update(extras.validated_data)
    else:
        errors += _flatten(extras.errors, "vehicle.")
    photos = _vehicle_photos(app, raw, errors)
    block = {
        "mode": "new",
        "applicant_battery": _applicant_battery(raw, errors),
        "chassis_source": "MANUAL",
        "manual": {k: data.get(k) for k in ("chassis_no", "motor_no", *dict(MANUAL_TEXT))}
        | {"manufacture_year": year, "passenger_capacity": seats},
        "vehicle": data,
        "photos": photos,
        "condition_notes": notes,
        "duplicate_vehicle_ids": [],
        "edits": [],
        "fields_editable": False,
        "summary": {
            "chassis_no": chassis_no,
            "motor_no": motor_no,
            "capacity": seats,
            "from_master": False,
        },
    }
    return StepResult(block, errors, [] if errors else [warning(Flag.CHASSIS_NOT_IN_MASTER)])


def _int_or_none(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def _zone_usage(app: Application, zone: Any) -> int:
    return (
        Application.objects.filter(
            op_zone=zone, state__in=SUBMITTED_OPEN_STATES, type__in=LIMIT_COUNTED_TYPES
        )
        .exclude(pk=app.pk)
        .count()
    )


def validate_zone_garage(app: Application, raw: dict[str, Any]) -> StepResult:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    block: dict[str, Any] = {}  # X2.2: no "owner is the garage owner" tick; a garage is only picked
    derived = owner_registration((app.form_data or {}).get("owner") or {})
    if derived is not None and derived.op_zone is not None:
        # R1.3: the owner's present-address area decides the registration zone, not a free choice
        raw = {**raw, "op_zone_id": str(derived.op_zone.pk)}
        block["zone_from_address"] = True
    garage_zone: Any = None
    garage_raw = raw.get("garage") or {}
    mode = garage_raw.get("mode")
    if mode == "existing":
        first_garage_error = len(errors)
        garage = _lookup(geo_selectors.get_garage, garage_raw.get("garage_id"))
        if garage is None:
            errors.append(issue("GARAGE_NOT_FOUND", "garage.garage_id"))
            block["garage"] = {"mode": "existing"}
        elif garage.status != "APPROVED" or not garage.is_active:
            # only an approved garage is picked; a new one waits for DSCC's approval (X1.2)
            errors.append(issue("GARAGE_NOT_USABLE", "garage.garage_id"))
            block["garage"] = {"mode": "existing", "garage_id": str(garage.pk)}
        elif not geo_licensing.is_licensed(garage):
            # X7.3: only a **licensed** garage can be picked (REVISION_X §8.6). The licence
            # decides — a garage with no licence, or one whose licence is suspended or
            # cancelled, is not offered and not accepted (a typed id cannot slip past).
            errors.append(issue("GARAGE_LICENCE_INACTIVE", "garage.garage_id"))
            block["garage"] = {"mode": "existing", "garage_id": str(garage.pk)}
        elif fleet_services.garage_blocks(garage) and not _already_in(app, garage):
            errors.append(issue("GARAGE_AT_CAPACITY", "garage.garage_id"))
            block["garage"] = {"mode": "existing", "garage_id": str(garage.pk)}
        else:
            if zones.zone_source() == "GARAGE" and garage.ward is not None:
                garage_zone = garage.ward.op_zone
            block["garage"] = {
                "mode": "existing",
                "garage_id": str(garage.pk),
                "summary": {
                    "garage_no": garage.garage_no,
                    "name_bn": garage.name_bn,
                    "name_en": garage.name_en,
                },
            }
        if app.channel == Channel.ONLINE and len(errors) > first_garage_error:
            # whether a garage exists, waits or is full is not the citizen's to learn (rule 19)
            errors[first_garage_error:] = [neutral_issue("garage.garage_id")]
    else:
        errors.append(issue("GARAGE_REQUIRED", "garage.mode"))
        block["garage"] = {}
    zone = _lookup(geo_selectors.get_op_zone, raw.get("op_zone_id"))
    if garage_zone is not None and "zone_from_address" not in block:
        # Rule 9(2), ZONE_SOURCE: the plate is issued in the garage's zone, so a free choice of
        # another zone would send the application to the wrong officers and quota (X11, I-54)
        zone = garage_zone
        block["zone_from_garage"] = True
    if zone is None:
        errors.append(issue("ZONE_REQUIRED", "op_zone_id"))
    else:
        block["op_zone_id"] = str(zone.pk)
        block["zone_summary"] = {
            "code": zone.code,
            "name_bn": zone.name_bn,
            "name_en": zone.name_en,
        }
        issued_in = zone
        if garage_zone is not None and garage_zone.pk != zone.pk:
            # B-126: the address keeps the review (R-D3), but the plate, its letter and its quota
            # are the garage's zone (ZONE_SOURCE); say so instead of surprising people at issuance
            issued_in = garage_zone
            block["plate_zone"] = {
                "code": garage_zone.code,
                "name_bn": garage_zone.name_bn,
                "name_en": garage_zone.name_en,
            }
        if issued_in.quota is not None:
            used = _zone_usage(app, issued_in)
            if used >= issued_in.quota:
                warnings.append(warning(Flag.QUOTA_FULL, used=used, quota=issued_in.quota))
    return StepResult(block, errors, warnings)


def _already_in(app: Application, garage: Any) -> bool:
    """The application's own vehicle holds one of the places already."""
    if app.vehicle is None:
        return False
    link = fleet_selectors.current_garage(app.vehicle)
    return link is not None and link.garage_id == garage.pk


def validate_drivers(app: Application, raw: dict[str, Any]) -> StepResult:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    if "drivers" not in raw:
        # a body without the key changes nothing: keep what was saved (X1.1)
        raw = (app.form_data or {}).get("drivers") or {"drivers": []}
    entries_raw = list(raw.get("drivers") or [])
    citizen_person = _citizen_person_id(app)
    too_many = len(entries_raw) > 2
    if citizen_person is not None:
        entries_raw = entries_raw[:2]  # never look up more NIDs than the two allowed (X1.1)
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    # a NID typed twice in this form (the new owner's too) would fail at submit (audit X1)
    owner_new = ((app.form_data or {}).get("owner") or {}).get("person") or {}
    seen_nids: set[str] = {str(owner_new["nid_hash"])} if owner_new.get("nid_hash") else set()
    min_age = rules.int_("MIN_DRIVER_AGE", _today())
    for i, item in enumerate(entries_raw[:4]):
        shift = item.get("shift")
        who = item.get("who")
        entry: dict[str, Any] = {"shift": shift, "who": who}
        if shift not in ("DAY", "NIGHT", "FULL"):
            errors.append(issue("FIELD_INVALID", f"drivers.{i}.shift"))
        if who == "owner":
            pass
        elif who in ("existing", "new"):
            block, person, errs = _person_block(
                {"mode": who, "person_id": item.get("person_id"), "person": item.get("person")},
                f"drivers.{i}.",
                citizen_person=citizen_person,
            )
            errors += errs
            entry.update({k: v for k, v in block.items() if k != "mode"})
            digest = (block.get("person") or {}).get("nid_hash") if who == "new" else None
            if digest:
                if str(digest) in seen_nids:
                    errors.append(issue("DRIVER_DUPLICATE", f"drivers.{i}.person"))
                seen_nids.add(str(digest))
            summary = block.get("summary") or {}
            if summary.get("age") is not None and summary["age"] < min_age:
                errors.append(
                    issue("PERSON_TOO_YOUNG_DRIVER", f"drivers.{i}.person", min_age=min_age)
                )
            if person is not None:
                if str(person.pk) in seen:
                    errors.append(issue("DRIVER_DUPLICATE", f"drivers.{i}.person_id"))
                seen.add(str(person.pk))
                if not person.has_nid and not any(w["flag"] == Flag.NID_MISSING for w in warnings):
                    warnings.append(warning(Flag.NID_MISSING))
            elif (
                who == "new"
                and not (item.get("person") or {}).get("nid")
                and not (item.get("person") or {}).get("nid_hash")
                and not any(w["flag"] == Flag.NID_MISSING for w in warnings)
            ):
                warnings.append(warning(Flag.NID_MISSING))
        else:
            errors.append(issue("FIELD_INVALID", f"drivers.{i}.who"))
        entries.append(entry)
    # X2.2: a driver is optional on both channels; the Blue Book then says "no driver"
    shifts = [e.get("shift") for e in entries]
    if too_many or len(set(shifts)) != len(shifts) or ("FULL" in shifts and len(shifts) > 1):
        errors.append(issue("DRIVER_SHIFTS_INVALID", "drivers"))
    if sum(1 for e in entries if e.get("who") == "owner") > 1:
        errors.append(issue("DRIVER_DUPLICATE", "drivers"))
    return StepResult({"drivers": entries}, errors, warnings)


def _check_picture(
    key: str, file_id: str, index: int, entry: dict[str, Any], errors: list[dict[str, Any]]
) -> bool:
    """Resolution and sharpness of an NID copy, a photo or a signature (W5.3). Returns True when
    the picture looks blurred. A PDF NID copy is not measured; a photo or a signature must be an
    image."""
    file = File.objects.filter(pk=file_id).first()
    if file is None:
        return False
    where = f"items.{index}.file_id"
    if key in ("photo", "signature") and photos.is_decodable(file) is False:
        errors.append(
            _picture_issue("DOCUMENT_NOT_IMAGE", key, where)
        )  # X17: read-only, a GET never rewrites
        return False
    found = upload_quality.assess(key, file)
    if found.not_image:
        errors.append(_picture_issue("DOCUMENT_NOT_IMAGE", key, where))
        return False
    if found.quality is not None:
        entry["quality"] = found.quality.as_dict()
    if found.too_small and found.quality is not None:
        min_w, min_h = upload_quality.minimum_size(key)
        errors.append(
            _picture_issue(
                "DOCUMENT_TOO_SMALL",
                key,
                where,
                width=found.quality.width,
                height=found.quality.height,
                min_width=min_w,
                min_height=min_h,
            )
        )
        return False
    return found.blurred


def may_attach(app: Application, file_id: Any) -> bool:
    """An application document that no other application uses. Asked before a picture is
    rewritten: a file id alone is never enough to change somebody else's papers (ADR-X117)."""
    return (
        _file_ok(app, file_id, FilePurpose.APPLICATION_DOC)
        and not ApplicationDocument.objects.filter(file_id=file_id)
        .exclude(application=app)
        .exists()
    )


def normalise_pictures(app: Application, items: Any, *, actor: Any, request: Any = None) -> None:
    """X17: make the photos and signatures among the saved document items upright, EXIF-free JPEGs
    within 1200 x 1500 (``core.photos``). Called where the draft is written (a step saved, the
    draft submitted), never by the validators, which also run on a GET. A picture that does not
    decode is left for ``validate_documents`` to report."""
    for item in items or []:
        if not isinstance(item, dict) or str(item.get("key", "")) not in ("photo", "signature"):
            continue
        file_id = str(item.get("file_id") or "")
        file = File.objects.filter(pk=file_id).first() if may_attach(app, file_id) else None
        if file is None:  # ``validate_documents`` reports it
            continue
        try:
            photos.normalise_stored(actor=actor, file=file, request=request)
        except photos.PhotoUnreadable:
            continue


def validate_documents(app: Application, raw: dict[str, Any]) -> StepResult:
    errors: list[dict[str, Any]] = []
    spec = {d.key: d for d in documents_of(app)}
    items: list[dict[str, Any]] = []
    blurry = False
    for i, item in enumerate(raw.get("items") or []):
        key = str(item.get("key", ""))
        if key not in spec:
            errors.append(issue("FIELD_INVALID", f"items.{i}.key"))
            continue
        file_id = item.get("file_id")
        if not file_id or not _file_ok(app, file_id, FilePurpose.APPLICATION_DOC):
            errors.append(issue("DOCUMENT_FILE_INVALID", f"items.{i}.file_id"))
            continue
        entry: dict[str, Any] = {"key": key, "file_id": str(file_id)}
        if key in upload_quality.QUALITY_KEYS:
            blurry |= _check_picture(key, str(file_id), i, entry, errors)
        items.append(entry)
    receipt = str(raw.get("receipt_no", "")).strip()[:60]
    online = app.channel == Channel.ONLINE
    for doc in spec.values():
        have = sum(1 for it in items if it["key"] == doc.key)
        if online and doc.key in ONLINE_NOT_NEEDED:
            continue  # paid online and declared on screen (P3.1)
        if doc.key == "fee_receipt":
            # a registration application's form fee was recorded when the form was bought (W5.2)
            if app.type not in (ApplicationType.NEW, ApplicationType.REGULARISE) and (
                not receipt and have == 0
            ):
                errors.append(issue("RECEIPT_REQUIRED", "receipt_no"))
        elif doc.required and have < doc.count:
            errors.append(_missing_document(doc.key))
    warnings = []
    if not any(it["key"] == "fitness_cert" for it in items):
        warnings.append(warning(Flag.MISSING_FITNESS))
    if blurry:
        warnings.append(warning(Flag.DOCUMENT_BLURRY))
    return StepResult({"receipt_no": receipt, "items": items}, errors, warnings)


def validate_declaration(app: Application, raw: dict[str, Any]) -> StepResult:
    signed = bool(raw.get("signed"))
    errors = [] if signed else [issue("DECLARATION_REQUIRED", "signed")]
    return StepResult({"signed": signed}, errors)


VALIDATORS = {
    "owner": validate_owner,
    "vehicle": validate_vehicle,
    "zone_garage": validate_zone_garage,
    "drivers": validate_drivers,
    "documents": validate_documents,
    "declaration": validate_declaration,
}


def validate_step(app: Application, step: str, raw: dict[str, Any]) -> StepResult:
    if step not in VALIDATORS:
        raise BusinessRuleError.from_code("STEP_UNKNOWN")
    return VALIDATORS[step](app, raw)


def evaluate(app: Application) -> dict[str, StepResult]:
    """Re-validate the saved data of every step (a step never saved is simply invalid)."""
    out: dict[str, StepResult] = {}
    for step in STEPS:
        saved = (app.form_data or {}).get(step)
        out[step] = validate_step(app, step, saved or {})
    return out


def flags_of(results: dict[str, StepResult]) -> list[str]:
    seen: list[str] = []
    for step in STEPS:
        for w in results[step].warnings:
            if w["flag"] not in seen:
                seen.append(w["flag"])
    return seen
