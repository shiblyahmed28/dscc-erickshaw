"""Geography write paths (AGENTS.md hard rule 4). Every change is audited as CONFIG_CHANGE.

Operating-zone boundaries are never edited: they are derived from the active wards of the zone
(ADR-016) and recomputed whenever ward assignment, a ward boundary or a ward's active flag changes.
"""

import re
from collections.abc import Callable, Iterable
from typing import Any

from django.contrib.gis.db.models import Union
from django.contrib.gis.geos import MultiPolygon
from django.db import IntegrityError, transaction

from apps.core import audit, colour, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from . import geometry
from .enums import BoundarySource, WardAssignmentSource
from .geometry import LINES, POLYGONS
from .models import SRID, AdminZone, OpZone, RestrictedRoad, Route, SlowArea, Ward

ZONE_FIELDS = (
    "code",
    "zone_number",
    "area_code_bn",
    "area_code_en",
    "name_bn",
    "name_en",
    "colour_name_bn",
    "colour_name_en",
    "colour_hex",
    "colour_print_code",
    "quota",
    "quota_approval_ref",
    "effective_from",
    "effective_to",
    "is_active",
    "is_sample",
)
WARD_FIELDS = (
    "number",
    "name_bn",
    "name_en",
    "admin_zone_id",
    "op_zone_id",
    "assignment_source",
    "boundary_source",
    "is_active",
)
_BN_LETTER = re.compile(r"^[অ-হ]$")  # one Bengali independent vowel or consonant

# Checks that tell whether an area code is already used (registrations arrive in P3.4)
_area_code_checks: list[Callable[[OpZone], bool]] = []


def register_area_code_check(check: Callable[[OpZone], bool]) -> None:
    _area_code_checks.append(check)


def area_code_in_use(zone: OpZone) -> bool:
    return any(check(zone) for check in _area_code_checks)


def _audit(
    actor: Any, entity: str, obj: Any, before: dict[str, Any] | None, after: dict[str, Any]
) -> None:
    audit.record(
        actor=actor,
        action=AuditAction.CONFIG_CHANGE,
        entity=entity,
        entity_id=obj.pk,
        before=before,
        after=after,
    )


def _snap(obj: Any, fields: Iterable[str]) -> dict[str, Any]:
    return audit.snapshot(obj, fields)  # geometry is never copied into the audit log


# ------------------------------------------------------------------ operating zones


def validate_colour(value: str) -> str:
    """Normalised ``#RRGGBB`` that keeps white text legible and is not a status colour."""
    value = colour.normalise_hex(value)
    if not colour.is_valid_hex(value):
        raise BusinessRuleError.from_code("COLOUR_INVALID")
    if value in colour.STATUS_COLOURS:
        raise BusinessRuleError.from_code("COLOUR_STATUS_CLASH")
    ratio = colour.contrast_ratio(value, "#FFFFFF")
    if ratio < colour.MIN_TEXT_CONTRAST:
        raise BusinessRuleError.from_code(
            "COLOUR_LOW_CONTRAST",
            ratio=f"{ratio:.2f}",
            minimum=colour.MIN_TEXT_CONTRAST,
            data={"ratio": round(ratio, 2), "minimum": colour.MIN_TEXT_CONTRAST},
        )
    return value


def update_op_zone(*, actor: Any, zone: OpZone, changes: dict[str, Any]) -> OpZone:
    allowed = {
        "zone_number",
        "area_code_bn",
        "area_code_en",
        "name_bn",
        "name_en",
        "colour_name_bn",
        "colour_name_en",
        "colour_hex",
        "colour_print_code",
        "quota",
        "quota_approval_ref",
        "effective_from",
        "effective_to",
        "is_active",
    }
    if set(changes) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    with transaction.atomic():
        zone = OpZone.objects.select_for_update().get(pk=zone.pk)
        before = _snap(zone, ZONE_FIELDS)
        if "colour_hex" in changes:
            changes["colour_hex"] = validate_colour(changes["colour_hex"])
        if "quota" in changes:
            quota = changes["quota"]
            if quota is not None and (
                not isinstance(quota, int) or isinstance(quota, bool) or quota < 0
            ):
                raise BusinessRuleError.from_code("QUOTA_INVALID")
            if quota != zone.quota and not str(changes.get("quota_approval_ref", "")).strip():
                raise BusinessRuleError.from_code("QUOTA_NEEDS_APPROVAL")
        if "zone_number" in changes:
            number = changes["zone_number"]
            if number is not None and (
                not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= 99
            ):
                raise BusinessRuleError.from_code("ZONE_NUMBER_INVALID")
        _validate_area_codes(zone, changes)
        if {"effective_from", "effective_to"} <= set(changes) or "effective_to" in changes:
            start = changes.get("effective_from", zone.effective_from)
            end = changes.get("effective_to", zone.effective_to)
            if start and end and end < start:
                raise BusinessRuleError.from_code("VALIDITY_INVALID")
        for field, value in changes.items():
            setattr(zone, field, value)
        zone.is_sample = (
            False if {"colour_hex", "name_bn", "name_en"} & set(changes) else zone.is_sample
        )
        zone.stamp(actor)
        try:
            zone.save()
        except IntegrityError as exc:
            raise ConflictError.from_code("CODE_EXISTS") from exc
        _audit(actor, "geo.op_zone", zone, before, _snap(zone, ZONE_FIELDS))
    return zone


def _validate_area_codes(zone: OpZone, changes: dict[str, Any]) -> None:
    new_bn = changes.get("area_code_bn", zone.area_code_bn)
    new_en = changes.get("area_code_en", zone.area_code_en)
    if not ({"area_code_bn", "area_code_en"} & set(changes)):
        return
    if not _BN_LETTER.match(new_bn) or not new_en.strip() or len(new_en) > 4:
        raise BusinessRuleError.from_code("AREA_CODE_INVALID")
    if (new_bn, new_en) != (zone.area_code_bn, zone.area_code_en) and area_code_in_use(zone):
        raise ConflictError.from_code("AREA_CODE_IN_USE")


def recompute_zone_boundary(zone: OpZone) -> OpZone:
    """``boundary = union of the zone's active ward boundaries`` (derived, never edited)."""
    union = Ward.objects.filter(op_zone=zone, is_active=True, boundary__isnull=False).aggregate(
        u=Union("boundary")
    )["u"]
    OpZone.objects.filter(pk=zone.pk).update(boundary=_union_to_multi(union))
    zone.refresh_from_db(fields=["boundary"])
    return zone


def recompute_admin_zone_boundary(zone: AdminZone) -> AdminZone:
    """``boundary = union of the zone's active ward boundaries`` (informational map layer)."""
    union = Ward.objects.filter(admin_zone=zone, is_active=True, boundary__isnull=False).aggregate(
        u=Union("boundary")
    )["u"]
    AdminZone.objects.filter(pk=zone.pk).update(boundary=_union_to_multi(union))
    zone.refresh_from_db(fields=["boundary"])
    return zone


def rebuild_zone_geometry() -> dict[str, int]:
    """Recompute every colour-zone and administrative-zone boundary from the wards."""
    ops = list(OpZone.objects.all())
    admins = list(AdminZone.objects.all())
    for op in ops:
        recompute_zone_boundary(op)
    for admin in admins:
        recompute_admin_zone_boundary(admin)
    return {"colour_zones": len(ops), "admin_zones": len(admins)}


def _union_to_multi(union: Any) -> Any:
    if union is None or union.empty:
        return None
    parts: list[Any] = []
    stack: list[Any] = [union]
    while stack:
        g = stack.pop()
        if g.geom_type == "Polygon":
            parts.append(g)
        elif g.geom_type in ("MultiPolygon", "GeometryCollection"):
            stack.extend(list(g))
    return MultiPolygon(*parts, srid=SRID) if parts else None


# ------------------------------------------------------------------ wards


def assign_wards(*, actor: Any, zone_id: Any, ward_ids: list[Any]) -> list[Ward]:
    """Move wards to an operating zone in one transaction and recompute every affected boundary."""
    ward_ids = list(dict.fromkeys(str(w) for w in ward_ids))
    with transaction.atomic():
        zone = OpZone.objects.select_for_update().filter(pk=zone_id, is_active=True).first()
        if zone is None:
            raise BusinessRuleError.from_code("ZONE_NOT_FOUND")
        wards = list(
            Ward.objects.select_for_update().select_related("op_zone").filter(pk__in=ward_ids)
        )
        if len(wards) != len(ward_ids):
            raise BusinessRuleError.from_code("WARD_UNKNOWN")
        affected = {zone.pk: zone}
        moved: list[Ward] = []
        for ward in wards:
            if ward.op_zone_id == zone.pk:
                continue
            affected.setdefault(ward.op_zone_id, ward.op_zone)
            before = {"number": ward.number, "op_zone": ward.op_zone.code}
            ward.op_zone = zone
            ward.assignment_source = WardAssignmentSource.MANUAL
            ward.stamp(actor)
            ward.save(update_fields=["op_zone", "assignment_source", "updated_at", "updated_by"])
            _audit(actor, "geo.ward", ward, before, {"number": ward.number, "op_zone": zone.code})
            moved.append(ward)
        if moved:
            for z in affected.values():
                recompute_zone_boundary(z)
    return moved


def update_ward(*, actor: Any, ward: Ward, changes: dict[str, Any]) -> Ward:
    """Names, admin zone, active flag and (GeoJSON) boundary; the operating zone moves only
    through ``assign_wards``."""
    allowed = {"name_bn", "name_en", "admin_zone_id", "is_active", "boundary"}
    if set(changes) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    with transaction.atomic():
        ward = Ward.objects.select_for_update().select_related("op_zone").get(pk=ward.pk)
        before = _snap(ward, WARD_FIELDS)
        geometry_changed = "boundary" in changes
        if geometry_changed:
            geom = changes.pop("boundary")
            ward.boundary = None if geom is None else geometry.to_multi(geom, POLYGONS)
            ward.boundary_source = BoundarySource.OFFICIAL
        admin_zone_id = changes.get("admin_zone_id")
        if (
            admin_zone_id is not None
            and not AdminZone.objects.filter(pk=admin_zone_id, is_active=True).exists()
        ):
            raise BusinessRuleError(
                "ADMIN_ZONE_NOT_FOUND", "প্রশাসনিক অঞ্চল পাওয়া যায়নি।", "Admin zone not found."
            )
        recompute = geometry_changed or (
            "is_active" in changes and changes["is_active"] != ward.is_active
        )
        old_admin_id = ward.admin_zone_id
        for field, value in changes.items():
            setattr(ward, field, value)
        ward.stamp(actor)
        ward.save()
        if recompute:
            recompute_zone_boundary(ward.op_zone)
        if recompute or ward.admin_zone_id != old_admin_id:
            for az in AdminZone.objects.filter(
                pk__in=[a for a in {old_admin_id, ward.admin_zone_id} if a is not None]
            ):
                recompute_admin_zone_boundary(az)
        after = {**_snap(ward, WARD_FIELDS), "boundary_changed": geometry_changed}
        _audit(actor, "geo.ward", ward, before, after)
    return ward


def import_ward_features(
    *,
    actor: Any,
    features: list[dict[str, Any]],
    number_field: str,
    source: str,
    name_bn_field: str | None = None,
    name_en_field: str | None = None,
) -> dict[str, list[int]]:
    """Replace ward boundaries by ward number (ids and zone assignments are kept).

    Returns ``{"updated": [...], "skipped": [...]}``; unknown numbers are skipped because a new
    ward needs an operating zone chosen by a person.
    """
    updated: list[int] = []
    skipped: list[int] = []
    with transaction.atomic():
        zones: dict[Any, OpZone] = {}
        for feature in features:
            props = feature.get("properties") or {}
            try:
                number = int(props[number_field])
            except KeyError, TypeError, ValueError:
                skipped.append(-1)
                continue
            ward = (
                Ward.objects.select_for_update()
                .select_related("op_zone")
                .filter(number=number)
                .first()
            )
            if ward is None:
                skipped.append(number)
                continue
            before = _snap(ward, WARD_FIELDS)
            ward.boundary = geometry.to_multi(feature, POLYGONS, make_valid=True)
            ward.boundary_source = source
            if name_bn_field and props.get(name_bn_field):
                ward.name_bn = str(props[name_bn_field])[:100]
            if name_en_field and props.get(name_en_field):
                ward.name_en = str(props[name_en_field])[:100]
            ward.stamp(actor)
            ward.save()
            zones[ward.op_zone_id] = ward.op_zone
            updated.append(number)
            _audit(
                actor,
                "geo.ward",
                ward,
                before,
                {**_snap(ward, WARD_FIELDS), "boundary_changed": True},
            )
        for zone in zones.values():
            recompute_zone_boundary(zone)
        for admin in AdminZone.objects.filter(wards__number__in=updated).distinct():
            recompute_admin_zone_boundary(admin)
    return {"updated": updated, "skipped": skipped}


# ------------------------------------------------------------------ routes, roads, slow areas


def _check_period(data: dict[str, Any], current: Any = None) -> None:
    start = data.get("valid_from", getattr(current, "valid_from", None))
    end = data.get("valid_to", getattr(current, "valid_to", None))
    if start and end and end < start:
        raise BusinessRuleError.from_code("VALIDITY_INVALID")


def _save_layer(
    *,
    actor: Any,
    model: Any,
    entity: str,
    instance: Any,
    data: dict[str, Any],
    geom_field: str,
    geom_kind: str,
    fields: tuple[str, ...],
    make_valid: bool,
) -> Any:
    data = dict(data)
    _check_period(data, instance)
    with transaction.atomic():
        created = instance is None
        if created:
            instance = model()
            before = None
        else:
            instance = model.objects.select_for_update().get(pk=instance.pk)
            before = _snap(instance, fields)
        geometry_changed = "geometry" in data
        if geometry_changed:
            setattr(
                instance,
                geom_field,
                geometry.to_multi(data.pop("geometry"), geom_kind, make_valid=make_valid),
            )
            instance.boundary_source = BoundarySource.OFFICIAL
        elif created:
            raise BusinessRuleError.from_code("GEOMETRY_TYPE")
        for key, value in data.items():
            setattr(instance, key, value)
        instance.stamp(actor)
        try:
            instance.save()
        except IntegrityError as exc:
            raise ConflictError.from_code("CODE_EXISTS") from exc
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity=entity,
            entity_id=instance.pk,
            before=before,
            after={**_snap(instance, fields), "geometry_changed": geometry_changed},
        )
    return instance


ROUTE_FIELDS = (
    "op_zone_id",
    "code",
    "name_bn",
    "name_en",
    "status",
    "approval_ref",
    "valid_from",
    "valid_to",
    "boundary_source",
    "is_active",
)
ROAD_FIELDS = (
    "name_bn",
    "name_en",
    "reason",
    "authority_ref",
    "valid_from",
    "valid_to",
    "boundary_source",
    "is_active",
)
SLOW_FIELDS = ("name_bn", "name_en", "kind", "speed_limit_kmh", "boundary_source", "is_active")


def save_route(
    *, actor: Any, instance: Route | None, data: dict[str, Any], make_valid: bool = False
) -> Route:
    if (
        "op_zone_id" in data
        and not OpZone.objects.filter(pk=data["op_zone_id"], is_active=True).exists()
    ):
        raise BusinessRuleError.from_code("ZONE_NOT_FOUND")
    return _save_layer(
        actor=actor,
        model=Route,
        entity="geo.route",
        instance=instance,
        data=data,
        geom_field="geom",
        geom_kind=LINES,
        fields=ROUTE_FIELDS,
        make_valid=make_valid,
    )


def save_restricted_road(
    *, actor: Any, instance: RestrictedRoad | None, data: dict[str, Any], make_valid: bool = False
) -> RestrictedRoad:
    return _save_layer(
        actor=actor,
        model=RestrictedRoad,
        entity="geo.restricted_road",
        instance=instance,
        data=data,
        geom_field="geom",
        geom_kind=LINES,
        fields=ROAD_FIELDS,
        make_valid=make_valid,
    )


def save_slow_area(
    *, actor: Any, instance: SlowArea | None, data: dict[str, Any], make_valid: bool = False
) -> SlowArea:
    data = dict(data)
    if instance is None and data.get("speed_limit_kmh") in (None, ""):
        data["speed_limit_kmh"] = rules.int_(
            "SLOW_AREA_SPEED_KMH"
        )  # never hard-coded (hard rule 1)
    return _save_layer(
        actor=actor,
        model=SlowArea,
        entity="geo.slow_area",
        instance=instance,
        data=data,
        geom_field="geom",
        geom_kind=POLYGONS,
        fields=SLOW_FIELDS,
        make_valid=make_valid,
    )


def save_admin_zone(*, actor: Any, instance: AdminZone | None, data: dict[str, Any]) -> AdminZone:
    """Create or update an administrative zone (number, names, active flag). Boundaries are not
    edited here: they stay empty until DSCC supplies them."""
    allowed = {"number", "name_bn", "name_en", "is_active"}
    if set(data) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    fields = ("number", "name_bn", "name_en", "boundary_source", "is_active")
    with transaction.atomic():
        if instance is None:
            zone = AdminZone()
            before = None
        else:
            zone = AdminZone.objects.select_for_update().get(pk=instance.pk)
            before = _snap(zone, fields)
        for key, value in data.items():
            setattr(zone, key, value)
        if "name_bn" in data or "name_en" in data:
            zone.boundary_source = BoundarySource.OFFICIAL  # edited by a person: not a sample
        zone.stamp(actor)
        try:
            zone.save()
        except IntegrityError as exc:
            raise ConflictError.from_code("CODE_EXISTS") from exc
        _audit(actor, "geo.admin_zone", zone, before, _snap(zone, fields))
    return zone
