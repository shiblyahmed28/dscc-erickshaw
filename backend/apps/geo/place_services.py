"""Garages, charging points and parking areas (Rule 11): create, update, status.

The ward is detected from the map location (``ward_for_point``); choosing a different ward is an
audited override that needs a reason. Garages keep an optional owner person; geo sits below person
in the layering, so the owner is checked through the app registry, not by importing it.
"""

import math
from datetime import date
from typing import Any

from django.apps import apps
from django.contrib.gis.geos import Point
from django.db import transaction

from apps.core import audit, numbering
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File

from . import geometry
from .enums import GarageStatus
from .models import SRID, ChargingPoint, Garage, ParkingArea, Ward
from .selectors import ward_for_point

KINDS: dict[str, type[Any]] = {
    "garage": Garage,
    "charging_point": ChargingPoint,
    "parking_area": ParkingArea,
}
_COMMON = ("name_bn", "name_en", "capacity")
FIELDS: dict[str, tuple[str, ...]] = {
    # X7.3: a garage is created only by a licence, so its own licence columns are **not**
    # writable by hand — they are the mirror of the licence, written by the licence module
    # (``garage.issue``) and kept in step by the renewal hook (``garage.renewal``).
    "garage": (
        *_COMMON,
        "address_bn",
        "address_en",
        "area",
        "area_other_text",
        "address_line",
        "has_charging",
        "uses_solar",
        "photo_file_id",
        "is_sample",
    ),
    "charging_point": (*_COMMON, "licence_no", "licence_valid_to", "operator_name", "is_sample"),
    "parking_area": (*_COMMON, "licence_no", "licence_valid_to", "operator_name", "is_sample"),
}
ENTITY = {
    "garage": "geo.garage",
    "charging_point": "geo.charging_point",
    "parking_area": "geo.parking_area",
}
# the kinds that carry an owner person: the link is what makes the per-NID limit of the kind
# countable (``person.counters`` counts the places a person owns). A garage and a charging
# point have one; a parking area has none (X7.1).
OWNER_KINDS = ("garage", "charging_point")


_SAME_PIN = 1e-6  # degrees, about 10 cm: the API sends 6 decimals, so an echo has not moved


def _snap(obj: Any, kind: str) -> dict[str, Any]:
    wanted = [*(f for f in FIELDS[kind] if f != "area"), "status", "ward_id", "is_active"]
    wanted.append("ward_overridden")
    if kind == "garage":
        wanted += ["garage_no", "area_id"]
    if kind in OWNER_KINDS:
        wanted.append("owner_person_id")
    data = audit.snapshot(obj, wanted)
    data["location"] = [obj.location.x, obj.location.y]
    return data


def make_point(lon: Any, lat: Any) -> Point:
    """A validated point inside the DSCC bounding box (GEO_DSCC_BBOX)."""
    try:
        x, y = float(lon), float(lat)
    except TypeError, ValueError:
        raise BusinessRuleError.from_code("LOCATION_INVALID") from None
    if not (math.isfinite(x) and math.isfinite(y) and -180 <= x <= 180 and -90 <= y <= 90):
        raise BusinessRuleError.from_code("LOCATION_INVALID")
    point = Point(x, y, srid=SRID)
    geometry.check_bbox(point)
    return point


def resolve_ward(
    point: Point, ward_id: Any = None, reason: str = ""
) -> tuple[Ward, dict[str, Any]]:
    """The ward for a location. Without ``ward_id`` the detected ward is used (``WARD_NOT_FOUND``
    outside every ward); a different ``ward_id`` than the detected one needs a reason."""
    detected = ward_for_point(point.x, point.y)
    if ward_id is None:
        if detected is None:
            raise BusinessRuleError.from_code("WARD_NOT_FOUND")
        return detected, {}
    ward = Ward.objects.select_related("op_zone").filter(pk=ward_id, is_active=True).first()
    if ward is None:
        raise BusinessRuleError.from_code("WARD_NOT_FOUND")
    if detected is not None and detected.pk != ward.pk:
        if not reason.strip():
            raise BusinessRuleError.from_code("WARD_OVERRIDE_REASON_REQUIRED")
        return ward, {"ward_override_reason": reason.strip(), "detected_ward_id": str(detected.pk)}
    return ward, {}


def _check_owner(owner_person_id: Any) -> None:
    person_model = apps.get_model("person", "Person")
    if not person_model.objects.filter(pk=owner_person_id).exists():
        raise BusinessRuleError.from_code("PERSON_NOT_FOUND")


def _chose_ward(point: Point, ward: Ward, ward_id: Any) -> bool:
    """True when a person chose a ward that the pin does not give."""
    detected = ward_for_point(point.x, point.y)
    return ward_id is not None and (detected is None or detected.pk != ward.pk)


def _check_photo(actor: Any, file_id: Any, current: Any = None) -> None:
    """A garage photo is a picture uploaded as a garage photo, by the person attaching it."""
    if file_id is None or file_id == current:
        return
    photo = File.objects.filter(pk=file_id, purpose=FilePurpose.GARAGE_PHOTO).first()
    if (
        photo is None
        or not photo.mime_type.startswith("image/")
        or photo.uploaded_by_id != getattr(actor, "pk", None)
    ):
        raise BusinessRuleError.from_code("GARAGE_PHOTO_INVALID")


def _clean(kind: str, fields: dict[str, Any]) -> dict[str, Any]:
    unknown = set(fields) - set(FIELDS[kind])
    if unknown:
        raise TypeError(f"unknown {kind} fields: {sorted(unknown)}")
    return dict(fields)


def _garage_address(clean: dict[str, Any], ward: Ward, actor: Any, ref: str) -> dict[str, Any]:
    """R1.3: a garage's chosen area (or "Other" text) and house/road line become the stored
    columns and the display address; the ward stays the pin's ward (decision: the pin decides)."""
    from . import address as geo_address

    if not any(k in clean for k in ("area", "area_other_text", "address_line")):
        return clean
    area = clean.get("area")
    resolved = geo_address.resolve_address(
        area_id=getattr(area, "pk", area),
        area_other_text=clean.get("area_other_text", ""),
        ward_id=ward.pk,
        address_line=clean.get("address_line", ""),
    )
    out = {k: v for k, v in clean.items() if k not in ("area", "area_other_text", "address_line")}
    out.update(
        area=resolved.area,
        area_other_text=resolved.area_other_text,
        address_line=resolved.address_line,
    )
    if resolved.area is not None or resolved.area_other_text or resolved.address_line:
        out["address_bn"] = resolved.text
        out["address_en"] = ", ".join(
            p
            for p in (
                resolved.address_line,
                (resolved.area.name_en or resolved.area.name_bn)
                if resolved.area
                else resolved.area_other_text,
                f"Ward {ward.number}",
            )
            if p
        )
    geo_address.report_if_unlisted(actor=actor, address=resolved, source_ref=ref)
    return out


def create_place(
    *,
    actor: Any,
    kind: str,
    lon: Any,
    lat: Any,
    ward_id: Any = None,
    ward_override_reason: str = "",
    owner_person_id: Any = None,
    request: Any = None,
    by_licence: bool = False,
    **fields: Any,
) -> Any:
    """Make a place of ``kind``.

    A **garage** is created only by a licence (REVISION_X §2 item 6; ADR-X59 point 1), so this
    service refuses a hand-made garage — the rule is not only at the HTTP edge. The two paths
    that carry a licence say so with ``by_licence=True``: the licence module
    (``garage.issue``), which makes the place as the **subject** of the licence it is issuing,
    and the seed's demo places, which the adoption (``geo.licensing_adoption``) gives a licence
    to right after.
    """
    if kind == "garage" and not by_licence:
        raise BusinessRuleError.from_code("GARAGE_CREATION_RETIRED", status=403)
    model = KINDS[kind]
    clean = _clean(kind, fields)
    point = make_point(lon, lat)
    with transaction.atomic():
        ward, extra = resolve_ward(point, ward_id, ward_override_reason)
        extras: dict[str, Any] = {}
        if kind == "garage":
            extras["garage_no"] = numbering.garage_no()
        if kind in OWNER_KINDS:
            # the owner link is what makes the per-NID limit of the kind countable
            # (``person.counters``): a garage and a charging point both have one (X7.1).
            if owner_person_id is not None:
                _check_owner(owner_person_id)
            extras["owner_person_id"] = owner_person_id
        if kind == "garage":
            _check_photo(actor, clean.get("photo_file_id"))
            clean = _garage_address(clean, ward, actor, "garage:new")
        extras["ward_overridden"] = _chose_ward(point, ward, ward_id)
        obj = model(ward=ward, location=point, **clean, **extras)
        obj.stamp(actor)
        obj.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY[kind],
            entity_id=obj.pk,
            after={**_snap(obj, kind), **extra},
            request=request,
        )
    return obj


def update_place(
    *,
    actor: Any,
    obj: Any,
    kind: str,
    lon: Any = None,
    lat: Any = None,
    ward_id: Any = None,
    ward_override_reason: str = "",
    owner_person_id: Any = ...,
    request: Any = None,
    **fields: Any,
) -> Any:
    clean = _clean(kind, fields)
    model = KINDS[kind]
    with transaction.atomic():
        locked = model.objects.select_for_update().select_related("ward").get(pk=obj.pk)
        before = _snap(locked, kind)
        extra: dict[str, Any] = {}
        moved = False
        if lon is not None or lat is not None:
            point = make_point(
                locked.location.x if lon is None else lon, locked.location.y if lat is None else lat
            )
            # a form that sends the same pin back has not moved it: a chosen ward stays (G4-5)
            moved = (
                abs(point.x - locked.location.x) > _SAME_PIN
                or abs(point.y - locked.location.y) > _SAME_PIN
            )
            if moved:
                locked.location = point
        if moved or ward_id is not None:
            ward, extra = resolve_ward(locked.location, ward_id, ward_override_reason)
            locked.ward = ward
            locked.ward_overridden = _chose_ward(locked.location, ward, ward_id)
        if kind == "garage" and "photo_file_id" in clean:
            _check_photo(actor, clean["photo_file_id"], locked.photo_file_id)
        if kind in OWNER_KINDS and owner_person_id is not ...:
            if owner_person_id is not None:
                _check_owner(owner_person_id)
            locked.owner_person_id = owner_person_id
        if kind == "garage":
            clean = _garage_address(clean, locked.ward, actor, f"garage:{locked.pk}")
        for name, value in clean.items():
            setattr(locked, name, value)
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY[kind],
            entity_id=locked.pk,
            before=before,
            after={**_snap(locked, kind), **extra},
            request=request,
        )
    return locked


def set_place_status(
    *, actor: Any, obj: Any, kind: str, status: str, reason: str = "", request: Any = None
) -> Any:
    """Approve, suspend or close. Closing and suspending need a reason; nothing is deleted."""
    status = GarageStatus(status)
    if status in (GarageStatus.SUSPENDED, GarageStatus.CLOSED) and not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        locked = KINDS[kind].objects.select_for_update().get(pk=obj.pk)
        before = {"status": locked.status}
        locked.status = status
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY[kind],
            entity_id=locked.pk,
            before=before,
            after={"status": status.value, "reason": reason.strip()},
            request=request,
        )
    return locked


def licence_valid(valid_to: date | None, on: date) -> bool:
    """True when there is no expiry or it has not passed (helper for later compliance checks)."""
    return valid_to is None or valid_to >= on
