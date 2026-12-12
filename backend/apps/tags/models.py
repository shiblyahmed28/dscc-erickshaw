"""The tag registry (X13.1): batches of chips, the chips, and what happened to them.

``Tag`` holds no key: its keys are diversified from a master key by UID (``keys``, ``crypto``).
``TagEvent`` is append-only: every issue, bind, check and block is a row, and a row is never
changed or deleted (hard rule 6). What a tag is bound **to** (a chassis, a plate) is a typed
reference (``bound_type`` + ``bound_id``) set through ``services.bind``; X13.2 and X13.3 own the
meaning.
"""

from typing import Any

from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import (
    AllocationStatus,
    BatchStatus,
    BoundType,
    EventType,
    PlateOrderKind,
    PlateOrderStatus,
    ReaderKind,
    ReaderStatus,
    ReplacementStatus,
    Source,
    TagKind,
    TagStatus,
    TamperState,
    WatchRule,
    WatchStatus,
)


class TagBatch(BaseModel):
    """One order of chips of one kind from one supplier, encoded with one key id."""

    batch_no = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=14, choices=TagKind.choices)
    supplier = models.CharField(max_length=60)  # the supplier id in the key file
    key_id = models.CharField(max_length=40)
    quantity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=10, choices=BatchStatus.choices, default=BatchStatus.ORDERED
    )
    simulated = models.BooleanField(default=False)  # made by the simulator (development, demo)
    note = models.CharField(max_length=300, blank=True)
    export_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    exported_at = models.DateTimeField(null=True, blank=True)
    manifest_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    manifest_sha256 = models.CharField(max_length=64, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tags_batch"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1), name="tags_batch_quantity_positive"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.batch_no} {self.kind} x{self.quantity}"


class Tag(BaseModel):
    """One chip. ``uid`` is the 7-byte NFC UID (upper-case hex) or, for a UHF tag, the TID; ``epc``
    is the UHF EPC (it can be rewritten, so it identifies but never proves)."""

    batch = models.ForeignKey(TagBatch, on_delete=models.PROTECT, related_name="tags")
    kind = models.CharField(max_length=14, choices=TagKind.choices)
    uid = models.CharField(max_length=48, unique=True)
    epc = models.CharField(max_length=48, blank=True, db_index=True)
    status = models.CharField(max_length=12, choices=TagStatus.choices, default=TagStatus.BLANK)
    status_before_block = models.CharField(max_length=12, blank=True)
    last_counter = models.PositiveIntegerField(
        null=True, blank=True
    )  # the highest counter accepted
    last_challenge = models.CharField(max_length=64, blank=True)  # the last UHF challenge (hash)
    tamper_state = models.CharField(
        max_length=8, choices=TamperState.choices, default=TamperState.UNKNOWN
    )
    bound_type = models.CharField(max_length=8, choices=BoundType.choices, blank=True)
    bound_id = models.UUIDField(null=True, blank=True)
    bound_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    sim_counter = models.PositiveIntegerField(default=0)  # what a simulated chip would show next

    class Meta:
        db_table = "tags_tag"
        ordering = ["batch", "uid"]
        indexes = [
            models.Index(fields=["kind", "status"], name="tags_tag_kind_status_idx"),
            models.Index(fields=["bound_type", "bound_id"], name="tags_tag_bound_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(Q(bound_type="") & Q(bound_id__isnull=True))
                | (~Q(bound_type="") & Q(bound_id__isnull=False)),
                name="tags_tag_bound_both_or_none",
            ),
            # one live tag of a kind per chassis or plate; a blocked or retired one keeps its
            # reference as history and a replacement may be bound
            models.UniqueConstraint(
                fields=["kind", "bound_id"],
                condition=Q(bound_id__isnull=False) & ~Q(status__in=["BLOCKED", "RETIRED"]),
                name="tags_tag_one_live_per_object",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.uid}"


class TagEvent(BaseModel):
    """What happened to a tag, or to a read that named no known tag. Append-only."""

    tag = models.ForeignKey(
        Tag, null=True, blank=True, on_delete=models.PROTECT, related_name="events"
    )
    uid = models.CharField(
        max_length=48, blank=True, db_index=True
    )  # the UID of a read, known or not
    type = models.CharField(max_length=12, choices=EventType.choices)
    source = models.CharField(max_length=5, choices=Source.choices, default=Source.ADMIN)
    actor = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField(default=timezone.now)
    place = models.CharField(max_length=120, blank=True)  # an inspection, a reader, a desk
    reason = models.CharField(max_length=40, blank=True)  # the failure code (officers only)
    authentic = models.BooleanField(null=True, blank=True)
    counter = models.PositiveIntegerField(null=True, blank=True)
    tamper = models.CharField(max_length=8, blank=True)
    flags = models.JSONField(default=list, blank=True)
    context = models.JSONField(default=dict, blank=True)  # what the caller expected
    data = models.JSONField(
        default=dict, blank=True
    )  # never a key, a plaintext block or a full MAC

    class Meta:
        db_table = "tags_event"
        ordering = ["-at", "-created_at"]
        indexes = [models.Index(fields=["tag", "type"], name="tags_event_tag_type_idx")]

    def __str__(self) -> str:
        return f"{self.type} {self.tag_id or self.uid}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise RuntimeError("a tag event is never changed")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise RuntimeError("a tag event is never deleted")


class ChipAllocation(BaseModel):
    """DSCC's issue of chassis chips to one manufacturer for one model licence's quota (X13.2).
    Each line is one chip, and one chassis number: assigned by DSCC from the pattern setting, or
    left empty for the manufacturer to give when it installs the chip."""

    allocation_no = models.CharField(max_length=30, unique=True)
    manufacturer = models.ForeignKey(
        "fleet.Manufacturer", on_delete=models.PROTECT, related_name="chip_allocations"
    )
    approved_model = models.ForeignKey(
        "fleet.ApprovedModel", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # the MODEL licence whose quota this allocation is for (a plain id: licensing sits above)
    licence_id = models.UUIDField(null=True, blank=True, db_index=True)
    quantity = models.PositiveIntegerField()
    numbers_by_dscc = models.BooleanField(default=True)
    status = models.CharField(
        max_length=12, choices=AllocationStatus.choices, default=AllocationStatus.PREPARED
    )
    note = models.CharField(max_length=300, blank=True)
    handed_over_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    handed_over_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    received_at = models.DateTimeField(null=True, blank=True)
    pdf_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1), name="tags_allocation_quantity_positive"
            ),
        ]

    def __str__(self) -> str:
        return self.allocation_no


class ChipAllocationLine(BaseModel):
    """One chip of an allocation and the chassis number it is issued with. ``installed_at`` is
    set when the manufacturer taps it onto that chassis (the first tap is verified)."""

    allocation = models.ForeignKey(ChipAllocation, on_delete=models.PROTECT, related_name="lines")
    tag = models.OneToOneField(Tag, on_delete=models.PROTECT, related_name="allocation_line")
    chassis_no = models.CharField(max_length=50, blank=True)  # normalised
    installed_at = models.DateTimeField(null=True, blank=True)
    installed_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    install_photo = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["allocation", "chassis_no", "created_at"]
        constraints = [
            # one chip per chassis number, ever (a replacement chip takes over its line)
            models.UniqueConstraint(
                fields=["chassis_no"],
                condition=~Q(chassis_no=""),
                name="tags_allocation_line_one_chip_per_chassis_no",
            ),
        ]


class ChipReplacement(BaseModel):
    """A damaged or lost chip: the manufacturer asks, DSCC approves with a reason, the old chip
    is blocked and the line gets a new one (to be installed again)."""

    line = models.ForeignKey(ChipAllocationLine, on_delete=models.PROTECT, related_name="+")
    old_tag = models.ForeignKey(Tag, on_delete=models.PROTECT, related_name="+")
    new_tag = models.ForeignKey(
        Tag, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300)
    status = models.CharField(
        max_length=10, choices=ReplacementStatus.choices, default=ReplacementStatus.REQUESTED
    )
    requested_by = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    decided_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # one open request per chip
            models.UniqueConstraint(
                fields=["old_tag"],
                condition=Q(status="REQUESTED"),
                name="tags_replacement_one_open_per_tag",
            ),
        ]


class PlateOrder(BaseModel):
    """The tags of one plate (X13.3): drawn from stock when the plate is ordered, bound to the
    registration when it arrives, fitted when the three-way check passes. The QR token printed is
    kept so the vendor's print file and the later check agree."""

    order_no = models.CharField(max_length=30, unique=True)
    registration = models.ForeignKey(
        "fleet.Registration", on_delete=models.PROTECT, related_name="plate_orders"
    )
    kind = models.CharField(max_length=12, choices=PlateOrderKind.choices)
    status = models.CharField(
        max_length=10, choices=PlateOrderStatus.choices, default=PlateOrderStatus.ORDERED
    )
    qr_token = models.CharField(max_length=32)
    nfc_tag = models.ForeignKey(Tag, on_delete=models.PROTECT, related_name="+")
    uhf_tag = models.ForeignKey(Tag, on_delete=models.PROTECT, related_name="+")
    body_tag = models.ForeignKey(
        Tag, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    note = models.CharField(max_length=300, blank=True)
    print_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    bound_at = models.DateTimeField(null=True, blank=True)
    bound_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fitted_at = models.DateTimeField(null=True, blank=True)
    fitted_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fit_photo = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fit_check = models.JSONField(default=dict, blank=True)  # server-produced, never client data

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(status__in=["ORDERED", "BOUND"]),
                name="tags_plate_order_one_open_per_registration",
            ),
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(kind="NEW") & ~Q(status="CANCELLED"),
                name="tags_plate_order_one_new_per_registration",
            ),
        ]

    def __str__(self) -> str:
        return self.order_no


# ------------------------------------------------------------------ X13.4: UHF readers


class Reader(BaseModel):
    """A UHF reader that sends its reads to the system (X13.4). One HMAC credential per reader:
    the server keeps it **encrypted** (it must recompute the signature) and shows it once, when it
    is made or rotated. ``adapter`` names the vendor adapter (``integrations.readers``)."""

    code = models.CharField(max_length=40, unique=True)  # the reader id in the signed headers
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=ReaderKind.choices)
    adapter = models.CharField(max_length=20, default="GENERIC_HTTP")
    organisation = models.ForeignKey("iam.Organisation", on_delete=models.PROTECT, related_name="+")
    police_division = models.ForeignKey(
        "police.PoliceDivision", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=ReaderStatus.choices, default=ReaderStatus.ACTIVE
    )
    secret_enc = models.BinaryField()  # ``core.pii.encrypt`` of the credential; never shown again
    credential_rotated_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "tags_reader"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.kind})"


class ReaderBatch(BaseModel):
    """One signed request from a reader. The signature of an accepted request is kept, so the same
    request sent again inside its minute is refused (a replay) and creates nothing twice."""

    reader = models.ForeignKey(Reader, on_delete=models.PROTECT, related_name="batches")
    signature_hash = models.CharField(max_length=64)
    received_at = models.DateTimeField(default=timezone.now)
    read_count = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)  # the same tag at the same reader, again

    class Meta:
        db_table = "tags_reader_batch"
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reader", "signature_hash"], name="tags_reader_batch_one_per_signature"
            )
        ]


class ReaderRead(BaseModel):
    """One tag seen by a reader. ``authenticated`` is true only when the tag answered its TAM1
    challenge correctly; a read without proof identifies a tag but proves nothing about it."""

    batch = models.ForeignKey(ReaderBatch, on_delete=models.PROTECT, related_name="reads")
    reader = models.ForeignKey(Reader, on_delete=models.PROTECT, related_name="reads")
    tag = models.ForeignKey(Tag, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    tid = models.CharField(max_length=48, blank=True)
    epc = models.CharField(max_length=48, blank=True)
    read_at = models.DateTimeField()
    rssi = models.SmallIntegerField(null=True, blank=True)
    antenna = models.PositiveSmallIntegerField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    authenticated = models.BooleanField(default=False)
    outcome = models.CharField(max_length=10)
    reason = models.CharField(max_length=40, blank=True)
    registration = models.ForeignKey(
        "fleet.Registration", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "tags_reader_read"
        ordering = ["-read_at"]
        indexes = [
            models.Index(fields=["reader", "epc", "read_at"], name="tags_read_reader_epc_idx"),
            models.Index(fields=["tag", "read_at"], name="tags_read_tag_idx"),
        ]


class WatchEvent(BaseModel):
    """A read that needs a person's attention (X13.4). Repeats of the same rule on the same vehicle
    or tag inside the dedupe window add to one event. **Only a person closes an event**: no later
    read, authenticated or not, acknowledges, dismisses or downgrades it."""

    rule = models.CharField(max_length=16, choices=WatchRule.choices)
    status = models.CharField(max_length=12, choices=WatchStatus.choices, default=WatchStatus.NEW)
    registration = models.ForeignKey(
        "fleet.Registration", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    tag = models.ForeignKey(Tag, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    uid = models.CharField(max_length=48, blank=True)  # the TID or EPC read, for an unknown tag
    reader = models.ForeignKey(Reader, on_delete=models.PROTECT, related_name="+")
    zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    police_division = models.ForeignKey(
        "police.PoliceDivision", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    read_count = models.PositiveIntegerField(default=1)
    authentic = models.BooleanField(default=False)  # at least one read proved the tag
    detail = models.JSONField(default=dict, blank=True)  # server-made: amounts, distance, speed
    acted_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    acted_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "tags_watch_event"
        ordering = ["-last_seen_at"]
        indexes = [
            models.Index(fields=["status", "-last_seen_at"], name="tags_watch_status_idx"),
            models.Index(fields=["rule", "registration"], name="tags_watch_rule_reg_idx"),
        ]
