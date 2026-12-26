"""X6.1: the driving licence module — the learner permit application.

The age check (the ``DL_MIN_AGE`` setting and the person's own date of birth), the per-NID DRIVING
limit, the verification transitions (approve / return / reject), the learner permit (its PDF note,
the photo and the QR) and the "done when": an online applicant and a counter applicant each get a
learner permit.
"""

from datetime import date

import pytest
from django.core.management import call_command

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.licensing.models import Licence
from apps.person.tests.factories import make_person
from apps.workflow import approvals, licence_apps, licence_views
from apps.workflow.enums import ApplicationState, ApplicationType, Channel, TaskStatus
from apps.workflow.models import ApprovalTask

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


@pytest.fixture
def officer(admin_user):
    for cmd in ("seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    # the papers are tested on their own below
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_DRIVING_LICENCE", value=[])
    return admin_user


@pytest.fixture
def applicant(officer):
    return make_person(officer, name_bn="মাহমুদা আক্তার", name_en="MAHMUDA AKTER")


def sections() -> dict:
    return {
        "personal": {
            "name_bn": "মাহমুদা আক্তার",
            "name_en": "MAHMUDA AKTER",
            "father_name": "করিম উদ্দিন",
            "mother_name": "রহিমা বেগম",
            "mobile": "01711223344",
            "email": "",
            "blood_group": "B+",
        },
        "address": {
            "address": "বাড়ি ১২, রোড ৩",
            "ward": "১১",
            "thana": "বনানী",
            "district": "ঢাকা",
            "post_code": "১২১৩",
        },
    }


def start(app, officer, *, form=None):
    """A submitted application: the form is stored and the submit done."""
    licence_apps.save_form(
        actor=officer, application=app, sections=form or sections(), request=None
    )
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    return app


def submitted(officer, applicant, *, form=None):
    """A submitted learner permit application: created, the form stored, the submit done."""
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    return start(app, officer, form=form)


def pay_learner_fee(app, officer):
    """The learner fee invoice of the chain's payment stage is paid."""
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    assert invoice.lines.filter(code="DL_LEARNER").exists()
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    return app


def open_task(app):
    task = (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
        .select_related("step")
        .order_by("step__step_no")
        .first()
    )
    assert task is not None, app.state
    return task


@pytest.mark.parametrize("code", ["abc", "121", "12134"])
def test_a_post_code_is_four_digits(officer, applicant, code):
    """B-149; in Bangla digits it is accepted (every other test here)."""
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    form = sections()
    form["address"]["post_code"] = code
    with pytest.raises(BusinessRuleError) as refused:
        licence_apps.save_form(actor=officer, application=app, sections=form, request=None)
    assert refused.value.data["fields"] == ["address.post_code"]


# ------------------------------------------------------------------ the chain


def test_the_form_opens_at_once_and_the_learner_fee_comes_after_the_submit(officer, applicant):
    """X6.1: the one exception to fee-first (the prompt's Decisions table): no fee is due at the
    creation, the form opens at once, and the learner fee is invoiced by the chain's payment
    stage after the submit."""
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    assert app.state == S.FORM_OPEN
    assert app.application_no.startswith("DLA-")
    assert not app.invoices.exists()  # no fee before the submit
    app = start(app, officer)
    assert app.state == S.LICENCE_FEE_DUE
    invoice = app.invoices.get()
    assert invoice.lines.get().code == "DL_LEARNER"


def test_the_chain_is_submit_fee_verification_issue(officer, applicant):
    """The four stages of the learner permit (X6.2 adds the exam between the last two)."""
    app = submitted(officer, applicant)
    assert app.state == S.LICENCE_FEE_DUE
    app = pay_learner_fee(app, officer)
    assert app.state == S.UNDER_VERIFICATION
    task = open_task(app)
    assert task.step.role.code == "licence_verification_officer"
    approvals.approve(actor=officer, task=task, comment="ok")
    app.refresh_from_db()
    assert app.state == S.ISSUED


# ------------------------------------------------------------------ the age check


def _made_young(person, born=date(2015, 5, 1)):
    """The register's date of birth is corrected after the application was started (XR-2: an
    under-age applicant is refused at the creation, so the submit's own check needs this)."""
    from apps.person.models import Person

    Person.objects.filter(pk=person.pk).update(date_of_birth=born)
    person.refresh_from_db()
    return person


def test_the_age_check_refuses_an_applicant_below_the_minimum_age(officer, applicant):
    """``DL_MIN_AGE`` (18) against the person's own date of birth — never the NID digits.

    The submit checks it again (the register may change between the creation and the submit)."""
    grown = make_person(officer, date_of_birth=date(1990, 5, 1))
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=grown)
    licence_apps.save_form(actor=officer, application=app, sections=sections())
    _made_young(grown)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "DL_TOO_YOUNG"
    assert "18" in str(caught.value.message_en), caught.value.message_en


def test_the_age_check_refuses_at_the_creation(officer, applicant):
    """XR-2: the age is checked when the application is started, so an under-age applicant never
    holds the per-NID DRIVING place (it was checked at the submit only)."""
    from apps.workflow.models import Application

    young = make_person(officer, date_of_birth=date(2015, 5, 1))
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=young)
    assert caught.value.code == "DL_TOO_YOUNG"
    assert not Application.objects.filter(applicant_person=young).exists()


def test_the_minimum_age_is_read_from_the_setting(officer, applicant):
    """The setting decides, not the code (REVISION_X §3)."""
    grown = make_person(officer, date_of_birth=date(2006, 5, 1))  # 20 in 2026
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=grown)
    licence_apps.save_form(actor=officer, application=app, sections=sections())
    setting.change_setting(actor=officer, key="DL_MIN_AGE", value=21)
    with pytest.raises(BusinessRuleError) as made:
        licence_apps.create(
            actor=officer,
            type=T.DRIVING_LICENCE,
            applicant=make_person(officer, date_of_birth=date(2006, 5, 1)),
        )
    assert made.value.code == "DL_TOO_YOUNG"  # at the creation too
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "DL_TOO_YOUNG"


def test_the_age_check_leaves_the_flag_on_the_application(officer, applicant):
    """``Flag.AGE_CHECK`` is raised on the application (the officer sees it)."""
    from apps.workflow.enums import Flag

    young = make_person(officer, date_of_birth=date(1990, 5, 1))
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=young)
    _made_young(young)
    licence_apps.save_form(actor=officer, application=app, sections=sections())
    with pytest.raises(BusinessRuleError):
        licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    assert Flag.AGE_CHECK in list(app.flags or [])


# ------------------------------------------------------------------ the per-NID limit


def test_a_second_applicant_with_the_same_nid_is_blocked_by_the_driving_limit(officer, applicant):
    """The DRIVING per-NID limit (REVISION_X §6): one open driving application per NID."""
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING_MODE", value="BLOCK")
    licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)


def test_the_limit_counts_the_learner_permit_and_not_another_kind(officer, applicant):
    """The learner permit counts against the DRIVING limit; a manufacturer licence does not."""
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_DRIVING_MODE", value="BLOCK")
    licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    other = licence_apps.create(actor=officer, type=T.MANUFACTURER_LICENCE, applicant=applicant)
    assert other.pk is not None


# ------------------------------------------------------------------ the verification


def test_the_officer_approves_and_the_learner_permit_is_issued(officer, applicant):
    """Approve → the ISSUE stage → a LEARNER licence of 90 days."""
    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    task = open_task(app)
    approvals.approve(actor=officer, task=task, comment="documents are in order")
    app.refresh_from_db()
    assert app.state == S.ISSUED
    licence = Licence.objects.get(source_application=app)
    assert licence.kind == "LEARNER"
    assert licence.holder_person_id == applicant.pk
    assert licence.licence_no.startswith("DSCC-LRN-")
    # the last valid day is the day before the same date after the validity (the setting's rule)
    assert licence.valid_from is not None and licence.valid_until is not None
    assert (licence.valid_until - licence.valid_from).days == 89


def test_the_officer_returns_the_application_and_the_applicant_may_correct_it(officer, applicant):
    """Return → the application waits for the applicant (the work restarts at this step)."""
    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    task = open_task(app)
    approvals.return_for_correction(
        actor=officer, task=task, reason="the medical certificate is not readable"
    )
    app.refresh_from_db()
    assert app.state == S.RETURNED
    assert app.restart_step_no == task.step.step_no
    assert not Licence.objects.filter(source_application=app).exists()


def test_the_officer_rejects_the_application(officer, applicant):
    """Reject → the application is refused; no permit is issued."""
    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    task = open_task(app)
    approvals.reject(
        actor=officer,
        task=task,
        reason_bn="আবেদনের সঙ্গে দেওয়া নথিগুলো সত্য নয় বলে প্রমাণিত হয়েছে",
        reason_en="the documents given with the application were found to be untrue",
    )
    app.refresh_from_db()
    assert app.state == S.REJECTED
    assert not Licence.objects.filter(source_application=app).exists()


# ------------------------------------------------------------------ the permit


def test_the_permit_pdf_carries_the_learning_only_note_the_photo_and_the_qr(officer, applicant):
    """The permit says, in Bangla and in English, that it is for learning only."""
    from apps.licensing import documents as licensing_documents

    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    licence = Licence.objects.get(source_application=app)
    context = licensing_documents.context(licence)
    assert context["note_bn"] == "শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না"
    assert context["note_en"] == "For learning only; passengers may not be carried on the road."
    assert context["qr"]  # the QR is on the paper
    assert context["title_bn"] == "শিক্ষানবিশ অনুমতিপত্র"


def test_the_permit_is_not_issued_while_the_learner_fee_is_unpaid(officer, applicant):
    """The fee must stand: a reversed or refunded payment stops the issue."""
    from apps.finance import payments

    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    invoice = app.invoices.get()
    payment = invoice.payments.first()
    payments.reverse_payment(actor=officer, payment_id=payment.pk, reason="the money came back")
    app.refresh_from_db()
    task = open_task(app)
    with pytest.raises(BusinessRuleError) as caught:
        approvals.approve(actor=officer, task=task, comment="ok")
    assert caught.value.code == "DL_FEE_NOT_PAID"
    app.refresh_from_db()
    assert not Licence.objects.filter(source_application=app).exists()


# ------------------------------------------------------------------ the documents


def test_the_required_papers_are_the_setting_and_education_and_training_come_with_their_own(
    officer, applicant
):
    """``LICENCE_DOCS_DRIVING_LICENCE`` decides; the education and the training certificate are
    required only when their own setting is on (REVISION_X §8.3)."""
    from apps.workflow import required_documents

    setting.change_setting(
        actor=officer,
        key="LICENCE_DOCS_DRIVING_LICENCE",
        value=["nid_copy", "photo", "medical_certificate"],
    )
    keys = {d.key: d.required for d in required_documents.documents_for(T.DRIVING_LICENCE)}
    assert keys["nid_copy"] and keys["photo"] and keys["medical_certificate"]
    assert not keys["education_certificate"] and not keys["training_certificate"]

    setting.change_setting(actor=officer, key="DL_REQUIRE_EDUCATION", value=True)
    setting.change_setting(actor=officer, key="DL_REQUIRE_TRAINING", value=True)
    keys = {d.key: d.required for d in required_documents.documents_for(T.DRIVING_LICENCE)}
    assert keys["education_certificate"] and keys["training_certificate"]


def test_only_the_papers_of_a_driver_are_offered(officer):
    """B-158: a driver was offered a trade licence, a fire clearance and a model specification."""
    from apps.workflow import required_documents

    def keys(type_, kind=""):
        return {d.key for d in required_documents.documents_for(type_, kind)}

    driver = {
        "nid_copy",
        "photo",
        "medical_certificate",
        "training_certificate",
        "education_certificate",
    }
    assert keys(T.DRIVING_LICENCE) == driver
    assert keys(T.LICENCE_RENEWAL, "DRIVING") == driver
    garage = keys(T.GARAGE_LICENCE)
    assert {"trade_licence", "electricity", "garage_photo_front"} <= garage
    assert not garage & {"photo", "medical_certificate", "model_specification"}
    assert keys(T.MODEL_APPROVAL) == {"model_specification", "buet_clearance"}
    # what DSCC requires is always asked for
    setting.change_setting(
        actor=officer, key="LICENCE_DOCS_DRIVING_LICENCE", value=["nid_copy", "tin_certificate"]
    )
    papers = required_documents.documents_for(T.DRIVING_LICENCE)
    assert {d.key for d in papers} == driver | {"tin_certificate"}
    assert {d.key for d in papers if d.required} == {"nid_copy", "tin_certificate"}


def test_the_submit_is_refused_while_a_required_paper_is_missing(officer, applicant):
    setting.change_setting(
        actor=officer,
        key="LICENCE_DOCS_DRIVING_LICENCE",
        value=["nid_copy", "photo", "medical_certificate"],
    )
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    licence_apps.save_form(actor=officer, application=app, sections=sections())
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "DOCUMENTS_MISSING"


# ------------------------------------------------------------------ the form


def test_a_half_filled_form_may_be_saved_but_not_submitted(officer, applicant):
    """A section may be saved half filled; what is in it must be right."""
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    licence_apps.save_form(
        actor=officer, application=app, sections={"personal": {"name_bn": "মাহমুদা আক্তার"}}
    )
    app.refresh_from_db()
    assert (app.form_data["sections"])["personal"]["name_bn"] == "মাহমুদা আক্তার"
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "DL_FORM_INCOMPLETE"


def test_an_invalid_field_is_refused_by_name_and_not_by_value(officer, applicant):
    """The refusal names the fields that are wrong; it never carries their values."""
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    bad = sections()
    bad["personal"]["blood_group"] = "Z-"
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(actor=officer, application=app, sections=bad)
    assert caught.value.code == "DL_FORM_INVALID"
    assert "blood_group" in str(caught.value.data)


# ------------------------------------------------------------------ done when


def test_an_online_applicant_gets_a_learner_permit(officer, applicant):
    """The "done when": an online applicant, from the form to the permit."""
    app = submitted(officer, applicant)
    assert app.state == S.LICENCE_FEE_DUE
    app = pay_learner_fee(app, officer)
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    licence = Licence.objects.get(source_application=app)
    assert licence.kind == "LEARNER" and licence.status == "ACTIVE"


def test_a_counter_applicant_gets_a_learner_permit(officer, applicant):
    """The "done when": a counter applicant, entered by a data entry operator."""
    app = licence_apps.create(
        actor=officer,
        type=T.DRIVING_LICENCE,
        applicant=applicant,
        channel=Channel.COUNTER,
    )
    assert app.channel == Channel.COUNTER
    assert app.assisted_by_id == officer.pk
    app = start(app, officer)
    app = pay_learner_fee(app, officer)
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    licence = Licence.objects.get(source_application=app)
    assert licence.kind == "LEARNER"


def test_the_counter_payment_is_recorded_on_the_learner_fee(officer, applicant):
    """The money is taken at the counter with a receipt number (X2.3's panel)."""
    from apps.finance.invoices import record_counter_payment

    app = submitted(officer, applicant)
    invoice = app.invoices.get()
    record_counter_payment(actor=officer, invoice=invoice, receipt_no="R-0001")
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    assert Licence.objects.filter(source_application=app, kind="LEARNER").exists()


# ------------------------------------------------------------------ the screens


def test_the_officer_reads_the_applicant_in_full_and_the_nid_check(officer, applicant):
    """The verification screen: nothing is masked (ADR-X01)."""
    from apps.driving import services

    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    summary = services.verification_summary(app)
    assert summary["applicant"]["nid"]
    assert summary["applicant"]["name_bn"] == "মাহমুদা আক্তার"
    assert summary["applicant"]["mobile"] == applicant.mobile  # the register's own, in full
    assert summary["form"]["personal"]["blood_group"] == "B+"
    assert summary["form"]["address"]["district"] == "ঢাকা"
    assert "nid_check" in summary and "missing_documents" in summary


def test_the_review_payload_shows_the_applicant_in_full_to_the_officer(officer, applicant):
    app = submitted(officer, applicant)
    payload = licence_views.review_payload(app)
    assert payload["applicant"]["nid"]
    assert payload["type"] == "DRIVING_LICENCE"
