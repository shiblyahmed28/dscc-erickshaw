"""X18 §4.7: things that must always be true of the data. Read-only: nothing here writes.

Each check returns one line per broken record, naming records by their numbers or ids only (never
by a NID, a mobile or a person's name). ``manage.py check_integrity`` runs them all.
"""

from collections.abc import Callable, Iterable, Iterator
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum

from apps.core import storage
from apps.core.models import File
from apps.finance import counter_day
from apps.finance.enums import OPEN_INVOICE_STATUSES, DayStatus, InvoiceStatus, PaymentStatus
from apps.finance.models import CounterDay, Invoice, Payment
from apps.fleet.enums import (
    ChassisStatus,
    DocumentPrintType,
    HandoverItem,
    HandoverStatus,
    VehicleStatus,
)
from apps.fleet.models import (
    BlueBook,
    ChassisMaster,
    DocumentHandover,
    DocumentPrint,
    Vehicle,
    VehicleOwnership,
)
from apps.licensing.enums import LicenceKind
from apps.licensing.models import Licence
from apps.workflow.enums import ApplicationState
from apps.workflow.models import Application

# a registration application here has a vehicle, a registration number and nothing left to pay
FINISHED = (
    ApplicationState.REGISTERED,
    ApplicationState.READY_FOR_COLLECTION,
    ApplicationState.COLLECTED,
)


def vehicles_without_owner() -> Iterator[str]:
    owned = VehicleOwnership.objects.filter(period__upper_inf=True).values("vehicle_id")
    bare = Vehicle.objects.exclude(
        status__in=(VehicleStatus.DRAFT, VehicleStatus.CANCELLED)
    ).exclude(pk__in=owned)
    for pk in bare.values_list("pk", flat=True):
        yield f"vehicle {pk} has no current owner"


def duplicate_vehicle_numbers() -> Iterator[str]:
    live = Vehicle.objects.exclude(status=VehicleStatus.CANCELLED)
    for field in ("chassis_no", "motor_no"):
        rows = (
            live.exclude(**{field: ""})
            .values(field)
            .order_by(field)
            .annotate(n=Count("pk"))
            .filter(n__gt=1)
        )
        for row in rows:
            yield f"{row['n']} vehicles share {field} {row[field]}"


def used_chassis_without_vehicle() -> Iterator[str]:
    rows = ChassisMaster.objects.filter(status=ChassisStatus.USED, used_by_vehicle__isnull=True)
    for chassis_no in rows.values_list("chassis_no", flat=True):
        yield f"chassis {chassis_no} is USED but no vehicle holds it"


def paid_invoices_not_covered() -> Iterator[str]:
    """A PAID invoice is covered exactly once: its successful payments add up to its total."""
    rows = (
        Invoice.objects.filter(status=InvoiceStatus.PAID)
        .annotate(
            got=Sum("payments__amount", filter=Q(payments__status=PaymentStatus.SUCCESS)),
        )
        .values_list("invoice_no", "total", "got")
    )
    for number, total, got in rows:
        if (got or Decimal("0")) != total:
            yield f"invoice {number} is PAID for {total} but its payments add up to {got or 0}"


def payments_without_receipt() -> Iterator[str]:
    rows = Payment.objects.filter(status=PaymentStatus.SUCCESS, receipt__isnull=True)
    for number in rows.values_list("payment_no", flat=True):
        yield f"payment {number} succeeded but has no receipt"


def closed_days_that_disagree() -> Iterator[str]:
    """A closed counter day holds the cash that operator's payments of that day add up to."""
    rows = CounterDay.objects.filter(status__in=(DayStatus.CLOSED, DayStatus.VERIFIED))
    for row in rows.select_related("operator"):
        expected = Decimal(counter_day.totals(row.operator, row.day)["cash_system"])
        if expected != row.cash_system:
            yield f"counter day {row.pk} ({row.day}) closed with {row.cash_system}, now {expected}"


def finished_applications_incomplete() -> Iterator[str]:
    done = Application.objects.filter(state__in=FINISHED)
    for number in done.filter(vehicle__isnull=False, registration_id__isnull=True).values_list(
        "application_no", flat=True
    ):
        yield f"application {number} is finished but has no registration"
    owing = Invoice.objects.filter(application__in=done, status__in=OPEN_INVOICE_STATUSES)
    for application_no, invoice_no in owing.values_list(
        "application__application_no", "invoice_no"
    ):
        yield f"application {application_no} is finished but invoice {invoice_no} is unpaid"
    # a change of an existing licence (more quota for a model, a renewal) issues no new licence
    issued = (
        Application.objects.filter(state=ApplicationState.ISSUED)
        .exclude(form_data__licence__has_key="change")
        .exclude(
            pk__in=Licence.objects.filter(source_application__isnull=False).values(
                "source_application_id"
            )
        )
    )
    for number in issued.exclude(type="LICENCE_RENEWAL").values_list("application_no", flat=True):
        yield f"application {number} is ISSUED but no licence came from it"


def handed_over_documents_without_print() -> Iterator[str]:
    """What the log says was handed over has a print record. (A plate and a card are printed on
    request, so a collection without them is allowed: only the items handed over count.)"""
    printed = set(DocumentPrint.objects.values_list("registration_id", "doc_type"))
    booked = set(BlueBook.objects.values_list("registration_id", flat=True))
    rows = DocumentHandover.objects.filter(status=HandoverStatus.DELIVERED)
    for registration_id, number, items in rows.values_list(
        "registration_id", "registration__registration_no", "items"
    ):
        for item in items:
            missing = (
                item in DocumentPrintType.values and (registration_id, item) not in printed
            ) or (item == HandoverItem.BLUE_BOOK and registration_id not in booked)
            if missing:
                yield f"registration {number}: {item} was handed over with no record of it"


def quota_disagrees_with_chassis() -> Iterator[str]:
    taken = dict(
        ChassisMaster.objects.filter(quota_licence_id__isnull=False)
        .values("quota_licence_id")
        .order_by("quota_licence_id")
        .annotate(n=Count("pk"))
        .values_list("quota_licence_id", "n")
    )
    rows = Licence.objects.filter(kind=LicenceKind.MODEL, quota_total__isnull=False)
    for pk, number, used in rows.values_list("pk", "licence_no", "quota_used"):
        if used != taken.get(pk, 0):
            yield f"model licence {number} says {used} used, {taken.get(pk, 0)} chassis hold it"


def _stored_keys() -> set[str]:
    pages = storage.internal_client().get_paginator("list_objects_v2")
    return {
        item["Key"]
        for page in pages.paginate(Bucket=settings.S3_BUCKET)
        for item in page.get("Contents", [])
    }


def orphan_files() -> Iterator[str]:
    """A file row without its object, or an object no file row names."""
    stored = _stored_keys()
    from apps.reports.models import ReportExport

    # an export file is removed when its time is over; the file row stays as history, with no
    # export pointing at it (``reports.services.purge_expired_exports``): its object is meant to be
    # gone, so a missing object is not a finding. The object of such a row, if it exists, still
    # has a row (X18 B-015: the tag encoding files are REPORT_EXPORT rows no ReportExport names).
    purged = File.objects.filter(purpose="REPORT_EXPORT").exclude(
        pk__in=ReportExport.objects.filter(file__isnull=False).values("file_id")
    )
    every = set(File.objects.filter(bucket=settings.S3_BUCKET).values_list("object_key", flat=True))
    expected = set(
        File.objects.filter(bucket=settings.S3_BUCKET)
        .exclude(pk__in=purged.values("pk"))
        .values_list("object_key", flat=True)
    )
    for key in sorted(expected - stored):
        yield f"file row without an object: {key}"
    for key in sorted(stored - every):
        yield f"object without a file row: {key}"


CHECKS: dict[str, Callable[[], Iterable[str]]] = {
    "vehicle-owner": vehicles_without_owner,
    "vehicle-numbers": duplicate_vehicle_numbers,
    "chassis-used": used_chassis_without_vehicle,
    "invoice-paid": paid_invoices_not_covered,
    "payment-receipt": payments_without_receipt,
    "counter-day": closed_days_that_disagree,
    "application-state": finished_applications_incomplete,
    "print-record": handed_over_documents_without_print,
    "quota": quota_disagrees_with_chassis,
    "files": orphan_files,
}


def run(names: Iterable[str] | None = None) -> dict[str, list[str]]:
    """The findings of each named check (all of them by default)."""
    return {name: list(CHECKS[name]()) for name in (names or CHECKS)}
