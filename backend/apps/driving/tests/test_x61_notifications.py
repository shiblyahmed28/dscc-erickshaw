"""X6.1: the driving licence notifications — the learner fee is due, the application came back
and the permit was issued (REVISION_X §9: SMS is a key event)."""

import pytest
from django.core.management import call_command

from apps.core import events
from apps.core import settings_services as setting
from apps.notify import services
from apps.notify.models import Message
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationType, TaskStatus
from apps.workflow.models import ApprovalTask

pytestmark = pytest.mark.django_db
T = ApplicationType


# Fixed: a counted NID can end in 0001, which is also in the application number …-000001.
NID = "9990487153"


@pytest.fixture
def seeds(admin_user):
    for cmd in ("seed_rules", "seed_fees", "seed_policies", "seed_templates"):
        call_command(cmd, verbosity=0)
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_DRIVING_LICENCE", value=[])
    return admin_user


@pytest.fixture
def applicant(seeds, django_user_model):
    from apps.person.tests.factories import make_person

    person = make_person(seeds, nid=NID, name_bn="মাহমুদা আক্তার", name_en="MAHMUDA AKTER")
    person.mobile = "01711223344"
    person.save()
    return django_user_model.objects.create_user(
        "mahmuda@example.com", None, user_type="CITIZEN", person=person
    )


def form() -> dict:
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


def submitted(seeds, applicant):
    app = licence_apps.create(actor=applicant, type=T.DRIVING_LICENCE, applicant=applicant.person)
    licence_apps.save_form(actor=applicant, application=app, sections=form())
    licence_apps.submit(actor=applicant, application=app)
    app.refresh_from_db()
    return app


def open_task(app):
    """The verification task: it opens when the learner fee is paid."""
    task = (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
        .select_related("step")
        .order_by("step__step_no")
        .first()
    )
    assert task is not None, app.state
    return task


def deliver(code, **payload):
    log = events.emit(code, payload=payload)
    services.handle_event(log.pk)
    return list(Message.objects.filter(event=log))


def test_the_learner_fee_reaches_the_applicant_by_sms(seeds, applicant):
    """The fee is due: the applicant is told the amount and the application number."""
    app = submitted(seeds, applicant)
    msgs = deliver("driving.fee_due", application_id=app.pk, fee_code="DL_LEARNER", amount="100")
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, [m.channel for m in msgs]
    assert app.application_no in sms[0].body
    assert "100" in sms[0].body  # the amount
    assert all(m.recipient_user_id == applicant.pk for m in msgs)


def test_the_returned_application_reaches_the_applicant_with_the_reason(seeds, applicant):
    """The officer returned it: the applicant is told why."""
    from apps.finance import invoices

    app = submitted(seeds, applicant)
    invoices.mock_pay(actor=seeds, invoice_id=app.invoices.get().pk)
    task = open_task(app)
    approvals.return_for_correction(
        actor=seeds, task=task, reason="the medical certificate is not readable"
    )
    app.refresh_from_db()
    msgs = deliver("driving.returned", application_id=app.pk, reason="the medical certificate")
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms and "the medical certificate" in sms[0].body


def test_the_issued_permit_reaches_the_applicant_with_its_number(seeds, applicant):
    """The permit is issued: the applicant is told the number and the validity."""
    from apps.finance import invoices
    from apps.licensing.models import Licence

    app = submitted(seeds, applicant)
    invoices.mock_pay(actor=seeds, invoice_id=app.invoices.get().pk)
    task = open_task(app)
    approvals.approve(actor=seeds, task=task, comment="ok")
    app.refresh_from_db()
    licence = Licence.objects.get(source_application=app)
    msgs = deliver("driving.approved", application_id=app.pk)
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms and licence.licence_no in sms[0].body
    # X8.2: the text message is short English (the gateway carries ASCII only for now)
    assert "for learning only" in sms[0].body


def test_no_context_carries_a_nid_a_mobile_or_an_address(seeds, applicant):
    """The catalogue's rule: a context holds no NID, no mobile number and no address."""
    app = submitted(seeds, applicant)
    for code in ("driving.fee_due", "driving.returned", "driving.approved"):
        context = (
            services.context_for(code, {"application_id": app.pk})
            if hasattr(services, "context_for")
            else None
        )
        if context is None:
            from apps.notify import catalogue

            context = catalogue.build(code, {"application_id": app.pk})
        assert context is not None
        rendered = repr(context.values)
        assert NID not in rendered
        assert applicant.person.nid_last4 not in rendered
        assert "01711223344" not in rendered
        assert "বাড়ি ১২" not in rendered
