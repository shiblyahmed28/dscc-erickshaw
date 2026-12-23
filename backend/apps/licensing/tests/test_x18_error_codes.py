"""G-018: refusals of the licensing and driving services that no other test reaches."""

from datetime import date

import pytest
from django.db import IntegrityError

from apps.core import settings_store
from apps.core.tests.refusals import refused
from apps.driving import exam
from apps.licensing import checklists, numbers
from apps.licensing.enums import ChecklistKind, LicenceKind
from apps.licensing.models import ChecklistTemplate

pytestmark = pytest.mark.django_db


def test_a_validity_setting_must_be_a_number_and_a_unit(monkeypatch):
    monkeypatch.setattr(settings_store, "get_value", lambda *a, **k: "soon")
    refused(
        "LICENCE_VALIDITY_INVALID",
        numbers.validity_of,
        LicenceKind.GARAGE,
        on=date(2026, 12, 1),
    )


def test_there_is_no_exam_booking_to_cancel(monkeypatch):
    monkeypatch.setattr(exam, "booked_appointment", lambda app: None)
    refused("DL_EXAM_NOT_BOOKED", exam.cancel_booking, actor=None, app=None, reason="x")


def test_two_publishers_of_one_checklist_kind_do_not_both_win(monkeypatch):
    def lost_the_race(*args, **kwargs):
        raise IntegrityError("duplicate version")

    monkeypatch.setattr(ChecklistTemplate, "save", lost_the_race)
    monkeypatch.setattr(checklists, "_clean_item", lambda item, where: {"code": "one"})
    refused(
        "CHECKLIST_TEMPLATE_BUSY",
        checklists.publish_template,
        actor=None,
        kind=ChecklistKind.values[0],
        name_bn="ক",
        name_en="A",
        sections=[{"code": "general", "name_bn": "ক", "name_en": "A", "items": [{}]}],
    )
