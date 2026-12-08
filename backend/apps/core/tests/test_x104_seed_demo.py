"""X10.4: the demonstration data set, seeded once at a fifth of its size through the real services,
and the guards around it."""

import logging
from dataclasses import replace
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.compliance.models import FitnessCertificate
from apps.core.demo_data import accounts, kit
from apps.core.demo_data.numbers import demo_mobile, is_demo_mobile
from apps.finance.models import Invoice, Payment
from apps.fleet.models import ChassisMaster, Registration
from apps.iam.models import Role, User, UserRole
from apps.iam.services import citizen_accounts
from apps.iam.tests.conftest import kc  # noqa: F401  (the Keycloak double)
from apps.licensing.models import Licence
from apps.notify import sms
from apps.notify.models import SmsMessage
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db
PASSWORD = "Demo-Pass-2026-long"


@pytest.fixture
def demo_settings(settings):
    settings.ALLOW_DEMO_SEED = True
    settings.PAYMENT_MODE = "mock"
    settings.DEMO_STAFF_PASSWORD = PASSWORD
    settings.DEMO_KEEP_PASSWORDS = False
    return settings


def seed(sheet: Path) -> str:
    out = StringIO()
    call_command("seed_demo", scale=0.2, sheet=str(sheet), stdout=out)
    return out.getvalue()


def counts_now() -> dict[str, int]:
    return {
        model.__name__: model.objects.count()
        for model in (
            Registration,
            Licence,
            Application,
            Invoice,
            Payment,
            ChassisMaster,
            User,
            FitnessCertificate,
            SmsMessage,
        )
    }


def test_the_demo_set_is_made_by_the_real_services_once(
    demo_settings,
    kc,  # noqa: F811
    admin_user,
    tmp_path,
    caplog,
):
    call_command("seed_all", verbosity=0)
    UserRole.objects.create(user=admin_user, role=Role.objects.get(code="super_admin"))
    sheet = tmp_path / "demo-sheet.md"
    wanted = kit.Counts.scaled(0.2)
    with caplog.at_level(logging.DEBUG):
        out = seed(sheet)

    active = Registration.objects.filter(status="ACTIVE")
    assert active.count() == wanted.vehicles
    for registration in active:
        assert registration.registration_no
        certificate = FitnessCertificate.objects.get(vehicle_id=registration.vehicle_id)
        assert certificate.status == "VALID" and certificate.countersigned_at
    # the sample masters have adopted licences of their own: only those earned here are counted
    from_applications = Licence.objects.filter(status="ACTIVE", source_application__isnull=False)
    for kind, number in (
        ("MANUFACTURER", wanted.makers),
        ("MODEL", wanted.makers),
        ("DRIVING", wanted.drivers),
        ("CHARGING", wanted.charging),
    ):
        made = from_applications.filter(kind=kind)
        assert made.count() == number, kind
    assert from_applications.filter(kind="GARAGE").count() == wanted.garages
    # the learners and the one who failed the exam still hold their permits
    permits = from_applications.filter(kind="LEARNER").count()
    assert permits == wanted.learners + wanted.failed_exams

    stock = ChassisMaster.objects.filter(chassis_no__startswith="DEMOCH")
    assert stock.count() == wanted.chassis
    free = stock.filter(status="AVAILABLE").exclude(claim_code_hash=None)
    assert free.count() == wanted.chassis - wanted.vehicles

    # fees of everything finished are paid
    for application in Application.objects.filter(state="COLLECTED"):
        assert not application.invoices.exclude(status="PAID").exists()
    # something waits at each kind of step
    waiting = set(
        Application.objects.exclude(state__in=["COLLECTED", "ISSUED", "ACTIVE"]).values_list(
            "type", flat=True
        )
    )
    assert {
        "NEW",
        "DRIVING_LICENCE",
        "GARAGE_LICENCE",
        "MANUFACTURER_LICENCE",
        "LICENCE_RENEWAL",
        "VEHICLE_CHANGE",
    } <= waiting

    # the sheet lists the codes of the free chassis; no password or code is printed or logged
    text = sheet.read_text(encoding="utf-8")
    spare, first = free.first(), active.first()
    assert spare is not None and first is not None
    code = kit.sale_code(spare.chassis_no)
    assert code in text and first.registration_no in text and "/q/" in text
    assert PASSWORD not in text
    for spoken in (out, caplog.text):
        assert PASSWORD not in spoken and code not in spoken
    owner = User.objects.get(person__mobile__contains=demo_mobile(kit.OWNERS)[1:])
    assert owner.person_link_verified

    before = counts_now()
    again = seed(sheet)
    assert counts_now() == before
    assert "registrations: 0 made" in again and "manufacturers: 0 made" in again


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"ALLOW_DEMO_SEED": False, "DEBUG": False}, "production build"),
        ({"PAYMENT_MODE": "live"}, "PAYMENT_MODE=mock"),
        ({"DEMO_STAFF_PASSWORD": ""}, "DEMO_STAFF_PASSWORD"),
    ],
)
def test_the_seed_refuses(demo_settings, changes: dict[str, Any], message: str):
    for name, value in changes.items():
        setattr(demo_settings, name, value)
    with pytest.raises(CommandError, match=message):
        call_command("seed_demo")
    assert not Application.objects.exists()


def test_reset_never_runs_on_a_production_build(demo_settings):
    demo_settings.DEBUG = False
    with pytest.raises(CommandError, match="never runs on a production build"):
        call_command("seed_demo", reset=True, yes=True)


def test_reset_leaves_a_database_with_other_people_alone(demo_settings):
    from apps.person.tests.factories import make_person

    demo_settings.DEBUG = True
    make_person(None)
    with pytest.raises(CommandError, match="nothing was deleted"):
        call_command("seed_demo", reset=True, yes=True)


def test_a_demo_install_with_a_real_gateway_never_texts_a_demo_number(demo_settings):
    assert is_demo_mobile("+880" + demo_mobile(7)[1:]) and not is_demo_mobile("01712345678")
    demo_settings.SMS_PROVIDER = "sendmysms"
    assert sms.queue(to_number=demo_mobile(7), text="x", purpose="test") is None
    assert not SmsMessage.objects.exists()


def test_an_account_the_counter_made_first_still_gets_the_demo_login(
    demo_settings,
    kc,  # noqa: F811
    admin_user,
):
    """Filing at the counter makes the account in a task, before the seed reaches the logins."""
    call_command("seed_all", verbosity=0)
    person = kit.person(admin_user, kit.OWNERS, as_owner=True)
    account = citizen_accounts.ensure_counter_account(actor=admin_user, person=person)
    assert account is not None
    kc.calls.clear()
    one = replace(kit.Counts.scaled(1), owners=1)
    assert accounts.citizens(admin_user, one) == 1
    assert kc.names().count("reset_password") == 1
    assert accounts.citizens(admin_user, one) == 0
