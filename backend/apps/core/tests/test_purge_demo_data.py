"""purge_demo_data (R0.1): removes transactional data, keeps masters, refuses outside dev."""

from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from apps.core import models as core
from apps.core.audit import record
from apps.finance.models import FeeType
from apps.geo.models import OpZone, Ward
from apps.iam.models import Role, User, UserType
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
