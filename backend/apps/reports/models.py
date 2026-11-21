"""Reports: read-only models over the database views (no migrations create tables for them)."""

from django.db import models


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
