"""W9.2: driver licence management - apply, issue, licence number, PDF."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_store, storage
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.person.enums import LicenceStatus
from apps.person.licences import apply_driver_licence, issue_driver_licence
from apps.person.models import DriverLicence
from apps.person.tests.factories import make_person
from apps.workflow.enums import ApplicationState, ApplicationType, Channel
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db
MM = 72 / 25.4


@pytest.fixture(autouse=True)
def masters(db):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    call_command("seed_policies", verbosity=0)
    call_command("seed_settings", verbosity=0)
    call_command("seed_rules", verbosity=0)


@pytest.fixture
def object_store(monkeypatch):
    """An in-memory object store (no MinIO needed)."""
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            date(2030, 1, 1),
        ),
    )
    return objects


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "lic@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def driver_person(actor):
    return make_person(
        actor,
        as_driver=True,
        name_bn="আব্দুল করিম",
        name_en="ABDUL KARIM",
        date_of_birth=date(1985, 6, 15),
    )


def test_apply_driver_licence_creates_application(actor, driver_person):
    app = apply_driver_licence(
        actor=actor,
        person=driver_person,
        data={"brta_licence_no": "BRTA-12345"},
        channel=Channel.COUNTER,
    )
    assert app.type == ApplicationType.DRIVER_CARD
    assert app.kind == "DRIVER_LICENCE"
    assert app.application_no.startswith("DLC-")
    assert app.applicant_person_id == driver_person.pk
    assert app.state in (ApplicationState.DRAFT, ApplicationState.AWAITING_FINAL_APPROVAL)


def test_apply_refuses_without_driver_profile(actor):
    person = make_person(actor, as_driver=False)
    with pytest.raises(BusinessRuleError):
        apply_driver_licence(actor=actor, person=person)


def test_apply_refuses_when_open_application_exists(actor, driver_person):
    apply_driver_licence(actor=actor, person=driver_person)
    with pytest.raises(BusinessRuleError):
        apply_driver_licence(actor=actor, person=driver_person)


def test_issue_driver_licence_creates_record(actor, driver_person):
    app = Application.objects.create(
        application_no="DLC-2026-000001",
        type=ApplicationType.DRIVER_CARD,
        kind="DRIVER_LICENCE",
        applicant_person=driver_person,
        state=ApplicationState.REGISTERED,
        decision="APPROVED",
        decided_at=timezone.now(),
        form_data={"request": {"driver_profile_id": str(driver_person.driver_profile.pk)}},
    )
    app.stamp(actor)
    app.save()

    licence = issue_driver_licence(application_id=app.pk, actor=actor)
    assert licence.licence_no.startswith("DL-")
    assert licence.status == LicenceStatus.ACTIVE
    assert licence.driver_profile_id == driver_person.driver_profile.pk
    assert licence.application_id == app.pk
    assert licence.file is not None


def test_issue_refuses_when_not_approved(actor, driver_person):
    app = Application.objects.create(
        application_no="DLC-2026-000002",
        type=ApplicationType.DRIVER_CARD,
        kind="DRIVER_LICENCE",
        applicant_person=driver_person,
        state=ApplicationState.UNDER_DSCC_VERIFICATION,
    )
    app.stamp(actor)
    app.save()

    with pytest.raises(BusinessRuleError):
        issue_driver_licence(application_id=app.pk, actor=actor)


def test_issue_refuses_when_active_licence_exists(actor, driver_person):
    profile = driver_person.driver_profile
    DriverLicence.objects.create(
        driver_profile=profile,
        application_id=None,
        licence_no="DL-2026-000000",
        issue_date=timezone.localdate(),
        expiry_date=timezone.localdate() + timedelta(days=365),
        status=LicenceStatus.ACTIVE,
    )
    profile.stamp(actor)
    profile.save()

    app = Application.objects.create(
        application_no="DLC-2026-000003",
        type=ApplicationType.DRIVER_CARD,
        kind="DRIVER_LICENCE",
        applicant_person=driver_person,
        state=ApplicationState.REGISTERED,
        decision="APPROVED",
        decided_at=timezone.now(),
        form_data={"request": {"driver_profile_id": str(profile.pk)}},
    )
    app.stamp(actor)
    app.save()

    with pytest.raises(BusinessRuleError):
        issue_driver_licence(application_id=app.pk, actor=actor)


def test_driver_licence_shown_on_profile(actor, driver_person):
    profile = driver_person.driver_profile
    today = timezone.localdate()
    DriverLicence.objects.create(
        driver_profile=profile,
        application_id=None,
        licence_no="DL-2026-000001",
        issue_date=today,
        expiry_date=today + timedelta(days=365),
        status=LicenceStatus.ACTIVE,
    )
    profile.stamp(actor)
    profile.save()

    assert driver_person.driver_profile.licences.filter(licence_no="DL-2026-000001").exists()


def test_driver_licence_emits_service_done_event(actor, driver_person):
    app = Application.objects.create(
        application_no="DLC-2026-000004",
        type=ApplicationType.DRIVER_CARD,
        kind="DRIVER_LICENCE",
        applicant_person=driver_person,
        state=ApplicationState.REGISTERED,
        decision="APPROVED",
        decided_at=timezone.now(),
        form_data={"request": {"driver_profile_id": str(driver_person.driver_profile.pk)}},
    )
    app.stamp(actor)
    app.save()

    issue_driver_licence(application_id=app.pk, actor=actor)

    assert EventLog.objects.filter(code="registration.service_done").exists()


def test_apply_refuses_when_required_item_missing(actor, driver_person):
    """Required item missing: DRIVER_LICENCE_REQUIRED_ITEMS=["photo"] but no photo_file_id given."""
    settings_store.save_current(
        code="DRIVER_LICENCE_REQUIRED_ITEMS",
        value=["photo"],
        group="DSCC",
        owner_org="licence",
    )
    with pytest.raises(BusinessRuleError) as exc:
        apply_driver_licence(actor=actor, person=driver_person, data={})
    assert exc.value.code == "REQUIRED_ITEM_MISSING"


def test_apply_succeeds_when_required_items_present(actor, driver_person):
    """Required item present: DRIVER_LICENCE_REQUIRED_ITEMS=["photo"] with photo_file_id given."""
    settings_store.save_current(
        code="DRIVER_LICENCE_REQUIRED_ITEMS",
        value=["photo"],
        group="DSCC",
        owner_org="licence",
    )
    app = apply_driver_licence(
        actor=actor,
        person=driver_person,
        data={"photo_file_id": str(uuid4())},
    )
    assert app.type == ApplicationType.DRIVER_CARD
    assert app.kind == "DRIVER_LICENCE"
