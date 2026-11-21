# ruff: noqa: F811
"""P5.1: what a scan means (result, zone at the location, restricted-road buffer, idempotency)."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core.models import AuditLog, EventLog
from apps.ops import services
from apps.ops.enums import ScanResult
from apps.ops.models import FieldScan
from apps.ops.tests.conftest import IN_OTHER_ZONE, IN_ZONE, OUTSIDE_DSCC, geo, restricted_road  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

pytestmark = pytest.mark.django_db


def scan(geo, point=IN_ZONE, **kw):
    kw.setdefault("registration", geo["reg"])
    return services.record_scan(actor=geo["world"].actor, lon=point[0], lat=point[1], **kw)


def test_an_eligible_vehicle_in_its_zone_is_ok(geo):
    s = scan(geo)
    assert s.result == ScanResult.OK and s.flags == []
    assert s.op_zone_at_location == geo["zone"] and s.on_restricted_road is False
    assert s.qr_token and s.source == "FIELD_APP"
    assert AuditLog.objects.filter(entity="ops.field_scan", entity_id=str(s.pk)).exists()
    assert EventLog.objects.filter(code="scan.recorded", payload__scan_id=s.pk).exists()


def test_a_scan_in_another_zone_is_out_of_zone(geo):
    s = scan(geo, IN_OTHER_ZONE)
    assert s.result == ScanResult.OUT_OF_ZONE and s.op_zone_at_location == geo["other"]


def test_a_scan_outside_every_zone_is_out_of_zone_with_a_flag(geo):
    s = scan(geo, OUTSIDE_DSCC)
    assert s.result == ScanResult.OUT_OF_ZONE and "OUTSIDE_DSCC" in s.flags
    assert s.op_zone_at_location is None


def test_a_point_on_the_shared_edge_belongs_to_the_first_zone_by_code(geo):
    s = scan(geo, (90.41, 23.705))
    first = min([geo["zone"], geo["other"]], key=lambda z: z.code)
    assert s.op_zone_at_location == first


def test_an_ineligible_vehicle_in_its_zone_is_not_eligible_with_reasons(geo):
    reg = geo["reg"]
    reg.status = "SUSPENDED"
    reg.save()
    s = scan(geo)
    assert s.result == ScanResult.NOT_ELIGIBLE
    assert "NOT_ELIGIBLE:REGISTRATION_NOT_ACTIVE" in s.flags


def test_out_of_zone_beats_not_eligible(geo):
    reg = geo["reg"]
    reg.status = "SUSPENDED"
    reg.save()
    s = scan(geo, IN_OTHER_ZONE)
    assert s.result == ScanResult.OUT_OF_ZONE and any(f.startswith("NOT_ELIGIBLE") for f in s.flags)


def test_unknown_and_revoked_tokens(geo):
    actor = geo["world"].actor
    unknown = services.record_scan(actor=actor, token="nosuchtoken", lon=IN_ZONE[0], lat=IN_ZONE[1])
    assert unknown.result == ScanResult.UNKNOWN_QR and unknown.registration is None
    token = geo["reg"].qr_tokens.get(revoked_at__isnull=True)
    token.revoked_at = timezone.now()
    token.save()
    revoked = services.record_scan(actor=actor, token=token.token, lon=IN_ZONE[0], lat=IN_ZONE[1])
    assert revoked.result == ScanResult.REVOKED_QR and revoked.registration == geo["reg"]


def test_a_scan_without_a_location_is_flagged_and_still_judged(geo):
    s = services.record_scan(actor=geo["world"].actor, registration=geo["reg"])
    assert s.result == ScanResult.OK and "NO_LOCATION" in s.flags and s.location is None


def test_the_restricted_road_buffer_is_twenty_metres(geo, restricted_road):
    on_road = scan(geo, (90.405, 23.702))
    assert on_road.on_restricted_road is True
    # 0.00018 degrees of latitude is about 20 m: just inside, and 0.0003 (33 m) outside
    near = scan(geo, (90.405, 23.70217))
    far = scan(geo, (90.405, 23.7023))
    assert near.on_restricted_road is True and far.on_restricted_road is False
    assert scan(geo, IN_ZONE).on_restricted_road is False


def test_an_expired_restricted_road_does_not_count(geo, restricted_road):
    restricted_road.valid_to = timezone.localdate() - timedelta(days=1)
    restricted_road.save()
    assert scan(geo, (90.405, 23.702)).on_restricted_road is False
    restricted_road.valid_to = None
    restricted_road.is_active = False
    restricted_road.save()
    assert scan(geo, (90.405, 23.702)).on_restricted_road is False


def test_recording_twice_with_the_same_client_uuid_keeps_one_row(geo):
    cid = uuid.uuid4()
    a = scan(geo, client_uuid=cid)
    b = scan(geo, client_uuid=str(cid))
    assert a.pk == b.pk and FieldScan.objects.count() == 1
    assert EventLog.objects.filter(code="scan.recorded").count() == 1


def test_the_latest_scan_of_a_registration_is_kept_for_the_reports(geo):
    from apps.ops.models import RegistrationLastSeen

    earlier = timezone.now() - timedelta(hours=3)
    scan(geo, IN_OTHER_ZONE)  # now, OUT_OF_ZONE
    assert (
        RegistrationLastSeen.objects.get(registration=geo["reg"]).result == ScanResult.OUT_OF_ZONE
    )
    scan(geo, IN_ZONE, scanned_at=earlier)  # an offline scan arriving late does not go backwards
    seen = RegistrationLastSeen.objects.get(registration=geo["reg"])
    assert seen.result == ScanResult.OUT_OF_ZONE
    scan(geo, IN_ZONE)  # newer: OK
    assert RegistrationLastSeen.objects.get(registration=geo["reg"]).result == ScanResult.OK
    assert RegistrationLastSeen.objects.count() == 1


def test_a_scan_is_judged_on_dhakas_day_not_utcs(geo):
    """18:30 UTC is already the next day in Dhaka: a registration that starts that day is valid."""
    from datetime import UTC, date, datetime

    import time_machine

    from apps.compliance.models import FitnessCertificate

    reg = geo["reg"]
    reg.valid_from, reg.valid_until = date(2026, 11, 22), date(2030, 1, 1)
    reg.save()
    FitnessCertificate.objects.filter(vehicle=reg.vehicle).update(
        issued_on=date(2026, 11, 1), valid_until=date(2027, 10, 31)
    )
    with time_machine.travel(datetime(2026, 11, 21, 18, 30, tzinfo=UTC), tick=False):
        assert scan(geo).result == ScanResult.OK
