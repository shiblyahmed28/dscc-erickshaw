"""Vehicles: manufacturers, approved models, vehicles, photos, ownership, garage links and driver
assignments, registrations, QR tokens and Blue Books (P3.4).

Periods are ``daterange`` ``[start, end)`` with an open end for "current"; the exclusion constraints
that keep them from overlapping are raw SQL in migrations 0002 (AGENTS.md §6).
"""

from datetime import date
from typing import Any

from django.contrib.postgres.fields import DateRangeField
from django.db import models
from django.db.models import PROTECT, OneToOneField, Q
from django.db.models.functions import Upper
from django.utils import timezone
from psycopg.types.range import Range

from apps.core.models import BaseModel, MasterModel

from .enums import (
    LIVE_REGISTRATION_STATUSES,
    AcquiredBy,
    BatteryType,
    ChassisApproval,
    ChassisBatchStatus,
    ChassisPhotoView,
    ChassisSource,
    ChassisStatus,
    DocumentPrintType,
    FreezeReason,
    HandoverStatus,
    ManufacturerStatus,
    ModelStatus,
    PhotoView,
    QrTargetType,
    RegistrationStatus,
    SaleMethod,
    Shift,
    SubmissionStatus,
    VehicleStatus,
)


def open_period(start: date | None = None) -> Range[date]:
    """``[start, ∞)``; ``start`` defaults to today (Asia/Dhaka)."""
    return Range(start or timezone.localdate(), None, "[)")


class Manufacturer(MasterModel):
    """A chassis manufacturer. From W4.1 it has a licence (number and expiry, both required when
    it is created through the admin API), allowed seat capacities and its own organisation; a
    licence that has expired suspends it. ``code`` is what their Excel files use."""

    code = models.CharField(max_length=30, blank=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    contact_person = models.CharField(max_length=150, blank=True)
    licence_no = models.CharField(max_length=60, blank=True)
    licence_valid_to = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=ManufacturerStatus.choices, default=ManufacturerStatus.ACTIVE
    )
    # X5.3: suspended by the expiry job, not by an administrator; a renewal lifts only this
    suspended_for_expiry = models.BooleanField(default=False)
    is_sample = models.BooleanField(default=False)
    # W4.1: one organisation per manufacturer; its users (manufacturer admin/user) belong to it
    # imported by name: ApprovedModel's reverse relation here is also called ``models``, which a
    # type checker may read instead of the module
    organisation = OneToOneField(
        "iam.Organisation",
        null=True,
        blank=True,
        on_delete=PROTECT,
        related_name="manufacturer",
    )

    class Meta:
        ordering = ["name_en"]
        constraints = [
            models.UniqueConstraint(
                Upper("code"),
                condition=~Q(code=""),
                name="fleet_manufacturer_code_uniq",
            )
        ]

    def __str__(self) -> str:
        return self.name_en


class ManufacturerCapacity(BaseModel):
    """A seat count (2 or 4) the DSCC admin allows a manufacturer to build (W4.1)."""

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.PROTECT, related_name="capacities"
    )
    seats = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "fleet_manufacturer_capacity"
        ordering = ["manufacturer_id", "seats"]
        constraints = [
            models.CheckConstraint(condition=Q(seats__in=[2, 4]), name="fleet_mfr_capacity_2_or_4"),
            models.UniqueConstraint(
                fields=["manufacturer", "seats"], name="fleet_mfr_capacity_unique"
            ),
        ]


class ApprovedModel(BaseModel):
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.PROTECT, related_name="models")
    model_name = models.CharField(max_length=100)
    passenger_capacity = models.PositiveSmallIntegerField()
    buet_ref = models.CharField(max_length=120, blank=True)
    approved_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=ModelStatus.choices, default=ModelStatus.APPROVED
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["manufacturer__name_en", "model_name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(passenger_capacity__in=[2, 4]), name="fleet_model_capacity_2_or_4"
            ),
            models.UniqueConstraint(
                fields=["manufacturer", "model_name"], name="fleet_model_unique_per_maker"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.manufacturer} {self.model_name}"


class Vehicle(BaseModel):
    """One physical e-rickshaw. Chassis and motor numbers are stored normalised and are unique
    across every vehicle ever recorded, cancelled ones included (BUSINESS_RULES §9)."""

    chassis_no = models.CharField(max_length=50, unique=True)
    motor_no = models.CharField(max_length=50, unique=True)
    controller_no = models.CharField(max_length=50, blank=True)
    chassis_no_raw = models.CharField(max_length=60, blank=True)
    motor_no_raw = models.CharField(max_length=60, blank=True)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="vehicles"
    )
    model = models.ForeignKey(
        ApprovedModel, null=True, blank=True, on_delete=models.PROTECT, related_name="vehicles"
    )
    manufacturer_name_text = models.CharField(max_length=150, blank=True)
    # X16: the model name an applicant typed for a chassis that is not in the master (no FK then)
    model_name_text = models.CharField(max_length=100, blank=True)
    passenger_capacity = models.PositiveSmallIntegerField()
    body_colour = models.CharField(max_length=50, blank=True)
    manufacture_year = models.PositiveSmallIntegerField(null=True, blank=True)
    insurance_policy_no = models.CharField(max_length=60, blank=True)  # Rule 4(14)
    battery_type = models.CharField(max_length=60, blank=True)
    battery_count = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=12, choices=VehicleStatus.choices, default=VehicleStatus.DRAFT
    )
    # R3.2: where the chassis data came from; "" for vehicles recorded before the chassis master
    chassis_master = models.ForeignKey(
        "ChassisMaster",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="vehicles",
    )
    chassis_source = models.CharField(max_length=7, choices=ChassisSource.choices, blank=True)
    # master-filled fields changed after selection: [{"field", "master", "value"}] (audited too)
    fields_edited_from_master = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(passenger_capacity__in=[2, 4]), name="fleet_vehicle_capacity_2_or_4"
            ),
        ]

    def __str__(self) -> str:
        return self.chassis_no


class VehiclePhoto(BaseModel):
    """History is kept: a replacement flips ``is_current`` from the old row to the new one."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="photos")
    view = models.CharField(max_length=12, choices=PhotoView.choices)
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    taken_at = models.DateTimeField(default=timezone.now)
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["view", "-taken_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle", "view"],
                condition=Q(is_current=True),
                name="fleet_photo_one_current_per_view",
            )
        ]


class VehicleOwnership(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="ownerships")
    person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="vehicle_ownerships"
    )
    period = DateRangeField()
    acquired_by = models.CharField(max_length=12, choices=AcquiredBy.choices)
    # string id until workflow_application exists (P2.3)
    application_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class VehicleGarage(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="garage_links")
    garage = models.ForeignKey("geo.Garage", on_delete=models.PROTECT, related_name="vehicle_links")
    period = DateRangeField()
    is_primary = models.BooleanField(default=True)
    # X1.2: when and why the link was closed (a same-day period becomes empty and keeps no date)
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_reason = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-created_at"]


class DriverAssignment(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="assignments")
    driver_person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="driver_assignments"
    )
    shift = models.CharField(max_length=6, choices=Shift.choices)
    period = DateRangeField()
    assigned_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    ended_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def is_active_on(self, on: date) -> bool:
        period: Any = self.period
        return bool(period.lower <= on and (period.upper is None or on < period.upper))


class Registration(BaseModel):
    """The legal registration / licence of a vehicle (Rule 4(4), Schedule III). Created only by the
    issuance service; history is never deleted, status changes are logged."""

    registration_no = models.CharField(max_length=30, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="registrations")
    owner_person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="registrations"
    )  # the owner at issue
    op_zone = models.ForeignKey(
        "geo.OpZone", on_delete=models.PROTECT, related_name="registrations"
    )
    # a plain id: fleet sits below workflow
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    area_code_bn = models.CharField(max_length=4)  # copy of the zone's code at issue
    area_code_en = models.CharField(max_length=4)
    plate_serial = models.PositiveIntegerField()
    plate_no_bn = models.CharField(max_length=40, unique=True)
    plate_no_en = models.CharField(max_length=40, unique=True)
    first_registered_on = models.DateField()
    valid_from = models.DateField()
    valid_until = models.DateField()
    economic_life_end = models.DateField()
    status = models.CharField(
        max_length=10, choices=RegistrationStatus.choices, default=RegistrationStatus.ACTIVE
    )
    status_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["-created_at"], name="fleet_reg_created_desc")]
        constraints = [
            models.UniqueConstraint(
                fields=["area_code_bn", "plate_serial"], name="fleet_registration_plate_unique"
            ),
            models.UniqueConstraint(
                fields=["vehicle"],
                condition=Q(status__in=LIVE_REGISTRATION_STATUSES),
                name="fleet_registration_one_live_per_vehicle",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__gt=models.F("valid_from")),
                name="fleet_registration_valid_range",
            ),
        ]

    def __str__(self) -> str:
        return self.registration_no


class RegistrationStatusHistory(BaseModel):
    """Append-only log of every status change (including the first, ``from_status`` empty)."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="status_history"
    )
    from_status = models.CharField(max_length=10, blank=True)
    to_status = models.CharField(max_length=10, choices=RegistrationStatus.choices)
    reason = models.TextField(blank=True)
    case_id = models.UUIDField(null=True, blank=True)
    actor = models.ForeignKey("iam.User", null=True, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "created_at"]


class RegistrationNumberHistory(BaseModel):
    """Append-only: the plate number a registration carried before it was re-formatted, for
    example when the owner moved to another ward (W8.1). The serial never changes."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="number_history"
    )
    old_plate_no_bn = models.CharField(max_length=40)
    old_plate_no_en = models.CharField(max_length=40)
    new_plate_no_bn = models.CharField(max_length=40)
    new_plate_no_en = models.CharField(max_length=40)
    reason = models.CharField(max_length=200)
    application_id = models.UUIDField(null=True, blank=True)
    actor = models.ForeignKey("iam.User", null=True, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "created_at"]


class QrToken(BaseModel):
    """The opaque token printed as a QR code (R2.2). ``target_type`` VEHICLE (the plate: a
    registration) or OWNER (the card: a person); ``target_id`` is that vehicle's or person's id.
    One live token per target; re-issuing revokes the old one."""

    registration = models.ForeignKey(
        Registration, null=True, blank=True, on_delete=models.PROTECT, related_name="qr_tokens"
    )
    target_type = models.CharField(
        max_length=8, choices=QrTargetType.choices, default=QrTargetType.VEHICLE
    )
    target_id = models.UUIDField(null=True, db_index=True)
    token = models.CharField(max_length=32, unique=True)
    issued_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoke_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-issued_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(revoked_at__isnull=True),
                name="fleet_qr_one_live_per_registration",
            ),
            models.UniqueConstraint(
                fields=["target_type", "target_id"],
                condition=Q(revoked_at__isnull=True),
                name="fleet_qr_one_live_per_target",
            ),
        ]


class BlueBook(BaseModel):
    """What was printed in a Blue Book. ``snapshot`` keeps exactly those values; a re-issue adds a
    new row and points the old one at it with ``superseded_by``."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="blue_books"
    )
    blue_book_no = models.CharField(max_length=30, unique=True)
    garage = models.ForeignKey(
        "geo.Garage", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    snapshot = models.JSONField()
    issued_on = models.DateField()
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    plate_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    plate_sheet_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    superseded_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="supersedes"
    )

    class Meta:
        ordering = ["-issued_on", "-created_at"]


class DocumentPrint(BaseModel):
    """One printed plate or card (R5.2, R5.3). Append-only: it records which paid invoice the print
    used (an invoice pays once per document type, so a renewal invoice can pay for a plate and a
    card), for which renewal cycle, and the PDF that was made, so a reprint needs a new payment."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="document_prints"
    )
    doc_type = models.CharField(max_length=8, choices=DocumentPrintType.choices)
    cycle_no = models.PositiveSmallIntegerField()
    invoice = models.ForeignKey(
        "finance.Invoice",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="document_prints",
    )
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    settings_snapshot = models.JSONField(default=dict)
    printed_at = models.DateTimeField(default=timezone.now)
    # X17: a defective card re-printed by a super admin points at the print it replaces
    reprint_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reprints"
    )
    reprint_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        db_table = "fleet_document_print"
        ordering = ["-printed_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice", "doc_type"],
                condition=Q(invoice__isnull=False),
                name="fleet_document_print_invoice_once",
            )
        ]


# ------------------------------------------------------------------ chassis master (R3.1)


class ChassisImportBatch(BaseModel):
    """One applied Excel import of chassis records; rolled back as a whole while every row is
    still AVAILABLE."""

    file_name = models.CharField(max_length=200)
    rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=12, choices=ChassisBatchStatus.choices, default=ChassisBatchStatus.APPLIED
    )
    rolled_back_at = models.DateTimeField(null=True, blank=True)
    created_makers = models.JSONField(default=list)  # manufacturers the import created

    class Meta:
        ordering = ["-created_at"]


class ChassisBatch(BaseModel):
    """A manufacturer's submission: chassis added by hand or imported together (W4.1). Rows carry
    their own approval status; W4.2 reviews them one by one or as a batch."""

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.PROTECT, related_name="chassis_batches"
    )
    batch_no = models.CharField(max_length=30, unique=True)
    source_file_name = models.CharField(max_length=200, blank=True)
    status = models.CharField(
        max_length=10, choices=SubmissionStatus.choices, default=SubmissionStatus.DRAFT
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "fleet_chassis_batch"
        ordering = ["-created_at"]


class ChassisMaster(BaseModel):
    """A chassis the manufacturer built, kept by DSCC staff. Numbers are stored normalised and
    never reused (R-D27): a USED record stays for ever."""

    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.PROTECT, related_name="chassis")
    chassis_no = models.CharField(max_length=50, unique=True)
    motor_no = models.CharField(max_length=50, unique=True)
    chassis_no_raw = models.CharField(max_length=60, blank=True)
    motor_no_raw = models.CharField(max_length=60, blank=True)
    model = models.CharField(max_length=100, blank=True)
    manufacture_year = models.PositiveSmallIntegerField(null=True, blank=True)
    colour = models.CharField(max_length=50, blank=True)
    seat_capacity = models.PositiveSmallIntegerField()
    body_type = models.CharField(max_length=60, blank=True)
    length_mm = models.PositiveIntegerField(null=True, blank=True)
    width_mm = models.PositiveIntegerField(null=True, blank=True)
    height_mm = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=ChassisStatus.choices, default=ChassisStatus.AVAILABLE
    )
    blocked_reason = models.TextField(blank=True)
    # a plain id: fleet sits below workflow (R3.2 fills it)
    reserved_by_application_id = models.UUIDField(null=True, blank=True)
    used_by_vehicle = models.ForeignKey(
        Vehicle, null=True, blank=True, on_delete=models.PROTECT, related_name="chassis_records"
    )
    import_batch = models.ForeignKey(
        ChassisImportBatch,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="chassis",
    )
    remarks = models.TextField(blank=True)
    # W4.1 manufacturer submission
    batch = models.ForeignKey(
        ChassisBatch, null=True, blank=True, on_delete=models.PROTECT, related_name="chassis"
    )
    approval_status = models.CharField(
        max_length=10, choices=ChassisApproval.choices, default=ChassisApproval.APPROVED
    )
    approved_model = models.ForeignKey(
        ApprovedModel, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # W4.2 review: the reviewer's reason when a row is returned, rejected or disapproved
    review_note = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    controller_no = models.CharField(max_length=60, blank=True)
    speed_limiter_kmh = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    horn_db = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    speedometer_fitted = models.BooleanField(null=True, blank=True)
    speedometer_no = models.CharField(max_length=60, blank=True)
    # X5.4: the MODEL licence (a plain id: fleet sits below licensing in migrations) whose quota
    # this chassis took a place of; empty for records DSCC staff added
    quota_licence_id = models.UUIDField(null=True, blank=True, db_index=True)
    # X5.4: a frozen chassis cannot be sold, claimed, picked or registered until unfrozen
    frozen_at = models.DateTimeField(null=True, blank=True)
    freeze_reason = models.CharField(max_length=20, choices=FreezeReason.choices, blank=True)
    unfrozen_at = models.DateTimeField(null=True, blank=True)
    # who may register it: only keyed hashes are kept (X2.2 lookup, X5.4 sale record)
    sold_to_nid_hash = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    claim_code_hash = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001

    class Meta:
        ordering = ["manufacturer__name_en", "chassis_no"]
        indexes = [
            models.Index(fields=["manufacturer", "status"], name="fleet_chassis_maker_status"),
            models.Index(fields=["approval_status", "status"], name="fleet_chassis_approval"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(seat_capacity__in=[2, 4]), name="fleet_chassis_seats_2_or_4"
            ),
            models.CheckConstraint(
                condition=~Q(status="BLOCKED") | ~Q(blocked_reason=""),
                name="fleet_chassis_blocked_has_reason",
            ),
            models.CheckConstraint(
                condition=Q(status="USED", used_by_vehicle__isnull=False)
                | (~Q(status="USED") & Q(used_by_vehicle__isnull=True)),
                name="fleet_chassis_used_has_vehicle",
            ),
            models.CheckConstraint(
                condition=Q(status="RESERVED", reserved_by_application_id__isnull=False)
                | (~Q(status="RESERVED") & Q(reserved_by_application_id__isnull=True))
                | Q(status="USED"),
                name="fleet_chassis_reserved_has_application",
            ),
        ]

    def __str__(self) -> str:
        return self.chassis_no


class ChassisSale(BaseModel):
    """X5.4: a manufacturer's sale of one chassis. Append-only: a later record closes the earlier
    one. The sale code is never stored here (the chassis keeps its keyed hash); a buyer's NID is
    kept encrypted, with its hash."""

    chassis = models.ForeignKey(ChassisMaster, on_delete=models.PROTECT, related_name="sales")
    method = models.CharField(max_length=4, choices=SaleMethod.choices)
    dealer_name = models.CharField(max_length=150)
    sold_on = models.DateField()
    invoice_no = models.CharField(max_length=60)
    buyer_nid_encrypted = models.BinaryField(null=True, blank=True)
    buyer_nid_hash = models.CharField(max_length=64, blank=True)
    buyer_nid_last4 = models.CharField(max_length=4, blank=True)
    code_issued_at = models.DateTimeField(null=True, blank=True)
    code_count = models.PositiveSmallIntegerField(default=0)  # codes made for this sale
    is_current = models.BooleanField(default=True)

    class Meta:
        db_table = "fleet_chassis_sale"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["chassis"],
                condition=Q(is_current=True),
                name="fleet_chassis_one_current_sale",
            )
        ]

    @property
    def nid_encrypted(self) -> Any:
        """So ``pii.plain_nid`` reads the buyer's NID like any other holder."""
        return self.buyer_nid_encrypted


class ChassisClaimAttempt(BaseModel):
    """X5.4: a refused citizen chassis check. A row is written for every refusal (also for a
    number that does not exist, so both take the same time); only ``counted`` rows (a known
    chassis with the wrong sale code and not the buyer) lead to a freeze."""

    chassis = models.ForeignKey(
        ChassisMaster,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="claim_attempts",
    )
    user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    counted = models.BooleanField(default=False)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "fleet_chassis_claim_attempt"
        ordering = ["-at"]
        indexes = [models.Index(fields=["chassis", "at"], name="fleet_claim_chassis_at")]


class ChassisPhoto(BaseModel):
    chassis = models.ForeignKey(ChassisMaster, on_delete=models.PROTECT, related_name="photos")
    view = models.CharField(max_length=14, choices=ChassisPhotoView.choices)
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["view", "-created_at"]


class Battery(BaseModel):
    """A battery set. The one linked to a chassis record is its *initial* battery; replacements
    are plain rows installed on a vehicle through ``VehicleBattery``."""

    chassis = models.OneToOneField(
        ChassisMaster, null=True, blank=True, on_delete=models.PROTECT, related_name="battery"
    )
    type = models.CharField(max_length=12, choices=BatteryType.choices, default=BatteryType.OTHER)
    capacity_ah = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    voltage_v = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    brand = models.CharField(max_length=80, blank=True)
    serial_no = models.CharField(max_length=80, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    count = models.PositiveSmallIntegerField(default=1)  # batteries in the set
    remarks = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "batteries"


class VehicleBattery(BaseModel):
    """Which battery set a vehicle carries and since when; the old rows stay as history."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="battery_history")
    battery = models.ForeignKey(Battery, on_delete=models.PROTECT, related_name="installations")
    installed_on = models.DateField()
    removed_on = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-installed_on", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle"],
                condition=Q(removed_on__isnull=True),
                name="fleet_vehicle_one_current_battery",
            ),
            models.CheckConstraint(
                condition=Q(removed_on__isnull=True) | Q(removed_on__gte=models.F("installed_on")),
                name="fleet_vehicle_battery_period_ok",
            ),
        ]


class DocumentHandover(BaseModel):
    """The handover of a new registration's documents to its owner at the DSCC desk (W7.2): an
    officer starts it, a one-time code goes to the owner's email or mobile, and after the owner
    tells the code the items are ticked and the handover is DELIVERED. Append-only: it is the log
    (items, officer, times, channel, resends, wrong tries) and is never deleted."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="handovers"
    )
    # a plain id: fleet sits below workflow
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=10, choices=HandoverStatus.choices, default=HandoverStatus.STARTED
    )
    channel = models.CharField(max_length=5)  # EMAIL or SMS
    target_hint = models.CharField(max_length=254, blank=True)  # the contact, in full (ADR-X01)
    otp = models.ForeignKey(
        "iam.Otp", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    started_by = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    started_at = models.DateTimeField(default=timezone.now)
    resend_count = models.PositiveSmallIntegerField(default=0)
    wrong_tries = models.PositiveSmallIntegerField(default=0)
    items = models.JSONField(default=list, blank=True)  # HandoverItem values delivered
    other_items = models.CharField(max_length=300, blank=True)
    delivered_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "fleet_document_handover"
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(status="STARTED"),
                name="fleet_handover_one_started",
            ),
            # X18 (the human, 2026-12-22): a collection may be partial, so a registration can have
            # more than one DELIVERED handover (the plate and card follow the Blue Book). The old
            # ``fleet_handover_one_delivered`` constraint is gone; ``workflow.handover`` keeps each
            # item handed over once.
        ]
