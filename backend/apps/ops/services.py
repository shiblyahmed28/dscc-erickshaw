"""Recording a field scan (P5.1). The scanning screens and API are P6.1; this is the one place
that decides what a scan means, so every later caller gets the same answer."""

import uuid
from datetime import datetime
from typing import Any

from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.compliance import eligibility
from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.fleet.models import QrToken, Registration
from apps.geo import selectors as geo_selectors
from apps.geo.models import RestrictedRoad

from .enums import ScanResult, ScanSource
from .models import SRID, FieldScan, RegistrationLastSeen

# How close a scan must be to a restricted road to count as "on" it. A measuring tolerance of the
# system (GPS accuracy), not a Gazette value.
RESTRICTED_ROAD_BUFFER_M = 20


def on_restricted_road(lon: float, lat: float, on: datetime | None = None) -> bool:
    """Is the point within ``RESTRICTED_ROAD_BUFFER_M`` metres of an active restricted road?"""
    day = timezone.localtime(on or timezone.now()).date()  # Dhaka's day, not UTC's
    qs = RestrictedRoad.objects.filter(is_active=True).filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=day),
        Q(valid_to__isnull=True) | Q(valid_to__gte=day),
    )
    return qs.extra(
        where=[
            "ST_DWithin(geo_restrictedroad.geom::geography, "
            "ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)"
        ],
        params=[lon, lat, RESTRICTED_ROAD_BUFFER_M],
    ).exists()


def classify(
    registration: Registration | None,
    token: QrToken | None,
    zone_id_at_location: Any,
    has_location: bool,
    on: datetime,
) -> tuple[str, list[str]]:
    """The scan result and its flags. Precedence: unknown or revoked QR, then out of zone (so an
    ineligible vehicle out of its zone still counts as operating outside it), then not
    eligible, then OK."""
    flags: list[str] = []
    if registration is None:
        return ScanResult.UNKNOWN_QR, flags
    if token is not None and token.revoked_at is not None:
        return ScanResult.REVOKED_QR, flags
    verdict = eligibility.eligibility(registration, on=timezone.localtime(on).date())
    if not verdict.eligible:
        flags.extend(f"NOT_ELIGIBLE:{r}" for r in verdict.reasons)
    if not has_location:
        flags.append("NO_LOCATION")
    else:
        if zone_id_at_location is None:
            flags.append("OUTSIDE_DSCC")
            return ScanResult.OUT_OF_ZONE, flags
        if zone_id_at_location != registration.op_zone_id:
            return ScanResult.OUT_OF_ZONE, flags
    if not verdict.eligible:
        return ScanResult.NOT_ELIGIBLE, flags
    return ScanResult.OK, flags


def record_scan(
    *,
    actor: Any,
    token: str | None = None,
    registration: Registration | None = None,
    lon: float | None = None,
    lat: float | None = None,
    scanned_at: datetime | None = None,
    client_uuid: Any = None,
    source: str = ScanSource.FIELD_APP,
    accuracy_m: Any = None,
    note: str = "",
) -> FieldScan:
    """Store one scan with its computed result. Idempotent by ``client_uuid`` (an offline app
    that retries gets the first row back). ``token`` is the printed QR token; a registration may
    be given instead (checkpoint readers, tests)."""
    cid = uuid.UUID(str(client_uuid)) if client_uuid else uuid.uuid4()
    existing = FieldScan.objects.filter(client_uuid=cid).first()
    if existing is not None:
        return existing
    when = scanned_at or timezone.now()
    qr = None
    if token:
        qr = (
            QrToken.objects.select_related("registration")
            .filter(token=token, registration__isnull=False)
            .first()
        )
        registration = qr.registration if qr else registration
    elif registration is not None:
        qr = registration.qr_tokens.order_by("-issued_at").first()
    has_location = lon is not None and lat is not None
    point = Point(lon, lat, srid=SRID) if has_location else None
    zone = geo_selectors.zone_for_point(lon, lat) if has_location else None  # type: ignore[arg-type]
    result, flags = classify(registration, qr, zone.pk if zone else None, has_location, when)
    restricted = on_restricted_road(lon, lat, when) if has_location else False  # type: ignore[arg-type]
    with transaction.atomic():
        scan = FieldScan.objects.create(
            registration=registration,
            qr_token=(token or (qr.token if qr else ""))[:32],
            scanned_by=actor if getattr(actor, "pk", None) else None,
            source=source,
            scanned_at=when,
            location=point,
            op_zone_at_location=zone,
            on_restricted_road=restricted,
            accuracy_m=accuracy_m,
            result=result,
            flags=flags,
            note=note,
            client_uuid=cid,
        )
        if registration is not None:
            seen, _ = RegistrationLastSeen.objects.select_for_update().get_or_create(
                registration=registration, defaults={"scanned_at": when, "result": result}
            )
            if seen.scanned_at < when:  # an offline scan arriving late never goes backwards
                seen.scanned_at, seen.result = when, result
                seen.save(update_fields=["scanned_at", "result"])
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="ops.field_scan",
            entity_id=scan.pk,
            after={
                "result": result,
                "registration": registration.registration_no if registration else None,
                "on_restricted_road": restricted,
            },
        )
        events.emit(
            "scan.recorded",
            payload={
                "scan_id": scan.pk,
                "registration_id": registration.pk if registration else None,
                "result": result,
                "on_restricted_road": restricted,
            },
            actor=actor,
        )
    return scan
