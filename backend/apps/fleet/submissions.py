"""The manufacturer's side of the chassis master (W4.1).

A manufacturer's users add chassis (by hand, or by Excel/CSV with the images in a ZIP
named ``<chassis_no>_<view>.jpg``), keep them as DRAFT, and submit them. Everything here is for
one manufacturer, found from the user's organisation; nothing of another manufacturer is ever
read or written. Review and approval of a submission is W4.2.
A new model is asked for with a model-approval application (``manufacturing``, X5.3).
X5.4: a chassis needs its model, the motor, controller, battery and speedometer serials and the
chassis plate photo at entry, and takes a place of the model licence's quota (``quota``).
"""

import io
import zipfile
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath
from typing import Any

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, files, numbering, row_problems, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair

from . import chassis_import, chassis_policy, chassis_services, manufacturers, quota
from .enums import (
    ChassisApproval,
    ChassisPhotoView,
    ModelStatus,
    SubmissionStatus,
)
from .models import ApprovedModel, Battery, ChassisBatch, ChassisMaster, Manufacturer
from .services import normalise_serial

EDITABLE = (ChassisApproval.DRAFT, ChassisApproval.RETURNED)
REQUIRED_VIEWS = (
    ChassisPhotoView.FRONT,
    ChassisPhotoView.BACK,
    ChassisPhotoView.LEFT,
    ChassisPhotoView.RIGHT,
    ChassisPhotoView.CHASSIS_PLATE,
)
_VIEW_TOKENS = {
    "front": ChassisPhotoView.FRONT,
    "back": ChassisPhotoView.BACK,
    "rear": ChassisPhotoView.BACK,
    "left": ChassisPhotoView.LEFT,
    "right": ChassisPhotoView.RIGHT,
    "plate": ChassisPhotoView.CHASSIS_PLATE,
    "chassis_plate": ChassisPhotoView.CHASSIS_PLATE,
    "chassisplate": ChassisPhotoView.CHASSIS_PLATE,
}
_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ZIP_MAX_TOTAL = 200 * 1024 * 1024
_TRUE = {"1", "true", "yes", "y", "হ্যাঁ", "হ্যা"}
_FALSE = {"0", "false", "no", "n", "না"}
_REQUIRED_FIELDS = (
    ("model", "model"),
    ("manufacture_year", "year"),
    ("colour", "colour"),
    ("seat_capacity", "seats"),
    ("body_type", "body type"),
    ("length_mm", "length"),
    ("width_mm", "width"),
    ("height_mm", "height"),
    ("controller_no", "controller no"),
    ("speed_limiter_kmh", "speed limiter"),
    ("horn_db", "horn"),
    ("speedometer_fitted", "speedometer"),
    ("speedometer_no", "speedometer serial"),
)
# X5.4: what every chassis carries from the moment it is entered
COMPONENT_LABELS = {
    "motor_no": ("মোটর নম্বর", "motor serial"),
    "controller_no": ("কন্ট্রোলার নম্বর", "controller serial"),
    "battery_serial": ("ব্যাটারি নম্বর", "battery serial"),
    "speedometer_no": ("স্পিডোমিটার নম্বর", "speedometer serial"),
    "plate_photo": ("চেসিস প্লেটের ছবি", "chassis plate photo"),
}
_REQUIRED_BATTERY = (
    ("type", "battery type"),
    ("capacity_ah", "battery capacity"),
    ("voltage_v", "battery voltage"),
    ("brand", "battery brand"),
    ("serial_no", "battery serial"),
    ("count", "battery count"),
    ("weight_kg", "battery weight"),
)
# the same parts in Bangla, for the refusal the maker reads (X18 B-108)
MISSING_BN = {
    "model": "মডেল",
    "year": "সাল",
    "colour": "রং",
    "seats": "আসন সংখ্যা",
    "body type": "বডির ধরন",
    "length": "দৈর্ঘ্য",
    "width": "প্রস্থ",
    "height": "উচ্চতা",
    "controller no": "কন্ট্রোলার নম্বর",
    "speed limiter": "গতি সীমাবদ্ধকের রেটিং",
    "horn": "হর্নের রেটিং",
    "speedometer": "স্পিডোমিটার লাগানো",
    "speedometer serial": "স্পিডোমিটার নম্বর",
    "battery type": "ব্যাটারির ধরন",
    "battery capacity": "ব্যাটারির ক্ষমতা",
    "battery voltage": "ব্যাটারির ভোল্টেজ",
    "battery brand": "ব্যাটারির ব্র্যান্ড",
    "battery serial": "ব্যাটারির সিরিয়াল",
    "battery count": "ব্যাটারির সংখ্যা",
    "battery weight": "ব্যাটারির ওজন",
    "photo front": "সামনের ছবি",
    "photo back": "পেছনের ছবি",
    "photo left": "বাঁ পাশের ছবি",
    "photo right": "ডান পাশের ছবি",
    "photo chassis_plate": "চেসিস প্লেটের ছবি",
}


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def maker_for_user(user: Any) -> Manufacturer | None:
    """The manufacturer whose organisation the user belongs to (None for everybody else)."""
    org_id = getattr(user, "organisation_id", None)
    if org_id is None:
        return None
    return Manufacturer.objects.filter(organisation_id=org_id, is_active=True).first()


def _limit(key: str) -> Decimal:
    return Decimal(str(settings_store.get_value(key)))


# ------------------------------------------------------------------ one chassis


def _rating(values: dict[str, Any], key: str, limit_key: str, what: tuple[str, str]) -> None:
    raw = values.get(key)
    if raw in (None, ""):
        values[key] = None
        return
    try:
        number = Decimal(str(raw))
    except InvalidOperation:
        raise _err("CHASSIS_RATING_TOO_HIGH", what_bn=what[0], what_en=what[1], limit="?") from None
    limit = _limit(limit_key)
    if number <= 0 or number > limit:
        raise _err("CHASSIS_RATING_TOO_HIGH", what_bn=what[0], what_en=what[1], limit=limit)
    values[key] = number


def check_values(maker: Manufacturer, values: dict[str, Any]) -> dict[str, Any]:
    """Validate the chassis fields of one manufacturer and fill in what follows from the model:
    the chassis seats are the model's seats, and the model must be the manufacturer's own."""
    out = dict(values)
    name = str(out.get("model") or "").strip()
    if name:
        model = ApprovedModel.objects.filter(
            manufacturer=maker, model_name__iexact=name, status=ModelStatus.APPROVED
        ).first()
        if model is None:
            raise _err("CHASSIS_MODEL_UNKNOWN")
        seats = out.get("seat_capacity")
        if seats not in (None, "") and int(seats) != model.passenger_capacity:
            raise _err("CHASSIS_SEATS_MISMATCH")
        if model.passenger_capacity not in manufacturers.allowed_seats(maker):
            raise _err("SEATS_NOT_ALLOWED", seats=model.passenger_capacity)
        out.update(
            model=model.model_name,
            approved_model=model,
            seat_capacity=model.passenger_capacity,
        )
    elif out.get("seat_capacity") not in (None, ""):
        seats = int(out["seat_capacity"])
        if seats not in manufacturers.allowed_seats(maker):
            raise _err("SEATS_NOT_ALLOWED", seats=seats)
    _rating(
        out, "speed_limiter_kmh", "CHASSIS_MAX_SPEED_LIMITER_KMH", ("গতি সীমাবদ্ধক", "speed limiter")
    )
    _rating(out, "horn_db", "CHASSIS_MAX_HORN_DB", ("হর্ন", "horn"))
    return out


def _current_draft_batch(actor: Any, maker: Manufacturer) -> ChassisBatch:
    batch = (
        ChassisBatch.objects.select_for_update()
        .filter(manufacturer=maker, status=SubmissionStatus.DRAFT, source_file_name="")
        .order_by("-created_at")
        .first()
    )
    if batch is None:
        batch = new_batch(actor, maker, "")
    return batch


def new_batch(actor: Any, maker: Manufacturer, file_name: str) -> ChassisBatch:
    batch = ChassisBatch(
        manufacturer=maker,
        batch_no=numbering.chassis_batch_no(timezone.localdate().year),
        source_file_name=file_name[:200],
    )
    batch.stamp(actor)
    batch.save()
    return batch


def _require_components(missing: list[str]) -> None:
    # X16: with CHASSIS_PROTECT_COMPONENTS off the serials and the plate photo are optional
    if missing and chassis_policy.active().components:
        raise BusinessRuleError.from_code(
            "CHASSIS_COMPONENTS_REQUIRED",
            missing_bn=", ".join(COMPONENT_LABELS[k][0] for k in missing),
            missing_en=", ".join(COMPONENT_LABELS[k][1] for k in missing),
            data={"missing": missing},
        )


def _blank(value: Any) -> bool:
    return not str(value or "").strip()


def _count_against_quota(
    actor: Any, maker: Manufacturer, rows: list[ChassisMaster], model: ApprovedModel
) -> None:
    """Take one place of the model's quota for each of ``rows`` and remember which licence."""
    placed = len(rows)
    if chassis_policy.active().quota:
        licence: Any = quota.take(actor=actor, maker=maker, model=model, count=len(rows))
    else:  # X16: nothing is refused; the places that are left are counted
        licence, placed = quota.count_without_limit(
            actor=actor, maker=maker, model=model, count=len(rows)
        )
    if licence is None:
        return
    for row in rows[:placed]:
        row.quota_licence_id = licence.pk
        row.save(update_fields=["quota_licence_id", "updated_at"])


def _count_at_submit(actor: Any, maker: Manufacturer, chassis: ChassisMaster) -> None:
    """A draft with no place of its own (entered while the quota switch was off, or before X5.4).
    The quota is checked when a chassis is entered, never a second time here: the draft takes a
    place while there is one, and is not refused because the switch came on later. A model without
    a valid licence is still refused while the switch is on."""
    model = chassis.approved_model
    if model is None:
        raise BusinessRuleError.from_code("CHASSIS_MODEL_REQUIRED")
    licence, placed = quota.count_without_limit(actor=actor, maker=maker, model=model, count=1)
    if licence is None:
        if chassis_policy.active().quota:
            raise BusinessRuleError.from_code("CHASSIS_NO_MODEL_LICENCE", model=model.model_name)
        return
    if placed:
        chassis.quota_licence_id = licence.pk
        chassis.save(update_fields=["quota_licence_id", "updated_at"])


@chassis_policy.pinned()
def add_chassis(
    *,
    actor: Any,
    maker: Manufacturer,
    chassis_no: str,
    motor_no: str,
    plate_photo: Any = None,
    battery: dict[str, Any] | None = None,
    request: Any = None,
    **fields: Any,
) -> ChassisMaster:
    manufacturers.assert_licence_valid(maker)
    values = check_values(maker, fields)
    model = values.get("approved_model")
    if model is None:
        raise BusinessRuleError.from_code("CHASSIS_MODEL_REQUIRED")
    given = {
        "motor_no": motor_no,
        "controller_no": values.get("controller_no"),
        "battery_serial": (battery or {}).get("serial_no"),
        "speedometer_no": values.get("speedometer_no"),
        "plate_photo": plate_photo,
    }
    _require_components([k for k, v in given.items() if _blank(v)])
    with transaction.atomic():
        batch = _current_draft_batch(actor, maker)
        chassis = chassis_services.create_chassis(
            actor=actor,
            manufacturer_id=maker.pk,
            chassis_no=chassis_no,
            motor_no=motor_no,
            battery=battery,
            approval_status=ChassisApproval.DRAFT,
            batch=batch,
            request=request,
            **values,
        )
        _count_against_quota(actor, maker, [chassis], model)
        if plate_photo is not None:  # X16: with the components switch off it may be missing
            set_photo(
                actor=actor,
                chassis=chassis,
                view=ChassisPhotoView.CHASSIS_PLATE,
                file_id=plate_photo,
                request=request,
            )
    return chassis


def _editable(chassis: ChassisMaster) -> None:
    if chassis.approval_status not in EDITABLE:
        raise _err("CHASSIS_NOT_EDITABLE")


@chassis_policy.pinned()
def update_chassis(
    *,
    actor: Any,
    maker: Manufacturer,
    chassis: ChassisMaster,
    battery: dict[str, Any] | None = None,
    request: Any = None,
    **fields: Any,
) -> ChassisMaster:
    _editable(chassis)
    # the components can be corrected, never removed (X5.4)
    blanked: list[str] = [
        k for k in ("controller_no", "speedometer_no") if k in fields and _blank(fields[k])
    ]
    if battery is not None and "serial_no" in battery and _blank(battery["serial_no"]):
        blanked.append("battery_serial")
    _require_components(blanked)
    merged = {
        "model": chassis.model,
        "seat_capacity": chassis.seat_capacity,
        "speed_limiter_kmh": chassis.speed_limiter_kmh,
        "horn_db": chassis.horn_db,
        **fields,
    }
    checked = check_values(maker, merged)
    changes = {
        k: checked[k] for k in {*fields, "approved_model", "seat_capacity", "model"} if k in checked
    }
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        _editable(locked)
        new_model = checked.get("approved_model")
        moved = "model" in fields and (
            new_model is None or str(checked["model"]).lower() != locked.model.lower()
        )
        if moved:
            if new_model is None:
                raise BusinessRuleError.from_code("CHASSIS_MODEL_REQUIRED")
            quota.give_back(actor=actor, chassis=locked)
        done = chassis_services.update_chassis(
            actor=actor, chassis=locked, battery=battery, request=request, **changes
        )
        if moved and new_model is not None:
            _count_against_quota(actor, maker, [done], new_model)
    return done


def delete_draft(*, actor: Any, chassis: ChassisMaster, request: Any = None) -> None:
    if chassis.approval_status != ChassisApproval.DRAFT:
        raise _err("CHASSIS_NOT_EDITABLE")
    chassis_services.delete_chassis(actor=actor, chassis=chassis, request=request)


def set_photo(
    *, actor: Any, chassis: ChassisMaster, view: str, file_id: Any, request: Any = None
) -> Any:
    _editable(chassis)
    # a manufacturer may only attach a picture its own organisation uploaded
    from apps.core.models import File

    file = File.objects.filter(pk=file_id).select_related("created_by").first()
    owner = file.created_by if file is not None else None
    mine = getattr(actor, "organisation_id", None)
    if file is not None and (
        owner is None
        or (
            owner.pk != getattr(actor, "pk", None)
            and (mine is None or owner.organisation_id != mine)
        )
    ):
        raise _err("PHOTO_FILE_INVALID")
    return chassis_services.set_chassis_photo(
        actor=actor, chassis=chassis, view=view, file_id=file_id, request=request
    )


# ------------------------------------------------------------------ submit


# X16: the part numbers and the chassis plate photo are the "components" the switch can waive
_COMPONENT_FIELDS = {"controller_no", "speedometer_no"}
_COMPONENT_BATTERY = {"serial_no"}


def missing_for_submit(chassis: ChassisMaster) -> list[str]:
    components = chassis_policy.active().components
    missing = [
        label
        for key, label in _REQUIRED_FIELDS
        if getattr(chassis, key) in (None, "") and (components or key not in _COMPONENT_FIELDS)
    ]
    battery = Battery.objects.filter(chassis=chassis).first()
    for key, label in _REQUIRED_BATTERY:
        if not components and key in _COMPONENT_BATTERY:
            continue
        if battery is None or getattr(battery, key) in (None, ""):
            missing.append(label)
    have = {p.view for p in chassis.photos.all() if p.is_current}
    missing += [
        f"photo {v.value.lower()}"
        for v in REQUIRED_VIEWS
        if v not in have and (components or v != ChassisPhotoView.CHASSIS_PLATE)
    ]
    return missing


@chassis_policy.pinned()
@transaction.atomic
def submit(
    *,
    actor: Any,
    maker: Manufacturer,
    chassis_ids: list[Any] | None = None,
    batch_id: Any = None,
    request: Any = None,
) -> list[ChassisMaster]:
    """Submit the DRAFT/RETURNED chassis of a batch, or the given ones. All or nothing: if any is
    incomplete, none is submitted and the problems are listed per chassis number."""
    manufacturers.assert_licence_valid(maker)
    rows = ChassisMaster.objects.select_for_update().filter(
        manufacturer=maker, approval_status__in=EDITABLE
    )
    if batch_id is not None:
        rows = rows.filter(batch_id=batch_id)
    if chassis_ids is not None:
        rows = rows.filter(pk__in=chassis_ids)
    chosen = list(rows.prefetch_related("photos").order_by("chassis_no"))
    if not chosen:
        raise _err("SUBMIT_NOTHING")
    problems = {c.chassis_no: missing_for_submit(c) for c in chosen}
    problems = {k: v for k, v in problems.items() if v}
    if problems:
        shown = "; ".join(f"{k}: {', '.join(v)}" for k, v in list(problems.items())[:3])
        code = (
            "CHASSIS_PHOTOS_REQUIRED"
            if all(all(p.startswith("photo ") for p in v) for v in problems.values())
            else "CHASSIS_INCOMPLETE"
        )
        shown_bn = "; ".join(
            f"{k}: {', '.join(MISSING_BN.get(x, x) for x in v)}"
            for k, v in list(problems.items())[:3]
        )
        raise BusinessRuleError(
            code,
            message_pair(code, missing=shown_bn)[0],
            message_pair(code, missing=shown)[1],
            data={"problems": problems},
        )
    now = timezone.now()
    for c in chosen:
        if quota.licence_blocked(c):
            raise BusinessRuleError.from_code("CHASSIS_NO_MODEL_LICENCE", model=c.model)
        if c.quota_licence_id is None:
            _count_at_submit(actor, maker, c)
    batch_ids = {c.batch_id for c in chosen if c.batch_id}
    for c in chosen:
        c.approval_status = ChassisApproval.SUBMITTED
        c.verified_by = c.decided_by = None  # a returned row starts the review again
        c.verified_at = c.decided_at = None
        c.stamp(actor)
        c.save(
            update_fields=[
                "approval_status",
                "verified_by",
                "verified_at",
                "decided_by",
                "decided_at",
                "updated_at",
                "updated_by",
            ]
        )
    for batch in ChassisBatch.objects.select_for_update().filter(pk__in=batch_ids):
        if not ChassisMaster.objects.filter(batch=batch, approval_status__in=EDITABLE).exists():
            batch.status = SubmissionStatus.SUBMITTED
            batch.submitted_at = now
            batch.submitted_by = actor if getattr(actor, "pk", None) else None
            batch.stamp(actor)
            batch.save()
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="fleet.chassis_batch",
            entity_id=batch.pk,
            after={
                "batch_no": batch.batch_no,
                "chassis": [c.chassis_no for c in chosen if c.batch_id == batch.pk],
            },
            request=request,
        )
        events.emit(
            "chassis.batch_submitted",
            payload={
                "batch": str(batch.pk),
                "manufacturer": str(maker.pk),
                "count": sum(1 for c in chosen if c.batch_id == batch.pk),
            },
            actor=actor,
        )
    return chosen


# ------------------------------------------------------------------ import


@dataclass
class Report:
    rows: int = 0
    create: int = 0
    images: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    unmatched_images: list[str] = field(default_factory=list)
    batch_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _yes_no(value: Any, problems: list[str]) -> bool | None:
    text = chassis_import._text(value).lower()
    if not text:
        return None
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    problems.append("speedometer_fitted: use yes or no")
    return None


def _whole(value: Any, label: str, problems: list[str]) -> int | None:
    text = chassis_import._text(value)
    if not text:
        return None
    if text.isdigit():
        return int(text)
    problems.append(f"{label}: use a whole number")
    return None


def _extras(raw: dict[str, Any], problems: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "body_type": chassis_import._text(raw.get("body_type"))[:60],
        "controller_no": chassis_import._text(raw.get("controller_no"))[:60],
        "speedometer_no": chassis_import._text(raw.get("speedometer_serial"))[:60],
        "remarks": chassis_import._text(raw.get("remarks")),
        "speedometer_fitted": _yes_no(raw.get("speedometer_fitted"), problems),
    }
    for key in ("length_mm", "width_mm", "height_mm"):
        out[key] = _whole(raw.get(key), key, problems)
    for key in ("speed_limiter_kmh", "horn_db"):
        out[key] = chassis_import._decimal(raw.get(key), problems, key)
    return out


def _message(exc: BusinessRuleError) -> str:
    return row_problems.Note(exc.message_en, exc.message_bn)


def read_images(
    content: bytes, wanted: set[str], max_entries: int
) -> tuple[dict[tuple[str, str], tuple[str, bytes]], list[str]]:
    """Pictures of a ZIP by (normalised chassis no, view); names that match no chassis of the
    file or no view are returned separately. A zip that is too big or too full is refused."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise _err("IMPORT_ZIP_INVALID") from None
    found: dict[tuple[str, str], tuple[str, bytes]] = {}
    unmatched: list[str] = []
    with archive:
        infos = [i for i in archive.infolist() if not i.is_dir()]
        if len(infos) > max_entries or sum(i.file_size for i in infos) > ZIP_MAX_TOTAL:
            raise _err("IMPORT_ZIP_INVALID")
        limit = files.max_bytes()
        for info in infos:
            base = PurePosixPath(info.filename.replace("\\", "/")).name
            if base.startswith(".") or "__MACOSX" in info.filename:
                continue
            stem, ext = base.rsplit(".", 1) if "." in base else (base, "")
            lowered = stem.lower()
            view = next(
                (
                    (token, v)
                    for token, v in sorted(_VIEW_TOKENS.items(), key=lambda kv: -len(kv[0]))
                    if lowered.endswith("_" + token)
                ),
                None,
            )
            if view is None or f".{ext.lower()}" not in _IMAGE_EXTENSIONS:
                unmatched.append(base)
                continue
            chassis_norm = normalise_serial(stem[: -len(view[0]) - 1])
            if chassis_norm not in wanted:
                unmatched.append(base)
                continue
            if info.file_size > limit or info.file_size == 0:
                raise _err("IMPORT_ZIP_INVALID")
            key = (chassis_norm, view[1].value)
            if key in found:
                unmatched.append(base)
                continue
            found[key] = (base, archive.read(info))
    return found, unmatched


def import_file(
    *,
    actor: Any,
    maker: Manufacturer,
    file_name: str,
    content: bytes,
    images_content: bytes | None = None,
    dry_run: bool = True,
    request: Any = None,
) -> Report:
    """Read a list (and its pictures), check every row and, when not a dry run and nothing is
    wrong, create all of it as DRAFT chassis of one new batch. Any error stops the whole import."""
    with chassis_policy.pinned():  # X16: one reading of the switches for the whole file
        return _import_file(
            actor=actor,
            maker=maker,
            file_name=file_name,
            content=content,
            images_content=images_content,
            dry_run=dry_run,
            request=request,
        )


def _import_file(
    *,
    actor: Any,
    maker: Manufacturer,
    file_name: str,
    content: bytes,
    images_content: bytes | None,
    dry_run: bool,
    request: Any,
) -> Report:
    policy = chassis_policy.active()
    manufacturers.assert_licence_valid(maker)
    rows = chassis_import.read_rows(file_name, content)
    prepared = [
        {**r, "manufacturer_code": maker.code, "manufacturer_name": maker.name_en} for r in rows
    ]
    good, errors, _ = chassis_import._validate(prepared, create_missing=False)
    problems: dict[int, list[str]] = {e["row"]: list(e["problems"]) for e in errors}
    plan: list[tuple[Any, dict[str, Any], dict[str, Any]]] = []
    for r in good:
        raw = rows[r.number - 2]
        notes: list[str] = []
        extras = _extras(raw, notes)
        battery = dict(r.battery)
        serial = chassis_import._text(raw.get("battery_serial"))[:80]
        if serial:
            battery["serial_no"] = serial
        values: dict[str, Any] = {}
        for column, value in (
            ("controller_no", extras["controller_no"]),
            ("battery_serial", serial),
            ("speedometer_serial", extras["speedometer_no"]),
        ):
            if not value and policy.components:
                notes.append(f"{column}: required")
        try:
            values = check_values(maker, {**r.fields, **extras})
            if values.get("approved_model") is None:
                notes.append("model: required (the seats and the quota come from the model)")
        except BusinessRuleError as exc:
            notes.append(_message(exc))
        if notes:
            problems.setdefault(r.number, []).extend(notes)
        else:
            plan.append((r, values, battery))
    wanted = {normalise_serial(r.chassis_no) for r, _v, _b in plan}
    pictures: dict[tuple[str, str], tuple[str, bytes]] = {}
    unmatched: list[str] = []
    if images_content:
        pictures, unmatched = read_images(images_content, wanted, 6 * len(rows) + 20)
        # the check, like the real import, looks at the bytes and not only at the name
        row_of = {normalise_serial(r.chassis_no): r.number for r, _v, _b in plan}
        for (norm, _view), (name, data) in pictures.items():
            try:
                mime, _ext = files.detect_type(data, name, FilePurpose.VEHICLE_PHOTO)
            except BusinessRuleError:
                mime = ""
            if mime not in ("image/jpeg", "image/png"):
                problems.setdefault(row_of[norm], []).append(
                    f"picture {name}: not a JPEG or PNG picture"
                )
    for r, _values, _battery in plan:
        norm = normalise_serial(r.chassis_no)
        if policy.components and (norm, ChassisPhotoView.CHASSIS_PLATE.value) not in pictures:
            problems.setdefault(r.number, []).append(
                f"chassis plate photo: required ({r.chassis_no}_plate.jpg in the ZIP)"
            )
    by_model: dict[Any, list[int]] = {}
    models: dict[Any, ApprovedModel] = {}
    for r, values, _battery in plan:
        model = values["approved_model"]
        models[model.pk] = model
        by_model.setdefault(model.pk, []).append(r.number)
    for pk, numbers_ in by_model.items() if policy.quota else ():
        for row_no, note in _quota_problems(maker, models[pk], numbers_):
            problems.setdefault(row_no, []).append(note)
    report = Report(
        rows=len(rows),
        create=sum(1 for r, _v, _b in plan if r.number not in problems),
        images=len(pictures),
        errors=[row_problems.row_error(n, p) for n, p in sorted(problems.items())],
        unmatched_images=unmatched,
    )
    if dry_run:
        return report
    if report.errors:
        raise BusinessRuleError.from_code(
            "CHASSIS_IMPORT_ERRORS", data={"report": report.as_dict()}
        )
    with transaction.atomic():
        batch = new_batch(actor, maker, file_name)
        made: dict[Any, list[ChassisMaster]] = {}
        for r, values, battery in plan:
            chassis = chassis_services.create_chassis(
                actor=actor,
                manufacturer_id=maker.pk,
                chassis_no=r.chassis_no,
                motor_no=r.motor_no,
                battery=battery,
                approval_status=ChassisApproval.DRAFT,
                batch=batch,
                request=request,
                **values,
            )
            made.setdefault(values["approved_model"].pk, []).append(chassis)
            norm = normalise_serial(r.chassis_no)
            for view in ChassisPhotoView:
                picture = pictures.get((norm, view.value))
                if picture is None:
                    continue
                stored = files.upload(
                    actor=actor,
                    uploaded_file=SimpleUploadedFile(picture[0], picture[1]),
                    purpose=FilePurpose.VEHICLE_PHOTO,
                    app="fleet",
                    request=request,
                )
                chassis_services.set_chassis_photo(
                    actor=actor,
                    chassis=chassis,
                    view=view.value,
                    file_id=stored.pk,
                    request=request,
                )
        # under the licences' row locks: the check above only previews it
        for pk in sorted(made, key=str):
            _count_against_quota(actor, maker, made[pk], models[pk])
        audit.record(
            actor=actor,
            action=AuditAction.IMPORT,
            entity="fleet.chassis_batch",
            entity_id=batch.pk,
            after={"batch_no": batch.batch_no, "file": file_name[:200], "created": len(plan)},
            request=request,
        )
        report.batch_id = str(batch.pk)
    return report


def _quota_problems(
    maker: Manufacturer, model: ApprovedModel, row_numbers: list[int]
) -> list[tuple[int, str]]:
    """What the quota would refuse: every row when the model has no valid licence, else the rows
    beyond the places left."""
    licence = quota.model_licence(maker, model)
    if licence is None or not quota.usable(licence):
        note = f"model {model.model_name}: no valid model licence"
        return [(n, note) for n in row_numbers]
    left = (licence.quota_total or 0) - licence.quota_used
    note = f"model {model.model_name}: over the quota ({left} places left)"
    return [(n, note) for n in sorted(row_numbers)[max(left, 0) :]]


TEMPLATE_COLUMNS = (
    "chassis_no",
    "motor_no",
    "model",
    "year",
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
    "speedometer_serial",
    "battery_type",
    "battery_capacity_ah",
    "battery_voltage_v",
    "battery_brand",
    "battery_serial",
    "battery_count",
    "battery_weight_kg",
    "remarks",
)


def template_xlsx(maker: Manufacturer) -> bytes:
    """The upload template with one example row and the instructions, including the limits."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    if ws is None:
        raise RuntimeError("no active sheet")
    ws.title = "chassis"
    ws.append(list(TEMPLATE_COLUMNS))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.append(
        ["CH-0001", "MT-0001", "Model name", 2026, "Green", 4, "Open", 2400, 1200, 1700, "CT-0001",
         20, 35, "yes", "SPD-0001", "LITHIUM_ION", 100, 48, "Brand", "BAT-0001", 1, 24, ""]
    )  # fmt: skip
    note = wb.create_sheet("instructions")
    for line in (
        "One chassis per row. Save as .xlsx or .csv (UTF-8). Do not rename the header row.",
        "model must be one of your models (add it first); "
        "seat_capacity is 2 or 4 and must equal the model's.",
        "Seats allowed for you: "
        + (", ".join(map(str, manufacturers.allowed_seats(maker))) or "none yet")
        + ".",
        f"speed_limiter_kmh at most {_limit('CHASSIS_MAX_SPEED_LIMITER_KMH')}; "
        f"horn_db at most {_limit('CHASSIS_MAX_HORN_DB')}; speedometer_fitted: yes or no.",
        "battery_type: LEAD_ACID, LITHIUM_ION, LIFEPO4 or OTHER.",
        "Images: one ZIP, files named <chassis_no>_<view>.jpg "
        "with view = front, back, left, right, plate.",
        "Use the check first: nothing is saved until you import. Everything is saved as a draft; "
        "submit it when all details and the five photos are there.",
        "Required in every row: model, motor_no, controller_no, battery_serial, "
        "speedometer_serial, and the picture <chassis_no>_plate.jpg in the ZIP.",
        "Each chassis takes one place of its model licence's quota.",
    ):
        note.append([line])
    note.column_dimensions["A"].width = 110
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
