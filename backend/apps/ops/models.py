"""Operations: field scans (violations, cases, complaints and accidents arrive in P6)."""

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.contrib.postgres.fields import ArrayField
from django.db import models

from .enums import ScanResult, ScanSource

SRID = 4326


class RegistrationLastSeen(models.Model):
    """The latest scan of each registration (one row, kept by ``record_scan``), so the reporting
    view can show "last seen" without searching a million scans for every vehicle."""

    registration = models.OneToOneField(
        "fleet.Registration",
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="last_seen",
    )
    scanned_at = models.DateTimeField()
    result = models.CharField(max_length=14, choices=ScanResult.choices)

    class Meta:
        db_table = "ops_registration_last_seen"

    def __str__(self) -> str:
        return f"{self.registration_id} {self.scanned_at}"


class QrResolution(models.Model):
    """Every attempt to open a QR link (R2.2): who, which token, what came back, from where. It
    feeds the scan statistics of P6.1. Append-only; the token is opaque and holds no personal
    data, and nothing about the person or vehicle is stored here."""

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    token = models.CharField(max_length=32)
    target_type = models.CharField(max_length=8, blank=True)
    result = models.CharField(max_length=12)  # OK / NOT_FOUND / NOT_ALLOWED / CITIZEN
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "ops_qr_resolution"
        indexes = [models.Index(fields=["token", "-at"], name="ops_qr_res_token_at")]

    def __str__(self) -> str:
        return f"{self.result} {self.token}"


class FieldScan(models.Model):
    """One QR scan in the field (or at a checkpoint). High volume, so a BIGINT key and no
    ``BaseModel`` columns; append-only. "Operating now (observed)" is computed from this table
    (ADR-010). The scanning app itself is P6.1; here only ``ops.services.record_scan`` writes it."""

    id = models.BigAutoField(primary_key=True)
    registration = models.ForeignKey(
        "fleet.Registration",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="scans",
    )
    qr_token = models.CharField(max_length=32, blank=True)
    scanned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    source = models.CharField(max_length=12, choices=ScanSource.choices)
    scanned_at = models.DateTimeField()
    location = gis.PointField(srid=SRID, null=True, blank=True)
    op_zone_at_location = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    on_restricted_road = models.BooleanField(default=False)
    accuracy_m = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    checkpoint_id = models.UUIDField(null=True, blank=True)  # P6.1 adds the checkpoint table
    result = models.CharField(max_length=14, choices=ScanResult.choices)
    flags = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    note = models.CharField(max_length=300, blank=True)
    client_uuid = models.UUIDField(unique=True)  # offline de-duplication
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ops_field_scan"
        ordering = ["-scanned_at"]
        indexes = [
            models.Index(fields=["scanned_at"], name="ops_scan_at"),
            models.Index(fields=["registration", "-scanned_at"], name="ops_scan_reg_at"),
            models.Index(fields=["result", "scanned_at"], name="ops_scan_result_at"),
        ]

    def __str__(self) -> str:
        return f"scan {self.pk} {self.result}"
