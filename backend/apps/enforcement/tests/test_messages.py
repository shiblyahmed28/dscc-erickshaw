# ruff: noqa: F811
"""W8 to W11 check: enforcement and accident events really produce messages."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.notify import catalogue
from apps.notify.models import Message
from apps.notify.services import handle_event
from apps.workflow.tests.test_engine import masters  # noqa: F401

from .. import services
from .test_enforcement import (  # noqa: F401
    case_officer,
    division,
    officer,
    owner_person,
    seeds,
    vehicle,
)
from .test_security import new_case

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def templates(db, seeds):
    call_command("seed_templates", verbosity=0)


def last_event(code):
    return EventLog.objects.filter(code=code).latest("id")


def record(actor, division, vehicle, **kw):
    kw.setdefault("accident_date", timezone.localdate())
    return services.record_accident(
        actor=actor,
        vehicle_id=vehicle.pk if vehicle else None,
        police_division_id=division.pk,
        location_bn="ওয়ারী",
        location_en="Wari",
        **kw,
    )


def test_an_accident_reaches_the_dscc_officers_of_the_zone(django_user_model, division, vehicle):
    police = officer(django_user_model, "police_admin", division)
    dscc = officer(django_user_model, "officer")
    record(police, division, vehicle)
    event = last_event("accident.recorded")
    assert catalogue.build(event.code, event.payload) is not None
    handle_event(event.pk)
    assert Message.objects.filter(event=event, recipient_key=f"user:{dscc.pk}").exists()


@pytest.mark.parametrize("code", ["enforcement.case_filed", "enforcement.case_withdrawn"])
def test_a_case_event_has_a_message_context(case_officer, division, vehicle, code):
    case = new_case(case_officer, division, vehicle)
    if code.endswith("withdrawn"):
        services.withdraw_case(case=case, actor=case_officer)
    ctx = catalogue.build(code, last_event(code).payload)
    assert ctx is not None and ctx.values["case_no"] == case.case_no


def test_an_accident_needs_a_subject_and_a_past_date(django_user_model, division, vehicle):
    police = officer(django_user_model, "police_admin", division)
    with pytest.raises(BusinessRuleError) as e:
        record(police, division, None)
    assert e.value.code == "ACCIDENT_SUBJECT_REQUIRED"
    with pytest.raises(BusinessRuleError) as e:
        record(
            police,
            division,
            vehicle,
            accident_date=timezone.localdate() + timedelta(days=1),
        )
    assert e.value.code == "ACCIDENT_DATE_IN_FUTURE"
