"""Reports: read-only models over the database views (no migrations create tables for them)."""

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel, File

from .enums import DatasetKind, ExportFormat, ExportStatus


class VehicleStatus(models.Model):
    """One row per registration that is ACTIVE or SUSPENDED (view ``rpt_vehicle_status``). The
    view repeats the legal eligibility rules of ``compliance.eligibility`` in SQL; a parity test
    keeps the two identical."""

    registration = models.OneToOneField(
        "fleet.Registration",
        primary_key=True,
        on_delete=models.DO_NOTHING,
        related_name="+",
        db_column="registration_id",
    )
    vehicle_id = models.UUIDField()
    registration_no = models.CharField(max_length=30)
    plate_no_bn = models.CharField(max_length=40)
    plate_no_en = models.CharField(max_length=40)
    op_zone_id = models.UUIDField()
    ward_id = models.UUIDField(null=True)
    capacity = models.SmallIntegerField()
    owner_person_id = models.UUIDField(null=True)
    registration_status = models.CharField(max_length=10)
    valid_from = models.DateField()
    valid_until = models.DateField()
    economic_life_end = models.DateField()
    registration_ok = models.BooleanField()
    fitness_ok = models.BooleanField()
    fitness_valid_until = models.DateField(null=True)
    overdue_cycles = models.IntegerField()
    dues_ok = models.BooleanField()
    arrears = models.DecimalField(max_digits=14, decimal_places=2)
    legally_eligible = models.BooleanField()
    owner_vehicle_count = models.IntegerField()
    current_driver_count = models.IntegerField()
    last_seen_at = models.DateTimeField(null=True)
    last_seen_result = models.CharField(max_length=14, null=True)  # noqa: DJ001

    class Meta:
        managed = False
        db_table = "rpt_vehicle_status"

    def __str__(self) -> str:
        return str(self.registration_no)


class KpiDaily(models.Model):
    """Flow metrics per day and operating zone (materialised view ``rpt_kpi_daily``, refreshed
    every 15 minutes). Stock numbers (registered, eligible, overdue, suspended, observed) are
    always computed live, never read from here. ``op_zone_id`` is the nil UUID for "no zone"."""

    key = models.CharField(max_length=80, primary_key=True)
    day = models.DateField()
    op_zone_id = models.UUIDField()
    apps_submitted = models.IntegerField()
    apps_approved = models.IntegerField()
    apps_rejected = models.IntegerField()
    sla_breaches = models.IntegerField()
    revenue_total = models.DecimalField(max_digits=14, decimal_places=2)
    revenue_by_channel = models.JSONField()
    revenue_by_fee = models.JSONField()
    scans = models.IntegerField()
    out_of_zone_scans = models.IntegerField()

    class Meta:
        managed = False
        db_table = "rpt_kpi_daily"

    def __str__(self) -> str:
        return str(self.key)


class ReportDefinition(BaseModel):
    """A saved report definition (W11.1): dataset + columns + filters + period, owned by a user
    and scoped to their organisation. ``is_shared`` lets other users in the same organisation run
    and export it."""

    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    dataset = models.CharField(max_length=20, choices=DatasetKind.choices)
    columns = models.JSONField(default=list)  # list of column ids
    filters = models.JSONField(default=dict)  # op_zones / wards / capacity / period params
    period = models.JSONField(default=dict)  # period / start / end
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="report_definitions",
    )
    organisation = models.ForeignKey(
        "iam.Organisation",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="report_definitions",
    )
    is_shared = models.BooleanField(default=False)

    class Meta:
        db_table = "reports_report_definition"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name_en or self.name_bn


class ReportExport(BaseModel):
    """An exported report file (W11.1): generated asynchronously from a saved definition, stored
    privately in MinIO and handed out through a short-lived presigned URL.

    X8.1: the export may also be one of the **thirteen pre-built reports** — then
    ``report_key`` names it and ``definition`` is empty. One row covers both, so the export
    queue, the download link and the purge job do not need a second path."""

    definition = models.ForeignKey(
        ReportDefinition,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="exports",
    )
    # X8.1: the key of the pre-built report this export is of (empty for a saved definition).
    # Exactly one of ``definition`` and ``report_key`` is set.
    report_key = models.CharField(max_length=60, blank=True, default="")
    # X8.1: the filters the export was asked for, kept so the worker builds the file from the
    # same rows the screen showed. Empty for a saved definition (its own filters are on it).
    filters = models.JSONField(default=dict, blank=True)
    format = models.CharField(max_length=10, choices=ExportFormat.choices)
    status = models.CharField(
        max_length=10, choices=ExportStatus.choices, default=ExportStatus.PENDING
    )
    file = models.ForeignKey(
        File,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="report_exports",
    )
    expires_at = models.DateTimeField()
    error = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="report_exports",
    )

    class Meta:
        db_table = "reports_report_export"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.definition_id} {self.format} {self.status}"
