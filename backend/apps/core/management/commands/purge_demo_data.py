"""Remove all demo (transactional) data and keep the masters (Revision R, R0.1).

Deleted: persons, vehicles, applications, registrations, invoices, payments' records, inspections,
uploaded files (rows and MinIO objects), audit rows, events, notifications, scans, citizen
accounts, every garage, non-sample charging points/parking areas, and (W0.1) the SAMPLE
manufacturers with their approved models and chassis records (``make seed`` brings back the
sample masters; the demo data is rebuilt by ``seed_demo``).
Number sequences restart at 1 only because every row that carries a number is deleted with them.
Kept: roles, permissions, staff users and their assignments, offices, geography (zones, wards,
routes, roads, slow areas, SAMPLE places), fees, rules, calendar, checklists, policies, templates,
manufacturers and approved models, inspection centres, offence types, saved report definitions.
Licences (X3.1) are demo data and go; the kept manufacturers' licence records are made again from
the number and date on the manufacturer.
Appointments, published slots and filled checklists (X3.3) and committee rounds (X3.4) are demo
data and go; appointment places, checklist templates, committees and their seats stay. The driving
exam attempts (X6.2) go with them.

Dev/demo only: refuses unless ``DEBUG`` is on and ``ALLOW_PURGE=true``; ``--yes`` is required.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.compliance import models as compliance
from apps.core import models as core
from apps.core import storage
from apps.driving import models as driving
from apps.enforcement import models as enforcement
from apps.finance import models as finance
from apps.fleet import models as fleet
from apps.geo import models as geo
from apps.iam import models as iam
from apps.licensing import models as licensing
from apps.manufacturing import models as manufacturing
from apps.notify import models as notify
from apps.ops import models as ops
from apps.person import models as person
from apps.police import models as police
from apps.reports import models as reports
from apps.ride import models as ride
from apps.tags import models as tags
from apps.workflow import models as workflow

# Emptied in one statement without CASCADE (people and files by DELETE): if a master ever
# points at one of these, the command fails loudly instead of silently emptying the master.
TRANSACTIONAL_MODELS = (
    manufacturing.Speedometer,  # its certificate is an uploaded file (PROTECT)
    person.Person,
    person.OwnerProfile,
    person.DriverProfile,
    person.PersonDocument,
    person.TrainingRecord,
    person.DriverCard,
    person.NidCheck,
    person.DriverLicence,  # W9.2
    # X3.1: every licence and its history; the kept manufacturers' licences are recorded again
    # from their number and date afterwards (``licensing.adoption``)
    licensing.LicenceEvent,
    licensing.Licence,
    # X3.3: filled checklists, appointments, their history and published slots; places and
    # checklist templates are masters and stay
    # X3.4: committee rounds, votes and papers; committees and their seats are masters and stay
    licensing.CommitteeVote,
    licensing.CommitteeAttachment,
    licensing.CommitteeRound,
    licensing.ChecklistAnswer,
    licensing.ChecklistRun,
    # X6.2: the driving exam attempts point at the applications, the appointments and the runs
    driving.DrivingExamAttempt,
    licensing.AppointmentChange,
    licensing.Appointment.officers.through,
    licensing.Appointment,
    licensing.AppointmentSlot,
    enforcement.EnfCase,  # W10: cases, evidence and accidents; offence types are a master
    enforcement.EnfEvidence,
    enforcement.EnfAccidentVehicle,
    enforcement.EnfAccidentPerson,
    enforcement.EnfAccidentFile,
    enforcement.EnfAccident,
    reports.ReportExport,  # W11.1: generated files; saved definitions stay
    fleet.Vehicle,
    fleet.VehiclePhoto,
    fleet.VehicleBattery,
    fleet.VehicleOwnership,
    fleet.VehicleGarage,
    fleet.DriverAssignment,
    fleet.Registration,
    fleet.RegistrationStatusHistory,
    fleet.RegistrationNumberHistory,
    fleet.QrToken,
    fleet.BlueBook,
    fleet.DocumentPrint,
    fleet.DocumentHandover,  # W7.2: the handover log points at registrations
    fleet.ChassisPhoto,
    fleet.ChassisSale,  # X5.4: buyers' NIDs and the citizen check attempts
    fleet.ChassisClaimAttempt,
    compliance.Inspection,
    compliance.InspectionResult,
    compliance.FitnessCertificate,
    compliance.AnnualCycle,
    finance.ReconLine,  # W3.2: money operations on the payments
    finance.ReconBatch,
    finance.Refund,
    finance.CounterDay,
    finance.Mushak63,
    finance.Receipt,
    finance.Payment,
    finance.Invoice,
    finance.InvoiceLine,
    police.InspectionBooking,  # W6.1: bookings point at applications; divisions and slots stay
    workflow.Application,
    workflow.ApplicationDocument,
    workflow.ApplicationEvent,
    workflow.FormPurchase,  # W5.2: how each form fee was settled
    workflow.ApplicationStatus,  # W5.1: the status history and the automatic checks
    workflow.CheckResult,
    workflow.ApplicationStep,
    workflow.ApprovalTask,
    workflow.Escalation,
    workflow.Clarification,
    workflow.Appeal,
    notify.Message,
    notify.SmsMessage,  # X8.2: the SMS outbox points at the event log and at the people
    tags.PlateOrder,  # X13.3: points at registrations and files; its tags are retired below
    tags.WatchEvent,  # X13.4: what the readers flagged (points at registrations and tags)
    tags.ReaderRead,  # X13.4: every read (the readers themselves are configuration and stay)
    tags.ReaderBatch,
    ride.TripPoint,  # RD1.3: the trips of the ride app
    ride.TripOffer,
    ride.TripEvent,
    ride.Trip,
    ride.RideRefreshToken,  # RD1.2: the people of the ride app
    ride.RideDevice,
    ride.EmergencyContact,
    ride.DriverVehicleLink,
    ride.RideDriver,
    ride.RideAccount,
    ride.Quote,  # RD1.1: the tariff, the landmarks and the service areas are masters and stay
    ops.RegistrationLastSeen,
    ops.FieldScan,
    core.File,
    core.AuditLog,
    core.EventLog,
)


class Command(BaseCommand):
    help = "Delete all demo data, keep masters and seeds (dev only: needs DEBUG and ALLOW_PURGE)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--yes", action="store_true", help="Confirm the deletion.")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG or not getattr(settings, "ALLOW_PURGE", False):
            raise CommandError(
                "purge_demo_data is for development only: it needs DEBUG=true and ALLOW_PURGE=true."
            )
        if not options["yes"]:
            raise CommandError("This deletes all demo data. Run again with --yes to confirm.")

        object_keys = list(core.File.objects.values_list("object_key", flat=True))
        with transaction.atomic():
            counts = self._purge()
        removed, failed = self._remove_objects(object_keys)
        self._refresh_reports()
        counts["storage objects removed"] = removed
        for name, n in counts.items():
            self.stdout.write(f"  {name}: {n}")
        if failed:
            self.stdout.write(
                self.style.WARNING(f"  {failed} storage objects could not be removed (left over)")
            )
        self.stdout.write(self.style.SUCCESS("purge_demo_data: done (masters and seeds kept)"))

    def _purge(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for model in TRANSACTIONAL_MODELS:
            counts[model._meta.db_table] = model._base_manager.count()
        # Detach masters from people so the truncate has no foreign keys pointing in from outside.
        iam.User.objects.filter(person__isnull=False).update(
            person=None, person_link_verified=False
        )
        geo.Garage.objects.filter(owner_person__isnull=False).update(owner_person=None)
        # Staff photos and signatures are uploaded files that go with the file table below.
        iam.StaffProfile.objects.update(photo_file=None, signature_file=None)
        # X13.3: a plate or body tag was bound to a registration or vehicle that goes; it is
        # retired (never reused). Chip allocations are kept but lose their files (the sheet, the
        # install photos), which go with the file table below.
        tags.Tag.objects.filter(bound_type__in=["PLATE", "BODY"]).update(status="RETIRED")
        tags.ChipAllocation.objects.update(pdf_file=None)
        tags.ChipAllocationLine.objects.update(install_photo=None)
        # The chassis master is kept, but its USED/RESERVED links point at purged vehicles and
        # applications: those records go back to AVAILABLE (R3.1).
        fleet.ChassisMaster.objects.filter(status__in=["USED", "RESERVED"]).update(
            status="AVAILABLE", used_by_vehicle=None, reserved_by_application_id=None
        )
        # X5.4: the kept chassis lose their sale, freeze and quota place: the buyers, the sale
        # records and the licences they point at are all purged (adopted licences are new rows)
        fleet.ChassisMaster.objects.update(
            sold_to_nid_hash=None,
            claim_code_hash=None,
            quota_licence_id=None,
            frozen_at=None,
            freeze_reason="",
            unfrozen_at=None,
        )
        # Postgres refuses TRUNCATE on a table that a master points at (people: users, garages),
        # even with null links, so people and files go with DELETE, after everything that points
        # at them has been truncated. A master still pointing at them makes the DELETE fail loudly.
        by_delete = (person.Person, fleet.Vehicle, manufacturing.Speedometer, core.File)
        tables = ", ".join(
            f'"{m._meta.db_table}"' for m in TRANSACTIONAL_MODELS if m not in by_delete
        )
        with connection.cursor() as cur:
            # deferred FK checks of rows written in this transaction must run before a truncate
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            # RESTART IDENTITY: the bigint ids of the logs start again at 1.
            cur.execute(f"TRUNCATE TABLE {tables} RESTART IDENTITY")
            # garages point at their photo file and their owner (links are truncated above), so
            # they go before both (X1.2, G4-3)
            counts["garages"] = geo.Garage.objects.all().delete()[0]
            for model in by_delete:
                cur.execute(f'DELETE FROM "{model._meta.db_table}"')  # noqa: S608
        fleet.Battery.objects.filter(chassis__isnull=True).delete()  # replacement batteries
        # Nothing references users or garages any more (audit, files, links are gone).
        for place in (geo.ChargingPoint, geo.ParkingArea):
            place.objects.filter(is_sample=False).delete()
        counts.update(self._purge_sample_fleet_masters())
        counts["manufacturer licences recorded again"] = self._readopt_manufacturer_licences()
        counts["number sequences"] = self._reset_sequences()
        citizens = iam.User.objects.filter(user_type=iam.UserType.CITIZEN)
        counts["citizen login events"] = iam.LoginEvent.objects.filter(user__in=citizens).delete()[
            0
        ]
        iam.UserRole.objects.filter(user__in=citizens).delete()
        counts["citizen accounts"] = citizens.delete()[0]
        return {k: v for k, v in counts.items() if v}

    def _purge_sample_fleet_masters(self) -> dict[str, int]:
        """SAMPLE manufacturers, their approved models, chassis records and initial batteries."""
        chassis = fleet.ChassisMaster.objects.filter(manufacturer__is_sample=True)
        counts = {
            "sample batteries": fleet.Battery.objects.filter(chassis__in=chassis).delete()[0],
            "sample chassis": chassis.delete()[0],
            "sample models": fleet.ApprovedModel.objects.filter(is_sample=True).delete()[0],
        }
        counts["sample manufacturers"] = fleet.Manufacturer.objects.filter(
            is_sample=True, chassis__isnull=True, models__isnull=True
        ).delete()[0]
        return counts

    def _readopt_manufacturer_licences(self) -> int:
        """The kept manufacturers keep a licence record (X3.1): it is recorded again from the
        number and date on the manufacturer, as the data migration did."""
        from django.apps import apps

        from apps.licensing.adoption import adopt_manufacturers

        return adopt_manufacturers(apps)

    def _reset_sequences(self) -> int:
        """Every numbered row (applications, registrations, invoices, garages...) is gone by now,
        so every series restarts at 1. A series must never be dropped while rows that carry its
        numbers survive: that was the ``GAR-000001`` collision found in the 2026-11-25 inventory.
        """
        return core.NumberSequence.objects.all().delete()[0]

    def _remove_objects(self, keys: list[str]) -> tuple[int, int]:
        removed = failed = 0
        for key in keys:
            try:
                storage.delete_object(key)
                removed += 1
            except Exception:
                failed += 1
        return removed, failed

    def _refresh_reports(self) -> None:
        from apps.reports import cache as reports_cache
        from apps.reports import services as reports_services

        reports_services.refresh_kpi_daily()
        reports_cache.invalidate()
