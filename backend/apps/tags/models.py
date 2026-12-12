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
    BatchStatus,
    BoundType,
    EventType,
    Source,
    TagKind,
    TagStatus,
    TamperState,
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
