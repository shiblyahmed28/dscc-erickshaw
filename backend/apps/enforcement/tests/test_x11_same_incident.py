# ruff: noqa: F811
"""X11 final review, D-02: the same offence filed twice for one incident is warned about, and
filed only when the officer confirms."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.enforcement.models import EnfCase
from apps.enforcement.tests.test_x41 import (  # noqa: F401
    FILE_URL,
    SIGNAL,
    SPEED,
    api,
    body,
    case_officer,
    clerk,
    division,
    fees,
    issued,
    masters,
    object_store,
    person,
    seeds,
    setting,
    world,
)

pytestmark = pytest.mark.django_db


def send(user, payload, key="", url=FILE_URL, **over):
    extra = {"HTTP_IDEMPOTENCY_KEY": key} if key else {}
    return api(user).post(url, {**payload, **over}, format="json", **extra)


def test_the_same_incident_is_warned_about_and_filed_when_confirmed(issued, case_officer, division):
    payload = body(division, issued["reg"].vehicle_id, codes=(SPEED,))
    first = send(case_officer, payload)
    assert first.status_code == 201, first.content
    number = first.json()["cases"][0]["case_no"]
    # the same key serves the refused try and the confirmed one, as on the officer's screen
    warned = send(case_officer, payload, key="same")
    assert warned.status_code == 409 and warned.json()["code"] == "CASE_POSSIBLE_DUPLICATE"
    assert warned.json()["data"]["case_nos"] == [number] and number in warned.json()["message_en"]
    assert EnfCase.objects.count() == 1
    done = send(case_officer, payload, key="same", confirm_duplicate=True)
    assert done.status_code == 201, done.content
    assert EnfCase.objects.count() == 2


def test_one_repeated_offence_stops_the_whole_filing(issued, case_officer, division):
    vehicle = issued["reg"].vehicle_id
    assert send(case_officer, body(division, vehicle, codes=(SPEED,))).status_code == 201
    assert send(case_officer, body(division, vehicle)).status_code == 409
    assert EnfCase.objects.count() == 1


def test_the_single_case_call_warns_too(issued, case_officer, division):
    payload = body(division, issued["reg"].vehicle_id, codes=(SPEED,))
    payload["offence_code"] = payload.pop("offence_codes")[0]
    url = "/api/v1/enforcement/cases/"
    assert send(case_officer, payload, url=url).status_code == 201
    assert send(case_officer, payload, url=url).status_code == 409
    assert send(case_officer, payload, url=url, confirm_duplicate=True).status_code == 201


def test_another_offence_time_or_a_withdrawn_case_is_no_duplicate(issued, case_officer, division):
    vehicle = issued["reg"].vehicle_id
    speed = body(division, vehicle, codes=(SPEED,))
    first = send(case_officer, speed)
    assert send(case_officer, body(division, vehicle, codes=(SIGNAL,))).status_code == 201
    earlier = (timezone.now() - timedelta(minutes=61)).isoformat()
    assert send(case_officer, speed, occurred_at=earlier).status_code == 201
    case = EnfCase.objects.get(pk=first.json()["cases"][0]["id"])
    EnfCase.objects.filter(pk=case.pk).update(status="WITHDRAWN")
    assert send(case_officer, speed).status_code == 201


def test_the_window_is_a_setting_and_zero_turns_it_off(issued, case_officer, division):
    speed = body(division, issued["reg"].vehicle_id, codes=(SPEED,))
    assert send(case_officer, speed).status_code == 201
    earlier = (timezone.now() - timedelta(minutes=90)).isoformat()
    setting("ENF_DUPLICATE_WINDOW_MINUTES", 120)
    assert send(case_officer, speed, occurred_at=earlier).status_code == 409
    setting("ENF_DUPLICATE_WINDOW_MINUTES", 0)
    assert send(case_officer, speed).status_code == 201
