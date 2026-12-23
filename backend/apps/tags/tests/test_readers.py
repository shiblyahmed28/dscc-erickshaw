# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.4: the UHF reader gateway: the signed ingest, the rules on each read and the watch list."""

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.enforcement import services as enforcement
from apps.enforcement.enums import SubjectType
from apps.enforcement.tests.test_enforcement import officer
from apps.fleet.models import Registration
from apps.geo.models import OpZone
from apps.iam.enums import ScopeType
from apps.iam.models import Organisation
from apps.police.models import PoliceDivision
from apps.tags import plates, readers, services, simulator, watch
from apps.tags.enums import BoundType, ReaderKind, TagKind, WatchRule, WatchStatus
from apps.tags.models import Reader, ReaderBatch, ReaderRead, Tag, WatchEvent
from apps.tags.tests.test_plates import arrive, desk, issued, tags  # noqa: F401  (fixtures)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401  (fixtures)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from integrations.readers import GenericHttpAdapter, ReaderPayloadError, sign

pytestmark = pytest.mark.django_db
URL = "/api/v1/tags/reads/"
NOW = timezone.now


@pytest.fixture(autouse=True)
def seeds(db, masters):
    for command in (
        "seed_rules",
        "seed_fees",
        "seed_police",
        "seed_offences",
        "seed_templates",
        "seed_settings",
        "seed_checklist",
        "seed_inspection_centres",
    ):
        call_command(command, verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def set_setting(key, value):
    definition = settings_registry.get_def(key)
    assert definition is not None
    settings_store.save_current(key, value, group=definition.group)


@pytest.fixture
def police_org(db):
    org = Organisation.objects.filter(kind="POLICE").first()
    return org or Organisation.objects.create(
        code="POLICE-X134", kind="POLICE", name_bn="পুলিশ", name_en="Police"
    )


def make_reader(actor, org, code="gate-1", kind=ReaderKind.HANDHELD, lat=None, lon=None, **extra):
    reader, secret = readers.create_reader(
        actor=actor,
        code=code,
        name=f"Reader {code}",
        kind=kind,
        organisation=org,
        latitude=lat,
        longitude=lon,
        **extra,
    )
    return reader, secret


@pytest.fixture
def reader(desk, police_org):
    return make_reader(desk, police_org)[0]


@pytest.fixture
def plated(issued, desk, tags):
    """A registration with its plate tags bound, and the UHF plate tag."""
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    return Tag.objects.get(pk=order.uhf_tag_id)


def send(reader, *items, now=None):
    response = simulator.send(reader, list(items), now=now)
    return response


def item(tag, **kw):
    kw.setdefault("at", NOW() - timedelta(seconds=30))
    return simulator.read_item(tag, **kw)


def events(rule=None):
    qs = WatchEvent.objects.all()
    return qs.filter(rule=rule) if rule else qs


def only_rule(rule):
    """Switch every read rule off but ``rule`` (a test of one rule must not see the others)."""
    for key in (
        "READ_RULE_TAG",
        "READ_RULE_REGISTRATION",
        "READ_RULE_FITNESS",
        "READ_RULE_FINES",
        "READ_RULE_MOVED_PLATE",
        "READ_RULE_CLONE",
    ):
        set_setting(key, key == rule)


# ------------------------------------------------------------------ the adapter and the signature


def test_the_adapter_signature_covers_the_id_the_time_and_every_byte_of_the_body():
    body = b'{"reads":[{"tid":"E2AA"}]}'
    good = sign("secret", "r1", 100, body)
    assert good != sign("other", "r1", 100, body)
    assert good != sign("secret", "r2", 100, body)
    assert good != sign("secret", "r1", 101, body)
    assert good != sign("secret", "r1", 100, body + b" ")


def test_the_adapter_refuses_a_body_that_is_not_reads_or_is_too_big():
    adapter = GenericHttpAdapter()
    for bad in (b"not json", b"[]", b'{"reads":[]}', b'{"reads":[{"rssi":1}]}'):
        with pytest.raises(ReaderPayloadError):
            adapter.parse(bad, max_reads=10)
    many = json.dumps({"reads": [{"tid": f"E2{i:02d}"} for i in range(5)]}).encode()
    with pytest.raises(ReaderPayloadError) as e:
        adapter.parse(many, max_reads=3)
    assert e.value.code == "READER_BATCH_TOO_BIG"


# ------------------------------------------------------------------ the registry


def test_a_reader_is_made_with_one_credential_that_is_kept_encrypted(desk, police_org):
    reader, secret = make_reader(desk, police_org, "depot-1", ReaderKind.FIXED, "23.71", "90.40")
    assert len(secret) >= 40 and secret.encode() not in bytes(reader.secret_enc)
    assert readers.secret_of(reader) == secret
    assert (reader.latitude, reader.longitude) == (Decimal("23.710000"), Decimal("90.400000"))
    audit = AuditLog.objects.filter(entity="tags.reader", entity_id=str(reader.pk))
    assert audit.count() == 1 and secret not in json.dumps(audit.first().after)  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"code": "x"}, "READER_CODE_INVALID"),
        ({"code": "has space"}, "READER_CODE_INVALID"),
        ({"kind": ReaderKind.FIXED}, "READER_PIN_REQUIRED"),
        ({"lat": "95", "lon": "10"}, "READER_PIN_INVALID"),
        ({"lat": "23.7"}, "READER_PIN_INVALID"),
    ],
)
def test_a_reader_with_a_bad_code_or_position_is_refused(desk, police_org, kwargs, code):
    args = {"code": "ok-1", "kind": ReaderKind.HANDHELD, **kwargs}
    with pytest.raises(BusinessRuleError) as e:
        make_reader(desk, police_org, **args)
    assert e.value.code == code


def test_a_reader_code_is_unique_and_the_owner_is_the_corporation_or_the_police(desk, police_org):
    make_reader(desk, police_org, "dup-1")
    with pytest.raises(BusinessRuleError) as e:
        make_reader(desk, police_org, "DUP-1")
    assert e.value.code == "READER_CODE_TAKEN"
    maker = Organisation.objects.filter(kind="MANUFACTURER").first() or Organisation.objects.create(
        code="MFR-X134", kind="MANUFACTURER", name_bn="প্র", name_en="Maker"
    )
    with pytest.raises(BusinessRuleError) as e2:
        make_reader(desk, maker, "maker-1")
    assert e2.value.code == "READER_ORG_INVALID"


# ------------------------------------------------------------------ authentication and replay


def test_a_signed_request_is_accepted_and_the_answer_holds_counts_only(reader, plated):
    response = send(reader, item(plated))
    assert response.status_code == 202
    assert set(response.data) == {"received", "stored", "duplicates", "hits"}
    assert ReaderRead.objects.filter(reader=reader).count() == 1


def post_signed(reader, items, *, now=None, secret=None, headers=None, body=None, tamper=None):
    """``body`` replaces the body and is signed; ``tamper`` replaces it **after** signing."""
    body_bytes, signed = simulator.signed_request(reader, items, now=now)
    if body is not None:
        body_bytes = body
        secret = secret or readers.secret_of(reader)
    if secret is not None:
        signed["X-Reader-Signature"] = sign(
            secret, reader.code, signed["X-Reader-Timestamp"], body_bytes
        )
    if tamper is not None:
        body_bytes = tamper
    signed.update(headers or {})
    client = APIClient()
    extra: dict[str, Any] = {
        "HTTP_" + k.upper().replace("-", "_"): v for k, v in signed.items() if v is not None
    }
    return client.post(URL, data=body_bytes, content_type="application/json", **extra)


def test_a_wrong_key_a_changed_body_and_a_missing_signature_look_the_same(reader, plated):
    items = [item(plated)]
    wrong_key = post_signed(reader, items, secret="not-the-credential")
    changed = post_signed(reader, items, tamper=b'{"reads":[{"tid":"E2FF"}]}')
    missing = post_signed(reader, items, headers={"X-Reader-Signature": None})
    unknown = post_signed(reader, items, headers={"X-Reader-Id": "nobody-here"})
    for r in (wrong_key, changed, missing, unknown):
        assert r.status_code == 401
        assert r.json()["code"] == "READER_AUTH_FAILED"
    assert not ReaderRead.objects.exists()


def test_a_request_older_than_sixty_seconds_is_refused_only_after_the_signature_checks(
    reader, plated
):
    old = NOW() - timedelta(seconds=120)
    stale = post_signed(reader, [item(plated)], now=old)
    assert stale.status_code == 401 and stale.json()["code"] == "READER_TIMESTAMP_OLD"
    # a stranger with a stale time learns nothing: the signature fails first
    stranger = post_signed(reader, [item(plated)], now=old, secret="guess")
    assert stranger.json()["code"] == "READER_AUTH_FAILED"
    ahead = post_signed(reader, [item(plated)], now=NOW() + timedelta(seconds=120))
    assert ahead.json()["code"] == "READER_TIMESTAMP_OLD"
    fresh = post_signed(reader, [item(plated)], now=NOW() - timedelta(seconds=30))
    assert fresh.status_code == 202


def test_the_same_signed_request_sent_twice_creates_nothing_twice(reader, plated):
    items = [item(plated)]
    stamp = NOW()
    first = post_signed(reader, items, now=stamp)
    again = post_signed(reader, items, now=stamp)
    assert first.status_code == 202
    assert again.status_code == 409 and again.json()["code"] == "READER_REPLAYED"
    assert ReaderBatch.objects.count() == 1 and ReaderRead.objects.count() == 1


def test_a_disabled_reader_and_a_rotated_credential_stop_working(reader, plated, desk):
    old_secret = readers.secret_of(reader)
    _, new_secret = readers.rotate_credential(actor=desk, reader=reader)
    assert new_secret != old_secret
    reader.refresh_from_db()
    assert post_signed(reader, [item(plated)], secret=old_secret).status_code == 401
    assert post_signed(reader, [item(plated)]).status_code == 202
    readers.set_status(actor=desk, reader=reader, status="DISABLED")
    reader.refresh_from_db()
    assert post_signed(reader, [item(plated, at=NOW() - timedelta(minutes=5))]).status_code == 401
    readers.set_status(actor=desk, reader=reader, status="ACTIVE")
    reader.refresh_from_db()
    assert post_signed(reader, [item(plated, at=NOW() - timedelta(minutes=9))]).status_code == 202


def test_a_reader_over_its_rate_is_told_to_slow_down(reader, plated):
    set_setting("READER_RATE_PER_MINUTE", 2)
    # the limit counts per clock minute: pin the clock mid-minute so the three calls cannot straddle
    # a boundary (B-021: the test failed once in a slow parallel run)
    middle = timezone.now().replace(second=30, microsecond=0)
    with time_machine.travel(middle, tick=False):
        codes = [
            post_signed(reader, [item(plated, at=NOW() - timedelta(minutes=i + 1))]).status_code
            for i in range(3)
        ]
    assert codes == [202, 202, 429]


def test_a_bad_body_and_a_too_big_batch_are_refused(reader, plated):
    set_setting("READER_MAX_BATCH", 2)
    bad = post_signed(reader, [], body=b"nonsense")
    assert bad.status_code == 400 and bad.json()["code"] == "READER_PAYLOAD_BAD"
    big = post_signed(reader, [item(plated)] * 3)
    assert big.status_code == 400 and big.json()["code"] == "READER_BATCH_TOO_BIG"


# ------------------------------------------------------------------ what a read is


def test_a_read_that_answers_its_challenge_is_authenticated_and_one_that_does_not_is_not(
    reader, plated
):
    send(reader, item(plated))
    send(reader, item(plated, bad="no_tam", at=NOW() - timedelta(minutes=2)))
    only_seen, proven = ReaderRead.objects.order_by("read_at")  # the 2-minute-old one is first
    assert proven.authenticated and proven.outcome == "PASS"
    assert not only_seen.authenticated and only_seen.outcome == "IDENTIFIED"
    assert proven.registration_id == plated.bound_id


def test_the_same_tag_read_again_at_one_reader_inside_the_debounce_is_a_repeat(reader, plated):
    at = NOW() - timedelta(seconds=30)
    send(reader, item(plated, at=at), item(plated, at=at + timedelta(seconds=3)))
    assert ReaderRead.objects.count() == 1
    assert ReaderBatch.objects.get().duplicates == 1


def test_a_read_in_the_future_is_stored_as_now(reader, plated):
    send(reader, item(plated, at=NOW() + timedelta(hours=3)))
    assert ReaderRead.objects.get().read_at <= NOW()


# ------------------------------------------------------------------ the rules


def test_a_clean_registration_raises_nothing_when_its_rules_are_off(reader, plated, issued):
    for key in ("READ_RULE_FITNESS",):
        set_setting(key, False)
    send(reader, item(plated))
    assert not events().exists()


def test_a_blocked_plate_tag_and_a_failed_proof_and_an_unknown_tag_each_raise_their_rule(
    reader, plated, desk
):
    only_rule("READ_RULE_TAG")
    send(reader, item(plated, bad="wrong_answer"))
    assert events(WatchRule.TAG_FAKE).count() == 1
    send(reader, item(plated, bad="unknown", at=NOW() - timedelta(minutes=3)))
    unknown = events(WatchRule.TAG_UNKNOWN).get()
    assert unknown.registration_id is None and unknown.uid
    services.block(actor=desk, tag=plated, reason="lost plate")
    send(reader, item(plated, bad="no_tam", at=NOW() - timedelta(minutes=5)))
    assert events(WatchRule.TAG_BLOCKED).count() == 1


def test_an_epc_that_is_not_ours_is_ignored_and_an_empty_prefix_flags_every_unknown(reader):
    only_rule("READ_RULE_TAG")
    shop = {"tid": "E2000000AAAABBBBCCCCDDDD", "epc": "ABCD00112233445566778899"}
    send(reader, {**shop, "time": (NOW() - timedelta(seconds=30)).isoformat()})
    assert not events().exists()
    set_setting("READ_EPC_PREFIX", "")
    send(reader, {**shop, "time": (NOW() - timedelta(minutes=2)).isoformat()})
    assert events(WatchRule.TAG_UNKNOWN).count() == 1


def test_a_suspended_or_expired_registration_is_flagged(reader, plated, issued):
    only_rule("READ_RULE_REGISTRATION")
    send(reader, item(plated))
    assert not events().exists()  # active and in date
    Registration.objects.filter(pk=issued.pk).update(status="SUSPENDED")
    send(reader, item(plated, at=NOW() - timedelta(minutes=2)))
    hit = events(WatchRule.REG_NOT_LIVE).get()
    assert hit.detail["status"] == "SUSPENDED" and hit.registration_id == issued.pk
    assert hit.zone_id == issued.op_zone_id


def test_a_registration_past_its_valid_until_is_flagged(reader, plated, issued):
    only_rule("READ_RULE_REGISTRATION")
    Registration.objects.filter(pk=issued.pk).update(
        valid_until=timezone.localdate() - timedelta(days=1),
        valid_from=timezone.localdate() - timedelta(days=366),
    )
    send(reader, item(plated))
    assert events(WatchRule.REG_NOT_LIVE).count() == 1


def make_certificate(reg, actor, valid_until):
    from apps.compliance.models import Checklist, FitnessCertificate, Inspection, InspectionCentre

    today = timezone.localdate()
    inspection = Inspection.objects.create(
        inspection_no="INS-X134-1",
        vehicle=reg.vehicle,
        centre=InspectionCentre.objects.first(),  # type: ignore[misc]  # seeded above
        inspector=actor,
        checklist=Checklist.objects.first(),
        kind="INITIAL",
        completed_at=timezone.now(),
        result="PASS",
    )
    return FitnessCertificate.objects.create(
        cert_no="FIT-X134-1",
        vehicle=reg.vehicle,
        inspection=inspection,
        status="VALID",
        issued_on=today - timedelta(days=5),
        valid_until=valid_until,
    )


def test_a_vehicle_without_a_valid_fitness_certificate_is_flagged(reader, plated, issued, desk):
    from apps.compliance.models import FitnessCertificate

    only_rule("READ_RULE_FITNESS")
    certificate = FitnessCertificate.objects.filter(vehicle_id=issued.vehicle_id).first()
    if certificate is None:  # the lifecycle fixture did not make one
        certificate = make_certificate(issued, desk, timezone.localdate() + timedelta(days=100))
    send(reader, item(plated))
    assert not events().exists()  # a valid certificate
    FitnessCertificate.objects.filter(pk=certificate.pk).update(
        valid_until=timezone.localdate() - timedelta(days=1)
    )
    send(reader, item(plated, at=NOW() - timedelta(minutes=2)))
    assert events(WatchRule.FITNESS_EXPIRED).count() == 1


def test_unpaid_fines_over_the_alert_amount_are_flagged_and_below_it_are_not(
    reader, plated, issued, django_user_model
):
    only_rule("READ_RULE_FINES")
    division = PoliceDivision.objects.get(code="WARI")
    case_officer = officer(django_user_model, "case_officer", division)
    enforcement.file_cases(
        actor=case_officer,
        offence_codes=["R19-OVERSPEED"],  # 1000
        subject_type=SubjectType.VEHICLE,
        subject_id=issued.vehicle_id,
        police_division_id=division.pk,
    )
    set_setting("ENF_READ_ALERT_MIN_DUE", "1500")
    send(reader, item(plated))
    assert not events().exists()
    set_setting("ENF_READ_ALERT_MIN_DUE", "1000")
    send(reader, item(plated, at=NOW() - timedelta(minutes=2)))
    hit = events(WatchRule.FINES_DUE).get()
    assert Decimal(hit.detail["due"]) == Decimal("1000") and hit.detail["cases"]


@pytest.fixture
def body_tag(issued, desk, tags):
    """The body sticker of the plated vehicle, bound to its vehicle."""
    tag = tags[TagKind.BODY_UHF][0]
    services.issue(actor=desk, tag=tag)
    services.bind(actor=desk, tag=tag, bound_type=BoundType.BODY, bound_id=issued.vehicle_id)
    return Tag.objects.get(pk=tag.pk)


def test_a_plate_read_without_its_body_tag_is_a_moved_plate_and_with_it_is_not(
    reader, plated, body_tag
):
    only_rule("READ_RULE_MOVED_PLATE")
    at = NOW() - timedelta(minutes=10)
    send(reader, item(plated, at=at))
    assert events(WatchRule.MOVED_PLATE).get().detail["missing"] == "partner"
    WatchEvent.objects.all().delete()
    at2 = NOW() - timedelta(minutes=5)
    send(reader, item(plated, at=at2), item(body_tag, at=at2 + timedelta(seconds=2)))
    assert not events().exists()


def test_a_body_tag_of_another_vehicle_does_not_complete_the_pair(
    reader, plated, body_tag, desk, tags
):
    only_rule("READ_RULE_MOVED_PLATE")
    other = tags[TagKind.BODY_UHF][1]
    services.issue(actor=desk, tag=other)
    import uuid

    services.bind(actor=desk, tag=other, bound_type=BoundType.BODY, bound_id=uuid.uuid4())
    at = NOW() - timedelta(minutes=5)
    send(reader, item(plated, at=at), item(Tag.objects.get(pk=other.pk), at=at))
    hit = events(WatchRule.MOVED_PLATE).get()
    assert hit.detail["other_vehicle_seen"] is True


def test_a_body_read_without_proof_never_completes_the_pair(reader, plated, body_tag):
    """The point of the ADR: a copied EPC cannot clear a mismatch."""
    only_rule("READ_RULE_MOVED_PLATE")
    at = NOW() - timedelta(minutes=5)
    send(reader, item(plated, at=at), item(body_tag, bad="no_tam", at=at + timedelta(seconds=1)))
    assert events(WatchRule.MOVED_PLATE).count() == 1
    # the setting that lets an unproven partner count is off by default and is the owner's choice
    WatchEvent.objects.all().delete()
    set_setting("READ_PAIR_NEEDS_PROOF", False)
    at2 = NOW() - timedelta(minutes=2)
    send(reader, item(plated, at=at2), item(body_tag, bad="no_tam", at=at2 + timedelta(seconds=1)))
    assert not events().exists()


def test_a_fixed_reader_does_not_judge_the_pair(issued, desk, plated, body_tag, police_org):
    only_rule("READ_RULE_MOVED_PLATE")
    fixed = make_reader(desk, police_org, "road-1", ReaderKind.FIXED, "23.70", "90.40")[0]
    send(fixed, item(plated))
    assert not events().exists()


def far_reader(desk, org):
    return make_reader(desk, org, "far-1", ReaderKind.FIXED, "23.80", "90.50")[0]


def test_the_same_tag_at_two_far_readers_minutes_apart_is_a_clone(reader, plated, desk, police_org):
    only_rule("READ_RULE_CLONE")
    near = make_reader(desk, police_org, "near-1", ReaderKind.FIXED, "23.70", "90.40")[0]
    far = far_reader(desk, police_org)  # about 15 km away
    send(near, item(plated, at=NOW() - timedelta(minutes=12)))
    assert not events().exists()
    send(far, item(plated, at=NOW() - timedelta(minutes=10)))
    hit = events(WatchRule.CLONE_DISTANCE).get()
    assert hit.detail["km"] > 10 and hit.detail["kmh"] > 80


def test_the_same_distance_with_time_to_drive_it_is_not_a_clone_and_nor_are_close_readers(
    reader, plated, desk, police_org
):
    only_rule("READ_RULE_CLONE")
    near = make_reader(desk, police_org, "near-1", ReaderKind.FIXED, "23.70", "90.40")[0]
    far = far_reader(desk, police_org)
    close = make_reader(desk, police_org, "close-1", ReaderKind.FIXED, "23.7001", "90.4001")[0]
    send(near, item(plated, at=NOW() - timedelta(hours=3)))
    send(close, item(plated, at=NOW() - timedelta(hours=3) + timedelta(minutes=1)))  # 15 m away
    send(far, item(plated, at=NOW() - timedelta(hours=1)))  # 15 km in 2 h
    assert not events().exists()


def test_a_late_upload_of_an_older_read_still_finds_the_clone(reader, plated, desk, police_org):
    only_rule("READ_RULE_CLONE")
    near = make_reader(desk, police_org, "near-1", ReaderKind.FIXED, "23.70", "90.40")[0]
    far = far_reader(desk, police_org)
    send(far, item(plated, at=NOW() - timedelta(minutes=10)))
    send(near, item(plated, at=NOW() - timedelta(minutes=12)))  # arrives second, happened first
    assert events(WatchRule.CLONE_DISTANCE).count() == 1


def test_a_handheld_with_a_gps_fix_is_placed_by_the_fix_not_by_a_pin(
    reader, plated, desk, police_org
):
    only_rule("READ_RULE_CLONE")
    other = make_reader(desk, police_org, "hand-2")[0]
    send(reader, item(plated, at=NOW() - timedelta(minutes=12), latitude=23.70, longitude=90.40))
    send(other, item(plated, at=NOW() - timedelta(minutes=10), latitude=23.80, longitude=90.50))
    assert events(WatchRule.CLONE_DISTANCE).count() == 1


# ------------------------------------------------------------------ events: merging, closing, scope


def test_repeats_inside_the_window_merge_and_a_later_one_starts_a_new_event(reader, plated, issued):
    only_rule("READ_RULE_REGISTRATION")
    Registration.objects.filter(pk=issued.pk).update(status="SUSPENDED")
    set_setting("READ_DEBOUNCE_SECONDS", 0)
    base = NOW() - timedelta(hours=3)
    send(reader, item(plated, at=base))
    send(reader, item(plated, at=base + timedelta(minutes=20)))
    first = events(WatchRule.REG_NOT_LIVE).get()
    assert first.read_count == 2
    send(reader, item(plated, at=base + timedelta(minutes=120)))
    assert events(WatchRule.REG_NOT_LIVE).count() == 2


def test_no_read_ever_closes_or_downgrades_an_open_event(reader, plated, issued):
    """An unauthenticated read must never clear a mismatch; nor must a later genuine one."""
    only_rule("READ_RULE_REGISTRATION")
    Registration.objects.filter(pk=issued.pk).update(status="SUSPENDED")
    send(reader, item(plated, bad="no_tam", at=NOW() - timedelta(minutes=30)))
    event = events().get()
    assert event.status == WatchStatus.NEW and event.authentic is False
    Registration.objects.filter(pk=issued.pk).update(status="ACTIVE")  # now it is clean
    send(reader, item(plated, at=NOW() - timedelta(minutes=20)))
    send(reader, item(plated, bad="no_tam", at=NOW() - timedelta(minutes=10)))
    event.refresh_from_db()
    assert event.status == WatchStatus.NEW and not event.acted_by_id
    assert events().count() == 1


# ------------------------------------------------------------------ the watch list API


def event_for(reader, plated, issued):
    only_rule("READ_RULE_REGISTRATION")
    Registration.objects.filter(pk=issued.pk).update(status="SUSPENDED")
    send(reader, item(plated))
    return events().get()


def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_watch_list_follows_the_users_area(reader, plated, issued, django_user_model, grant):
    event = event_for(reader, plated, issued)
    inside = django_user_model.objects.create_user(
        "w-in@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(inside, "page.watch", scope_type=ScopeType.OP_ZONE, scope_ids=[issued.op_zone_id])
    elsewhere = django_user_model.objects.create_user(
        "w-out@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    other_zone = OpZone.objects.exclude(pk=issued.op_zone_id).first()
    grant(
        elsewhere,
        "page.watch",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[other_zone.pk if other_zone else issued.pk],
    )
    by_division = django_user_model.objects.create_user(
        "w-div@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    event.police_division = PoliceDivision.objects.get(code="WARI")
    event.save()
    grant(
        by_division,
        "page.watch",
        scope_type=ScopeType.POLICE_DIVISION,
        scope_ids=[event.police_division_id],
    )
    everyone = django_user_model.objects.create_user(
        "w-all@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(everyone, "page.watch")
    nobody = django_user_model.objects.create_user(
        "w-none@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    url = "/api/v1/tags/watch/"
    assert api(inside).get(url).data["count"] == 1
    assert api(by_division).get(url).data["count"] == 1
    assert api(everyone).get(url).data["count"] == 1
    assert api(elsewhere).get(url).data["count"] == 0
    assert api(nobody).get(url).status_code == 403
    assert api(elsewhere).get(f"{url}{event.pk}/").status_code == 404


def test_acknowledge_dismiss_and_open_case_need_the_right_and_only_a_person_closes(
    reader, plated, issued, django_user_model, grant
):
    event = event_for(reader, plated, issued)
    watcher = django_user_model.objects.create_user(
        "w-1@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(watcher, "page.watch")
    actor = django_user_model.objects.create_user(
        "w-2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(actor, "page.watch", "watch.manage")
    base = f"/api/v1/tags/watch/{event.pk}/"
    assert api(watcher).post(base + "acknowledge/", {}, format="json").status_code == 403
    assert api(actor).post(base + "dismiss/", {"note": ""}, format="json").status_code == 422
    ack = api(actor).post(base + "acknowledge/", {"note": "seen"}, format="json")
    assert ack.status_code == 200 and ack.data["status"] == "ACKNOWLEDGED"
    assert api(actor).post(base + "acknowledge/", {}, format="json").status_code == 422  # twice
    case = api(actor).post(base + "open-case/", {"note": "to the desk"}, format="json")
    assert case.status_code == 200 and case.data["subject_type"] == "VEHICLE"
    assert case.data["subject_id"] == str(issued.vehicle_id)
    assert api(actor).post(base + "dismiss/", {"note": "x"}, format="json").status_code == 422
    event.refresh_from_db()
    assert event.status == WatchStatus.CASE_OPENED and event.acted_by is not None
    assert AuditLog.objects.filter(entity="tags.watch_event", entity_id=str(event.pk)).count() >= 3


def test_an_event_about_an_unknown_tag_has_no_vehicle_and_opens_no_case(
    reader, django_user_model, grant
):
    only_rule("READ_RULE_TAG")
    send(
        reader,
        {"tid": "E2000000AAAABBBBCCCC0001", "epc": "3034AAAABBBBCCCC00112233"},
    )
    event = events(WatchRule.TAG_UNKNOWN).get()
    actor = django_user_model.objects.create_user(
        "w-3@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(actor, "page.watch", "watch.manage")
    got = api(actor).post(f"/api/v1/tags/watch/{event.pk}/open-case/", {}, format="json")
    assert got.status_code == 422
    assert (
        api(actor)
        .post(f"/api/v1/tags/watch/{event.pk}/dismiss/", {"note": "a shop tag"}, format="json")
        .status_code
        == 200
    )


def test_the_watch_list_filters_by_status_rule_and_search(
    reader, plated, issued, django_user_model, grant
):
    event = event_for(reader, plated, issued)
    actor = django_user_model.objects.create_user(
        "w-4@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(actor, "page.watch", "watch.manage")
    c = api(actor)
    assert c.get("/api/v1/tags/watch/?status=open").data["count"] == 1
    assert c.get("/api/v1/tags/watch/?rule=FINES_DUE").data["count"] == 0
    assert c.get(f"/api/v1/tags/watch/?q={issued.registration_no[:6]}").data["count"] == 1
    watch.dismiss(actor=actor, event=event, note="done")
    assert c.get("/api/v1/tags/watch/?status=open").data["count"] == 0
    assert c.get("/api/v1/tags/watch/?status=DISMISSED").data["count"] == 1


# ------------------------------------------------------------------ the reader registry API


def test_the_registry_api_shows_the_credential_once_and_never_again(
    desk, police_org, django_user_model, grant
):
    admin = django_user_model.objects.create_user(
        "r-1@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(admin, "tags.manage_readers")
    c = api(admin)
    made = c.post(
        "/api/v1/tags/readers/",
        {"code": "van-1", "name": "Traffic van", "kind": "HANDHELD", "note": ""},
        format="json",
    )
    assert made.status_code == 201 and made["Cache-Control"] == "no-store"
    credential = made.data["credential"]
    assert credential and made.data["reader"]["status"] == "ACTIVE"
    rid = made.data["reader"]["id"]
    for response in (c.get("/api/v1/tags/readers/"), c.get(f"/api/v1/tags/readers/{rid}/")):
        assert credential not in json.dumps(response.json())
        assert "secret" not in json.dumps(response.json()).lower()
    rotated = c.post(f"/api/v1/tags/readers/{rid}/rotate/")
    assert rotated.status_code == 200 and rotated.data["credential"] != credential
    assert c.post(f"/api/v1/tags/readers/{rid}/disable/").data["status"] == "DISABLED"
    assert c.post(f"/api/v1/tags/readers/{rid}/enable/").data["status"] == "ACTIVE"
    assert (
        c.post(
            "/api/v1/tags/readers/",
            {"code": "van-1", "name": "x", "kind": "HANDHELD"},
            format="json",
        ).status_code
        == 422
    )


def test_the_registry_api_needs_its_right_and_shows_only_the_own_organisation(
    desk, police_org, django_user_model, grant
):
    dscc = Organisation.objects.filter(kind="DSCC").first()
    mine = make_reader(desk, dscc, "mine-1")[0]
    theirs = make_reader(desk, police_org, "theirs-1")[0]
    cop = django_user_model.objects.create_user(
        "r-2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(cop, "tags.manage_readers")
    nobody = django_user_model.objects.create_user(
        "r-3@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(nobody).get("/api/v1/tags/readers/").status_code == 403
    listed = api(cop).get("/api/v1/tags/readers/").data["results"]
    assert [r["code"] for r in listed] == [mine.code]
    assert api(cop).post(f"/api/v1/tags/readers/{theirs.pk}/rotate/").status_code == 404


def test_an_administrator_cannot_register_a_reader_for_another_organisation(
    desk, police_org, django_user_model, grant
):
    """Audit X13: a foreign organisation id used to create the reader and then fail with a 500
    (the credential lost); it is refused before anything is written."""
    cop = django_user_model.objects.create_user(
        "r-4@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(cop, "tags.manage_readers")
    assert cop.organisation_id != police_org.pk
    got = api(cop).post(
        "/api/v1/tags/readers/",
        {
            "code": "foreign-1",
            "name": "x",
            "kind": "HANDHELD",
            "organisation": str(police_org.pk),
        },
        format="json",
    )
    assert got.status_code == 422 and got.json()["code"] == "READER_ORG_OTHER"
    assert not Reader.objects.filter(code="foreign-1").exists()


# ------------------------------------------------------------------ the simulator command


def test_reader_sim_makes_a_reader_and_replays_the_bound_plates(plated, capsys):
    call_command(
        "reader_sim",
        "make-reader",
        "--code",
        "sim-gate",
        "--kind",
        "FIXED",
        "--lat",
        "23.7",
        "--lon",
        "90.4",
    )
    only_rule("READ_RULE_TAG")
    call_command("reader_sim", "send", "--reader", "sim-gate", "--plates")
    out = capsys.readouterr().out
    assert "202" in out and "credential is not shown" in out
    assert ReaderRead.objects.filter(reader__code="sim-gate").count() == 1


def test_reader_sim_refuses_when_the_simulator_is_off(settings, plated):
    settings.TAG_SIMULATOR_ENABLED = False
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("reader_sim", "make-reader", "--code", "nope-1")
