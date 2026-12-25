# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.2: the chassis chip check at the fitness inspection: a pass, and each way it fails."""

import uuid

import pytest
from rest_framework.test import APIClient

from apps.compliance import services
from apps.compliance.models import FitnessCertificate
from apps.compliance.tests.helpers import all_parts_match
from apps.compliance.tests.test_fitness import (  # noqa: F401  (fixtures and helpers)
    case,
    fees_on,
    object_store,
    seeded,
)
from apps.compliance.tests.test_w62 import TICKS, _fill, _start
from apps.compliance.tests.test_x54_parts import chassis  # noqa: F401
from apps.core import pdf
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import EventLog
from apps.fleet.models import ChassisMaster
from apps.tags import chips, keys, simulator, verification
from apps.tags import services as tag_services
from apps.tags.enums import BoundType, TagKind, TagStatus
from apps.tags.models import Tag, TagEvent
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _keys():
    keys.reset_cache()
    yield
    keys.reset_cache()


@pytest.fixture
def chip(case, chassis):
    """The chassis's own chip, installed and bound to it."""
    batch = simulator.make_batch(
        actor=case["police_inspector"], kind=TagKind.CHASSIS_CHIP, quantity=3
    )
    tag = batch.tags.order_by("uid")[0]
    tag_services.issue(actor=case["police_inspector"], tag=tag)
    tag_services.install(actor=case["police_inspector"], tag=tag)
    tag_services.bind(
        actor=case["police_inspector"], tag=tag, bound_type=BoundType.CHASSIS, bound_id=chassis.pk
    )
    return Tag.objects.get(pk=tag.pk)


def spare(case, skip=1):
    """Another personalised chip (a foreign or an unbound one)."""
    return Tag.objects.filter(kind=TagKind.CHASSIS_CHIP, status=TagStatus.PERSONALISED).order_by(
        "uid"
    )[skip - 1]


def ready(case):
    """An open inspection with every checklist item, tick and part answered, but no chip result."""
    insp = _start(case)
    _fill(case, insp)
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, verification=TICKS
    )
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, serial_matches=all_parts_match(insp)
    )
    return insp


def tap(case, insp, tag, bad=None):
    return chips.check_for_inspection(
        actor=case["police_inspector"], inspection=insp, url=simulator.tap(tag, bad=bad)
    )


def state(insp):
    insp.refresh_from_db()  # the service wrote the result to the row
    return chips.inspection_state(insp)


def finish(case, insp):
    return services.complete_inspection(actor=case["police_inspector"], inspection=insp)


def test_a_chassis_without_a_chip_is_inspected_as_before(case, chassis):
    insp = ready(case)
    assert not state(insp)["required"]
    assert finish(case, insp).result == "PASS"


def test_the_authentic_chip_of_this_chassis_passes_the_inspection(case, chassis, chip):
    insp = ready(case)
    assert state(insp) == {"required": True, "present": True, "result": None}
    with pytest.raises(BusinessRuleError) as e:  # a chip that was not tapped is not a pass
        finish(case, insp)
    assert e.value.code == "INSPECTION_CHIP_REQUIRED"
    got = tap(case, insp, chip)
    assert got["ok"] and got["recorded"] and not got["retry"] and got["match"] == "MATCH"
    stored = state(insp)["result"]
    assert stored["outcome"] == "PASS" and stored["uid"] == chip.uid
    done = finish(case, insp)
    assert done.result == "PASS" and FitnessCertificate.objects.filter(inspection=done).exists()
    assert not ChassisMaster.objects.get(pk=chassis.pk).frozen_at
    assert not EventLog.objects.filter(code="chassis.chip_mismatch").exists()


@pytest.mark.parametrize(
    ("how", "reason"),
    [
        ("foreign", "UNKNOWN_TAG"),  # a chip DSCC never registered
        ("other_chassis", "CONTEXT_MISMATCH"),  # a real chip, but another chassis's
        ("unbound", "NOT_BOUND"),  # a real chip, fixed to nothing
        ("clone", "CLONE_BAD_CMAC"),  # the MAC is wrong: a copy
        ("tamper", "TAMPER_OPEN"),  # the loop is cut
    ],
)
def test_each_way_the_chip_fails_fails_the_inspection_freezes_and_alerts(
    case, chassis, chip, how, reason, django_capture_on_commit_callbacks
):
    insp = ready(case)
    bad = None
    if how == "foreign":
        subject, bad = chip, "unknown_uid"
    elif how == "other_chassis":
        subject = spare(case)
        tag_services.issue(actor=case["police_inspector"], tag=subject)
        tag_services.install(actor=case["police_inspector"], tag=subject)
        tag_services.bind(
            actor=case["police_inspector"],
            tag=subject,
            bound_type=BoundType.CHASSIS,
            bound_id=uuid.uuid4(),  # some other chassis
        )
    elif how == "unbound":
        subject = spare(case)
    elif how == "clone":
        subject, bad = chip, "wrong_cmac"
    elif how == "tamper":
        subject, bad = chip, "tamper_open"
    else:
        raise AssertionError(how)
    with django_capture_on_commit_callbacks(execute=True):
        got = tap(case, insp, subject, bad=bad)
    assert not got["ok"] and got["reason"] == reason and got["recorded"] and not got["retry"]
    assert state(insp)["result"]["outcome"] == "FAIL"
    frozen = ChassisMaster.objects.get(pk=chassis.pk)
    assert frozen.frozen_at and frozen.freeze_reason == "CHIP_MISMATCH"
    event = EventLog.objects.get(code="chassis.chip_mismatch")
    assert event.payload["chassis"] == str(chassis.pk) and event.payload["reason"] == reason
    assert not EventLog.objects.filter(code="chassis.suspicious_attempt").exists()  # one alert only
    done = finish(case, insp)
    assert done.result == "FAIL" and "Chassis chip check failed" in done.defects_summary
    assert not FitnessCertificate.objects.filter(inspection=done).exists()


def test_a_cloned_chip_is_blocked_and_the_result_is_final(case, chassis, chip):
    insp = ready(case)
    tap(case, insp, chip, bad="wrong_cmac")
    assert Tag.objects.get(pk=chip.pk).status == TagStatus.BLOCKED
    with pytest.raises(ConflictError) as e:  # the right chip afterwards cannot erase the failure
        tap(case, insp, chip)
    assert e.value.code == "CHIP_ALREADY_CHECKED"
    assert finish(case, insp).result == "FAIL"


def test_a_counter_that_goes_backwards_is_a_clone(case, chassis, chip):
    insp = ready(case)
    for _ in range(2):  # two honest taps elsewhere (the counter is now 1)
        assert verification.verify_nfc(simulator.tap(chip)).ok
    got = tap(case, insp, chip, bad="backwards")
    assert got["reason"] == "CLONE_COUNTER_BACKWARDS" and got["recorded"]
    assert Tag.objects.get(pk=chip.pk).status == TagStatus.BLOCKED
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at


def test_a_replayed_tap_only_asks_to_tap_again(case, chassis, chip):
    insp = ready(case)
    url = simulator.tap(chip)
    assert verification.verify_nfc(url).ok  # the address was already used once (a reloaded page)
    got = chips.check_for_inspection(actor=case["police_inspector"], inspection=insp, url=url)
    assert got["retry"] and not got["recorded"] and got["reason"] == "REPLAY"
    assert state(insp)["result"] is None
    assert not ChassisMaster.objects.get(pk=chassis.pk).frozen_at
    assert not EventLog.objects.filter(code="chassis.chip_mismatch").exists()
    assert tap(case, insp, chip)["ok"]  # a fresh tap then passes


def test_an_unreadable_address_asks_to_tap_again(case, chassis, chip):
    insp = ready(case)
    got = chips.check_for_inspection(actor=case["police_inspector"], inspection=insp, url="hello")
    assert got["retry"] and got["reason"] == "MALFORMED" and not got["recorded"]
    assert not ChassisMaster.objects.get(pk=chassis.pk).frozen_at
    assert tap(case, insp, chip)["ok"]  # then the real tap works


def test_the_chip_result_cannot_be_written_by_the_client(case, chassis, chip):
    insp = ready(case)
    with pytest.raises(BusinessRuleError):
        services.record_verification(
            actor=case["police_inspector"], inspection=insp, verification={"chassis_chip": True}
        )


def test_the_defect_notice_tells_the_owner_nothing_of_the_reason(case, chassis, chip, monkeypatch):
    seen: list[dict] = []
    original = pdf.render

    def render(template, context, **kwargs):
        seen.append(context)
        return original(template, context, **kwargs)

    monkeypatch.setattr(pdf, "render", render)
    insp = ready(case)
    tap(case, insp, chip, bad="unknown_uid")
    finish(case, insp)
    notice = str(seen[-1]["failed"])
    assert "contact the office" in notice and "অফিসে যোগাযোগ করুন" in notice
    for word in ("chip", "clone", "UNKNOWN", chip.uid, "frozen"):
        assert word.lower() not in notice.lower()


def test_a_chassis_with_no_chip_has_nothing_to_tap(case, chassis):
    insp = ready(case)
    with pytest.raises(BusinessRuleError) as e:
        chips.check_for_inspection(actor=case["police_inspector"], inspection=insp, url="x")
    assert e.value.code == "CHIP_NONE_ON_CHASSIS"


def test_the_inspector_taps_through_the_api_and_the_screen_shows_the_state(case, chassis, chip):
    insp = ready(case)
    c = APIClient()
    c.force_authenticate(case["police_inspector"])
    url = f"/api/v1/compliance/inspections/{insp.pk}/"
    assert c.get(url).data["chip_check"] == {"required": True, "present": True, "result": None}
    got = c.post(f"{url}chip-check/", {"url": simulator.tap(chip)}, format="json")
    assert got.status_code == 200 and got.data["ok"] and got.data["recorded"]
    assert c.get(url).data["chip_check"]["result"]["outcome"] == "PASS"
    assert c.post(f"{url}complete/").data["result"] == "PASS"


def test_a_roadside_check_from_the_vehicle_profile_alerts_but_freezes_nothing(
    case, chassis, chip, django_capture_on_commit_callbacks
):
    c = APIClient()
    c.force_authenticate(case["police_inspector"])
    url = f"/api/v1/tags/vehicles/{case['vehicle'].pk}/chip-check/"
    good = c.post(url, {"url": simulator.tap(chip)}, format="json")
    assert good.status_code == 200 and good.data["ok"] and not good.data["recorded"]
    with django_capture_on_commit_callbacks(execute=True):
        bad = c.post(url, {"url": simulator.tap(chip, bad="unknown_uid")}, format="json")
    assert bad.data["ok"] is False and bad.data["reason"] == "UNKNOWN_TAG"
    assert not ChassisMaster.objects.get(pk=chassis.pk).frozen_at
    assert EventLog.objects.filter(code="chassis.chip_mismatch").count() == 1
    assert TagEvent.objects.filter(place="vehicle profile").count() == 2
    assert c.post(url, {"url": "x"}, format="json").data["retry"] is True
    # a vehicle outside the officer's scope or without a chip looks like none
    assert (
        c.post(
            f"/api/v1/tags/vehicles/{chassis.pk}/chip-check/", {"url": "x"}, format="json"
        ).status_code
        == 404
    )


def test_a_citizen_is_told_one_neutral_line_and_never_why(case, chassis, chip):
    from apps.citizen.views import _neutral_chip_problem

    insp = ready(case)
    assert _neutral_chip_problem(insp) == []
    tap(case, insp, chip, bad="wrong_cmac")
    insp.refresh_from_db()
    line = _neutral_chip_problem(insp)
    assert [(i["name_bn"], i["name_en"]) for i in line] == [
        (
            "পরিদর্শনে সমস্যা, অফিসে যোগাযোগ করুন",
            "A problem was found at the inspection; contact the office",
        )
    ]
    shown = str(line).lower()
    for word in ("chip", "clone", "cmac", chip.uid.lower(), "frozen", "mismatch"):
        assert word not in shown


def test_the_citizen_inspection_answer_never_carries_the_chip_or_the_reason(
    case, chassis, chip, monkeypatch, django_user_model
):
    """The real citizen endpoint, not the helper: the whole JSON has one neutral line and nothing
    that names the chip, the reason, the UID or the freeze."""
    import json

    from apps.citizen import views as citizen_views

    insp = ready(case)
    tap(case, insp, chip, bad="wrong_cmac")
    done = finish(case, insp)
    assert done.result == "FAIL"
    monkeypatch.setattr(citizen_views, "_app", lambda request, pk: case["app"])
    owner = django_user_model.objects.create_user(
        "owner-x132@dscc.local", "pw-12345-test", user_type="CITIZEN"
    )
    c = APIClient()
    c.force_authenticate(owner)
    got = c.get(f"/api/v1/citizen/applications/{case['app'].pk}/inspection/")
    assert got.status_code == 200
    failed = got.json()["inspection"]["failed"]
    assert [i["name_en"] for i in failed][-1] == (
        "A problem was found at the inspection; contact the office"
    )
    text = json.dumps(got.json(), ensure_ascii=False).lower()
    for word in ("chip", "clone", "cmac", chip.uid.lower(), "frozen", "mismatch", "tamper"):
        assert word not in text


def test_a_chip_installed_but_never_tied_to_the_chassis_still_fails_closed(case, chassis):
    """A chassis that entered by a path that did not attach its chip must not pass unchecked."""
    from apps.fleet.models import Manufacturer
    from apps.tags.models import ChipAllocation, ChipAllocationLine

    maker = Manufacturer.objects.get(pk=chassis.manufacturer_id)
    tag = simulator.make_batch(
        actor=case["police_inspector"], kind=TagKind.CHASSIS_CHIP, quantity=1
    ).tags.get()
    tag_services.issue(actor=case["police_inspector"], tag=tag)
    tag_services.install(actor=case["police_inspector"], tag=tag)
    allocation = ChipAllocation.objects.create(
        allocation_no="CHA-TEST-000001",
        manufacturer=maker,
        approved_model=chassis.approved_model,
        licence_id=uuid.uuid4(),
        quantity=1,
        status="RECEIVED",
    )
    ChipAllocationLine.objects.create(
        allocation=allocation,
        tag=tag,
        chassis_no=chassis.chassis_no,
        installed_at=chassis.created_at,
    )
    assert chips.has_chip(chassis.pk)  # fail closed: the unbound chip still makes it a chipped one
    insp = ready(case)
    assert state(insp)["required"]
    got = tap(case, insp, Tag.objects.get(pk=tag.pk))
    assert not got["ok"] and got["reason"] == "NOT_BOUND"
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at


@pytest.mark.parametrize("policy", ["WARN", "FAIL"])
def test_a_chassis_chip_needs_a_closed_tamper_loop_whatever_the_policy(case, chassis, chip, policy):
    from apps.core import settings_services

    settings_services.change_setting(
        actor=case["police_inspector"], key="TAG_TAMPER_POLICY", value=policy, reason="test"
    )
    insp = ready(case)
    got = tap(case, insp, chip, bad="tamper_open")
    assert not got["ok"] and got["reason"] == "TAMPER_OPEN" and got["recorded"]
    assert state(insp)["result"]["outcome"] == "FAIL"
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at


@pytest.mark.parametrize("bad", ["foreign_key"])
def test_a_garbled_or_foreign_key_address_is_a_retry_not_a_frozen_chassis(case, chassis, chip, bad):
    insp = ready(case)
    got = tap(case, insp, chip, bad=bad)
    assert got["retry"] and not got["recorded"]
    assert not ChassisMaster.objects.get(pk=chassis.pk).frozen_at
    assert tap(case, insp, chip)["ok"]


def test_the_chip_alert_says_whether_the_chassis_was_frozen(
    case, chassis, chip, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        tap(case, ready(case), chip, bad="wrong_cmac")
    assert EventLog.objects.get(code="chassis.chip_mismatch").payload["frozen"] is True
    EventLog.objects.all().delete()
    other = APIClient()
    other.force_authenticate(case["police_inspector"])
    tag_services.unblock(
        actor=case["police_inspector"], tag=Tag.objects.get(pk=chip.pk), reason="t"
    )
    with django_capture_on_commit_callbacks(execute=True):
        other.post(
            f"/api/v1/tags/vehicles/{case['vehicle'].pk}/chip-check/",
            {"url": simulator.tap(chip, bad="unknown_uid")},
            format="json",
        )
    assert EventLog.objects.get(code="chassis.chip_mismatch").payload["frozen"] is False


def test_the_blue_book_says_the_chassis_has_a_chip_and_that_the_inspection_checked_it(
    case, chassis, chip
):
    """X13.2: the Blue Book carries the chip line: outcome and date only, never the UID or why."""
    from apps.fleet import bluebook, bluebook_view

    vehicle = case["vehicle"]
    assert bluebook._chip_block(vehicle) == {"outcome": None, "checked_on": ""}
    assert bluebook_view._chip_text(bluebook._chip_block(vehicle)) == "আছে"
    insp = ready(case)
    assert tap(case, insp, chip)["ok"]
    assert finish(case, insp).result == "PASS"
    block = bluebook._chip_block(vehicle)
    assert block and block["outcome"] == "PASS" and block["checked_on"]
    text = bluebook_view._chip_text(block)
    assert text.startswith("আছে; পরিদর্শনে যাচাই হয়েছে") and chip.uid not in text
    assert bluebook_view._chip_text(None) == ""  # a chassis with no chip has no line
