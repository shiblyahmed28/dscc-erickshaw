"""X7.1: the garage and charging point licence notifications — the application fee is due, the
application came back and the verification passed (the site visit comes next)."""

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
def seeds(admin_user, seeded_geo):
    for cmd in ("seed_rules", "seed_fees", "seed_policies", "seed_templates"):
        call_command(cmd, verbosity=0)
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_GARAGE_LICENCE", value=[])
    return admin_user


@pytest.fixture
def applicant(seeds, django_user_model):
    from apps.person.tests.factories import make_person

    person = make_person(seeds, nid=NID, name_bn="কামাল উদ্দিন", name_en="KAMAL UDDIN")
    person.mobile = "01711223344"
    person.save()
    return django_user_model.objects.create_user(
        "kamal@example.com", None, user_type="CITIZEN", person=person
    )


def form() -> dict:
    return {
        "request": {
            "wants_garage": True,
            "wants_charging": False,
            "ownership": "OWN",
            "ownership_document_no": "DA-1024",
        },
        "premises": {
            "name_bn": "আল-আমিন গ্যারেজ",
            "name_en": "Al-Amin Garage",
            "lat": 23.705,
            "lon": 90.405,
            "address": "বাড়ি ১২, রোড ৩, ধানমন্ডি",
            "area": "ধানমন্ডি",
        },
        "garage": {"capacity": 12, "trade_licence_no": "TL-5566"},
        "safety": {
            "has_fire_extinguishers": True,
            "fire_extinguisher_count": 2,
            "has_emergency_exit": True,
            "battery_storage_arrangement": "গ্যারেজের পেছনে আলাদা চার্জিং বার্থে ব্যাটারি রাখা হয়",
            "battery_disposal_arrangement": "উৎপাদকের কাছে ফেরত দেওয়ার ব্যবস্থা",
        },
    }


def submitted(seeds, applicant):
    """A submitted application: created, the fee paid, the form stored, the submit done."""
    from apps.finance import invoices

    app = licence_apps.create(actor=applicant, type=T.GARAGE_LICENCE, applicant=applicant.person)
    invoices.mock_pay(actor=seeds, invoice_id=app.invoices.get().pk)
    licence_apps.save_form(actor=applicant, application=app, sections=form())
    licence_apps.submit(actor=applicant, application=app)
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


def deliver(code, **payload):
    log = events.emit(code, payload=payload)
    services.handle_event(log.pk)
    return list(Message.objects.filter(event=log))


def test_the_application_fee_reaches_the_applicant_by_sms(seeds, applicant):
    """The fee is due: the applicant is told the amount and the application number."""
    app = submitted(seeds, applicant)
    msgs = deliver("garage.fee_due", application_id=app.pk, fee_code="GAR_APP", amount="500")
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, [m.channel for m in msgs]
    assert app.application_no in sms[0].body
    assert "500" in sms[0].body
    assert all(m.recipient_user_id == applicant.pk for m in msgs)


def test_the_returned_application_reaches_the_applicant_with_the_reason(seeds, applicant):
    """The officer returned it: the applicant is told why."""
    app = submitted(seeds, applicant)
    approvals.return_for_correction(
        actor=seeds, task=open_task(app), reason="the meter number does not match the paper"
    )
    app.refresh_from_db()
    msgs = deliver(
        "garage.returned", application_id=app.pk, reason="the meter number does not match"
    )
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms and "the meter number does not match" in sms[0].body


def test_the_verified_application_reaches_the_applicant(seeds, applicant):
    """The verification passed: the applicant is told, and the site visit comes next."""
    app = submitted(seeds, applicant)
    approvals.approve(actor=seeds, task=open_task(app), comment="ok")
    app.refresh_from_db()
    assert app.state == "AWAITING_ISSUE"
    msgs = deliver("garage.approved", application_id=app.pk)
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, [m.channel for m in msgs]
    assert app.application_no in sms[0].body


def test_the_kind_of_licence_is_in_the_message(seeds, applicant):
    """The context says which kind was applied for."""
    app = submitted(seeds, applicant)
    msgs = deliver("garage.fee_due", application_id=app.pk, fee_code="GAR_APP", amount="500")
    sms = [m for m in msgs if m.channel == "SMS"]
    # X8.2: the text message is short English (the gateway carries ASCII only for now)
    assert "Garage" in sms[0].body


def test_no_context_carries_a_nid_a_mobile_or_an_address(seeds, applicant):
    """The catalogue's rule: a context holds no NID, no mobile number and no address."""
    from apps.notify import catalogue

    app = submitted(seeds, applicant)
    for code in ("garage.fee_due", "garage.returned", "garage.approved"):
        context = catalogue.build(code, {"application_id": app.pk})
        assert context is not None
        rendered = repr(context.values)
        assert NID not in rendered
        assert applicant.person.nid_last4 not in rendered
        assert "01711223344" not in rendered
        assert "বাড়ি ১২" not in rendered
