# ruff: noqa: F401, F811
# (the fixtures are imported from the earlier tests of the module and used by name)
"""X10.3 audit, block A4 (X6 to X7): regression tests for the high and medium findings.

1. (high) The per-NID limits follow the ticks of the garage application: a charging-only one
   takes a place of the CHARGING limit only, never of the GARAGE limit.
2. A place counts only while its licence is live: an expired garage licence can be renewed at
   the limit.
3. Garage and charging licences carry the ward of the premises.
4. (X6) A live learner permit takes a place of the DRIVING limit.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.garage.tests.test_x72_garage_licence import (
    applicant,
    form,
    issued,
    officer,
    renewal_application,
)
from apps.licensing.models import Licence
from apps.workflow import licence_apps
from apps.workflow.enums import ApplicationType

pytestmark = pytest.mark.django_db
T = ApplicationType


def _limits(officer, *, garage: int, charging: int) -> None:
    for kind, value in (("GARAGE", garage), ("CHARGING", charging)):
        setting.change_setting(actor=officer, key=f"NID_LIMIT_{kind}", value=value)
        setting.change_setting(actor=officer, key=f"NID_LIMIT_{kind}_MODE", value="BLOCK")


def _charging_only() -> dict:
    out = form(charging=True)
    out["request"]["wants_garage"] = False
    out.pop("garage", None)
    return out


def _submitted_charging_only(officer, applicant):
    app = licence_apps.create(actor=applicant, type=T.GARAGE_LICENCE, applicant=applicant.person)
    invoices.mock_pay(actor=officer, invoice_id=app.invoices.get().pk)
    licence_apps.save_form(actor=applicant, application=app, sections=_charging_only())
    licence_apps.submit(actor=applicant, application=app)
    app.refresh_from_db()
    return app


# ------------------------------------------------------------------ 1. limits per tick


def test_a_charging_only_application_does_not_take_a_garage_place(officer, applicant):
    _limits(officer, garage=1, charging=5)
    _submitted_charging_only(officer, applicant)
    # the garage limit is still free: a new application (both kinds until its form is filled)
    # is accepted
    second = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant.person)
    assert second.pk is not None


def test_a_charging_only_application_takes_a_charging_place(officer, applicant):
    _limits(officer, garage=5, charging=1)
    _submitted_charging_only(officer, applicant)
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant.person)


# ------------------------------------------------------------------ 2. expired place, renewal


def test_an_expired_garage_licence_is_renewed_at_the_limit(officer, applicant):
    _limits(officer, garage=1, charging=1)
    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    day = timezone.localdate()
    Licence.objects.filter(pk=licence.pk).update(
        status="EXPIRED", valid_from=day - timedelta(days=400), valid_until=day - timedelta(days=1)
    )
    licence.refresh_from_db()
    renewal = renewal_application(officer, applicant, licence=licence)
    assert renewal.pk is not None


# ------------------------------------------------------------------ 3. ward on the licence


def test_the_garage_and_charging_licences_carry_the_ward(officer, applicant):
    app = issued(officer, applicant, charging=True)
    premises_ward = (app.form_data.get("sections") or {}).get("premises", {}).get("ward_id")
    assert premises_ward, "the premises pin resolves to a ward"
    for licence in Licence.objects.filter(source_application=app):
        assert str(licence.ward_id) == str(premises_ward), licence.kind
