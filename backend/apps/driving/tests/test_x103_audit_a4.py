# ruff: noqa: F401, F811
# (the fixtures are imported from the earlier tests of the module and used by name)
"""X10.3 audit, block A4 (X6): the learner permit takes a place of the DRIVING limit.

The application waits in ISSUED with its permit until the exam; ISSUED is not an open state,
so before the fix a second application got a second permit (and later a second licence)."""

import pytest

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.driving.tests.test_x61_driving_licence import (
    applicant,
    officer,
    open_task,
    pay_learner_fee,
    submitted,
)
from apps.licensing.models import Licence
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType

pytestmark = pytest.mark.django_db


def test_a_live_learner_permit_takes_the_driving_place(officer, applicant):
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING_MODE", value="BLOCK")
    app = pay_learner_fee(submitted(officer, applicant), officer)
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    assert app.state == ApplicationState.ISSUED
    assert Licence.objects.filter(source_application=app, kind="LEARNER").exists()
    with pytest.raises(BusinessRuleError):
        licence_apps.create(
            actor=officer, type=ApplicationType.DRIVING_LICENCE, applicant=applicant
        )


def test_a_closed_permit_no_longer_counts(officer, applicant):
    from apps.person.nid_limits import NidLimitService

    app = pay_learner_fee(submitted(officer, applicant), officer)
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    before = NidLimitService.check(applicant, "DRIVING").count
    Licence.objects.filter(pk=permit.pk).update(status="CLOSED")
    assert NidLimitService.check(applicant, "DRIVING").count == before - 1
