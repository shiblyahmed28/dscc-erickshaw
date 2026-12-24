"""purge_demo_data (R0.1): removes transactional data, keeps masters, refuses outside dev."""

from datetime import date
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction
from django.test import override_settings

from apps.core import models as core
from apps.core.audit import record
from apps.core.enums import FilePurpose
from apps.finance.models import FeeType
from apps.geo.models import OpZone, Ward
from apps.iam.models import Role, User, UserType
from apps.manufacturing.models import Speedometer
from apps.person.models import Person
from apps.person.tests.factories import make_person

pytestmark = pytest.mark.django_db

DEV = {"DEBUG": True, "ALLOW_PURGE": True}


def _run(*args: str) -> str:
    out = StringIO()
    with mock.patch("apps.core.storage.delete_object"):
        call_command("purge_demo_data", *args, stdout=out)
    return out.getvalue()


@pytest.fixture
def staff():
    return User.objects.create_user(email="staff@example.com", user_type=UserType.STAFF)


def test_refuses_without_confirmation(staff):
    with override_settings(**DEV), pytest.raises(CommandError, match="--yes"):
        _run()


@pytest.mark.parametrize(
    "flags", [{"DEBUG": False, "ALLOW_PURGE": True}, {"DEBUG": True, "ALLOW_PURGE": False}]
)
def test_refuses_outside_dev(staff, flags):
    make_person(staff)
    with override_settings(**flags), pytest.raises(CommandError, match="development only"):
        _run("--yes")
    assert Person.objects.count() == 1


def test_deletes_transactional_rows_and_keeps_masters(staff):
    person = make_person(staff)
    staff.person = person
    staff.save()
    citizen = User.objects.create_user(email="citizen@example.com", user_type=UserType.CITIZEN)
    record(actor=staff, action="CREATE", entity="person", entity_id=str(person.id))
    core.EventLog.objects.create(code="x.y")
    core.NumberSequence.objects.create(key="k", next_value=5)
    fee = FeeType.objects.count()
    zones, wards, roles = OpZone.objects.count(), Ward.objects.count(), Role.objects.count()

    with override_settings(**DEV):
        _run("--yes")

    assert Person.objects.count() == 0
    assert core.AuditLog.objects.count() == 0
    assert core.EventLog.objects.count() == 0
    assert core.NumberSequence.objects.count() == 0
    assert not User.objects.filter(pk=citizen.pk).exists()
    staff.refresh_from_db()
    assert staff.person_id is None
    assert (
        FeeType.objects.count(),
        OpZone.objects.count(),
        Ward.objects.count(),
        Role.objects.count(),
    ) == (
        fee,
        zones,
        wards,
        roles,
    )


def test_is_idempotent_and_removes_storage_objects(staff):
    core.File.objects.create(
        bucket="b",
        object_key="core/2026/11/a.pdf",
        original_name="a.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose="GENERATED_PDF",
    )
    with override_settings(**DEV), mock.patch("apps.core.storage.delete_object") as delete:
        call_command("purge_demo_data", "--yes", stdout=StringIO())
        call_command("purge_demo_data", "--yes", stdout=StringIO())
    delete.assert_called_once_with("core/2026/11/a.pdf")
    assert core.File.objects.count() == 0
    assert User.objects.filter(pk=staff.pk).exists()


def test_purge_then_new_garage_never_collides_with_a_remaining_number(staff):
    """W0.1 regression: the GAR series was emptied while sample garages stayed, so the next
    garage got GAR-000001 again (HTTP 500)."""
    from apps.core import numbering
    from apps.fleet.tests.factories import make_garage, make_ward
    from apps.geo.models import Garage

    zone = OpZone.objects.create(code="ZT", name_bn="জোন", name_en="Zone", colour_hex="#996600")
    ward = make_ward(70, zone)
    for _ in range(2):
        with transaction.atomic():
            make_garage(ward, garage_no=numbering.garage_no(), is_sample=True)
    with override_settings(**DEV):
        _run("--yes")
    assert Garage.objects.count() == 0
    with transaction.atomic():
        assert numbering.garage_no() == "GAR-000001"


def test_purge_removes_sample_fleet_masters_and_keeps_real_ones(staff):
    from apps.fleet.models import ApprovedModel, Manufacturer

    sample = Manufacturer.objects.create(name_bn="নমুনা", name_en="Sample Motors", is_sample=True)
    ApprovedModel.objects.create(
        manufacturer=sample, model_name="S1", passenger_capacity=4, is_sample=True
    )
    real = Manufacturer.objects.create(name_bn="আসল", name_en="Real Motors")
    with override_settings(**DEV):
        _run("--yes")
    assert not Manufacturer.objects.filter(pk=sample.pk).exists()
    assert ApprovedModel.objects.count() == 0
    assert Manufacturer.objects.filter(pk=real.pk).exists()


def test_purge_handles_nid_checks_and_staff_signature_files(staff):
    """W0.1: the first purge on the dev DB failed on these two references."""
    from django.utils import timezone

    from apps.iam.models import StaffProfile
    from apps.person.models import NidCheck

    person = make_person(staff)
    NidCheck.objects.create(person=person, result="MATCH", checked_at=timezone.now())
    sig = core.File.objects.create(
        bucket="b",
        object_key="iam/2026/11/sig.png",
        original_name="sig.png",
        mime_type="image/png",
        size_bytes=1,
        sha256="1" * 64,
        purpose="OTHER",
    )
    StaffProfile.objects.create(user=staff, signature_file=sig)
    with override_settings(**DEV), mock.patch("apps.core.storage.delete_object"):
        _run("--yes")
    assert NidCheck.objects.count() == 0 and core.File.objects.count() == 0
    assert StaffProfile.objects.get(user=staff).signature_file_id is None


def test_purge_removes_chassis_sales_and_what_pointed_at_them(staff):
    """X5.4: a sale on a sample chassis must not block the purge; a kept chassis forgets the
    buyer, the freeze and the licence that is purged."""
    import uuid

    from django.utils import timezone

    from apps.fleet.models import ChassisClaimAttempt, ChassisMaster, ChassisSale, Manufacturer

    def chassis(maker, no):
        return ChassisMaster.objects.create(
            manufacturer=maker,
            chassis_no=no,
            motor_no=f"M{no}",
            seat_capacity=4,
            claim_code_hash="a" * 64,
            quota_licence_id=uuid.uuid4(),
            frozen_at=timezone.now(),
            freeze_reason="FAILED_ATTEMPTS",
        )

    sample = Manufacturer.objects.create(name_bn="নমুনা", name_en="Sample Motors", is_sample=True)
    real = Manufacturer.objects.create(name_bn="আসল", name_en="Real Motors")
    for row in (chassis(sample, "SMP1001"), chassis(real, "REAL1001")):
        ChassisSale.objects.create(
            chassis=row,
            method="CODE",
            dealer_name="Dealer",
            sold_on=timezone.localdate(),
            invoice_no="INV-1",
        )
        ChassisClaimAttempt.objects.create(chassis=row, counted=True)
    with override_settings(**DEV):
        _run("--yes")
    assert ChassisSale.objects.count() == 0 and ChassisClaimAttempt.objects.count() == 0
    kept = ChassisMaster.objects.get()
    assert kept.chassis_no == "REAL1001"
    assert kept.claim_code_hash is None and kept.quota_licence_id is None
    assert kept.frozen_at is None and kept.freeze_reason == ""


def test_a_speedometer_and_its_certificate_go_together(staff):
    """The certificate is a PROTECT link to a file: the purge failed on a demo database."""
    certificate = core.File.objects.create(
        bucket="b",
        object_key="speedometer.pdf",
        original_name="speedometer.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose=FilePurpose.APPLICATION_DOC,
    )
    Speedometer.objects.create(
        maker="M",
        model_name="S1",
        buet_approval_no="BUET-1",
        buet_approved_on=date(2026, 1, 1),
        valid_until=date(2030, 1, 1),
        certificate=certificate,
    )
    with override_settings(**DEV):
        _run("--yes")
    assert not Speedometer.objects.exists() and not core.File.objects.exists()
