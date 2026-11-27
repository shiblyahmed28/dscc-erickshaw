# ruff: noqa: F811
"""Fixes from the TODO.md gap list (2026-11-28): each one has its regression test here."""

from datetime import timedelta
from unittest import mock

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_registry, settings_store, versioning
from apps.core.models import Setting
from apps.fleet.tests.factories import make_ward, make_zone
from apps.notify import services as notify_services
from apps.notify.models import SmsOutbox
from apps.workflow import limits
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_w72 import issued  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def seeds(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_mock_sms_outbox_is_trimmed_after_the_retention_days(settings):
    settings.SMS_OUTBOX_RETENTION_DAYS = 14
    old = SmsOutbox.objects.create(to="+8801700000001", sender="DSCC", text="old")
    fresh = SmsOutbox.objects.create(to="+8801700000002", sender="DSCC", text="fresh")
    SmsOutbox.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=15))
    assert notify_services.purge_sms_outbox() == 1
    assert list(SmsOutbox.objects.values_list("pk", flat=True)) == [fresh.pk]
    assert notify_services.purge_sms_outbox() == 0  # idempotent


def test_two_first_writers_of_a_setting_do_not_give_a_500():
    """The second writer finds version 1 already made (the unique constraint refuses its own) and
    carries on with the rows the first one made."""
    key = "FITNESS_VALIDITY_MONTHS"
    Setting.objects.filter(code=key).delete()
    real = versioning.lock_versions
    calls = {"n": 0}

    def late(model, code):
        calls["n"] += 1
        if calls["n"] == 1:
            settings_store.ensure_base(code)  # the other writer gets there first
            return []  # ...while this one still saw nothing
        return real(model, code)

    with mock.patch.object(versioning, "lock_versions", side_effect=late):
        rows = settings_store.ensure_base(key)
    assert len(rows) == 1 and Setting.objects.filter(code=key).count() == 1
    definition = settings_registry.get_def(key)
    assert definition is not None and rows[0].value == definition.default


def test_an_approved_application_counts_in_the_zone_issuance_will_use(
    world, person, django_capture_on_commit_callbacks
):
    """The pending count of the quota follows ZONE_SOURCE like the issuance does, not the zone
    written on the form."""
    other = make_zone("Z5", "ছ", "CHH")
    make_ward(8, other, x=90.80, y=23.99)
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    Application.objects.filter(pk=app.pk).update(op_zone=other)  # the form says Z5...
    assert limits.check_quota(world.zone).breakdown["approved"] == 1  # ...the garage says Z9
    assert limits.check_quota(other).breakdown["approved"] == 0


def test_the_citizen_sees_legal_to_operate_as_the_whole_eligibility(issued, django_user_model):
    reg = issued
    me = django_user_model.objects.create_user(
        "owner-todo@example.com", None, user_type="CITIZEN", person=reg.owner_person
    )
    row = api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]["fitness"]
    assert row["state"] == "VALID" and row["legal_to_operate"] is True
    type(reg).objects.filter(pk=reg.pk).update(status="SUSPENDED")  # a valid fitness is not enough
    row = api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]["fitness"]
    assert row["state"] == "VALID" and row["legal_to_operate"] is False


def test_the_application_page_offers_form4_only_when_it_may_be_downloaded(
    issued, django_user_model
):
    reg = issued
    me = django_user_model.objects.create_user(
        "owner-form4@example.com", None, user_type="CITIZEN", person=reg.owner_person
    )
    url = f"/api/v1/citizen/applications/{reg.application_id}/"
    assert api(me).get(url).json()["form4_available"] is True
    settings_store.save_current("CITIZEN_CAN_SEE_FORM4", False, group="citizen")
    assert api(me).get(url).json()["form4_available"] is False


def test_the_bangla_rule_covers_charging_points_and_parking_areas_too():
    from apps.geo.serializers import PlaceWriteSerializer

    bad = PlaceWriteSerializer(
        data={"name_bn": "Charging Point", "name_en": "Charging", "lon": 90.4, "lat": 23.7}
    )
    assert not bad.is_valid() and "name_bn" in bad.errors
    good = PlaceWriteSerializer(
        data={"name_bn": "চার্জিং পয়েন্ট", "name_en": "Charging", "lon": 90.4, "lat": 23.7}
    )
    assert good.is_valid(), good.errors


def test_a_reversed_form_fee_cancels_a_bought_form_and_flags_a_submitted_application(
    world, person, django_capture_on_commit_callbacks
):
    from apps.finance import payments
    from apps.workflow import billing, simulation
    from apps.workflow.enums import ApplicationState as S
    from apps.workflow.enums import Flag
    from apps.workflow.models import FormPurchase
    from apps.workflow.tests.test_w71 import at_fee_stage

    admin = person("dscc_admin")

    def reverse(invoice):
        pay = invoice.payments.filter(status="SUCCESS").first()
        payments.reverse_payment(actor=admin, payment_id=pay.pk, reason="bounced")

    # a form bought and not yet submitted: the number is not kept
    bought = simulation.buy_form(world.unbought(), world.actor)
    assert bought.state == S.FORM_BOUGHT and bought.application_no
    reverse(billing.form_invoice(bought))
    bought.refresh_from_db()
    assert bought.state == S.CANCELLED

    # a submitted application keeps going; the officers see a flag
    submitted = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    purchase = FormPurchase.objects.get(application=submitted)
    reverse(purchase.invoice)
    submitted.refresh_from_db()
    assert submitted.state not in (S.CANCELLED, S.REJECTED)
    assert Flag.FORM_FEE_REVERSED in submitted.flags
