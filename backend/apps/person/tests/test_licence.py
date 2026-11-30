"""W9.2: driver licence management - apply, issue, licence number, PDF."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_registry, settings_store, storage
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog, File
from apps.iam import access
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.person import licences
from apps.person.enums import LicenceStatus
from apps.person.licences import apply_driver_licence, issue_driver_licence
from apps.person.models import DriverLicence, DriverProfile, Person
from apps.person.tests.factories import make_person
from apps.workflow import approvals, limits
from apps.workflow.enums import ApplicationState, ApplicationType, Channel
from apps.workflow.models import Application, ApprovalTask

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


def upload(user, purpose=FilePurpose.PERSON_DOC):
    return File.objects.create(
        bucket="b",
        object_key=f"lic/{uuid4()}",
        original_name="p.png",
        mime_type="image/png",
        size_bytes=1,
        sha256="2" * 64,
        purpose=purpose,
        uploaded_by=user,
    )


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
        data={"photo_file_id": str(upload(actor).pk)},  # a real upload, never a bare id
    )
    assert app.type == ApplicationType.DRIVER_CARD
    assert app.kind == "DRIVER_LICENCE"


# ---------------------------------------------------------------- W8 to W11 check fixes


def require(*items):
    settings_store.save_current(
        code="DRIVER_LICENCE_REQUIRED_ITEMS",
        value=list(items),
        group="DSCC",
        owner_org="licence",
    )


@pytest.fixture
def officer(django_user_model):
    user = django_user_model.objects.create_user(
        "root@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        **user_kwargs_for_role("dscc_admin"),
    )
    UserRole.objects.create(
        user=user, role=Role.objects.get(code="dscc_admin"), scope_type="ALL", scope_ids=[]
    )
    access.bump_user_version(user.pk)
    return user


def test_apply_by_api_then_approval_issues_the_licence_and_its_pdf(
    officer, driver_person, object_store, django_capture_on_commit_callbacks
):
    require("photo")
    client = APIClient()
    client.force_authenticate(officer)
    url = f"/api/v1/person/drivers/{driver_person.pk}/"
    made = client.post(
        f"{url}apply-licence/", {"photo_file_id": str(upload(officer).pk)}, format="json"
    )
    assert made.status_code == 201, made.content
    app = Application.objects.get(pk=made.json()["id"])
    assert not DriverLicence.objects.exists()

    with django_capture_on_commit_callbacks(execute=True):
        task = ApprovalTask.objects.get(application=app)
        approvals.approve(actor=officer, task=task, comment="ok")

    app.refresh_from_db()
    licence = DriverLicence.objects.get(application_id=app.pk)
    assert (app.state, app.decision) == (ApplicationState.COLLECTED, "APPROVED")
    assert licence.status == LicenceStatus.ACTIVE and licence.file is not None
    assert client.get(f"{url}licence-pdf/").status_code == 200
    assert EventLog.objects.filter(code="registration.service_done").count() == 1
    again = client.post(f"{url}apply-licence/", {}, format="json")
    assert again.json()["code"] == "ACTIVE_LICENCE_EXISTS"
    assert limits.check_nid(driver_person).count == 0  # a licence uses no vehicle slot


@pytest.mark.parametrize("item", ["nid", "training", "brta_licence", "medical_certificate"])
def test_what_the_caller_claims_never_satisfies_a_requirement(actor, driver_person, item):
    require(item)
    claims = {
        "nid_verified": True,
        "training_status": "COMPLETED",
        "brta_licence_no": "FAKE-1",
    }
    with pytest.raises(BusinessRuleError) as e:
        apply_driver_licence(actor=actor, person=driver_person, data=claims)
    assert e.value.code == "REQUIRED_ITEM_MISSING"


def test_the_records_satisfy_a_requirement(actor, driver_person):
    require("nid", "training", "brta_licence")
    Person.objects.filter(pk=driver_person.pk).update(nid_verify_status="MANUAL_VERIFIED")
    DriverProfile.objects.filter(person=driver_person).update(
        training_status="COMPLETED",
        brta_licence_no="BRTA-9",
        brta_licence_expiry=timezone.localdate(),
    )
    person = Person.objects.get(pk=driver_person.pk)
    assert apply_driver_licence(actor=actor, person=person).kind == "DRIVER_LICENCE"


def test_someone_elses_file_or_another_kind_of_file_is_refused(actor, officer, driver_person):
    for bad in (upload(officer), upload(actor, FilePurpose.EVIDENCE)):
        with pytest.raises(BusinessRuleError) as e:
            apply_driver_licence(actor=actor, person=driver_person, data={"photo_file_id": bad.pk})
        assert e.value.code == "DOCUMENT_NOT_FOUND"


def test_a_misspelt_required_item_cannot_be_saved():
    with pytest.raises(BusinessRuleError):
        settings_registry.validate_value(
            settings_registry.get_def("DRIVER_LICENCE_REQUIRED_ITEMS"), ["fotograph"]
        )


@pytest.mark.parametrize(
    ("issued", "expires"),
    [
        (date(2026, 1, 31), date(2027, 1, 30)),
        (date(2024, 2, 29), date(2025, 2, 27)),
        (date(2026, 3, 1), date(2027, 2, 28)),
    ],
)
def test_expiry_is_the_day_before_the_same_day_a_year_later(issued, expires):
    assert licences._expiry_date(issued) == expires
