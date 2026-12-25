"""X3.2: licence applications on the workflow engine — fee first, neutral states, policies,
ISSUE_LICENCE, per-NID limits, required documents.

X7.1 changed the vehicles these tests use. The **garage** type, which the generic engine's
tests rode on, got its own chain (the verification and then the site visit — the licence is
X7.2's business) and its own module-owned form (``apps/garage/application_form.py``). The
generic engine is therefore tested on the types that still carry it:

* the **renewal** for the free-form application and the generic chain (it has no module form
  and no licence fee of its own — the renewal fee is paid first);
* the **manufacturer** for the chain that issues a licence: the generic X3.2 shape is seeded
  for it here (the way X5.1 and X5.2 do it) and the manufacturer module's own form fills it.

Nothing was weakened: the same rules are checked, on a type that still has them.
"""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.licensing.models import Licence
from apps.person.tests.factories import make_person
from apps.workflow import approvals, licence_apps, transitions
from apps.workflow.enums import (
    LICENCE_TYPES,
    STATE_INFO,
    ApplicationState,
    ApplicationType,
    TaskStatus,
)
from apps.workflow.models import ApprovalTask

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


@pytest.fixture
def officer(admin_user, ward):
    """The ward is here because the garage application (the vehicle of the generic engine's
    tests) resolves its premises pin to a ward."""
    for cmd in ("seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    for t in LICENCE_TYPES:  # documents are tested on their own below
        setting.change_setting(actor=admin_user, key=f"LICENCE_DOCS_{t}", value=[])
    return admin_user


@pytest.fixture
def person(officer):
    return make_person(officer, name_bn="মাহমুদা আক্তার", name_en="MAHMUDA AKTER", mobile="01711223344")


def pay_fee(app, officer):
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    return app


def approve_next(app, officer):
    task = (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
        .select_related("step")
        .order_by("step__step_no")
        .first()
    )
    assert task is not None, app.state
    approvals.approve(actor=officer, task=task, comment="ok")
    app.refresh_from_db()
    return app


def company(officer):
    from apps.iam.services import organisations

    return organisations.create_manufacturer_organisation(
        actor=officer, code="LICO", name_bn="লাইসেন্স কোম্পানি", name_en="Licence Co"
    )


def generic_chain(officer, app_type=T.GARAGE_LICENCE, fee="GAR_LIC"):
    """Seed the generic X3.2 chain (verification, decision, licence fee, issue) for a type.

    X5.1 replaced the manufacturer's chain with the committee round and X7.1 the garage's with
    the verification and the site visit. The generic engine — the thing X3.2 built — is still
    what the ``ISSUE_LICENCE`` action and the ``LICENCE_FEE_DUE`` state belong to, so the tests
    that exercise them seed the generic shape here (the way ``apps/manufacturing/tests`` does)."""
    from apps.workflow.management.commands import seed_policies

    seed_policies._seed_chain(
        app_type,
        "কর্মকর্তা",
        "Officer chain",
        seed_policies._licence_steps(fee),
        None,
        replace=True,
    )


def renewal(officer, person, kind="GARAGE"):
    """A licence renewal: the generic chain, the renewal fee paid first, and no module form.

    The garage kind is used because a driving renewal carries its own paper (the medical
    certificate, when ``DL_RENEWAL_REQUIRES_MEDICAL`` is on) — the renewal's own papers are
    tested on their own below."""
    from apps.licensing import services as licensing

    licence = licensing.issue(actor=officer, kind=kind, holder_person=person)
    return licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
    )


def garage_form():
    """The garage module's own form (the sections its application carries)."""
    from apps.garage.tests import test_x71_garage_application as g

    return g.garage_form()


def garage_application(officer, person):
    """A garage application on the generic chain, with the module's form filled in (the module
    owns the form; the engine owns the chain)."""
    generic_chain(officer)
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    app = pay_fee(app, officer)
    licence_apps.save_form(actor=officer, application=app, sections=garage_form())
    return app


def run(app, officer, *, licence_fee=True, form=True):
    """APP_FEE_DUE → FORM_OPEN → SUBMITTED → … → ISSUED with a dummy form.

    A module-owned form is already filled when the application arrives here (``form=False``),
    so the free-form save is skipped."""
    if app.state == S.APP_FEE_DUE:
        assert app.application_no == ""
        app = pay_fee(app, officer)
    assert app.state == S.FORM_OPEN and app.application_no
    if form:
        licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    seen = [app.state]
    assert app.state == S.UNDER_VERIFICATION
    app = approve_next(app, officer)
    seen.append(app.state)
    assert app.state == S.AWAITING_DECISION
    app = approve_next(app, officer)
    seen.append(app.state)
    assert app.decision == "APPROVED"
    if licence_fee:
        assert app.state == S.LICENCE_FEE_DUE
        app = pay_fee(app, officer)
    assert app.state == S.ISSUED, app.state
    history = list(app.status_history.order_by("at", "id").values_list("state", flat=True))
    assert history[:2] == [S.FORM_OPEN, S.SUBMITTED]
    assert history[-1] == S.ISSUED
    return app


# ------------------------------------------------------------------ done when (1)


def test_a_garage_licence_application_runs_to_issued_and_creates_the_licence(officer, person):
    app = garage_application(officer, person)
    assert app.invoices.get().lines.get().code == "GAR_APP"
    app = run(app, officer, form=False)
    licence = Licence.objects.get(source_application=app)
    assert licence.kind == "GARAGE" and licence.holder_person == person
    assert app.application_no.startswith("GLA-")
    assert set(app.invoices.values_list("lines__code", flat=True)) == {"GAR_APP", "GAR_LIC"}


def test_a_garage_licence_application_runs_to_issued(officer, person):
    app = garage_application(officer, person)
    app = run(app, officer, form=False)
    assert Licence.objects.get(source_application=app).kind == "GARAGE"


def test_a_model_approval_runs_to_issued_without_a_licence_fee(officer, person):
    from apps.licensing import services as licensing
    from apps.workflow.management.commands import seed_policies

    # X5.3 seeds a committee chain for model approvals (tested in manufacturing); this one keeps
    # checking the generic engine, so it puts the officer chain back, bypassing the admin rules
    seed_policies._seed_chain(
        T.MODEL_APPROVAL,
        "কর্মকর্তা",
        "Officer chain",
        seed_policies._licence_steps(""),
        None,
        replace=True,
    )
    org = company(officer)
    parent = licensing.issue(
        actor=officer, kind="MANUFACTURER", holder_person=person, organisation=org
    )
    app = licence_apps.create(actor=officer, type=T.MODEL_APPROVAL, applicant=person)
    app.form_data = {
        **app.form_data,
        "licence": {
            "kind": "MODEL",
            "organisation_id": str(org.pk),
            "parent_id": str(parent.pk),
            "quota_total": 50,
        },
    }
    app.save(update_fields=["form_data"])
    app = run(app, officer, licence_fee=False)
    model = Licence.objects.get(source_application=app)
    assert model.kind == "MODEL" and model.quota_total == 50 and model.parent == parent


def test_a_renewal_extends_the_licence_it_renews(officer, person):
    from apps.licensing import services as licensing

    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    old_end = licence.valid_until
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
    )
    assert app.invoices.get().lines.get().code == "GAR_RENEW"
    app = run(app, officer, licence_fee=False)
    licence.refresh_from_db()
    assert licence.valid_until > old_end
    assert licence.events.filter(type="RENEWED", data__application=str(app.pk)).exists()
    assert not Licence.objects.filter(source_application=app).exists()  # no new licence
    with pytest.raises(BusinessRuleError) as other:  # a licence of somebody else
        licence_apps.create(
            actor=officer, type=T.LICENCE_RENEWAL, applicant=make_person(officer), renews=licence.pk
        )
    assert other.value.code == "LICENCE_RENEWAL_INVALID"


def test_the_officer_reads_which_licence_is_renewed(officer, person):
    from apps.licensing import services as licensing
    from apps.workflow.licence_views import review_payload

    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
    )
    shown = review_payload(app)["licence"]
    assert (shown["licence_no"], shown["kind"]) == (licence.licence_no, licence.kind)
    assert shown["valid_until"] == licence.valid_until.isoformat()


def test_one_open_renewal_per_licence(officer, person):
    from apps.licensing import services as licensing

    licence = licensing.issue(actor=officer, kind="DRIVING", holder_person=person)
    licence_apps.create(actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk)
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(
            actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
        )
    assert exc.value.code == "LICENCE_RENEWAL_INVALID"


# ------------------------------------------------------------------ the gate


def test_the_form_and_submit_are_refused_before_the_fee_is_paid(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    for call in (
        lambda: licence_apps.save_form(actor=officer, application=app, sections={"a": {}}),
        lambda: licence_apps.attach_documents(actor=officer, application=app, documents={}),
        lambda: licence_apps.submit(actor=officer, application=app),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            call()
        assert exc.value.code == "LICENCE_FORM_CLOSED"
    app.refresh_from_db()
    assert app.state == S.APP_FEE_DUE and not app.workflow_steps.exists()


def test_without_an_active_fee_the_form_opens_at_once(officer, person):
    from apps.finance.models import FeeType

    FeeType.objects.filter(code="GAR_APP").update(is_active=False)
    from apps.finance import fees

    fees.bump_version()  # an update() skips the save that bumps it
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert app.state == S.FORM_OPEN and not app.invoices.exists()


def test_a_paid_fee_opens_the_form_once(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    app = pay_fee(app, officer)
    number = app.application_no
    licence_apps.open_form(app, actor=None)  # a repeat does nothing
    app.refresh_from_db()
    assert app.application_no == number and app.state == S.FORM_OPEN
    assert app.status_history.filter(state=S.FORM_OPEN).count() == 1


def test_withdrawing_cancels_the_unpaid_fee(officer, person):
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    licence_apps.withdraw(actor=officer, application=app, reason="changed my mind")
    app.refresh_from_db()
    assert app.state == S.WITHDRAWN
    assert app.invoices.get().status == "CANCELLED"


# ------------------------------------------------------------------ ISSUE_LICENCE


def test_issue_licence_is_idempotent(officer, person):
    from apps.licensing import application_issue

    app = garage_application(officer, person)
    app = run(app, officer, form=False)
    first = Licence.objects.get(source_application=app)
    again = application_issue.issue_for_application(app, officer)
    assert again.pk == first.pk and Licence.objects.filter(source_application=app).count() == 1


# ------------------------------------------------------------------ states and transitions


def test_the_licence_words_have_tracker_text_and_registration_words_did_not_change():
    for state in (S.APP_FEE_DUE, S.FORM_OPEN, S.SUBMITTED, S.UNDER_COMMITTEE_REVIEW, S.ISSUED):
        bn, en, shown, _next_bn, _next_en = STATE_INFO[state]
        assert bn and en and shown
    assert STATE_INFO[S.UNDER_DSCC_VERIFICATION][1].startswith("Under")
    assert set(S.values) >= {"FORM_BOUGHT", "REGISTRATION_FEE_DUE", "REGISTERED", "COLLECTED"}


@pytest.mark.parametrize(
    ("current", "to", "ok"),
    [
        (S.APP_FEE_DUE, S.FORM_OPEN, True),
        (S.APP_FEE_DUE, S.SUBMITTED, False),  # never past the fee
        (S.FORM_OPEN, S.SUBMITTED, True),
        (S.UNDER_VERIFICATION, S.UNDER_COMMITTEE_REVIEW, True),
        (S.AWAITING_DECISION, S.REJECTED, True),
        (S.AWAITING_ISSUE, S.ISSUED, True),
        (S.AWAITING_DECISION, S.ISSUED, False),  # only through the issue stage
        (S.ISSUED, S.WITHDRAWN, False),  # the end
        (S.RETURNED, S.UNDER_VERIFICATION, True),
        (S.FORM_OPEN, S.REGISTERED, False),  # no registration word for a licence
    ],
)
def test_licence_transitions(current, to, ok):
    assert transitions.can_move(current, to) is ok


def test_each_licence_type_has_its_policy(officer):
    from apps.workflow.models import ApprovalPolicy

    # X7.2: the garage chain now goes all the way — the site visit, the CRO's decision, the
    # licence fee and the issue — so it ends at ISSUE like every other licence type and it
    # **does** carry a licence fee of its own (the lines GAR_LIC and/or CHG_LIC). X6.2/X6.3: the
    # driving chain goes on after the learner permit is issued (the exam, the fee, the decision
    # and the second issue).
    last_code = {
        T.DRIVING_LICENCE: "ISSUE_LICENCE",
    }
    for t in LICENCE_TYPES:
        policy = ApprovalPolicy.objects.get(application_type=t, is_active=True)
        codes = list(policy.steps.order_by("step_no").values_list("code", flat=True))
        assert codes[0] == "SUBMIT"
        assert codes[-1] == last_code.get(t, "ISSUE")
        # the fee paid after the approval (the map); the driving chain pays its own fees in its
        # own payment stages, before each decision (X6.1, X6.3). X7.2: the garage chain pays its
        # licence fee after the CRO's decision.
        assert ("LICENCE_FEE" in codes) is (
            (t in licence_apps.LICENCE_FEE) or t == T.DRIVING_LICENCE
        )
    call_command("seed_policies", verbosity=0)  # idempotent
    assert ApprovalPolicy.objects.filter(application_type__in=LICENCE_TYPES).count() == 5


def test_a_rejected_licence_application_ends_rejected(officer, person):
    app = renewal(officer, person)
    app = pay_fee(app, officer)
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.reject(
        actor=officer,
        task=task,
        reason_bn="জমা দেওয়া নথিগুলো জাল প্রমাণিত হয়েছে",
        reason_en="The submitted documents were found to be forged",
    )
    app.refresh_from_db()
    assert app.state == S.REJECTED and not Licence.objects.filter(source_application=app).exists()


# ------------------------------------------------------------------ per-NID limits


def test_the_limit_is_checked_at_create_and_counts_open_applications(officer, person):
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    with pytest.raises(BusinessRuleError) as exc:  # NID_LIMIT_GARAGE = 1 (BLOCK)
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert exc.value.code == "NID_KIND_LIMIT_EXCEEDED"
    # a manufacturer application is another kind
    licence_apps.create(actor=officer, type=T.MANUFACTURER_LICENCE, applicant=person)


def test_the_limit_is_checked_again_at_submit(officer, person):
    from apps.licensing import services as licensing

    app = pay_fee(
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person), officer
    )
    licensing.issue(actor=officer, kind="GARAGE", holder_person=person)  # one appeared meanwhile
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.submit(actor=officer, application=app)
    assert exc.value.code == "NID_KIND_LIMIT_EXCEEDED"


def test_a_citizen_gets_the_neutral_refusal(officer, person, django_user_model):
    citizen = django_user_model.objects.create_user(
        "mahmuda@example.com", None, user_type="CITIZEN", person=person
    )
    licence_apps.create(actor=citizen, type=T.GARAGE_LICENCE, applicant=person)
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(actor=citizen, type=T.GARAGE_LICENCE, applicant=person)
    assert exc.value.code != "NID_KIND_LIMIT_EXCEEDED"  # nothing about counts or other cities


# ------------------------------------------------------------------ required documents


def test_required_documents_come_from_the_setting(officer, person):
    from apps.core.models import File
    from apps.workflow import required_documents

    setting.change_setting(
        actor=officer, key="LICENCE_DOCS_LICENCE_RENEWAL", value=["medical_certificate"]
    )
    required = [d.key for d in required_documents.documents_for(T.LICENCE_RENEWAL) if d.required]
    assert required == ["medical_certificate"]
    app = pay_fee(renewal(officer, person), officer)
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.submit(actor=officer, application=app)
    assert exc.value.code == "DOCUMENTS_MISSING"
    with pytest.raises(BusinessRuleError) as bad:
        licence_apps.attach_documents(actor=officer, application=app, documents={"x": []})
    assert bad.value.code == "DOCUMENT_KEY_INVALID"
    file = File.objects.create(
        object_key="t/med.pdf",
        original_name="med.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=officer,
    )
    licence_apps.attach_documents(
        actor=officer, application=app, documents={"medical_certificate": [file.pk]}
    )
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION


def test_a_citizen_attaches_only_their_own_upload(officer, person, django_user_model):
    from apps.core.models import File

    citizen = django_user_model.objects.create_user(
        "own@example.com", None, user_type="CITIZEN", person=person
    )
    app = pay_fee(
        licence_apps.create(actor=citizen, type=T.GARAGE_LICENCE, applicant=person), officer
    )
    others = File.objects.create(
        object_key="t/x.pdf",
        original_name="x.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="1" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=officer,
    )
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.attach_documents(
            actor=citizen, application=app, documents={"trade_licence": [others.pk]}
        )
    assert exc.value.code == "FILE_NOT_FOUND"


# ------------------------------------------------------------------ fees


def test_the_licence_fees_are_seeded_with_their_amounts_and_vat(officer):
    from decimal import Decimal

    from apps.finance.models import FeeType

    rows = {
        f.code: f
        for f in FeeType.objects.filter(code__in=["MFR_APP", "MFR_LIC", "DL_LEARNER", "CHG_RENEW"])
    }
    assert rows["MFR_APP"].amount == Decimal("5000") and not rows["MFR_APP"].vat_applicable
    assert rows["MFR_LIC"].amount == Decimal("50000") and rows["MFR_LIC"].vat_applicable
    assert rows["DL_LEARNER"].amount == Decimal("100") and not rows["DL_LEARNER"].vat_applicable
    assert rows["CHG_RENEW"].amount == Decimal("5000") and rows["CHG_RENEW"].vat_applicable


def test_the_licence_application_number_has_its_own_series(officer, person):
    app = pay_fee(
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person), officer
    )
    year = timezone.localdate().year
    assert app.application_no == f"GLA-{year}-000001"
    assert app.submitted_at is None and (timezone.now() - app.created_at) < timedelta(minutes=5)


# ------------------------------------------------------------------ review fixes (X3.2 ★)


def test_a_returned_licence_application_is_resubmitted_and_issued(officer, person):
    from apps.workflow.models import ApprovalTask as Task

    app = pay_fee(renewal(officer, person), officer)
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    task = Task.objects.get(application=app, status=TaskStatus.PENDING)
    with pytest.raises(BusinessRuleError) as question:  # nobody could answer it (X18 walk)
        approvals.request_clarification(actor=officer, task=task, question="Which garage?")
    assert question.value.code == "CLARIFY_NOT_FOR_LICENCE"
    approvals.return_for_correction(actor=officer, task=task, reason="add the trade licence")
    app.refresh_from_db()
    assert app.state == S.RETURNED
    licence_apps.save_form(actor=officer, application=app, sections={"fix": {"done": True}})
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION
    app = approve_next(app, officer)
    app = approve_next(app, officer)
    assert app.state == S.ISSUED


def test_a_resubmit_still_needs_the_required_documents(officer, person):
    from apps.workflow.models import ApprovalTask as Task

    app = pay_fee(renewal(officer, person), officer)
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    approvals.return_for_correction(
        actor=officer,
        task=Task.objects.get(application=app, status=TaskStatus.PENDING),
        reason="documents",
    )
    setting.change_setting(
        actor=officer, key="LICENCE_DOCS_LICENCE_RENEWAL", value=["trade_licence"]
    )
    app.refresh_from_db()
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.submit(actor=officer, application=app)
    assert exc.value.code == "DOCUMENTS_MISSING"


def test_a_paid_fee_whose_hook_failed_opens_on_retry(officer, person, monkeypatch):
    from apps.core.models import EventLog

    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)

    def boom(*a, **k):
        raise RuntimeError("down")

    monkeypatch.setattr(licence_apps, "open_form", boom)
    app = pay_fee(app, officer)
    assert app.state == S.APP_FEE_DUE  # the payment stands; the form did not open
    assert EventLog.objects.filter(code="application.stage_resume_failed").exists()
    monkeypatch.undo()
    from apps.workflow import engine

    assert engine.resume_stalled_payments()["resumed"] == 1
    app.refresh_from_db()
    assert app.state == S.FORM_OPEN and app.application_no


def test_the_submit_never_skips_verification():
    assert not transitions.can_move(S.FORM_OPEN, S.AWAITING_ISSUE)
    assert not transitions.can_move(S.FORM_OPEN, S.AWAITING_DECISION)


# ------------------------------------------------------------------ independent review (X3.2 ★)


def test_a_renewal_is_applied_once(officer, person):
    from apps.licensing import application_issue
    from apps.licensing import services as licensing

    licence = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    app = run(
        licence_apps.create(
            actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=licence.pk
        ),
        officer,
        licence_fee=False,
    )
    licence.refresh_from_db()
    end = licence.valid_until
    application_issue.issue_for_application(app, officer)  # a repeat of the issue stage
    licence.refresh_from_db()
    assert licence.valid_until == end
    assert licence.events.filter(type="RENEWED", data__application=str(app.pk)).count() == 1


def test_a_rejected_document_must_be_replaced_before_the_submit(officer, person):
    from apps.core.models import File

    setting.change_setting(
        actor=officer, key="LICENCE_DOCS_GARAGE_LICENCE", value=["medical_certificate"]
    )
    app = pay_fee(
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person), officer
    )
    file = File.objects.create(
        object_key="t/m2.pdf",
        original_name="m2.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="2" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=officer,
    )
    licence_apps.attach_documents(
        actor=officer, application=app, documents={"medical_certificate": [file.pk]}
    )
    app.documents.update(status="REJECTED")
    assert licence_apps.missing_documents(app) == ["medical_certificate"]


# ------------------------------------------------------------------ audit Phase X3


def lapse(licence):
    day = timezone.localdate()
    Licence.objects.filter(pk=licence.pk).update(
        status="EXPIRED",
        valid_from=day - timedelta(days=400),
        valid_until=day - timedelta(days=1),
    )
    licence.refresh_from_db()
    return licence


def test_a_lapsed_licence_is_not_renewed_past_the_limit(officer, person):
    from apps.licensing import services as licensing

    old = lapse(licensing.issue(actor=officer, kind="DRIVING", holder_person=person))
    licensing.issue(actor=officer, kind="DRIVING", holder_person=person)  # the new one
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=old.pk)
    assert exc.value.code == "NID_KIND_LIMIT_EXCEEDED"


def test_an_open_renewal_of_a_lapsed_licence_takes_the_place(officer, person):
    from apps.licensing import services as licensing

    old = lapse(licensing.issue(actor=officer, kind="GARAGE", holder_person=person))
    licence_apps.create(actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=old.pk)
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert exc.value.code == "NID_KIND_LIMIT_EXCEEDED"


def test_a_live_renewal_takes_no_new_place(officer, person):
    from apps.licensing import services as licensing

    live = licensing.issue(actor=officer, kind="GARAGE", holder_person=person)
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=person, renews=live.pk
    )
    assert licence_apps.limit_kind(app.type, app.form_data) is None


def test_a_warn_limit_is_kept_on_the_application(officer, person):
    setting.change_setting(actor=officer, key="NID_LIMIT_GARAGE_MODE", value="WARN")
    # a garage application takes a charging place too until its ticks are known; the charging
    # limit is counted since the X10.3 audit (block A4), so it is a WARN limit here as well
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING_MODE", value="WARN")
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    second = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert "OVER_NID_LIMIT" in second.flags


def test_an_approved_applicant_may_withdraw_instead_of_paying(officer, person):
    app = garage_application(officer, person)
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    app = approve_next(approve_next(app, officer), officer)
    assert app.state == S.LICENCE_FEE_DUE
    licence_apps.withdraw(actor=officer, application=app, reason="will not pay")
    app.refresh_from_db()
    assert app.state == S.WITHDRAWN
    assert not app.invoices.filter(status="UNPAID").exists()
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)  # place free


def test_a_replaced_rejected_document_does_not_block_the_verification(officer, person):
    from apps.core.models import File
    from apps.workflow import gates

    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    for n, status in enumerate(("REJECTED", "VERIFIED"), start=4):
        file = File.objects.create(
            object_key=f"t/d{n}.pdf",
            original_name=f"d{n}.pdf",
            mime_type="application/pdf",
            size_bytes=10,
            sha256=str(n) * 64,
            purpose="APPLICATION_DOC",
            uploaded_by=officer,
        )
        app.documents.create(doc_type="MEDICAL_CERT", file=file, status=status)
        assert gates.docs_verified(app) is (status == "VERIFIED")


def test_a_licence_application_notice_links_to_its_own_citizen_page(officer, person):
    from apps.notify import catalogue

    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    context = catalogue._application_context(app)
    assert context.citizen_path == f"/citizen/licence-applications/{app.pk}"


def test_the_dashboard_counts_licence_applications(officer, person):
    """X8.1 (ADR-X61): the licence applications count in the reports too.

    This test was written in X3.2, when the reports counted the registration chain only. ADR-X61
    changed that: the licence chain's applications are counted as well, so the debt ADR-X32 spoke
    of is paid here.
    """
    from apps.reports import selectors as reports
    from apps.reports.filters import Filters

    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)
    assert reports.application_qs(officer, Filters()).filter(pk=app.pk).exists()


def test_an_overturned_appeal_takes_the_place_again(officer, person):
    from apps.workflow import appeals

    app = pay_fee(
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person), officer
    )
    licence_apps.save_form(actor=officer, application=app, sections=garage_form())
    licence_apps.submit(actor=officer, application=app)
    approvals.reject(
        actor=officer,
        task=ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING),
        reason_bn="জমা দেওয়া নথিগুলো জাল প্রমাণিত হয়েছে",
        reason_en="The submitted documents were found to be forged",
    )
    app.refresh_from_db()
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=person)  # a new one
    appeal = appeals.file_appeal(actor=officer, application=app, grounds="পুনর্বিবেচনা চাই")
    with pytest.raises(BusinessRuleError) as exc:
        appeals.decide_appeal(actor=officer, appeal=appeal, decision="OVERTURNED", note="দেখুন")
    assert exc.value.code == "NID_KIND_LIMIT_EXCEEDED"
    app.refresh_from_db()
    assert app.state == S.APPEALED  # nothing changed
