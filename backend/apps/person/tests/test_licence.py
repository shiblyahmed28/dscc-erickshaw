"""W9.2: the retired driver card — what stays of it (X6.3, ADR-X54).

The driver card (the old W9.2 system: the ``DRIVER_CARD`` application type, the
``person_driver_licence`` table and its own PDF) is **retired for new work**: the driving licence
(X6.1 — X6.3) replaces it. Nothing of it is written any more, and the type cannot be started.

What this file protects is the half that stays: the **old rows are still readable** (the profile
lists them, the old table still holds them) and the helpers that read them still work. The
behaviour that is *superseded* — applying for a card, the card being issued — moved with the
behaviour into ``apps/driving/tests/test_x63_driving_licence.py``; it is no longer protected here
because it no longer happens.
"""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_registry, storage
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.person import licences
from apps.person.enums import LicenceStatus
from apps.person.models import DriverLicence
from apps.person.tests.factories import make_person
from apps.workflow.enums import ApplicationType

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


@pytest.fixture
def officer(django_user_model):
    """An officer with the DSCC role (the screens need a permission)."""
    from apps.iam import access
    from apps.iam.models import Role, UserRole
    from apps.iam.testing import user_kwargs_for_role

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


# ------------------------------------------------------------------ the retirement


def test_the_driver_card_cannot_be_applied_for_any_more(actor, driver_person):
    """X6.3: the type is retired for new work; the old applications stay readable."""
    from apps.person.licences import apply_driver_licence

    with pytest.raises(BusinessRuleError) as exc:
        apply_driver_licence(
            actor=actor,
            person=driver_person,
            data={"brta_licence_no": "BRTA-12345"},
        )
    assert exc.value.code == "DRIVER_CARD_RETIRED"


def test_the_retired_type_is_marked_as_such():
    """The type is in the retired list, so no screen offers it."""
    from apps.workflow.enums import RETIRED_TYPES

    assert ApplicationType.DRIVER_CARD in RETIRED_TYPES


# ------------------------------------------------------------------ the old rows stay readable


def test_driver_licence_shown_on_profile(actor, driver_person):
    """The old cards are still listed on the driver profile: they stay readable."""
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


def test_the_old_table_still_holds_its_rows(actor, driver_person):
    """The retired table is still there and still readable."""
    profile = driver_person.driver_profile
    today = timezone.localdate()
    DriverLicence.objects.create(
        driver_profile=profile,
        application_id=None,
        licence_no="DL-2026-000002",
        issue_date=today,
        expiry_date=today + timedelta(days=365),
        status=LicenceStatus.CANCELLED,
    )
    assert DriverLicence._meta.db_table == "person_driver_licence"
    old = DriverLicence.objects.get(licence_no="DL-2026-000002")
    assert old.status == LicenceStatus.CANCELLED


def test_the_old_card_pdf_is_still_readable(officer, driver_person, object_store):
    """The old PDF endpoint still serves the cards that were issued before the retirement."""
    from rest_framework.test import APIClient

    profile = driver_person.driver_profile
    today = timezone.localdate()
    file = upload(officer)
    DriverLicence.objects.create(
        driver_profile=profile,
        application_id=None,
        licence_no="DL-2026-000003",
        issue_date=today,
        expiry_date=today + timedelta(days=365),
        status=LicenceStatus.ACTIVE,
        file=file,
    )

    client = APIClient()
    client.force_authenticate(officer)
    answer = client.get(f"/api/v1/person/drivers/{driver_person.pk}/licence-pdf/")
    assert answer.status_code == 200, answer.content
    assert answer.json()["licence_no"] == "DL-2026-000003"


def test_a_misspelt_required_item_cannot_be_saved():
    """The settings of the retired system are still validated (they stay readable)."""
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
    """The reader of the old rows still computes the expiry the old way."""
    assert licences._expiry_date(issued) == expires
