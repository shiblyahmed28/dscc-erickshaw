"""X13.1: the verification engine, with the simulator's good and bad taps."""

import uuid
from typing import Any

import pytest

from apps.core.models import EventLog
from apps.tags import crypto, keys, services, simulator, verification
from apps.tags.enums import (
    BoundType,
    EventType,
    Flag,
    Match,
    Outcome,
    Reason,
    TagKind,
    TagStatus,
    TamperState,
)
from apps.tags.models import Tag, TagEvent
from apps.tags.verification import Context

pytestmark = pytest.mark.django_db


def nfc(tag, bad=None, **kw):
    return verification.verify_nfc(simulator.tap(tag, bad=bad), **kw)


def fresh(tag):
    return Tag.objects.get(pk=tag.pk)


# ------------------------------------------------------------------ a good tap


def test_a_good_tap_passes_and_is_recorded(chips, actor):
    chip = chips[0]
    check = nfc(chip, actor=actor, place="fitness inspection")
    assert check.ok and check.outcome == Outcome.PASS and check.reason == ""
    assert (check.authentic, check.counter_ok, check.tamper) == (True, True, TamperState.CLOSED)
    assert check.match == Match.NOT_CHECKED and check.flags == []
    chip = fresh(chip)
    assert chip.last_counter == 0 and chip.last_seen_at and chip.tamper_state == TamperState.CLOSED
    event = TagEvent.objects.get(tag=chip, type=EventType.VERIFY_OK)
    assert (event.actor, event.place, event.counter, event.authentic) == (
        actor,
        "fitness inspection",
        0,
        True,
    )
    assert event.source == "NFC" and event.uid == chip.uid


def test_every_next_tap_has_a_higher_counter(chips):
    for expected in range(4):
        check = nfc(chips[0])
        assert check.ok and check.counter == expected
    assert fresh(chips[0]).last_counter == 3


def test_the_check_names_the_tag_for_an_officer_and_a_citizen_only_gets_pass_or_not(chips):
    view = nfc(chips[0]).officer_view()
    assert view["uid"] == chips[0].uid and view["tag_status"] == TagStatus.PERSONALISED
    assert nfc(chips[0], bad="wrong_cmac").public_view() == {"ok": False}
    assert nfc(chips[1]).public_view() == {"ok": True}


# ------------------------------------------------------------------ replay, backwards, clone


def test_the_same_tap_twice_is_a_replay_and_refused_without_blocking(chips):
    url = simulator.tap(chips[0])
    assert verification.verify_nfc(url).ok
    again = verification.verify_nfc(url)
    assert (again.outcome, again.reason, again.authentic) == (Outcome.FAIL, Reason.REPLAY, True)
    assert not again.blocked and fresh(chips[0]).status == TagStatus.PERSONALISED
    assert fresh(chips[0]).last_counter == 0
    assert TagEvent.objects.filter(tag=chips[0], reason=Reason.REPLAY).count() == 1


def test_a_counter_that_goes_backwards_is_a_clone_and_blocks_the_tag(chips, actor):
    for _ in range(3):
        assert nfc(chips[0]).ok
    check = nfc(chips[0], bad="backwards", actor=actor)
    assert (check.outcome, check.reason, check.blocked) == (
        Outcome.FAIL,
        Reason.COUNTER_BACKWARDS,
        True,
    )
    assert fresh(chips[0]).status == TagStatus.BLOCKED and fresh(chips[0]).last_counter == 2
    assert TagEvent.objects.filter(tag=chips[0], type=EventType.BLOCK).count() == 1
    alarm = EventLog.objects.get(code="tag.clone_suspected")
    assert alarm.payload["uid"] == chips[0].uid and alarm.payload["blocked"] is True
    assert alarm.payload["alert_roles"] == ["cro", "police_admin"]
    # the next good tap of a blocked chip fails: an officer unblocks it with a reason
    later = nfc(chips[0])
    assert (later.reason, later.authentic) == (Reason.TAG_BLOCKED, True)


def test_a_wrong_mac_is_a_fake_tag_and_does_not_advance_the_counter(chips):
    assert nfc(chips[0]).ok
    check = nfc(chips[0], bad="wrong_cmac")
    assert (check.reason, check.authentic, check.blocked) == (Reason.BAD_CMAC, False, True)
    assert fresh(chips[0]).last_counter == 0 and fresh(chips[0]).status == TagStatus.BLOCKED
    assert TagEvent.objects.get(
        tag=chips[0], type=EventType.VERIFY_FAIL, reason=Reason.BAD_CMAC
    ).data["mac4"]


def test_the_clone_action_can_be_flag_only(chips, set_setting):
    set_setting("TAG_CLONE_ACTION", "FLAG")
    check = nfc(chips[0], bad="wrong_cmac")
    assert check.reason == Reason.BAD_CMAC and not check.blocked
    assert fresh(chips[0]).status == TagStatus.PERSONALISED
    assert EventLog.objects.filter(code="tag.clone_suspected", payload__blocked=False).exists()


def test_a_large_counter_jump_passes_but_is_flagged(chips):
    assert nfc(chips[0]).ok
    check = nfc(chips[0], bad="jump")
    assert check.ok and check.flags == [Flag.COUNTER_JUMP] and check.counter_ok
    assert TagEvent.objects.filter(tag=chips[0], flags=[Flag.COUNTER_JUMP]).exists()


def test_the_jump_limit_is_a_setting(chips, set_setting):
    assert nfc(chips[0]).ok
    set_setting("TAG_COUNTER_MAX_JUMP", 1)
    assert nfc(chips[0]).flags == []  # a step of one is normal
    assert nfc(chips[0], bad="jump").flags == [Flag.COUNTER_JUMP]


def test_the_first_ever_tap_is_never_a_jump(chips):
    check = verification.verify_nfc(simulator.tap(_ahead(chips[0], 5000)))
    assert check.ok and check.flags == []


def _ahead(tag, taps):
    tag.sim_counter = taps
    tag.save()
    return tag


# ------------------------------------------------------------------ the tamper loop


def test_an_open_tamper_loop_fails_by_default(chips):
    check = nfc(chips[0], bad="tamper_open")
    assert (check.outcome, check.reason, check.tamper) == (
        Outcome.FAIL,
        Reason.TAMPER_OPEN,
        TamperState.OPEN,
    )
    assert check.authentic and check.counter_ok and not check.blocked
    assert fresh(chips[0]).tamper_state == TamperState.OPEN
    assert TagEvent.objects.filter(tag=chips[0], type=EventType.TAMPER_OPEN).count() == 1
    assert EventLog.objects.filter(code="tag.tamper_open").count() == 1


def test_the_tamper_policy_can_warn(chips, set_setting):
    set_setting("TAG_TAMPER_POLICY", "WARN")
    check = nfc(chips[0], bad="tamper_open")
    assert check.ok and check.flags == [Flag.TAMPER_OPEN] and check.tamper == TamperState.OPEN


def test_tamper_letters_are_read_only_after_the_mac_is_proven(chips):
    # the letters are inside the MAC: changing them without the key is a wrong MAC, not an open loop
    url = simulator.tap(chips[0]).replace("&s=CC&", "&s=OO&")
    check = verification.verify_nfc(url)
    assert check.reason == Reason.BAD_CMAC and check.tamper == TamperState.UNKNOWN


# ------------------------------------------------------------------ what is not our tag


def test_an_unknown_chip_is_recorded_with_its_uid_and_no_tag(chips):
    stranger = Tag.objects.get(pk=chips[0].pk)
    check = verification.verify_nfc(simulator.tap(stranger, bad="unknown_uid"))
    assert (check.outcome, check.reason, check.tag) == (Outcome.FAIL, Reason.UNKNOWN_TAG, None)
    event = TagEvent.objects.get(reason=Reason.UNKNOWN_TAG)
    assert event.tag is None and event.uid == check.uid and event.uid != chips[0].uid


def test_a_chip_made_with_another_key_cannot_be_read(chips):
    check = nfc(chips[0], bad="foreign_key")
    assert check.outcome == Outcome.FAIL and check.reason in (Reason.BAD_PICC, Reason.UNKNOWN_TAG)
    assert not check.authentic


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://dscc.example/q/abc",
        "https://dscc.example/t/chassis",
        "https://dscc.example/t/chassis?k=TEST-1&p=zz&m=00",
        "https://dscc.example/t/other?k=TEST-1&p=" + "00" * 16 + "&m=" + "00" * 8,
        "https://dscc.example/t/chassis?k=TEST-1&p=" + "00" * 16 + "&m=" + "00" * 8 + "&x=1",
        "https://dscc.example/t/chassis?k=a b&p=" + "00" * 16 + "&m=" + "00" * 8,
        "x" * 500,
    ],
)
def test_a_url_that_is_not_ours_is_malformed(url):
    check = verification.verify_nfc(url)
    assert (check.outcome, check.reason) == (Outcome.FAIL, Reason.MALFORMED)
    assert TagEvent.objects.get(reason=Reason.MALFORMED).authentic is None


def test_an_unknown_key_id_is_reported(chips):
    url = simulator.tap(chips[0]).replace("k=TEST-1", "k=NOPE-1")
    assert verification.verify_nfc(url).reason == Reason.UNKNOWN_KEY


def test_a_chassis_chip_presented_as_a_plate_tag_is_a_kind_mismatch(chips):
    url = simulator.tap(chips[0]).replace("/t/chassis", "/t/plate")
    check = verification.verify_nfc(url)
    assert check.reason == Reason.KIND_MISMATCH and check.tag == chips[0]


def test_a_blank_or_retired_tag_cannot_pass(actor):
    batch = services.create_batch(
        actor=actor,
        kind=TagKind.PLATE_NFC,
        supplier=keys.TEST_SUPPLIER,
        key_id=keys.TEST_KEY_ID,
        uids=["04AABBCCDDEE01"],
        simulated=True,
    )
    blank = batch.tags.get()
    assert nfc(blank).reason == Reason.NOT_PERSONALISED
    blank.status = TagStatus.RETIRED
    blank.save()
    assert nfc(blank).reason == Reason.TAG_RETIRED


def test_a_simulated_tag_is_refused_where_the_simulator_is_off(actor, settings, tmp_path):
    path = tmp_path / "prod.json"
    path.write_text(
        f'{{"keys": {{"PROD-1": {{"meta": "{"aa" * 16}", "file": "{"bb" * 16}"}}}}}}',
        encoding="utf-8",
    )
    settings.TAG_KEYS_FILE = str(path)
    settings.TAG_SIMULATOR_ENABLED = False
    batch = services.create_batch(
        actor=actor,
        kind=TagKind.CHASSIS_CHIP,
        supplier="ACME",
        key_id="PROD-1",
        quantity=1,
        simulated=True,
    )
    uid = bytes.fromhex("04AABBCCDDEE02")
    from apps.tags.models import Tag as T

    tag = T.objects.create(
        batch=batch, kind=batch.kind, uid=uid.hex().upper(), status=TagStatus.PERSONALISED
    )
    keyset = keys.get_store().keyset("PROD-1")
    mac = crypto.sdm_mac(
        crypto.diversify(keyset.file, uid, system_id=crypto.SYSTEM_IDS[batch.kind]),
        uid,
        1,
        b"CC&m=",
    )
    picc = crypto.encrypt_picc(keyset.meta, uid, 1, bytes(5))
    url = f"https://x.example/t/chassis?k=PROD-1&p={picc.hex()}&s=CC&m={mac.hex()}"
    check = verification.verify_nfc(url)
    assert check.reason == Reason.SIMULATED_REFUSED and check.tag == tag


# ------------------------------------------------------------------ what the tag is bound to


def test_a_chip_bound_to_the_expected_chassis_matches(chips, actor):
    chassis = uuid.uuid4()
    services.bind(actor=actor, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=chassis)
    check = nfc(chips[0], context=Context(chassis_id=chassis))
    assert check.ok and check.match == Match.MATCH
    assert TagEvent.objects.get(tag=chips[0], type=EventType.VERIFY_OK).context == {
        "chassis": str(chassis)
    }


def test_a_chip_from_another_chassis_is_a_mismatch(chips, actor):
    services.bind(actor=actor, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4())
    check = nfc(chips[0], context=Context(chassis_id=uuid.uuid4()))
    assert (check.outcome, check.reason, check.match) == (
        Outcome.FAIL,
        Reason.CONTEXT_MISMATCH,
        Match.MISMATCH,
    )
    assert check.authentic and not check.blocked  # a genuine chip on the wrong chassis: not a clone


def test_an_unbound_chip_does_not_match_an_expectation(chips):
    check = nfc(chips[0], context=Context(chassis_id=uuid.uuid4()))
    assert (check.reason, check.match) == (Reason.NOT_BOUND, Match.UNBOUND)


def test_an_expectation_about_another_kind_of_object_fails_closed(chips, actor):
    """X13.1 review: a chip cannot vouch for a plate when it is bound to a chassis; a check that
    names only other objects is not a pass."""
    services.bind(actor=actor, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4())
    check = nfc(chips[0], context=Context(plate_id=uuid.uuid4()))
    assert not check.ok and check.match == Match.MISMATCH
    assert check.reason == Reason.CONTEXT_MISMATCH and not check.blocked  # not a clone


# ------------------------------------------------------------------ UHF


@pytest.fixture
def plates(actor):
    return list(
        simulator.make_batch(actor=actor, kind=TagKind.PLATE_UHF, quantity=2).tags.order_by("uid")
    )


def test_a_uhf_read_with_a_good_answer_passes(plates):
    check = verification.verify_uhf(simulator.read(plates[0]))
    assert check.ok and check.authentic and check.match == Match.NOT_CHECKED
    assert (
        TagEvent.objects.filter(tag=plates[0], source="UHF", type=EventType.VERIFY_OK).count() == 1
    )


def test_the_same_uhf_answer_twice_is_a_replay(plates):
    read = simulator.read(plates[0])
    assert verification.verify_uhf(read).ok
    again = verification.verify_uhf(read)
    assert (again.reason, again.authentic, again.blocked) == (Reason.REPLAY, True, False)


def test_a_wrong_uhf_answer_raises_the_alarm_but_never_blocks(plates):
    """X13.1 review: a UHF answer needs no secret to garble (a TID is readable over the air), so
    it flags and alerts and cannot block a genuine plate, whatever TAG_CLONE_ACTION says."""
    check = verification.verify_uhf(simulator.read(plates[0], bad="wrong_answer"))
    assert (check.reason, check.authentic, check.blocked) == (Reason.BAD_TAM, False, False)
    assert fresh(plates[0]).status == TagStatus.PERSONALISED
    alarm = EventLog.objects.get(code="tag.clone_suspected")
    assert alarm.payload["blocked"] is False and alarm.payload["reason"] == Reason.BAD_TAM
    assert verification.verify_uhf(simulator.read(plates[0])).ok  # the next honest read passes


def test_a_very_long_epc_of_an_unknown_tag_is_recorded_not_a_server_error(plates):
    """Audit X13: the event's uid column holds 48 characters; a longer EPC used to overflow it
    (a database error and a 500) instead of an UNKNOWN_TAG record."""
    check = verification.verify_uhf(verification.UhfRead(epc="AB" * 30))
    assert check.reason == Reason.UNKNOWN_TAG
    assert TagEvent.objects.filter(uid="AB" * 24).exists()


def test_a_tamper_alarm_names_its_reason_and_a_verification_logs_no_key(chips, actor, caplog):
    """Audit X13: the tamper alarm's message has a reason; and what a check writes to the log is
    the UID and the outcome only, never a key, the PICC plaintext or a full MAC."""
    import logging

    caplog.set_level(logging.DEBUG)
    check = nfc(chips[0], bad="tamper_open")
    assert check.reason == Reason.TAMPER_OPEN
    alarm = EventLog.objects.get(code="tag.tamper_open")
    assert alarm.payload["reason"] == Reason.TAMPER_OPEN
    nfc(chips[1], bad="wrong_cmac")
    text = caplog.text.lower()
    keyset = keys.get_store().keyset(chips[0].batch.key_id)
    for secret in (keyset.meta, keyset.file, keyset.uhf):
        assert secret is not None and secret.hex() not in text
    assert chips[0].uid.lower() in text  # the UID is what is logged


def test_an_epc_copied_onto_another_chip_is_caught(plates):
    """The EPC can be rewritten: a known EPC read together with a different TID is a copy."""
    other = plates[1]
    read = verification.UhfRead(epc=plates[0].epc, tid=other.uid.replace(other.uid[:4], "E280", 1))
    check = verification.verify_uhf(read)
    assert (check.outcome, check.reason, check.blocked) == (
        Outcome.FAIL,
        Reason.TID_MISMATCH,
        False,
    )
    assert EventLog.objects.filter(code="tag.clone_suspected").exists()


def test_a_line_break_inside_a_tap_address_is_malformed_but_a_pasted_one_at_the_end_is_not(chips):
    url = simulator.tap(chips[0])
    assert verification.verify_nfc(url.replace("&m=", "\n&m=")).reason == Reason.MALFORMED
    assert verification.verify_nfc(url + "\n").ok  # the page trims what a person pastes


@pytest.mark.django_db(transaction=True)
def test_two_taps_of_the_same_address_at_once_give_one_pass_and_one_replay(chips):
    """The row lock on the tag: the counter cannot be used twice, however the taps interleave."""
    import threading

    from django.db import connection

    url = simulator.tap(chips[0])
    results: list[str] = []

    def run() -> None:
        try:
            check = verification.verify_nfc(url)
            results.append(check.reason or check.outcome)
        finally:
            connection.close()

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == sorted([Outcome.PASS, Reason.REPLAY])


def test_the_alarm_is_in_the_notification_catalogue_and_reaches_the_staff_by_default():
    """X13.1: an alarm nobody is told about is no alarm. The defaults name the CRO and the police
    administrator; an administrator edits them in the notification rules."""
    from apps.notify import catalogue, defaults

    for code in ("tag.clone_suspected", "tag.tamper_open"):
        assert code in catalogue.VARIABLES
        audiences = {a for a, _channels in defaults.DEFAULTS[code][0]}
        # audit X13: the roles come from the setting TAG_ALERT_ROLES (default CRO and police admin)
        assert audiences == {"TAG_ALERT"}
    context = catalogue.build(
        "tag.clone_suspected",
        {
            "uid": "04AABBCCDD0001",
            "kind": "CHASSIS_CHIP",
            "reason": "CLONE_BAD_CMAC",
            "blocked": True,
        },
    )
    assert context is not None and context.values["tag_uid"] == "04AABBCCDD0001"


def test_the_roles_of_the_setting_tag_alert_roles_are_the_ones_told(django_user_model):
    """Audit X13: the setting used to be copied into the payload and read by nobody."""
    from django.core.management import call_command

    from apps.core import settings_registry, settings_store
    from apps.enforcement.tests.test_enforcement import officer
    from apps.notify import audiences
    from apps.notify.catalogue import EventContext

    call_command("seed_permissions")
    call_command("seed_roles", "--add-missing")
    cro = officer(django_user_model, "cro")
    police = officer(django_user_model, "police_admin")

    def told() -> set[Any]:
        return {r.user.pk for r in audiences.resolve("TAG_ALERT", EventContext()) if r.user}

    assert {cro.pk, police.pk} <= told()  # the default roles
    definition = settings_registry.get_def("TAG_ALERT_ROLES")
    assert definition is not None
    settings_store.save_current("TAG_ALERT_ROLES", ["police_admin"], group=definition.group)
    assert police.pk in told() and cro.pk not in told()
