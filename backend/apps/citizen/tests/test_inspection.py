"""The owner sees the fitness outcome and the defect notice of their own application only."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.compliance import services
from apps.compliance.tests.helpers import complete
from apps.core import storage
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.workflow import simulation
from apps.workflow.models import Application

from .conftest import api
from .test_application import C
from .test_clarification import admin_officer, chain, submitted_online  # noqa: F401
from .test_security import citizen_with_profile

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            timezone.now() + timedelta(minutes=5),
        ),
    )


@pytest.fixture
def inspector(django_user_model, world):
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    user = django_user_model.objects.create_user(
        "insp@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        **user_kwargs_for_role("police_inspector"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="police_inspector"),
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[world.zone.pk],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def online(make_citizen, world, django_user_model):
    """An online application whose fitness fee is paid and inspection booked (W5.1): it waits for
    the police inspector."""
    citizen, app_id = submitted_online(make_citizen, world)
    app = simulation.advance(Application.objects.get(pk=app_id), admin_officer(django_user_model))
    assert app.state == "INSPECTION_SCHEDULED"
    return {"citizen": citizen, "id": app_id}


def inspect(inspector, app, horn):
    insp = services.start_inspection(actor=inspector, vehicle=app.vehicle, application_id=app.pk)
    # the fitness fee is paid first (P4.1); in the W5.1 flow its stage has paid it already
    if insp.invoice is not None and insp.invoice.status != "PAID":
        from apps.finance import invoices

        invoices.mock_pay(actor=inspector, invoice_id=insp.invoice_id)
    values = {"HORN": horn, "SPEED_CONTROLLER": 24}
    services.record_results(
        actor=inspector,
        inspection=insp,
        results=[
            {"item": i.code, "passed": True, "measured_value": values.get(i.code)}
            for i in insp.checklist.items.all()
        ],
    )
    return complete(actor=inspector, inspection=insp)


def test_the_owner_sees_the_defects_and_downloads_the_defect_notice(online, inspector):
    app = Application.objects.get(pk=online["id"])
    c = api(online["citizen"])
    assert c.get(f"{C}applications/{app.pk}/inspection/").json() == {"inspection": None}
    inspect(inspector, app, horn=45)
    out = c.get(f"{C}applications/{app.pk}/inspection/").json()["inspection"]
    assert out["result"] == "FAIL" and out["has_defect_notice"] and out["certificate"] is None
    assert [f["name_en"] for f in out["failed"]] == ["Horn"]
    assert float(out["failed"][0]["limit_value"]) == 40
    link = c.get(f"{C}applications/{app.pk}/inspection/defect-notice/")
    assert link.status_code == 200 and link.json()["url"].startswith("https://files.test/")


def test_a_passed_inspection_shows_the_certificate_state_and_no_notice(online, inspector):
    app = Application.objects.get(pk=online["id"])
    c = api(online["citizen"])
    inspect(inspector, app, horn=38)
    out = c.get(f"{C}applications/{app.pk}/inspection/").json()["inspection"]
    assert out["result"] == "PASS" and out["failed"] == []
    assert out["certificate"]["status"] == "PENDING_COUNTERSIGN"
    assert c.get(f"{C}applications/{app.pk}/inspection/defect-notice/").status_code == 404


def test_someone_elses_application_is_a_404_and_staff_have_no_citizen_access(
    online, inspector, make_citizen
):
    app = Application.objects.get(pk=online["id"])
    inspect(inspector, app, horn=45)
    other = citizen_with_profile(make_citizen)
    for path in ("inspection/", "inspection/defect-notice/"):
        assert api(other).get(f"{C}applications/{app.pk}/{path}").status_code == 404
        assert api(inspector).get(f"{C}applications/{app.pk}/{path}").status_code == 403


def _countersigned(online, inspector, django_user_model):
    app = Application.objects.get(pk=online["id"])
    cert = inspect(inspector, app, horn=38).certificate
    with services.simulated_countersign():
        services.countersign_certificate(
            actor=django_user_model.objects.get(email="dscc.admin@dscc.local"), certificate=cert
        )
    return app


def test_the_owner_downloads_form4_only_when_the_setting_allows(
    online, inspector, django_user_model, make_citizen
):
    from apps.compliance.tests.helpers import police_setting
    from apps.core.models import AuditLog

    app = _countersigned(online, inspector, django_user_model)
    c = api(online["citizen"])
    police_setting("CITIZEN_CAN_SEE_FORM4", True)
    got = c.get(f"{C}applications/{app.pk}/form4/")
    assert got.status_code == 200 and got.json()["url"].startswith("https://files.test/")
    assert AuditLog.objects.filter(entity="compliance.fitness_certificate").exists()
    assert c.get(f"{C}applications/{app.pk}/inspection/").json()["form4_available"]
    police_setting("CITIZEN_CAN_SEE_FORM4", False)
    assert c.get(f"{C}applications/{app.pk}/form4/").status_code == 404
    assert not c.get(f"{C}applications/{app.pk}/inspection/").json()["form4_available"]


def test_someone_elses_form4_is_a_404(online, inspector, django_user_model, make_citizen):
    from apps.compliance.tests.helpers import police_setting

    app = _countersigned(online, inspector, django_user_model)
    police_setting("CITIZEN_CAN_SEE_FORM4", True)
    other = citizen_with_profile(make_citizen)
    assert api(other).get(f"{C}applications/{app.pk}/form4/").status_code == 404
