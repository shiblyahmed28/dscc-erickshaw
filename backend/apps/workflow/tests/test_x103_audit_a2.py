# ruff: noqa: F401, F811
# (the fixtures are imported from the earlier tests of the module and used by name)
"""X10.3 audit, block A2 (X3): regression tests for the medium findings.

1. X3.2: a reversed or refunded application or renewal fee stops the issue and the renewal, and
   flags the application for the officers.
2. X3.1: renewing an EXPIRED licence whose subject already holds a newer live licence is a 409,
   not a server error.
3. X3.3: a measured reading below zero is refused (a max-only limit would let it pass).

(The fourth, the Settings menu, is a frontend test: ``OfficerLayout.test.tsx`` and
``PermissionMatrix.test.tsx``.)
"""

import pytest

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.finance import payments
from apps.licensing import application_issue, checklists
from apps.licensing import services as licensing
from apps.licensing.models import Licence
from apps.licensing.tests.test_x33_checklists import boss, run_of, seeded
from apps.workflow import licence_apps
from apps.workflow.enums import ApplicationType, Flag
from apps.workflow.tests.test_x32_licence_apps import (
    approve_next,
    lapse,
    officer,
    pay_fee,
    person,
)

pytestmark = pytest.mark.django_db
T = ApplicationType


def _submitted_renewal(officer, person, licence):
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
    )
    app = pay_fee(app, officer)
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    return app


def _reverse_fee(app, officer):
    invoice = app.invoices.get(status="PAID")
    payment = invoice.payments.get(status="SUCCESS")
    payments.reverse_payment(actor=officer, payment_id=payment.pk, reason="bounced")
    app.refresh_from_db()
    return invoice


# ------------------------------------------------------------------ 1. fees stand at the issue


def test_a_reversed_renewal_fee_stops_the_renewal_and_flags_the_application(officer, person):
    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    end = licence.valid_until
    app = _submitted_renewal(officer, person, licence)
    _reverse_fee(app, officer)
    assert Flag.APP_FEE_REVERSED in app.flags
    with pytest.raises(ConflictError) as err:
        application_issue.issue_for_application(app, officer)
    assert err.value.code == "LICENCE_FEE_NOT_PAID"
    licence.refresh_from_db()
    assert licence.valid_until == end  # not extended


def test_paying_the_reversed_fee_again_lets_the_renewal_go_on(officer, person):
    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    end = licence.valid_until
    app = _submitted_renewal(officer, person, licence)
    _reverse_fee(app, officer)
    pay_fee(app, officer)  # the invoice is UNPAID again: paid a second time
    application_issue.issue_for_application(app, officer)
    licence.refresh_from_db()
    assert licence.valid_until > end


def test_a_refunded_application_fee_stops_the_issue(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    app = pay_fee(app, officer)
    app.invoices.filter(status="PAID").update(status="REFUNDED")
    with pytest.raises(ConflictError) as err:
        application_issue.issue_for_application(app, officer)
    assert err.value.code == "LICENCE_FEE_NOT_PAID"
    assert not Licence.objects.filter(source_application=app).exists()


def test_a_licence_already_made_is_returned_even_if_a_fee_is_later_refunded(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    app = pay_fee(app, officer)
    made = licensing.issue(
        actor=officer, kind="GARAGE", holder_person=person, source_application=app
    )
    app.invoices.filter(status="PAID").update(status="REFUNDED")
    assert application_issue.issue_for_application(app, officer).pk == made.pk  # idempotent


def test_the_fees_before_the_issue_are_the_application_and_the_licence_fee(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert licence_apps.fees_before_issue(app) == {"GAR_APP", "GAR_LIC"}


# ------------------------------------------------------------------ 2. renew → 409


def test_renewing_an_expired_licence_whose_subject_has_a_new_one_is_a_conflict(
    officer, person, ward
):
    garage = ward  # any row will do as the subject: the one-live rule is per kind and subject
    old = licensing.issue(actor=officer, kind="GARAGE", holder_person=person, subject=garage)
    lapse(old)
    new = licensing.issue(actor=officer, kind="GARAGE", holder_person=person, subject=garage)
    with pytest.raises(ConflictError) as err:
        licensing.renew(actor=officer, licence=old)
    assert err.value.code == "LICENCE_ALREADY_HELD"
    old.refresh_from_db()
    new.refresh_from_db()
    assert old.status == "EXPIRED" and new.status == "ACTIVE"


# ------------------------------------------------------------------ 3. negative readings


@pytest.mark.parametrize("reading", ["-5", "-0.01"])
def test_a_negative_reading_is_refused_under_a_max_only_limit(boss, seeded, reading):
    run = run_of(boss, "MODEL_TEST", T.MANUFACTURER_LICENCE)
    with pytest.raises(BusinessRuleError) as err:
        checklists.save_answers(
            actor=boss, run=run, answers=[{"item": "safety.horn", "number": reading}]
        )
    assert err.value.code == "CHECKLIST_VALUE_INVALID"


def test_zero_and_a_positive_reading_are_kept(boss, seeded):
    run = run_of(boss, "MODEL_TEST", T.MANUFACTURER_LICENCE)
    checklists.save_answers(actor=boss, run=run, answers=[{"item": "safety.horn", "number": "0"}])
    checklists.save_answers(actor=boss, run=run, answers=[{"item": "safety.horn", "number": "80"}])
