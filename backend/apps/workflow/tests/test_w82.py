# ruff: noqa: F811
"""W8.2: yearly renewal fee, dues on profiles, suspend/cancel. Suspend is new here (cancel was
P3.5); renewals and dues were built in P4.1/W6.3. Cycle 1 has no renewal invoice; the renewal fee
codes RENEW_2P/RENEW_4P are seeded."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.compliance import cycles
from apps.compliance.enums import CycleStatus
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.fleet import registration_services
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.workflow import issuance
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import (
    approved,
)

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def fees(db, masters):
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    return {"reg": reg, "world": world}


# ------------------------------------------------------------------ suspend service


def test_suspend_an_active_registration(issued, person):
    reg = issued["reg"]
    actor = issued["world"].actor
    assert reg.status == RegistrationStatus.ACTIVE
    registration_services.suspend_registration(
        actor=actor, registration=reg, reason="Owner requested"
    )
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.SUSPENDED
    assert reg.status_reason == "Owner requested"
    reg.vehicle.refresh_from_db()
    assert reg.vehicle.status == VehicleStatus.SUSPENDED
    hist = reg.status_history.order_by("at")
    assert [h.to_status for h in hist] == ["ACTIVE", "SUSPENDED"]
    assert hist.last().reason == "Owner requested"
    assert AuditLog.objects.filter(entity="fleet.registration", after__status="SUSPENDED").exists()


def test_suspend_refuses_a_non_active_registration(issued, person):
    reg = issued["reg"]
    actor = issued["world"].actor
    registration_services.suspend_registration(actor=actor, registration=reg, reason="first")
    with pytest.raises(BusinessRuleError):
        registration_services.suspend_registration(actor=actor, registration=reg, reason="second")


def test_suspend_refuses_empty_reason(issued, person):
    reg = issued["reg"]
    actor = issued["world"].actor
    with pytest.raises(BusinessRuleError):
        registration_services.suspend_registration(actor=actor, registration=reg, reason="   ")


def test_suspend_emits_notification_event(issued, person):
    reg = issued["reg"]
    actor = issued["world"].actor
    registration_services.suspend_registration(
        actor=actor, registration=reg, reason="Owner requested"
    )
    event = EventLog.objects.filter(code="registration.suspended").latest("id")
    assert event.payload["registration_id"] == str(reg.pk)


# ------------------------------------------------------------------ suspend API


def test_suspend_api_needs_permission(issued, person, django_user_model):
    reg = issued["reg"]
    nobody = django_user_model.objects.create_user(
        "nobody@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert (
        api(nobody).post(f"{R}{reg.pk}/suspend/", {"reason": "x"}, format="json").status_code == 403
    )


def test_suspend_api_succeeds(issued, person):
    reg = issued["reg"]
    cro = api(person("cro"))  # cro holds registration.suspend
    out = cro.post(f"{R}{reg.pk}/suspend/", {"reason": "Owner requested"}, format="json")
    assert out.status_code == 200, out.content
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.SUSPENDED
    assert reg.status_reason == "Owner requested"


def test_suspend_api_refuses_non_active(issued, person):
    reg = issued["reg"]
    cro = api(person("cro"))
    cro.post(f"{R}{reg.pk}/suspend/", {"reason": "first"}, format="json")
    out = cro.post(f"{R}{reg.pk}/suspend/", {"reason": "second"}, format="json")
    assert out.status_code == 422


def test_suspend_api_refuses_empty_reason(issued, person):
    reg = issued["reg"]
    cro = api(person("cro"))
    out = cro.post(f"{R}{reg.pk}/suspend/", {"reason": "   "}, format="json")
    assert out.status_code == 400


# ------------------------------------------------------------------ cycle 1 has no renewal invoice


def test_cycle_one_has_no_renewal_invoice(issued):
    reg = issued["reg"]
    c1 = reg.cycles.get(cycle_no=1)
    assert c1.invoice is None
    assert c1.status in (CycleStatus.COMPLIANT, CycleStatus.OPEN)
    assert not reg.cycles.filter(cycle_no=2).exists()


def test_cycle_two_renewal_invoice_amounts(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    c2 = reg.cycles.get(cycle_no=2)
    assert c2.status == CycleStatus.OPEN
    assert c2.invoice is not None
    assert c2.invoice.kind == "RENEWAL"
    assert c2.invoice.lines.count() == 1
    assert str(c2.invoice.lines.first().code) == "RENEW_4P"
    assert c2.invoice.total == 5750  # 5,000 + 15 % VAT
    # no print lines on a renewal (W0.2)
    assert "PLATE_PRINT" not in [str(line.code) for line in c2.invoice.lines.all()]
    assert "CARD_PRINT" not in [str(line.code) for line in c2.invoice.lines.all()]
