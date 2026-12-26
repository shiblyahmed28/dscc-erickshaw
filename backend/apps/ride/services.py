"""Writes of the ride module (RD1.1): tariff versions, landmarks, service areas, fare quotes."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.contrib.gis.geos import Point
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.core import audit, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.geo import geometry
from apps.geo.models import SRID, OpZone

from . import fares, routing, selectors
from .enums import TariffStatus
from .models import Place, Quote, ServiceArea, Tariff

TARIFF_FIELDS = (
    "effective_from",
    "base_fare",
    "base_km",
    "per_km",
    "per_wait_min",
    "free_wait_min",
    "min_fare",
    "booking_fee",
    "prebook_fee",
    "night_start",
    "night_end",
    "night_multiplier",
    "zone_multiplier",
    "rounding",
    "cancel_fee_after_arrival",
    "note",
)
_TARIFF_SNAP = (*TARIFF_FIELDS, "version_no", "status", "approved_by_id", "approved_at")
_PLACE_SNAP = ("name_bn", "name_en", "zone_id", "sort", "is_active")
_AREA_SNAP = ("code", "name_bn", "name_en", "is_active")
MULTIPLIER_MIN, MULTIPLIER_MAX = Decimal("0.5"), Decimal("5")  # a slip of the keyboard, not a rule


def _snap(tariff: Tariff) -> dict[str, Any]:
    return audit.snapshot(tariff, _TARIFF_SNAP)


# ------------------------------------------------------------------ tariff
def zone_multipliers(value: Any) -> dict[str, str]:
    """{zone code: multiplier} with known zones and sensible numbers; a multiplier of 1 is left
    out."""
    if not isinstance(value, dict):
        raise BusinessRuleError.from_code("RIDE_ZONE_MULTIPLIER_INVALID")
    known = set(OpZone.objects.values_list("code", flat=True))
    out: dict[str, str] = {}
    for code, raw in value.items():
        try:
            number = Decimal(str(raw))
        except InvalidOperation:
            raise BusinessRuleError.from_code("RIDE_ZONE_MULTIPLIER_INVALID") from None
        if code not in known or not number.is_finite():
            raise BusinessRuleError.from_code("RIDE_ZONE_MULTIPLIER_INVALID")
        if not MULTIPLIER_MIN <= number <= MULTIPLIER_MAX:
            raise BusinessRuleError.from_code("RIDE_ZONE_MULTIPLIER_INVALID")
        if number != 1:
            out[code] = str(number.quantize(Decimal("0.01")))
    return out


def _assign(tariff: Tariff, fields: dict[str, Any]) -> None:
    unknown = set(fields) - set(TARIFF_FIELDS)
    if unknown:
        raise TypeError(f"unknown tariff fields: {sorted(unknown)}")
    if "zone_multiplier" in fields:
        fields = {**fields, "zone_multiplier": zone_multipliers(fields["zone_multiplier"])}
    for name, value in fields.items():
        setattr(tariff, name, value)


def _lock(tariff_id: Any) -> Tariff:
    return Tariff.objects.select_for_update().get(pk=tariff_id)


def _need_draft(tariff: Tariff) -> None:
    if tariff.status != TariffStatus.DRAFT:
        raise BusinessRuleError.from_code("RIDE_TARIFF_NOT_DRAFT")


@transaction.atomic
def create_tariff(*, actor: Any, request: Any = None, **fields: Any) -> Tariff:
    # one number at a time: a row lock would not do (the waiter would see the old newest row)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["ride.tariff"])
    last = Tariff.objects.order_by("-version_no").first()
    tariff = Tariff(version_no=(last.version_no if last else 0) + 1)
    _assign(tariff, fields)
    tariff.stamp(actor)
    tariff.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="ride.tariff",
        entity_id=tariff.pk,
        after=_snap(tariff),
        request=request,
    )
    return tariff


@transaction.atomic
def update_tariff(*, actor: Any, tariff_id: Any, request: Any = None, **fields: Any) -> Tariff:
    tariff = _lock(tariff_id)
    _need_draft(tariff)
    before = _snap(tariff)
    _assign(tariff, fields)
    tariff.stamp(actor)
    tariff.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="ride.tariff",
        entity_id=tariff.pk,
        before=before,
        after=_snap(tariff),
        request=request,
    )
    return tariff


@transaction.atomic
def approve_tariff(*, actor: Any, tariff_id: Any, seen: datetime, request: Any = None) -> Tariff:
    """The draft becomes a version in force from its start. A start in the past becomes now: a
    fare is never changed backwards. With RIDE_TARIFF_TWO_PERSON whoever wrote or last changed the
    draft cannot approve it. ``seen`` is the ``updated_at`` of the numbers on the approver's
    screen: a draft changed since is refused, so nobody approves what they did not read."""
    tariff = _lock(tariff_id)
    _need_draft(tariff)
    if tariff.updated_at != seen:
        raise ConflictError.from_code("RIDE_TARIFF_CHANGED")
    if settings_store.get_value("RIDE_TARIFF_TWO_PERSON") and actor.pk in {
        tariff.created_by_id,
        tariff.updated_by_id,
    }:
        raise BusinessRuleError.from_code("RIDE_TARIFF_SECOND_PERSON")
    before = _snap(tariff)
    now = timezone.now()
    tariff.effective_from = max(tariff.effective_from, now)
    tariff.status = TariffStatus.APPROVED
    tariff.approved_by = actor
    tariff.approved_at = now
    try:
        with transaction.atomic():
            tariff.save()  # not stamped: ``updated_by`` stays the person who wrote it
    except IntegrityError:
        raise BusinessRuleError.from_code("RIDE_TARIFF_SAME_START") from None
    audit.record(
        actor=actor,
        action=AuditAction.APPROVE,
        entity="ride.tariff",
        entity_id=tariff.pk,
        before=before,
        after=_snap(tariff),
        request=request,
    )
    return tariff


@transaction.atomic
def retire_tariff(*, actor: Any, tariff_id: Any, request: Any = None) -> Tariff:
    """Put aside a draft, or an approved version that has not started. The one in force is
    replaced by a newer version, never taken away."""
    tariff = _lock(tariff_id)
    started = tariff.status == TariffStatus.APPROVED and tariff.effective_from <= timezone.now()
    if tariff.status == TariffStatus.RETIRED or started:
        raise BusinessRuleError.from_code("RIDE_TARIFF_CANNOT_RETIRE")
    before = _snap(tariff)
    tariff.status = TariffStatus.RETIRED
    tariff.save(update_fields=["status", "updated_at"])
    audit.record(
        actor=actor,
        action=AuditAction.CANCEL,
        entity="ride.tariff",
        entity_id=tariff.pk,
        before=before,
        after=_snap(tariff),
        request=request,
    )
    return tariff


# ------------------------------------------------------------------ places and areas
def make_point(lon: Any, lat: Any) -> Point:
    """A point with possible coordinates. Whether rides go there is the service areas' answer."""
    try:
        x, y = float(lon), float(lat)
    except TypeError, ValueError:
        raise BusinessRuleError.from_code("LOCATION_INVALID") from None
    if not (math.isfinite(x) and math.isfinite(y) and -180 <= x <= 180 and -90 <= y <= 90):
        raise BusinessRuleError.from_code("LOCATION_INVALID")
    return Point(x, y, srid=SRID)


def _place_snap(place: Place) -> dict[str, Any]:
    return {
        **audit.snapshot(place, _PLACE_SNAP),
        "location": [place.location.x, place.location.y],
    }


@transaction.atomic
def save_place(
    *,
    actor: Any,
    place: Place | None = None,
    lon: Any = None,
    lat: Any = None,
    request: Any = None,
    **fields: Any,
) -> Place:
    """Create a landmark or change one; its zone follows its point."""
    adding = place is None
    place = Place() if place is None else Place.objects.select_for_update().get(pk=place.pk)
    before = None if adding else _place_snap(place)
    for name in ("name_bn", "name_en", "sort", "is_active"):
        if name in fields:
            setattr(place, name, fields[name])
    if adding or lon is not None or lat is not None:
        place.location = make_point(lon, lat)
        geometry.check_bbox(place.location)
        place.zone = selectors.zone_of(place.location)
    place.stamp(actor)
    try:
        with transaction.atomic():
            place.save()
    except IntegrityError:
        raise BusinessRuleError.from_code("RIDE_PLACE_NAME_TAKEN") from None
    audit.record(
        actor=actor,
        action=AuditAction.CREATE if adding else AuditAction.UPDATE,
        entity="ride.place",
        entity_id=place.pk,
        before=before,
        after=_place_snap(place),
        request=request,
    )
    return place


@transaction.atomic
def save_area(
    *,
    actor: Any,
    area: ServiceArea | None = None,
    boundary: Any = None,
    request: Any = None,
    **fields: Any,
) -> ServiceArea:
    """Create a service area or change one. ``boundary`` is GeoJSON."""
    adding = area is None
    area = (
        ServiceArea() if area is None else ServiceArea.objects.select_for_update().get(pk=area.pk)
    )
    before = None if adding else audit.snapshot(area, _AREA_SNAP)
    for name in ("code", "name_bn", "name_en", "is_active"):
        if name in fields:
            setattr(area, name, fields[name])
    if adding or boundary is not None:
        area.boundary = geometry.to_multi(boundary, geometry.POLYGONS, make_valid=True)
    area.stamp(actor)
    try:
        with transaction.atomic():
            area.save()
    except IntegrityError:
        raise BusinessRuleError.from_code("RIDE_AREA_CODE_TAKEN") from None
    after = audit.snapshot(area, _AREA_SNAP)
    if boundary is not None:
        after["boundary_changed"] = True
    audit.record(
        actor=actor,
        action=AuditAction.CREATE if adding else AuditAction.UPDATE,
        entity="ride.service_area",
        entity_id=area.pk,
        before=before,
        after=after,
        request=request,
    )
    return area


# ------------------------------------------------------------------ fares
@dataclass(frozen=True)
class Priced:
    """A fare with everything it came from; stored as a ``Quote`` or only shown."""

    tariff: Tariff
    pickup: Point
    drop: Point
    zone: OpZone | None
    when: datetime
    way: routing.Distance
    fare: fares.Fare


def price(
    pickup: Point,
    drop: Point,
    *,
    when: datetime | None = None,
    prebook: bool = False,
    tariff: Tariff | None = None,
) -> Priced:
    """The fare between two points at a time (now by default), or a plain refusal. ``tariff``
    tries out a draft."""
    when = when or timezone.now()
    tariff = tariff or selectors.tariff_at(when)
    if tariff is None:
        raise BusinessRuleError.from_code("RIDE_NO_TARIFF")
    start, end = (pickup.x, pickup.y), (drop.x, drop.y)
    straight = routing.straight_line_m(start, end)
    if straight < 1:
        raise BusinessRuleError.from_code("RIDE_SAME_PLACE")
    if not selectors.in_service(pickup):
        raise BusinessRuleError.from_code("RIDE_PICKUP_OUTSIDE")
    if not selectors.in_service(drop):
        raise BusinessRuleError.from_code("RIDE_DROP_OUTSIDE")
    max_km = int(settings_store.get_value("RIDE_MAX_KM"))
    if straight > max_km * 1000:  # no need to ask the routing server
        raise BusinessRuleError.from_code("RIDE_TOO_FAR", km=max_km)
    way = routing.distance(start, end)
    if way.distance_m > max_km * 1000:
        raise BusinessRuleError.from_code("RIDE_TOO_FAR", km=max_km)
    min_m = int(settings_store.get_value("RIDE_MIN_M"))
    if way.distance_m < min_m:
        raise BusinessRuleError.from_code("RIDE_TOO_NEAR", metres=min_m)
    zone = selectors.zone_of(pickup)
    fare = fares.quote(
        tariff,
        distance_m=way.distance_m,
        when=when,
        zone_code=zone.code if zone else None,
        prebook=prebook,
    )
    return Priced(tariff, pickup, drop, zone, when, way, fare)


def _check_party(party_size: int) -> None:
    most = int(settings_store.get_value("RIDE_MAX_PARTY"))
    if not 1 <= party_size <= most:
        raise BusinessRuleError.from_code("RIDE_PARTY_TOO_BIG", people=most)


def _check_pickup_time(when: datetime | None, now: datetime) -> datetime:
    """A pre-booking names a time between RIDE_PREBOOK_MIN_MIN and RIDE_PREBOOK_MAX_DAYS ahead."""
    minutes = int(settings_store.get_value("RIDE_PREBOOK_MIN_MIN"))
    days = int(settings_store.get_value("RIDE_PREBOOK_MAX_DAYS"))
    if when is None or not (now + timedelta(minutes=minutes) <= when <= now + timedelta(days=days)):
        raise BusinessRuleError.from_code("RIDE_PREBOOK_TIME", minutes=minutes, days=days)
    return when


def make_quote(
    *,
    pickup: Point,
    drop: Point,
    when: datetime | None = None,
    party_size: int = 1,
    prebook: bool = False,
    account_id: UUID | None = None,
) -> Quote:
    """Work out a fare for a person of the app and keep it for RIDE_QUOTE_TTL_S seconds.
    Not in a transaction: one row is written, and the routing server may take its time."""
    if not selectors.ride_enabled():
        raise BusinessRuleError.from_code("RIDE_OFF")
    _check_party(party_size)
    now = timezone.now()
    at = _check_pickup_time(when, now) if prebook else now
    priced = price(pickup, drop, when=at, prebook=prebook)
    ttl = int(settings_store.get_value("RIDE_QUOTE_TTL_S"))
    return Quote.objects.create(
        tariff=priced.tariff,
        pickup=pickup,
        drop=drop,
        pickup_zone=priced.zone,
        pickup_at=at,
        party_size=party_size,
        prebook=prebook,
        distance_m=priced.way.distance_m,
        duration_s=priced.way.duration_s,
        approximate=priced.way.approximate,
        breakdown=priced.fare.as_dict(),
        fare=priced.fare.fare,
        expires_at=now + timedelta(seconds=ttl),
        created_for=account_id,
    )
