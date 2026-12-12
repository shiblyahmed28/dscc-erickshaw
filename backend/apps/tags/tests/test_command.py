"""X13.1: ``manage.py tag_sim`` makes batches and taps them (good and bad)."""

import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.tags.enums import TagStatus
from apps.tags.models import Tag, TagEvent

pytestmark = pytest.mark.django_db


def run(*args):
    out = StringIO()
    call_command("tag_sim", *args, stdout=out)
    return out.getvalue()


def uids_of(text):
    return re.findall(r"^  ([0-9A-F]{14,24})$", text, re.MULTILINE)


def test_a_batch_a_good_tap_and_the_bad_taps():
    made = run("batch", "--kind", "CHASSIS_CHIP", "--count", "2")
    uid = uids_of(made)[0]
    assert "x2 (RECEIVED)" in made and len(uids_of(made)) == 2
    assert Tag.objects.filter(
        uid=uid, status=TagStatus.PERSONALISED, batch__simulated=True
    ).exists()
    good = run("tap", uid, "--verify")
    assert "/t/chassis?k=TEST-1&p=" in good and "PASS" in good and "authentic: True" in good
    for _ in range(2):
        run("tap", uid, "--verify")
    wrong = run("tap", uid, "--bad", "wrong_cmac", "--verify")
    assert "CLONE_BAD_CMAC" in wrong and "blocked: True" in wrong
    assert TagEvent.objects.filter(tag__uid=uid, reason="CLONE_BAD_CMAC").exists()


def test_each_bad_tap_is_named_in_its_result():
    uid = uids_of(run("batch", "--kind", "PLATE_NFC", "--count", "3"))[0]
    run("tap", uid, "--verify")
    assert "TAMPER_OPEN" in run("tap", uid, "--bad", "tamper_open", "--verify")
    assert "UNKNOWN_TAG" in run("tap", uid, "--bad", "unknown_uid", "--verify")
    assert "COUNTER_JUMP" in run("tap", uid, "--bad", "jump", "--verify")


def test_a_uhf_batch_is_read_with_and_without_tam():
    uid = uids_of(run("batch", "--kind", "PLATE_UHF", "--count", "1"))[0]
    assert "PASS" in run("read", uid, "--verify")
    assert "IDENTIFIED" in run("read", uid, "--bad", "no_tam", "--verify")
    assert "CLONE_BAD_TAM" in run("read", uid, "--bad", "wrong_answer", "--verify")


def test_list_shows_simulated_tags_only():
    run("batch", "--count", "1")
    assert len(run("list").strip().splitlines()) == 1


def test_an_unknown_tag_and_a_server_with_the_simulator_off_are_refused(settings):
    with pytest.raises(CommandError, match="no simulated tag"):
        run("tap", "04000000000000")
    settings.TAG_SIMULATOR_ENABLED = False
    with pytest.raises(CommandError, match="simulator is off"):
        run("batch")
