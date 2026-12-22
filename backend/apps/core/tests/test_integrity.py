"""X18 §4.7: each integrity check finds its own kind of damage and is quiet otherwise."""

import pytest
from django.core.management import CommandError, call_command

from apps.core import integrity
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import services as fleet_services
from apps.fleet.models import Vehicle, VehicleOwnership
from apps.fleet.tests.factories import make_person

pytestmark = pytest.mark.django_db

DATA_CHECKS = [name for name in integrity.CHECKS if name != "files"]


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "integrity@dscc.local", "pw-12345-test", user_type="STAFF"
    )


def _vehicle(actor, chassis_no, motor_no):
    call_command("seed_rules", verbosity=0)
    return fleet_services.create_vehicle(
        actor=actor,
        owner_person_id=make_person(actor).pk,
        chassis_no=chassis_no,
        motor_no=motor_no,
        passenger_capacity=4,
    )


def test_an_empty_database_is_clean():
    assert integrity.run(DATA_CHECKS) == {name: [] for name in DATA_CHECKS}


def test_a_registered_vehicle_with_no_owner_is_found(actor):
    vehicle = _vehicle(actor, "INTA001", "INTM001")
    Vehicle.objects.filter(pk=vehicle.pk).update(status="REGISTERED")
    assert integrity.run(["vehicle-owner"])["vehicle-owner"] == []
    VehicleOwnership.objects.filter(vehicle=vehicle).delete()
    assert integrity.run(["vehicle-owner"])["vehicle-owner"] == [
        f"vehicle {vehicle.pk} has no current owner"
    ]


def test_a_paid_invoice_nobody_paid_is_found(actor, settings):
    call_command("seed_fees", verbosity=0)
    invoice = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    assert integrity.run(["invoice-paid"])["invoice-paid"] == []
    Invoice.objects.filter(pk=invoice.pk).update(
        status=InvoiceStatus.PAID, paid_total=invoice.total
    )
    (finding,) = integrity.run(["invoice-paid"])["invoice-paid"]
    assert invoice.invoice_no in finding


def test_a_handover_of_an_unprinted_plate_is_found(monkeypatch):
    rows = [("r1", "DSCC-ER-1", ["PLATE", "BLUE_BOOK"])]

    class Query:
        def __init__(self, data):
            self.data = data

        def filter(self, **kwargs):
            return self

        def values_list(self, *fields, **kwargs):
            return self.data

    monkeypatch.setattr(integrity.DocumentPrint, "objects", Query([]))
    monkeypatch.setattr(integrity.BlueBook, "objects", Query(["r1"]))
    monkeypatch.setattr(integrity.DocumentHandover, "objects", Query(rows))
    assert integrity.run(["print-record"])["print-record"] == [
        "registration DSCC-ER-1: PLATE was handed over with no record of it"
    ]


def test_files_and_objects_must_match(monkeypatch, settings):
    File.objects.create(
        bucket=settings.S3_BUCKET,
        object_key="t/kept.pdf",
        original_name="a.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose="VEHICLE_PHOTO",
    )
    monkeypatch.setattr(integrity, "_stored_keys", lambda: {"t/stray.pdf"})
    assert integrity.run(["files"])["files"] == [
        "file row without an object: t/kept.pdf",
        "object without a file row: t/stray.pdf",
    ]


def test_an_expired_export_file_is_history_not_an_orphan(monkeypatch, settings):
    """An export's object is removed when its time is over and its file row stays (X18)."""
    File.objects.create(
        bucket=settings.S3_BUCKET,
        object_key="reports/2026/12/gone.bin",
        original_name="r.xlsx",
        mime_type="application/octet-stream",
        size_bytes=1,
        sha256="1" * 64,
        purpose="REPORT_EXPORT",
    )
    monkeypatch.setattr(integrity, "_stored_keys", lambda: set())
    assert integrity.run(["files"])["files"] == []


def test_the_object_of_an_export_row_without_an_export_has_a_row(monkeypatch, settings):
    """X18 B-015: a tag encoding file is a REPORT_EXPORT row no ReportExport names; its object is
    kept and must not be reported as an object without a file row."""
    File.objects.create(
        bucket=settings.S3_BUCKET,
        object_key="tags/2026/12/encoding.bin",
        original_name="TB-1-encoding.json",
        mime_type="application/json",
        size_bytes=1,
        sha256="2" * 64,
        purpose="REPORT_EXPORT",
    )
    monkeypatch.setattr(integrity, "_stored_keys", lambda: {"tags/2026/12/encoding.bin"})
    assert integrity.run(["files"])["files"] == []


def test_a_change_of_an_existing_licence_needs_no_new_licence():
    """A quota increase for a model is an ISSUED application that changes the licence it names."""
    from apps.workflow.models import Application

    changed = Application.objects.create(
        application_no="MDA-T-1",
        type="MODEL_APPROVAL",
        state="ISSUED",
        form_data={"licence": {"kind": "MODEL", "change": "QUOTA_INCREASE"}},
    )
    plain = Application.objects.create(
        application_no="MDA-T-2",
        type="MODEL_APPROVAL",
        state="ISSUED",
        form_data={"licence": {"kind": "MODEL"}},
    )
    found = integrity.run(["application-state"])["application-state"]
    assert any(changed.application_no not in line for line in found) or not found
    assert not any(changed.application_no in line for line in found)
    assert any(plain.application_no in line for line in found)


def test_the_command_fails_when_something_is_broken(actor, monkeypatch, capsys):
    monkeypatch.setitem(integrity.CHECKS, "quota", lambda: ["model licence X is wrong"])
    with pytest.raises(CommandError, match="1 finding"):
        call_command("check_integrity", only=["quota"])
    assert "model licence X is wrong" in capsys.readouterr().out


def test_the_tests_use_their_own_bucket_when_the_stack_names_one(settings):
    """X18 B-004: with ``S3_TEST_BUCKET`` set, the suite never writes to the stack's bucket."""
    import os

    wanted = os.environ.get("S3_TEST_BUCKET")
    if not wanted:
        pytest.skip("no S3_TEST_BUCKET: the tests share the bucket (development default)")
    assert wanted == settings.S3_BUCKET
