# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.5: the ``watch.hit`` message, and the four reports of the smart plates and chips."""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import EventLog
from apps.enforcement.tests.test_enforcement import officer
from apps.fleet.models import Registration
from apps.iam.enums import ScopeType
from apps.notify import services as notify
from apps.notify.models import Message
from apps.police.models import PoliceDivision
from apps.reports import catalogue, filters
from apps.tags import plates, services, simulator
from apps.tags.enums import BoundType, ReaderKind, TagKind, WatchRule
from apps.tags.models import WatchEvent
from apps.tags.tests.test_plates import arrive, desk, issued, tags  # noqa: F401  (fixtures)
from apps.tags.tests.test_readers import (  # noqa: F401  (fixtures)
    body_tag,
    item,
    make_reader,
    only_rule,
    plated,
    police_org,
    reader,
    send,
    set_setting,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401  (fixtures)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db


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


def fake_read(reader, plated):
    """A read whose proof fails: a TAG_FAKE event on the watch list."""
    only_rule("READ_RULE_TAG")
    send(reader, item(plated, bad="wrong_answer"))
    return WatchEvent.objects.get(rule=WatchRule.TAG_FAKE)


# ------------------------------------------------------------------ the message


def test_a_new_watch_event_announces_itself_once_and_a_repeat_does_not(
    reader, plated, django_capture_on_commit_callbacks
):
    set_setting("READ_DEBOUNCE_SECONDS", 0)
    with django_capture_on_commit_callbacks(execute=True):
        fake_read(reader, plated)
    assert EventLog.objects.filter(code="watch.hit").count() == 1
    with django_capture_on_commit_callbacks(execute=True):
        send(reader, item(plated, bad="wrong_answer", at=timezone.now() - timedelta(seconds=5)))
    assert WatchEvent.objects.get().read_count == 2
    assert EventLog.objects.filter(code="watch.hit").count() == 1  # one more read, not a message


def test_the_message_holds_the_reason_and_the_place_and_nothing_secret(
    reader, plated, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        event = fake_read(reader, plated)
    body = EventLog.objects.get(code="watch.hit").payload
    flat = str(body).lower()
    assert body["event"] == str(event.pk) and body["rule"] == "TAG_FAKE"
    assert body["reader"] == reader.name and body["authentic"] is False
    for secret in ("secret", "credential", "nid", "key"):
        assert secret not in flat


def test_the_officers_of_the_area_are_told_and_others_are_not(
    reader, plated, django_user_model, django_capture_on_commit_callbacks
):
    wari = PoliceDivision.objects.get(code="WARI")
    other = PoliceDivision.objects.exclude(pk=wari.pk).first()
    reader.police_division = wari
    reader.save()
    here = officer(django_user_model, "police_inspector", wari)
    there = officer(django_user_model, "police_inspector", other)
    with django_capture_on_commit_callbacks(execute=True):
        fake_read(reader, plated)
    log = EventLog.objects.get(code="watch.hit")
    notify.handle_event(log.pk)
    told = Message.objects.filter(event=log)
    assert told.filter(recipient_user=here).exists()
    assert not told.filter(recipient_user=there).exists()
    mine = told.get(recipient_user=here, channel="IN_APP")
    assert "TAG_FAKE" not in mine.subject  # words, not a code
    assert mine.body and "Flag" not in mine.body


def test_the_duty_officers_are_texted_only_for_the_reasons_the_setting_names(
    reader, plated, django_user_model, django_capture_on_commit_callbacks
):
    wari = PoliceDivision.objects.get(code="WARI")
    reader.police_division = wari
    reader.save()
    duty = officer(django_user_model, "police_inspector", wari)
    duty.phone = "01712345678"
    duty.save()
    with django_capture_on_commit_callbacks(execute=True):
        fake_read(reader, plated)
    log = EventLog.objects.get(code="watch.hit")
    notify.handle_event(log.pk)
    assert not Message.objects.filter(event=log, channel="SMS").exists()  # none by default
    # now the setting names the reason: the next new event also texts the duty officer
    WatchEvent.objects.all().delete()
    set_setting("WATCH_SMS_RULES", ["TAG_FAKE"])
    with django_capture_on_commit_callbacks(execute=True):
        send(reader, item(plated, bad="wrong_answer", at=timezone.now() - timedelta(minutes=2)))
    second = EventLog.objects.filter(code="watch.hit").order_by("-id").first()
    assert second is not None
    notify.handle_event(second.pk)
    sms = Message.objects.filter(event=second, channel="SMS")
    assert sms.count() == 1 and sms.get().recipient_user_id == duty.pk
    assert len(sms.get().body) <= 60


def test_the_event_is_known_to_the_notification_catalogue():
    from apps.notify.catalogue import build
    from apps.notify.defaults import DEFAULTS
    from apps.notify.event_names import NAMES

    assert "watch.hit" in NAMES and "watch.hit" in DEFAULTS
    ctx = build("watch.hit", {"rule": "FINES_DUE", "reader": "van-1", "uid": "E2AA"})
    assert ctx is not None and ctx.officer_path == "/officer/watch"
    assert ctx.values["subject"] == "E2AA" and ctx.values["reason"]["en"] == "Unpaid fines"


# ------------------------------------------------------------------ the reports


def run(key: str, user: Any, **params: Any) -> dict[str, Any]:
    return catalogue.run(key, user, filters.parse({"period": "30d", **params}))


@pytest.fixture
def admin(person):
    return person("super_admin", scope=ScopeType.ALL)


def test_the_four_reports_are_numbered_after_the_thirteen_and_scoped_by_permission(
    admin, django_user_model, grant
):
    keys = {e["key"]: e["number"] for e in catalogue.catalogue(admin)}
    assert [keys[k] for k in ("tag-chips", "tag-plates", "tag-alarms", "tag-readers")] == [
        14,
        15,
        16,
        17,
    ]
    nobody = django_user_model.objects.create_user(
        "rep-0@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert not {e["key"] for e in catalogue.catalogue(nobody)} & set(keys) - {
        k for k in keys if keys[k] <= 13
    }
    watcher = django_user_model.objects.create_user(
        "rep-1@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(watcher, "page.watch")
    seen = {e["key"] for e in catalogue.catalogue(watcher)}
    assert "tag-readers" in seen and "tag-chips" not in seen
    client = APIClient()
    client.force_authenticate(watcher)
    assert client.get("/api/v1/reports/fixed/reports/tag-chips/").status_code == 403


def test_the_plates_report_counts_bound_fitted_and_old_plates_per_zone(issued, desk, tags, admin):
    before = run("tag-plates", admin)
    row = next(r for r in before["rows"] if r["zone"] == issued.op_zone.code)
    assert row["registrations"] >= 1 and row["old_plates"] >= 1 and row["plates_bound"] == 0
    arrive(desk, plates.create_order(actor=desk, registration=issued))
    after = run("tag-plates", admin)
    row2 = next(r for r in after["rows"] if r["zone"] == issued.op_zone.code)
    assert row2["plates_bound"] == 1
    assert row2["old_plates"] == row["old_plates"] - 1  # a chipped plate is no longer old
    assert after["totals"]["plates_bound"] == 1


def test_the_alarms_report_counts_mismatches_and_blocked_tags_by_day_and_zone(
    issued, desk, tags, admin
):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    # a blocked plate tag, and a plate mismatch event of this registration
    services.block(actor=desk, tag=order.nfc_tag, reason="lost plate")
    from apps.core import events

    events.emit(
        "plate.mismatch",
        payload={"registration": str(issued.pk), "reason": "wrong_plate", "place": "desk"},
        actor=desk,
    )
    out = run("tag-alarms", admin)
    today = timezone.localdate().isoformat()
    row = next(r for r in out["rows"] if r["day"] == today and r["zone"] == issued.op_zone.code)
    assert row["plate_mismatches"] == 1 and row["tags_blocked"] == 1
    assert out["totals"]["plate_mismatches"] == 1


def test_the_alarms_report_of_a_scoped_officer_shows_their_zones_only(
    issued, desk, tags, admin, django_user_model, grant
):
    from apps.core import events
    from apps.geo.models import OpZone

    events.emit(
        "plate.mismatch",
        payload={"registration": str(issued.pk), "reason": "x", "place": ""},
        actor=desk,
    )
    mine = django_user_model.objects.create_user(
        "rep-2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(mine, "report.operations", scope_type=ScopeType.OP_ZONE, scope_ids=[issued.op_zone_id])
    other = OpZone.objects.exclude(pk=issued.op_zone_id).first()
    theirs = django_user_model.objects.create_user(
        "rep-3@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(
        theirs,
        "report.operations",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[other.pk if other else issued.pk],
    )
    assert run("tag-alarms", mine)["totals"]["plate_mismatches"] == 1
    if other is not None:
        assert run("tag-alarms", theirs)["rows"] == []


def test_a_clone_and_a_tamper_alarm_land_in_the_zone_of_the_tags_plate(
    issued, desk, tags, admin, django_user_model, grant
):
    """Audit X13: these alarms name only the tag's UID; they were counted in a blank zone and a
    scoped officer never saw them."""
    from apps.core import events

    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    for code in ("tag.clone_suspected", "tag.tamper_open"):
        events.emit(
            code,
            payload={"uid": order.nfc_tag.uid, "kind": "PLATE_NFC", "reason": "x"},
            actor=desk,
        )
    out = run("tag-alarms", admin)
    row = next(r for r in out["rows"] if r["zone"] == issued.op_zone.code)
    assert row["clone_suspected"] == 1 and row["tamper_open"] == 1
    mine = django_user_model.objects.create_user(
        "rep-4@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(mine, "report.operations", scope_type=ScopeType.OP_ZONE, scope_ids=[issued.op_zone_id])
    scoped = run("tag-alarms", mine)["totals"]
    assert scoped["clone_suspected"] == 1 and scoped["tamper_open"] == 1


def test_the_readers_report_counts_reads_and_what_they_raised(
    reader, plated, admin, django_capture_on_commit_callbacks
):
    only_rule("READ_RULE_TAG")
    send(reader, item(plated))
    send(reader, item(plated, bad="wrong_answer", at=timezone.now() - timedelta(minutes=3)))
    out = run("tag-readers", admin)
    row = next(r for r in out["rows"] if r["reader_code"] == reader.code)
    assert row["reads"] == 2 and row["proven_reads"] == 1
    assert row["watch_events"] == 1 and row["watch_open"] == 1
    # a reader's credential is never a column
    assert not any("secret" in c or "credential" in c for c in out["columns"])


def test_unused_names_stay_importable():
    # the enums the reports and these tests share
    assert BoundType.PLATE and ReaderKind.FIXED and TagKind.PLATE_NFC
    assert Registration is not None and make_reader is not None and simulator is not None
    assert body_tag is not None
