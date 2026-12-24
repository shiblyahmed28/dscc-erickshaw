"""X6.3: the driving licence — the issue after the exam, its lifecycle and the retirement of the
old driver card.

The "done when" of the prompt: a full path from the application to the licence, a renewal that
extends it by five years, and the assignment rule that works when it is on.

The rules are tested with the setting that governs them changed: the medical certificate of a
renewal, the assignment rule, the validity of the licence.
"""

# ruff: noqa: F811 (the fixtures are imported from the learner permit's and the exam's tests)
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.licensing.models import Licence
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, TaskStatus
from apps.workflow.models import ApprovalTask

from .test_x61_driving_licence import (  # noqa: F401 (the fixtures of the learner permit)
    applicant,
    officer,
    pay_learner_fee,
    start,
    submitted,
)
from .test_x62_exam import (  # noqa: F401 (the fixtures and helpers of the exam)
    examiner,
    passing_run,
    with_permit,
)

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


def pass_the_exam(officer, app):
    """The examiner sits the applicant: the exam is passed."""
    from apps.driving import exam

    run = passing_run(officer, app)
    exam.record_attempt(actor=officer, app=app, run=run)
    app.refresh_from_db()
    return app


def approve_exam(officer, app):
    """The examiner approves the exam stage: the chain moves on to the licence fee."""
    task = app.workflow_steps.filter(code="EXAM").first().tasks.filter(status="PENDING").first()
    assert task is not None, app.state
    approvals.approve(actor=officer, task=task, comment="passed")
    app.refresh_from_db()
    return app


def pay_licence_fee(officer, app):
    """The driving licence fee invoice of the chain's second payment stage is paid."""
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    assert invoice.lines.filter(code="DL_LIC").exists()
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    return app


def open_task(app, code: str = ""):
    qs = ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING).select_related(
        "step"
    )
    if code:
        qs = qs.filter(step__code=code)
    task = qs.order_by("step__step_no").first()
    assert task is not None, app.state
    return task


def licensed(examiner, applicant):
    """The whole path: the application, the permit, the exam, the fee, the decision, the licence."""
    app = with_permit(examiner, applicant)
    app = pass_the_exam(examiner, app)
    app = approve_exam(examiner, app)
    app = pay_licence_fee(examiner, app)
    task = open_task(app, "DECISION")
    assert task.step.role.code == "dl_issuing_officer"
    approvals.approve(actor=examiner, task=task, comment="documents are in order")
    app.refresh_from_db()
    return app


# ------------------------------------------------------------------ the chain tail


def test_the_chain_ends_with_the_fee_the_decision_and_the_second_issue(examiner, applicant):
    """X6.3: the driving chain issues twice — the permit first, the DRIVING licence last."""
    app = with_permit(examiner, applicant)
    steps = list(app.workflow_steps.order_by("step_no").values_list("code", flat=True))
    assert steps == [
        "SUBMIT",
        "LEARNER_FEE",
        "VERIFICATION",
        "ISSUE",
        "EXAM",
        "LICENCE_FEE",
        "DECISION",
        "ISSUE_LICENCE",
    ]
    issuing = app.workflow_steps.filter(system_action="ISSUE_LICENCE").order_by("step_no")
    assert [s.step_no for s in issuing] == [4, 8]


def test_a_passed_exam_opens_the_licence_fee(examiner, applicant):
    """The exam is passed and approved → the driving licence fee is invoiced."""
    app = with_permit(examiner, applicant)
    app = pass_the_exam(examiner, app)
    app = approve_exam(examiner, app)
    assert app.state == S.LICENCE_FEE_DUE
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None
    assert invoice.lines.filter(code="DL_LIC").exists()
    # the decision comes after this fee, so the citizen does not read "approved" (X11, I-43)
    from apps.citizen.next_actions import next_action

    step = next_action(app)
    assert "Approved" not in step["text_en"] and "passed" in step["text_en"]


def test_the_driving_licence_is_issued_after_the_exam_and_the_decision(examiner, applicant):
    """The full path: a DRIVING licence, valid five years, and the permit closed."""
    app = licensed(examiner, applicant)
    assert app.state == S.ISSUED
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    assert licence.holder_person_id == applicant.pk
    assert licence.licence_no.startswith("DSCC-DL-")
    # the last valid day is the day before the same date after the validity (60 months)
    assert (licence.valid_until - licence.valid_from).days == 1825


def test_the_learner_permit_is_closed_when_the_driving_licence_is_issued(examiner, applicant):
    """ADR-X54: the permit is closed, stays readable, and the driving licence is the live one."""
    app = licensed(examiner, applicant)
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    permit.refresh_from_db()
    assert permit.status == "CLOSED"
    assert permit.status_reason == "DL_SUPERSEDED_BY_DRIVING_LICENCE"
    assert permit.events.filter(type="CLOSED").exists()
    driving = Licence.objects.get(source_application=app, kind="DRIVING")
    assert driving.status == "ACTIVE"


def test_the_issue_is_idempotent(examiner, applicant):
    """The prompt's first test: a repeat of the stage returns the same licence."""
    from apps.driving import issue

    app = licensed(examiner, applicant)
    before = Licence.objects.get(source_application=app, kind="DRIVING")
    assert issue.on_issue_stage(app, None, examiner) is True
    after = Licence.objects.get(source_application=app, kind="DRIVING")
    assert after.pk == before.pk
    assert Licence.objects.filter(source_application=app, kind="DRIVING").count() == 1


def test_the_driving_licence_is_not_issued_while_the_licence_fee_is_unpaid(examiner, applicant):
    """The fee must stand: a reversed or refunded payment stops the issue."""
    from apps.finance import payments

    app = with_permit(examiner, applicant)
    app = pass_the_exam(examiner, app)
    app = approve_exam(examiner, app)
    app = pay_licence_fee(examiner, app)
    invoice = app.invoices.filter(status="PAID").order_by("-created_at").first()
    payment = invoice.payments.first()
    payments.reverse_payment(actor=examiner, payment_id=payment.pk, reason="the money came back")
    app.refresh_from_db()
    task = open_task(app, "DECISION")
    with pytest.raises(BusinessRuleError) as caught:
        approvals.approve(actor=examiner, task=task, comment="ok")
    assert caught.value.code == "DL_FEE_NOT_PAID"
    assert not Licence.objects.filter(source_application=app, kind="DRIVING").exists()


def test_a_disapproval_rejects_the_application_and_the_permit_stays_valid(examiner, applicant):
    """ADR-X54: a disapproval rejects the application; the learner permit stays valid."""
    app = with_permit(examiner, applicant)
    app = pass_the_exam(examiner, app)
    app = approve_exam(examiner, app)
    app = pay_licence_fee(examiner, app)
    task = open_task(app, "DECISION")
    approvals.reject(
        actor=examiner,
        task=task,
        reason_bn="পরীক্ষার স্কোরশিটে স্বাক্ষর নেই",
        reason_en="the exam score sheet carries no signature",
    )
    app.refresh_from_db()
    assert app.state == S.REJECTED
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    permit.refresh_from_db()
    assert permit.status == "ACTIVE"
    assert not Licence.objects.filter(source_application=app, kind="DRIVING").exists()


def test_the_driving_licence_pdf_carries_no_brta_line(examiner, applicant):
    """ADR-X89: the human removed the "not a BRTA licence" line from the paper."""
    from apps.licensing import documents as licensing_documents

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    context = licensing_documents.context(licence)
    assert context["note_bn"] == "" and context["note_en"] == ""
    assert context["qr"]  # the QR is on the paper
    assert context["title_bn"] == "ই-রিকশা ড্রাইভিং লাইসেন্স"


def test_the_applicant_is_told_the_licence_is_issued(examiner, applicant):
    """The licence issued is an SMS key event (REVISION_X §9)."""
    from apps.core.models import EventLog

    licensed(examiner, applicant)
    assert EventLog.objects.filter(code="driving.licence_issued").exists()


def test_the_driver_profile_is_created_for_the_holder(examiner, applicant):
    """REVISION_X §8.3 step 7: the licence is added to the driver profile (created if missing)."""
    from apps.person.models import DriverProfile

    app = licensed(examiner, applicant)
    profile = DriverProfile.objects.filter(person=applicant).first()
    assert profile is not None
    assert Licence.objects.filter(source_application=app, kind="DRIVING").exists()


def test_the_driving_licence_is_shown_on_the_driver_profile(examiner, applicant):
    """X6.3: the driver's page shows the DSCC driving licence."""
    from apps.fleet import profiles

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    block = profiles._driving_licence_block(applicant, timezone.localdate())
    assert block is not None
    assert block["licence_no"] == licence.licence_no
    assert block["status"] == "ACTIVE"
    assert block["active"] is True
    assert block["expired"] is False
    assert block["valid_until"] == licence.valid_until.isoformat()


# ------------------------------------------------------------------ the licence's own life


def test_a_driving_licence_can_be_suspended_and_reinstated(examiner, applicant):
    """X6.3: the X3.1 actions work on the driving licence: suspend, then reinstate."""
    from apps.licensing import services as licensing_services

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")

    licensing_services.suspend(actor=examiner, licence=licence, reason="the papers were forged")
    licence.refresh_from_db()
    assert licence.status == "SUSPENDED"
    assert licence.events.filter(type="SUSPENDED").exists()

    licensing_services.reinstate(actor=examiner, licence=licence, reason="the papers are in order")
    licence.refresh_from_db()
    assert licence.status == "ACTIVE"
    assert licence.events.filter(type="REINSTATED").exists()


def test_a_cancelled_driving_licence_is_no_longer_valid(examiner, applicant):
    """X6.3: a cancelled driving licence does not pass the validity check."""
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing import services as licensing_services

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    assert licensing_selectors.is_valid(licence, timezone.localdate())

    licensing_services.cancel(actor=examiner, licence=licence, reason="the holder asked for it")
    licence.refresh_from_db()
    assert licence.status == "CANCELLED"
    assert not licensing_selectors.is_valid(licence, timezone.localdate())


# ------------------------------------------------------------------ the QR and the case


def test_the_driving_licence_carries_a_qr_that_leads_to_its_profile(examiner, applicant):
    """X6.3: the QR on the licence resolves to the licence profile, where a case may be filed."""
    from apps.fleet import qr_services

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")

    token = qr_services.live_target_token("LICENCE", licence.pk)
    assert token is not None
    assert token.target_id == licence.pk


def test_a_case_about_a_driving_licence_is_paid_by_the_driver(examiner, applicant):
    """X6.3: the payer of a case about a driving licence is the driver (the holder)."""
    from apps.enforcement import payers

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")

    subject = payers.resolve(subject_type="DRIVING_LICENCE", subject_id=licence.pk)
    assert subject.payer == applicant
    assert subject.driver_profile is not None


# ------------------------------------------------------------------ the renewal


def medical_file(officer):
    """A medical certificate file to attach to a renewal."""
    from apps.core.models import File

    return File.objects.create(
        object_key="t/med.pdf",
        original_name="med.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=officer,
    )


def renewal_application(officer, applicant, *, licence=None, medical=True):
    """A renewal application for the driving licence of the applicant: the fee is paid, the form
    is stored and the submit is done."""
    licence = licence or Licence.objects.get(
        source_application__applicant_person=applicant, kind="DRIVING"
    )
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=applicant, renews=licence.pk
    )
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    if medical:
        licence_apps.attach_documents(
            actor=officer,
            application=app,
            documents={"medical_certificate": [medical_file(officer).pk]},
        )
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    return app, licence


def run_renewal(officer, app):
    """The renewal chain: the verification, the decision and the issue (no exam, no retest)."""
    for document in app.documents.all():
        approvals.verify_document(
            actor=officer, application=app, document=document, status="VERIFIED"
        )
    for _ in range(3):  # verification, decision, issue
        task = (
            ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
            .select_related("step")
            .order_by("step__step_no")
            .first()
        )
        if task is None:
            break
        approvals.approve(actor=officer, task=task, comment="ok")
        app.refresh_from_db()
    return app


def test_a_renewal_extends_the_licence_by_five_years(examiner, applicant):
    """The prompt's second test: the renewal dates. Five years from the day after the last one."""
    from apps.compliance.services import add_months
    from apps.licensing import services as licensing_services

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    last_day = licence.valid_until
    issued_on = licence.valid_from

    renewed = licensing_services.renew(actor=examiner, licence=licence, application=None)
    # the licence keeps its issue day; the new period runs 60 months (the setting) from the day
    # after the last one
    assert renewed.valid_from == issued_on
    assert renewed.valid_until == add_months(last_day + timedelta(days=1), 60) - timedelta(days=1)


def test_a_renewal_application_renews_the_driving_licence(examiner, applicant):
    """The renewal chain (no exam, no retest) extends the licence it renews."""
    from apps.compliance.services import add_months

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    last_day = licence.valid_until

    renewal, _ = renewal_application(examiner, applicant, licence=licence)
    invoice = renewal.invoices.get()
    assert invoice.status == "PAID"
    assert invoice.lines.filter(code="DL_RENEW").exists()
    renewal = run_renewal(examiner, renewal)
    assert renewal.state == S.ISSUED

    licence.refresh_from_db()
    assert licence.valid_until == add_months(last_day + timedelta(days=1), 60) - timedelta(days=1)
    assert licence.events.filter(type="RENEWED").exists()


def test_a_renewal_pays_the_renewal_fee_of_the_driving_licence(examiner, applicant):
    """``DL_RENEW`` is the fee of a driving licence renewal (the fee table)."""
    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    renewal, _ = renewal_application(examiner, applicant, licence=licence)
    invoice = renewal.invoices.get()
    assert invoice.lines.get().code == "DL_RENEW"


def test_the_renewal_needs_a_medical_certificate_when_the_setting_is_on(examiner, applicant):
    """``DL_RENEWAL_REQUIRES_MEDICAL`` decides; the gate refuses a renewal without it."""
    from apps.workflow import required_documents

    setting.change_setting(actor=examiner, key="DL_RENEWAL_REQUIRES_MEDICAL", value=True)
    keys = {
        d.key
        for d in required_documents.documents_for(T.LICENCE_RENEWAL, kind="DRIVING")
        if d.required
    }
    assert "medical_certificate" in keys

    # the gate refuses a renewal without it
    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    with pytest.raises(BusinessRuleError) as caught:
        renewal_application(examiner, applicant, licence=licence, medical=False)
    assert caught.value.code == "DOCUMENTS_MISSING"

    setting.change_setting(actor=examiner, key="DL_RENEWAL_REQUIRES_MEDICAL", value=False)
    keys = {
        d.key
        for d in required_documents.documents_for(T.LICENCE_RENEWAL, kind="DRIVING")
        if d.required
    }
    assert "medical_certificate" not in keys


# ------------------------------------------------------------------ the assignment rule


def test_the_assignment_setting_is_off_by_default(officer):
    """``DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`` is off (the prompt's Decisions table)."""
    from apps.core import settings_registry

    definition = settings_registry.get_def("DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT")
    assert definition is not None
    assert definition.default is False


@pytest.fixture
def driver_and_vehicle(officer, applicant):
    """A driver (with a driver profile) and a vehicle to assign them to."""
    from apps.fleet import services as fleet_services
    from apps.fleet.enums import Shift
    from apps.fleet.tests.factories import make_driver

    driver = make_driver(officer)
    vehicle = fleet_services.create_vehicle(
        actor=officer,
        owner_person_id=applicant.pk,
        chassis_no="CH000001",
        motor_no="MT000001",
        passenger_capacity=4,
    )
    return driver, vehicle, Shift.DAY


def test_the_assignment_rule_refuses_a_driver_without_a_valid_licence_when_it_is_on(
    officer, driver_and_vehicle
):
    """The prompt's fourth test: with the setting on, a driver may not be assigned without a
    valid driving licence."""
    from apps.fleet import services as fleet_services

    driver, vehicle, shift = driver_and_vehicle
    setting.change_setting(actor=officer, key="DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT", value=True)
    with pytest.raises(BusinessRuleError) as caught:
        fleet_services.assign_driver(
            actor=officer, vehicle=vehicle, driver_person_id=driver.pk, shift=shift
        )
    assert caught.value.code == "DRIVER_LICENCE_REQUIRED"


def test_the_assignment_rule_lets_a_driver_without_a_licence_through_when_it_is_off(
    officer, driver_and_vehicle
):
    """With the setting off, the rule is not applied: the assignment goes through."""
    from apps.fleet import services as fleet_services

    driver, vehicle, shift = driver_and_vehicle
    setting.change_setting(actor=officer, key="DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT", value=False)
    assignment = fleet_services.assign_driver(
        actor=officer, vehicle=vehicle, driver_person_id=driver.pk, shift=shift
    )
    assert assignment.driver_person_id == driver.pk


def test_the_assignment_rule_lets_a_driver_with_a_valid_licence_through(
    examiner, applicant, officer, driver_and_vehicle
):
    """With the setting on, a driver **with** a valid licence is assigned."""
    from apps.fleet import services as fleet_services

    driver, vehicle, shift = driver_and_vehicle
    setting.change_setting(actor=officer, key="DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT", value=True)
    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    licence.holder_person = driver
    licence.save(update_fields=["holder_person"])
    assignment = fleet_services.assign_driver(
        actor=officer, vehicle=vehicle, driver_person_id=driver.pk, shift=shift
    )
    assert assignment.driver_person_id == driver.pk


# ------------------------------------------------------------------ the retired driver card


def test_the_driver_card_type_cannot_be_created_any_more(officer, applicant):
    """The prompt's third test: the retired type cannot be created."""
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.create(actor=officer, type=T.DRIVER_CARD, applicant=applicant)
    # XR-2: only the retirement's own refusal; "INVALID" would pass with the retirement removed
    assert caught.value.code == "APPLICATION_TYPE_RETIRED"


def test_the_old_driver_licence_rows_stay_readable(officer, applicant):
    """Old cards stay readable: the rows of the retired table are still there to read."""
    from datetime import date

    from apps.person.models import DriverLicence, DriverProfile

    # nothing of the retired system is written any more, but the table and its rows remain
    assert DriverLicence._meta.db_table == "person_driver_licence"
    # XR-2: an old row is read back (the count ">= 0" could never fail)
    profile = DriverProfile.objects.create(person=applicant, driver_no="OLD-DRV-READ")
    old = DriverLicence.objects.create(
        driver_profile=profile,
        licence_no="OLD-DL-READ",
        issue_date=date(2024, 3, 1),
        expiry_date=date(2025, 3, 1),
        status="ACTIVE",
    )
    read = DriverLicence.objects.get(pk=old.pk)
    assert read.licence_no == "OLD-DL-READ"
    assert read.driver_profile.person_id == applicant.pk


def test_the_retired_type_gets_no_new_policy_and_a_leftover_one_is_closed(officer):
    """ADR-X54: the policy of a retired type is **closed, not deleted**.

    The seed does not create one, so no new work can start on the type. A policy left over from
    before the retirement is closed by the seed, so the applications already on the way keep their
    steps.
    """
    from apps.workflow.management.commands.seed_policies import (
        deactivate_retired_policies,
    )
    from apps.workflow.models import ApprovalPolicy

    # the seed creates no policy for the retired type
    call_command("seed_policies", verbosity=0)
    assert not ApprovalPolicy.objects.filter(
        application_type=T.DRIVER_CARD, is_active=True
    ).exists()

    # a policy left over from before the retirement is closed, not deleted
    leftover = ApprovalPolicy.objects.create(
        application_type=T.DRIVER_CARD, name_bn="পুরোনো", name_en="old", is_active=True
    )
    deactivate_retired_policies()
    leftover.refresh_from_db()
    assert leftover.is_active is False
    assert ApprovalPolicy.objects.filter(pk=leftover.pk).exists()


# ------------------------------------------------------------------ the exam's pass mark (L4)


def test_a_section_of_the_exam_without_a_pass_mark_does_not_pass_everybody(examiner, applicant):
    """L4 (from X6.2): a ``DL_EXAM`` version published without a section pass mark must not pass
    everybody; the module applies ``DL_EXAM_PASS_PERCENT`` to that section."""
    from apps.licensing import checklists
    from apps.licensing.enums import ChecklistKind, ChecklistResult

    app = with_permit(examiner, applicant)

    # a version of the exam whose sections carry no pass mark of their own
    checklists.publish_template(
        actor=examiner,
        kind=ChecklistKind.DL_EXAM,
        name_bn="ড্রাইভিং পরীক্ষা",
        name_en="Driving exam",
        sections=[
            {
                "code": "written",
                "name_bn": "লিখিত",
                "name_en": "Written",
                "items": [
                    {
                        "code": "marks",
                        "name_bn": "প্রাপ্ত নম্বর",
                        "name_en": "Marks",
                        "item_type": "SCORE",
                        "max_score": 100,
                    }
                ],
            }
        ],
    )

    run = checklists.start_run(
        actor=examiner, application=app, kind=ChecklistKind.DL_EXAM, appointment=None
    )
    checklists.save_answers(
        actor=examiner,
        run=run,
        answers=[{"item": "written.marks", "number": "40"}],
    )
    signed = checklists.sign(actor=examiner, run=run)
    # the section has no mark of its own; the setting (the pass percent of the exam) decides
    assert signed.result == ChecklistResult.FAIL


def test_a_section_of_the_exam_keeps_its_own_pass_mark(examiner, applicant):
    """A section's own pass mark (a fixed percent) is used before the kind's setting."""
    from apps.licensing import checklists
    from apps.licensing.enums import ChecklistKind, ChecklistResult

    app = with_permit(examiner, applicant)

    checklists.publish_template(
        actor=examiner,
        kind=ChecklistKind.DL_EXAM,
        name_bn="ড্রাইভিং পরীক্ষা",
        name_en="Driving exam",
        sections=[
            {
                "code": "written",
                "name_bn": "লিখিত",
                "name_en": "Written",
                "pass_percent": "50",
                "items": [
                    {
                        "code": "marks",
                        "name_bn": "প্রাপ্ত নম্বর",
                        "name_en": "Marks",
                        "item_type": "SCORE",
                        "max_score": 100,
                    }
                ],
            }
        ],
    )

    run = checklists.start_run(
        actor=examiner, application=app, kind=ChecklistKind.DL_EXAM, appointment=None
    )
    checklists.save_answers(
        actor=examiner,
        run=run,
        answers=[{"item": "written.marks", "number": "40"}],
    )
    signed = checklists.sign(actor=examiner, run=run)
    assert signed.result == ChecklistResult.FAIL

    # the same sheet with a mark that reaches the section's own pass mark passes
    run = checklists.start_run(
        actor=examiner, application=app, kind=ChecklistKind.DL_EXAM, appointment=None
    )
    checklists.save_answers(
        actor=examiner,
        run=run,
        answers=[{"item": "written.marks", "number": "60"}],
    )
    signed = checklists.sign(actor=examiner, run=run)
    assert signed.result == ChecklistResult.PASS
